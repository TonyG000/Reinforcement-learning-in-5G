#!/usr/bin/env python3
"""T5: the three contextual-bandit agents on the core20 training table (same PPO recipe as the 14 Oct agent).
  pcf     action set = the 8 PCF-reach generous setups (Discrete(8))
  upf     all 528 setups (MultiDiscrete (8, 3, 4, 2, 3)), SLA only through the reward
  masked  all 528, the 20 ms SLA mask at train and deploy time: a pick outside the mask is projected to the nearest allowed
          setup and receives that setup's reward (projection wrapper; sb3-contrib is not installed, DECISIONS 13)
One step: draw a training mix, observe a sampled measured-style state, pick, reward = mean score(pick) - best mean score on
that mix (<= 0), episode over. Logged per update: mean reward, policy entropy, picks violating the voice / gaming bound,
picks whose table outcome violates the voice SLA, mask override rate.
Usage: python3 overnight/agents.py --agent pcf|upf|masked --seed S [--updates 3000]
Output results/grid_sweep/agents/<agent>_s<S>.csv (+ .done json, ppo zip)."""
import argparse
import csv
import json
import os
import sys
import time

import numpy as np
import gymnasium as gym

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import space as X                                                  # noqa: E402
import overnight.grid as G                                         # noqa: E402
import overnight.sla as sla                                        # noqa: E402
import overnight.analyse_grid as AG                                # noqa: E402
from overnight.mask import Mask                                    # noqa: E402

OUT = os.path.join(ROOT, "results", "grid_sweep", "agents")
TRAIN = os.path.join(ROOT, "results", "grid_sweep", "train")
MASK_TRAIN = os.path.join(ROOT, "results", "grid_sweep", "mask_train.json")
N_ENVS, N_STEPS = 16, 32


def load_table():
    J = G.register_all()
    train = list(J["train"])
    R, _ = AG.load_runs(TRAIN)
    M = AG.summarise(R, train)
    cids = sorted(set.intersection(*[set(M[k]) for k in train if M[k]]) - {sla.SHARED_QUEUE})
    keys = [k for k in train if len(M[k]) >= len(cids)]
    score = {k: {c: M[k][c]["s20"] for c in cids} for k in keys}
    viol = {k: {c: M[k][c]["viol"] > 0 for c in cids} for k in keys}
    best = {k: max(score[k].values()) for k in keys}
    obs = json.load(open(G.OBS))["samples"]
    return keys, cids, score, viol, best, obs, J


class BanditEnv(gym.Env):
    def __init__(self, agent, keys, score, viol, best, obs, mask, seed, stats):
        self.agent, self.keys, self.score, self.viol, self.best, self.obs, self.mask, self.stats = agent, keys, score, viol, best, obs, mask, stats
        self.rng = np.random.default_rng(seed)
        if agent == "pcf":
            self.actions = list(sla.PCF_GENEROUS)
            self.action_space = gym.spaces.Discrete(len(self.actions))
        else:
            self.action_space = gym.spaces.MultiDiscrete(list(X.NVEC_V4))
        self.observation_space = gym.spaces.Box(0.0, 2.0, shape=(8,), dtype=np.float32)
        self.k = None

    def reset(self, *, seed=None, options=None):
        if seed is not None:
            self.rng = np.random.default_rng(seed)
        self.k = self.keys[int(self.rng.integers(len(self.keys)))]
        ser = self.obs[self.k]
        sd = list(ser)[int(self.rng.integers(len(ser)))]
        self.o = np.array(ser[sd][int(self.rng.integers(len(ser[sd])))], dtype=np.float32)
        return self.o, {}

    def step(self, a):
        raw = self.actions[int(a)] if self.agent == "pcf" else X.to_cid_v4(a)
        exe = self.mask.project(self.k, raw) if self.agent == "masked" else raw
        r = self.score[self.k][exe] - self.best[self.k]
        mk = self.mask.M[self.k]
        bv, bg = mk["bounds"][raw]
        st = self.stats
        st["n"] += 1
        st["reward"] += r
        st["viol_voice_bound"] += bv > 20.0
        st["viol_gaming_bound"] += (mk["gaming_feasible"] and bg > 20.0)
        st["viol_outcome"] += self.viol[self.k][raw]
        st["override"] += exe != raw
        return self.o, float(r), True, False, {}


def greedy(model, agent, obs_list, mask, mixes):
    import torch
    with torch.no_grad():
        acts = model.policy.get_distribution(torch.as_tensor(np.array(obs_list, dtype=np.float32))).mode().cpu().numpy()
    raw = [sla.PCF_GENEROUS[int(a)] if agent == "pcf" else X.to_cid_v4(a) for a in acts]
    exe = [mask.project(k, c) if agent == "masked" else c for k, c in zip(mixes, raw)]
    return raw, exe


def train(agent, seed, updates):
    import torch
    torch.set_num_threads(2)
    from stable_baselines3 import PPO
    from stable_baselines3.common.vec_env import DummyVecEnv
    os.makedirs(OUT, exist_ok=True)
    keys, cids, score, viol, best, obs, J = load_table()
    mask = Mask(MASK_TRAIN)
    stats = dict(n=0, reward=0.0, viol_voice_bound=0, viol_gaming_bound=0, viol_outcome=0, override=0)
    venv = DummyVecEnv([(lambda i=i: BanditEnv(agent, keys, score, viol, best, obs, mask, 1000 * seed + i, stats)) for i in range(N_ENVS)])
    model = PPO("MlpPolicy", venv, n_steps=N_STEPS, batch_size=256, n_epochs=8, learning_rate=5e-4, ent_coef=0.01, gamma=1.0,
                gae_lambda=1.0, seed=seed, verbose=0, device="cpu", policy_kwargs=dict(net_arch=[128, 128]))
    tag = f"{agent}_s{seed}"
    fh = open(os.path.join(OUT, f"{tag}.csv"), "w", newline="")
    w = csv.writer(fh)
    w.writerow(["update", "steps", "mean_reward", "entropy", "viol_voice_bound", "viol_gaming_bound", "viol_outcome", "override", "pool_mean_regret", "pool_distinct", "seconds"])
    t0 = time.time()
    nom = [X.descriptor(k) for k in keys]
    for u in range(1, updates + 1):
        for k_ in stats:
            stats[k_] = 0
        model.learn(total_timesteps=N_ENVS * N_STEPS, reset_num_timesteps=False)
        ent = -float(model.logger.name_to_value.get("train/entropy_loss", float("nan")))
        n = max(1, stats["n"])
        row = [u, model.num_timesteps, f"{stats['reward'] / n:.4f}", f"{ent:.4f}", stats["viol_voice_bound"], stats["viol_gaming_bound"], stats["viol_outcome"], stats["override"]]
        if u % 25 == 0 or u == updates:
            raw, exe = greedy(model, agent, nom, mask, keys)
            reg = [best[k] - score[k][c] for k, c in zip(keys, exe)]
            row += [f"{np.mean(reg):.4f}", len(set(exe))]
        else:
            row += ["", ""]
        row.append(f"{time.time() - t0:.0f}")
        w.writerow(row)
        if u % 100 == 0:
            fh.flush()
            print(f"{tag}: update {u}, mean reward {stats['reward'] / n:.3f}, entropy {ent:.3f}, override {stats['override']}/{n}, {time.time() - t0:.0f} s", flush=True)
    fh.close()
    model.save(os.path.join(OUT, f"ppo_{tag}"))
    # greedy picks on the grid cells: nominal state and measured-style states (every seed, 30-s window)
    cells = list(J["grid"])
    gobs = json.load(open(G.OBS))["samples"]
    mask_grid = Mask(os.path.join(ROOT, "results", "grid_sweep", "mask_grid.json"))
    raw_n, exe_n = greedy(model, agent, [X.descriptor(k) for k in cells], mask_grid, cells)
    ms = {}
    for k in cells:
        sds = sorted(gobs[k], key=int)
        raw, exe = greedy(model, agent, [gobs[k][sd][-1] for sd in sds], mask_grid, [k] * len(sds))
        ms[k] = dict(seeds=sds, raw=raw, executed=exe)
    json.dump(dict(agent=agent, seed=seed, updates=updates, steps=model.num_timesteps, seconds=time.time() - t0,
                   grid_nominal_raw=dict(zip(cells, raw_n)), grid_nominal=dict(zip(cells, exe_n)), grid_measured=ms,
                   pool_picks=dict(zip(keys, greedy(model, agent, nom, mask, keys)[1]))),
              open(os.path.join(OUT, f"{tag}.done"), "w"), indent=1)
    print(f"{tag}: done in {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", required=True, choices=["pcf", "upf", "masked"])
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--updates", type=int, default=3000)
    a = ap.parse_args()
    train(a.agent, a.seed, a.updates)
