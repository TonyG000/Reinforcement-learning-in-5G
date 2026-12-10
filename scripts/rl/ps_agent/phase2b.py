#!/usr/bin/env python3
"""Phase 2b (13 Oct 2026): retrain the pipeline agent offline for the LIVE run on the UPF.
Differences from phase 2 (phase2.py), both asked by the user:
  - action space = 792 configurations: the reduced 660 (no order-EDF, no virtual clock, no RED/CoDel, no whole-link
    bucket) plus the hybrid outer rule EDFV (voice first, EDF between gaming and best-effort) added on 13 Oct;
  - every mix fits the testbed: one UE tunnel per flow, 30 tunnels, 6 best-effort flows -> calls + gaming flows <= 18 (24 working tunnels).
Traffic: 20 Mbit/s link, total offered 1.1 of the link, the mix changes. Pool of 48 random mixes (calls 4/8/12/16, gaming
flows 2/4/6/8, gaming load 0.2-1.0, sometimes one flow at 2x/4x), seeds 11-40. Test trajectory: 12 epochs, none in the pool,
replayable on the testbed. Usage: phase2b.py train --seed S [--shield] | pool"""
import argparse
import csv
import json
import os
import sys
import time

import numpy as np
import gymnasium as gym

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ps_theory"))
import space as X                                                  # noqa: E402
import ps_study3 as S                                              # noqa: E402
import phase2 as P2                                                # noqa: E402

OUT = os.path.join(S.P.ROOT, "results", "pktsched", "phase2b")
MAX_QOS_FLOWS = 18                                                 # 24 working UE tunnels on 13 Oct (26 up, 2 dead) - 6 best-effort flows
TEST_EPOCHS = [  # (calls, gaming flows, gaming load, heavy); calls + gaming flows <= 18 (testbed tunnels)
    (4, 8, 0.30, None), (4, 8, 0.60, None), (4, 8, 0.80, None), (4, 8, 0.95, None), (4, 8, 1.05, None),
    (4, 8, 0.80, 2), (12, 6, 0.60, None), (14, 4, 0.45, None), (12, 6, 0.80, None), (10, 8, 0.85, 4),
    (8, 2, 0.25, None), (4, 8, 0.90, None)]


def train_pool(n=48, seed=7):
    rng = np.random.default_rng(seed)
    test = {P2.mix_key(*e) for e in TEST_EPOCHS}
    out, keys = [], set()
    while len(out) < n:
        nv = int(rng.choice([4, 8, 10, 12, 14, 16]))
        ng = int(rng.choice([2, 4, 6, 8]))
        if nv + ng > MAX_QOS_FLOWS:
            continue
        g = float(rng.choice([0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 1.0, 1.05]))
        heavy = int(rng.choice([2, 4])) if (rng.random() < 0.25 and ng >= 4) else None
        k = P2.mix_key(nv, ng, g, heavy)
        if k in test or k in keys:
            continue
        keys.add(k)
        out.append((nv, ng, g, heavy))
    return out


def test_keys():
    return [P2.register(*e) for e in TEST_EPOCHS]


class MixEnv2(gym.Env):
    def __init__(self, keys, shield=False, seed=0):
        import t5
        self.t5 = t5
        self.keys, self.shield = keys, shield
        self.rng = np.random.default_rng(seed)
        self.action_space = gym.spaces.MultiDiscrete(list(X.NVEC_V3))
        self.observation_space = gym.spaces.Box(0.0, 2.0, shape=(8,), dtype=np.float32)
        self.scn = None

    def reset(self, *, seed=None, options=None):
        if seed is not None:
            self.rng = np.random.default_rng(seed)
        self.scn = self.keys[int(self.rng.integers(len(self.keys)))]
        return np.array(X.descriptor(self.scn), dtype=np.float32), {}

    def step(self, action):
        cid = X.to_cid_v3(action)
        exe, status = self.t5.shield_or_flag(cid, self.scn) if self.shield else (cid, "off")
        rep = int(self.rng.choice(X.TRAIN_REPS))
        try:
            o = P2.run_one(self.scn, rep, exe)
        except Exception:
            o = dict(score=float("nan"), fail=True, reason="error", be_frac=0.0, reward=-40.0, voice=float("nan"), gaming=float("nan"), be_mbps=0)
        o.update(cid=cid, executed=exe, shielded=(exe != cid), shield_status=status, scn=self.scn, rep=rep)
        return np.array(X.descriptor(self.scn), dtype=np.float32), float(o["reward"]), True, False, o


def train(seed, shield, updates=300, n_envs=5, n_steps=8):
    import torch
    from stable_baselines3 import PPO
    from stable_baselines3.common.vec_env import SubprocVecEnv
    from stable_baselines3.common.callbacks import BaseCallback
    os.makedirs(OUT, exist_ok=True)
    pool = [P2.register(*m) for m in train_pool()]
    tkeys = test_keys()
    for k in pool + tkeys:
        if k not in S.MAXFRAME:
            S.MAXFRAME[k] = S.max_frame_pkts(k, range(1, 11))
    tag = f"s{seed}" + ("_shield" if shield else "")
    logp = os.path.join(OUT, f"train_{tag}.csv")
    venv = SubprocVecEnv([(lambda k=k: MixEnv2(pool, shield, seed=1000 * seed + k)) for k in range(n_envs)], start_method="fork")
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
            picks = [X.to_cid_v3(a) for a in dist.mode().cpu().numpy()]
            ent = float(dist.entropy().mean())
        ch = sum(a != b for a, b in zip(picks, last)) if last else len(picks)
        last = picks
        r = np.array(st.rows, dtype=float)
        w.writerow([u, model.num_timesteps, f"{r[:, 0].mean():.3f}", f"{r[:, 1].mean():.3f}", f"{r[:, 2].mean():.3f}", f"{ent:.3f}", ch,
                    f"{time.time() - t0:.0f}"])
        fh.flush()
        if u % 25 == 0:
            print(f"{tag}: update {u}, reward {r[:, 0].mean():.2f}, fail {r[:, 1].mean():.2f}, entropy {ent:.2f}, {time.time() - t0:.0f} s", flush=True)
    model.save(os.path.join(OUT, f"ppo_{tag}"))
    json.dump(dict(seed=seed, shield=shield, updates=updates, runs=model.num_timesteps, test_picks=dict(zip(tkeys, picks)),
                   seconds=time.time() - t0, space="v3-792"), open(logp + ".done", "w"), indent=1)
    venv.close()
    print(f"{tag}: done", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["train", "pool"])
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--shield", action="store_true")
    ap.add_argument("--updates", type=int, default=300)
    ap.add_argument("--envs", type=int, default=5)
    a = ap.parse_args()
    if a.cmd == "pool":
        for m in train_pool():
            print(P2.register(*m))
        print("test:", test_keys())
    else:
        train(a.seed, a.shield, a.updates, a.envs)
