#!/usr/bin/env python3
"""train one PPO agent per traffic model and training seed; log the greedy configuration after every update until it has
been stable for STABLE updates (convergence) or MAX_UPDATES. Usage: train.py --models g0.90 ... --seeds 0 1 2 3 4"""
import argparse
import csv
import json
import os
import sys
import time

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import space as X                                                  # noqa: E402
from pipeline_env import PipelineEnv                                        # noqa: E402

N_ENVS = 8
N_STEPS = 8                                                        # per env per update -> 64 runs per update with 8 envs
STABLE = 25                                                        # reported, not used to stop (fixed budget)
MIN_UPDATES = 100
MAX_UPDATES = 100


def make_env(model, k, seed):
    def _f():
        e = PipelineEnv(model, seed=1000 * seed + k)
        return e
    return _f


def greedy(policy, obs):
    """the mode of each action head (deterministic action) and the entropy of the policy at obs"""
    with torch.no_grad():
        o = torch.as_tensor(obs[None], dtype=torch.float32, device=policy.device)
        dist = policy.get_distribution(o)
        a = dist.mode().cpu().numpy()[0]
        ent = float(dist.entropy().mean().cpu())
        probs = [float(d.probs[0].max().cpu()) for d in dist.distribution]   # confidence per head
    return a, ent, probs


def run(model, seed, out_dir, n_envs=N_ENVS, ent=0.005, tag=""):
    from stable_baselines3 import PPO
    from stable_baselines3.common.vec_env import SubprocVecEnv
    tag = f"{model}_s{seed}{tag}"
    log_path = os.path.join(out_dir, f"train_{tag}.csv")
    if os.path.exists(log_path + ".done") or os.path.exists(log_path):
        print(tag, "done or in progress elsewhere, skipped", flush=True)
        return
    venv = SubprocVecEnv([make_env(model, k, seed) for k in range(n_envs)], start_method="fork")
    model_ = PPO("MlpPolicy", venv, n_steps=N_STEPS, batch_size=64, n_epochs=4, learning_rate=1e-3, ent_coef=ent,
                 clip_range=0.2, gamma=1.0, gae_lambda=1.0, vf_coef=0.5, seed=seed, verbose=0, device="cpu",
                 policy_kwargs=dict(net_arch=[64, 64]))
    obs = np.array(X.descriptor(model), dtype=np.float32)
    fh = open(log_path, "w", newline="")
    w = csv.writer(fh)
    w.writerow(["update", "timesteps", "greedy_cid", "entropy", "conf_min", "batch_reward_mean", "batch_fail_frac",
                "batch_score_mean", "seconds"])
    t0 = time.time()
    last_cid, stable, k = None, 0, 0
    # collect per-rollout stats via a small callback
    from stable_baselines3.common.callbacks import BaseCallback

    class Stats(BaseCallback):
        def __init__(self):
            super().__init__()
            self.rows = []

        def _on_step(self):
            for info in self.locals.get("infos", []):
                if "score" in info:
                    self.rows.append((info["reward"], info["fail"], info["score"]))
            return True

    st = Stats()
    while k < MAX_UPDATES:
        st.rows = []
        model_.learn(total_timesteps=N_STEPS * n_envs, reset_num_timesteps=False, callback=st)
        k += 1
        a, ent, probs = greedy(model_.policy, obs)
        cid = X.to_cid(a)
        rw = np.array([r[0] for r in st.rows], float)
        fl = np.array([r[1] for r in st.rows], float)
        sc = np.array([r[2] for r in st.rows], float)
        w.writerow([k, model_.num_timesteps, cid, f"{ent:.4f}", f"{min(probs):.3f}", f"{rw.mean():.3f}", f"{fl.mean():.3f}",
                    f"{np.nanmean(sc):.3f}", f"{time.time() - t0:.0f}"])
        fh.flush()
        stable = stable + 1 if cid == last_cid else 0
        last_cid = cid
        if k % 10 == 0:
            print(f"{tag}: update {k}, {model_.num_timesteps} runs, greedy {cid}, entropy {ent:.2f}, stable {stable}, "
                  f"{time.time() - t0:.0f} s", flush=True)
        if k >= MIN_UPDATES and stable >= STABLE:
            break
    fh.close()
    model_.save(os.path.join(out_dir, f"ppo_{tag}"))
    json.dump(dict(model=model, seed=seed, updates=k, timesteps=model_.num_timesteps, final_cid=last_cid,
                   converged=stable >= STABLE, stable_updates=stable, seconds=time.time() - t0),
              open(log_path + ".done", "w"))
    venv.close()
    print(f"{tag}: finished after {k} updates, final {last_cid}, converged={stable >= STABLE}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="*", default=X.MODELS)
    ap.add_argument("--seeds", nargs="*", type=int, default=[0, 1, 2, 3, 4])
    ap.add_argument("--envs", type=int, default=N_ENVS)
    ap.add_argument("--out", default=X.OUT)
    ap.add_argument("--ent", type=float, default=0.005, help="entropy bonus (main runs 0.005)")
    ap.add_argument("--tag", default="", help="suffix for variant runs, e.g. _ent03")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for m in a.models:
        for s in a.seeds:
            run(m, s, a.out, a.envs, a.ent, a.tag)
