#!/usr/bin/env python3
"""Phase 2c, step 2 (14 Oct 2026): train the pipeline agent from the exact score table (phase2c_table.py).
Each step: a training mix is drawn, the agent observes its 8-number traffic descriptor and picks one of the 528
configurations (the shielded agent's pick goes through the T5 shield); reward = the configuration's mean score on that mix
over seeds 11-15 MINUS the best mean score on that mix (regret, <= 0). Score per run = -(voice + gaming miss %) - 20 if it
fails the gate + 0.4 x best-effort delivered fraction (as before). Because the reward is exact and relative to the best for
THIS mix, the only way to score well is to choose per mix.
Convergence log every 25 updates: mean regret of the greedy picks over the 48 training mixes, number of distinct picks.
Usage: phase2c_train.py --seed S [--shield] [--updates N]"""
import argparse
import csv
import gzip
import json
import math
import os
import sys
import time
from collections import defaultdict

import numpy as np
import gymnasium as gym

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ps_theory"))
import space as X                                                  # noqa: E402
import ps_study3 as S                                              # noqa: E402
import phase2 as P2                                                # noqa: E402
import phase2b as B                                                # noqa: E402
import t5                                                          # noqa: E402

OUT = os.environ.get("PHASE2C_OUT", os.path.join(S.P.ROOT, "results", "pktsched", "phase2c"))
FAIL_PENALTY, BE_WEIGHT = 20.0, 0.4
# phase 2d (14 Oct): with PHASE2C_OBS = obs_samples.json the agent observes what the live controller measures (traffic since
# the last session change, at a random decision time of a random seed) instead of the exact nominal descriptor
OBS = json.load(open(os.environ["PHASE2C_OBS"]))["samples"] if os.environ.get("PHASE2C_OBS") else None


def load_table(path=os.path.join(OUT, "train_table.csv.gz")):
    """-> score[mix][cfg] = mean over seeds of the per-run score; fails[mix][cfg] = number of failing seeds"""
    acc = defaultdict(lambda: defaultdict(list))
    with gzip.open(path, "rt") as fh:
        for r in csv.DictReader(fh):
            v, g = float(r["voice"]), float(r["gaming"])
            off = float(r["be_off"])
            bef = float(r["be_mbps"]) / off if off > 0 else 0.0
            fail = r["fail"] == "1"
            acc[r["scn"]][r["cfg"]].append((-(v + g) - FAIL_PENALTY * fail + BE_WEIGHT * bef, fail))
    score = {k: {c: float(np.mean([x[0] for x in L])) for c, L in d.items()} for k, d in acc.items()}
    fails = {k: {c: int(sum(x[1] for x in L)) for c, L in d.items()} for k, d in acc.items()}
    return score, fails


class TableEnv(gym.Env):
    def __init__(self, score, keys, shield, seed):
        self.score, self.keys, self.shield = score, keys, shield
        self.best = {k: max(score[k].values()) for k in keys}
        self.rng = np.random.default_rng(seed)
        self.action_space = gym.spaces.MultiDiscrete(list(X.NVEC_V4))
        self.observation_space = gym.spaces.Box(0.0, 2.0, shape=(8,), dtype=np.float32)
        self.k = None

    def reset(self, *, seed=None, options=None):
        if seed is not None:
            self.rng = np.random.default_rng(seed)
        self.k = self.keys[int(self.rng.integers(len(self.keys)))]
        if OBS is not None:
            ser = OBS[self.k][int(self.rng.integers(len(OBS[self.k])))]
            self.o = np.array(ser[int(self.rng.integers(len(ser)))], dtype=np.float32)
        else:
            self.o = np.array(X.descriptor(self.k), dtype=np.float32)
        return self.o, {}

    _SH = {}                                                       # shield decision cache: (mix, cfg) -> executed cfg

    def step(self, a):
        c = X.to_cid_v4(a)
        if self.shield:
            key = (self.k, c)
            if key not in TableEnv._SH:
                TableEnv._SH[key] = t5.shield_or_flag(c, self.k)[0]
            exe = TableEnv._SH[key]
        else:
            exe = c
        r = self.score[self.k][exe] - self.best[self.k]
        return self.o, float(r), True, False, dict(cfg=c, executed=exe, mix=self.k, regret=-r)


def greedy(model, keys, shield):
    import torch
    obs = torch.as_tensor(np.array([X.descriptor(k) for k in keys], dtype=np.float32))
    with torch.no_grad():
        acts = model.policy.get_distribution(obs).mode().cpu().numpy()
    out = {}
    for k, a in zip(keys, acts):
        c = X.to_cid_v4(a)
        out[k] = t5.shield_or_flag(c, k)[0] if shield else c
    return out


def train(seed, shield, updates=3000, n_envs=16, n_steps=32):
    import torch
    torch.set_num_threads(2)                                       # 10 trainings run side by side on 32 cores
    from stable_baselines3 import PPO
    from stable_baselines3.common.vec_env import DummyVecEnv
    pool = [P2.register(*m) for m in B.train_pool()]
    score, fails = load_table()
    keys = [k for k in pool if k in score and len(score[k]) == len(X.all_cids_v4())]
    best = {k: max(score[k].values()) for k in keys}
    tag = f"s{seed}" + ("_shield" if shield else "")
    venv = DummyVecEnv([(lambda i=i: TableEnv(score, keys, shield, 1000 * seed + i)) for i in range(n_envs)])
    model = PPO("MlpPolicy", venv, n_steps=n_steps, batch_size=256, n_epochs=8, learning_rate=5e-4, ent_coef=0.01, gamma=1.0,
                gae_lambda=1.0, seed=seed, verbose=0, device="cpu", policy_kwargs=dict(net_arch=[128, 128]))
    logp = os.path.join(OUT, f"train_{tag}.csv")
    fh = open(logp, "w", newline="")
    w = csv.writer(fh)
    w.writerow(["update", "steps", "pool_mean_regret", "pool_max_regret", "pool_distinct_picks", "pool_picks_failing", "seconds"])
    t0 = time.time()
    for u in range(25, updates + 1, 25):
        model.learn(total_timesteps=25 * n_envs * n_steps, reset_num_timesteps=False)
        pk = greedy(model, keys, shield)
        reg = [best[k] - score[k][pk[k]] for k in keys]
        w.writerow([u, model.num_timesteps, f"{np.mean(reg):.4f}", f"{np.max(reg):.4f}", len(set(pk.values())),
                    sum(fails[k][pk[k]] > 0 for k in keys), f"{time.time() - t0:.0f}"])
        fh.flush()
        if u % 250 == 0:
            print(f"{tag}: update {u}, pool mean regret {np.mean(reg):.3f}, distinct picks {len(set(pk.values()))}, {time.time() - t0:.0f} s", flush=True)
    fh.close()
    model.save(os.path.join(OUT, f"ppo_{tag}"))
    tk = B.test_keys()
    json.dump(dict(seed=seed, shield=shield, updates=updates, steps=model.num_timesteps, pool_picks=greedy(model, keys, shield),
                   test_picks=greedy(model, tk, shield), seconds=time.time() - t0), open(logp + ".done", "w"), indent=1)
    print(f"{tag}: done", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--shield", action="store_true")
    ap.add_argument("--updates", type=int, default=3000)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    train(a.seed, a.shield, a.updates)
