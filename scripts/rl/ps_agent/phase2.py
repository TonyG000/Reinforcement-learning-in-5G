#!/usr/bin/env python3
"""Phase 2 — the pipeline agent under a changing traffic mix (simulator), with and without the T5 shield.

Traffic: link 20 Mbit/s, total offered load fixed at 1.1 of the link (best-effort fills to 1.1, never below 0.1), the MIX
changes: number of calls, number of gaming flows, gaming load, optionally one gaming flow at 2x / 4x its guaranteed rate.
  train pool : 48 random mixes (rng 7), training seeds 11-40
  test run   : 12 epochs (a hand-made shifting trajectory, none of them in the pool), test seeds 1-10
Each epoch is simulated as its own run (piecewise-stationary): switching transients are NOT modelled (that is the
switching-bound item). The agent observes the 8-number traffic descriptor of the epoch and picks one configuration.
Usage: phase2.py train --seed S [--shield] | phase2.py eval"""
import argparse
import csv
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ps_theory"))
import space as X                                                  # noqa: E402
import ps_study3 as S                                              # noqa: E402
from pipeline_env import outcome                                   # noqa: E402

OUT = os.path.join(S.P.ROOT, "results", "pktsched", "phase2")
TOTAL = 1.1
C = 20e6
TEST_EPOCHS = [  # (calls, gaming flows, gaming load as fraction of the link, heavy factor or None)
    (4, 8, 0.30, None), (4, 8, 0.55, None), (4, 8, 0.75, None), (4, 8, 0.90, None), (4, 8, 1.00, None),
    (4, 8, 0.80, 2), (16, 6, 0.60, None), (32, 4, 0.40, None), (32, 4, 0.70, None), (24, 8, 0.85, 4),
    (8, 2, 0.20, None), (4, 8, 0.95, None)]


def mix_key(nv, ng, g, heavy):
    return f"p2-v{nv}-g{ng}-{g:.2f}" + (f"-h{heavy}" if heavy else "")


def register(nv, ng, g, heavy):
    k = mix_key(nv, ng, g, heavy)
    if k not in S.SCN:
        if heavy:
            hv = heavy * S.GFBR["gaming"]
            rest = max(g * C - hv, 0.1 * C) / (ng - 1)
            gaming = [hv] + [rest] * (ng - 1)
        else:
            gaming = [g * C / ng] * ng
        vfrac = nv * S.VOICE_WIRE / C
        be = max(S.BE_MIN, TOTAL - vfrac - sum(gaming) / C)
        S.SCN[k] = S._scn(C=C, nv=nv, gaming=gaming, nb=6, be=be, heavy=(0 if heavy else None))
    return k


def train_pool(n=48, seed=7):
    rng = np.random.default_rng(seed)
    test = {mix_key(*e) for e in TEST_EPOCHS}
    out = []
    while len(out) < n:
        nv = int(rng.choice([4, 8, 16, 24, 32]))
        ng = int(rng.choice([2, 4, 6, 8]))
        g = float(rng.choice([0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 1.0]))
        heavy = int(rng.choice([2, 4])) if (rng.random() < 0.25 and ng >= 4) else None
        k = mix_key(nv, ng, g, heavy)
        if k in test or k in [mix_key(*o) for o in out]:
            continue
        out.append((nv, ng, g, heavy))
    return out


def test_keys():
    return [register(*e) for e in TEST_EPOCHS]


def run_one(scn, rep, cid):
    if scn not in S.MAXFRAME:                                      # (setdefault would recompute it every call)
        S.MAXFRAME[scn] = S.max_frame_pkts(scn, range(1, 11))
    g, lf = S.sim_one(scn, rep, cid)
    return outcome(g, lf)


# ------------------------------------------------------------------------------------------------ environment
import gymnasium as gym                                            # noqa: E402


class MixEnv(gym.Env):
    def __init__(self, keys, shield=False, seed=0):
        import t5
        self.t5 = t5
        self.keys = keys
        self.shield = shield
        self.rng = np.random.default_rng(seed)
        self.action_space = gym.spaces.MultiDiscrete(list(X.NVEC))
        self.observation_space = gym.spaces.Box(0.0, 2.0, shape=(8,), dtype=np.float32)
        self.scn = None

    def reset(self, *, seed=None, options=None):
        if seed is not None:
            self.rng = np.random.default_rng(seed)
        self.scn = self.keys[int(self.rng.integers(len(self.keys)))]
        return np.array(X.descriptor(self.scn), dtype=np.float32), {}

    def step(self, action):
        cid = X.to_cid(action)
        exe, status = self.t5.shield_or_flag(cid, self.scn) if self.shield else (cid, "off")
        rep = int(self.rng.choice(X.TRAIN_REPS))
        try:
            o = run_one(self.scn, rep, exe)
        except Exception as e:
            o = dict(score=float("nan"), fail=True, reason="error", be_frac=0.0, reward=-40.0, voice=float("nan"), gaming=float("nan"), be_mbps=0)
        o.update(cid=cid, executed=exe, shielded=(exe != cid), shield_status=status, scn=self.scn, rep=rep)
        obs = np.array(X.descriptor(self.scn), dtype=np.float32)
        return obs, float(o["reward"]), True, False, o


def make(keys, shield, k, seed):
    def f():
        for kk in keys:                                            # scenario registry lives in each worker process
            pass
        return MixEnv(keys, shield, seed=1000 * seed + k)
    return f


def train(seed, shield, updates=400, n_envs=5, n_steps=8):
    import torch
    from stable_baselines3 import PPO
    from stable_baselines3.common.vec_env import SubprocVecEnv
    from stable_baselines3.common.callbacks import BaseCallback
    os.makedirs(OUT, exist_ok=True)
    pool = [register(*m) for m in train_pool()]
    tkeys = test_keys()
    for k in pool:                                                 # frame table once, in the parent (workers inherit it)
        if k not in S.MAXFRAME:
            S.MAXFRAME[k] = S.max_frame_pkts(k, range(1, 11))
    tag = f"s{seed}" + ("_shield" if shield else "")
    logp = os.path.join(OUT, f"train_{tag}.csv")
    venv = SubprocVecEnv([make(pool, shield, k, seed) for k in range(n_envs)], start_method="fork")
    model = PPO("MlpPolicy", venv, n_steps=n_steps, batch_size=n_envs * n_steps, n_epochs=4, learning_rate=1e-3, ent_coef=0.005,
                gamma=1.0, gae_lambda=1.0, seed=seed, verbose=0, device="cpu", policy_kwargs=dict(net_arch=[64, 64]))

    class St(BaseCallback):
        def __init__(self):
            super().__init__()
            self.rows = []

        def _on_step(self):
            for i in self.locals.get("infos", []):
                if "score" in i:
                    self.rows.append((i["reward"], i["fail"], i["shielded"]))
            return True

    st = St()
    fh = open(logp, "w", newline="")
    w = csv.writer(fh)
    w.writerow(["update", "runs", "reward_mean", "fail_frac", "shield_frac", "entropy_mean", "test_picks_changed", "seconds"])
    obs_t = torch.as_tensor(np.array([X.descriptor(k) for k in tkeys], dtype=np.float32))
    last, t0 = None, time.time()
    for u in range(1, updates + 1):
        st.rows = []
        model.learn(total_timesteps=n_envs * n_steps, reset_num_timesteps=False, callback=st)
        with torch.no_grad():
            dist = model.policy.get_distribution(obs_t)
            picks = [X.to_cid(a) for a in dist.mode().cpu().numpy()]
            ent = float(dist.entropy().mean())
        ch = sum(a != b for a, b in zip(picks, last)) if last else len(picks)
        last = picks
        r = np.array(st.rows, dtype=float)
        w.writerow([u, model.num_timesteps, f"{r[:, 0].mean():.3f}", f"{r[:, 1].mean():.3f}", f"{r[:, 2].mean():.3f}", f"{ent:.3f}", ch,
                    f"{time.time() - t0:.0f}"])
        fh.flush()
        if u % 25 == 0:
            print(f"{tag}: update {u}, reward {r[:, 0].mean():.2f}, fail {r[:, 1].mean():.2f}, shield {r[:, 2].mean():.2f}, "
                  f"entropy {ent:.2f}, test picks changed {ch}, {time.time() - t0:.0f} s", flush=True)
    model.save(os.path.join(OUT, f"ppo_{tag}"))
    json.dump(dict(seed=seed, shield=shield, updates=updates, runs=model.num_timesteps, test_picks=dict(zip(tkeys, picks)),
                   seconds=time.time() - t0), open(logp + ".done", "w"), indent=1)
    venv.close()
    print(f"{tag}: done", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["train", "pool"])
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--shield", action="store_true")
    ap.add_argument("--updates", type=int, default=400)
    ap.add_argument("--envs", type=int, default=5)
    a = ap.parse_args()
    if a.cmd == "pool":
        for m in train_pool():
            k = register(*m)
            print(k, [round(x, 3) for x in X.descriptor(k)])
        print("test:", [register(*e) for e in TEST_EPOCHS])
    else:
        train(a.seed, a.shield, a.updates, a.envs)
