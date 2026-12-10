#!/usr/bin/env python3
"""PPO (stable-baselines3) on the UPF scheduler MDP (overnight7/rl_env7.py). Factorised action (MultiDiscrete), MLP policy,
gamma 0.9 (our choice; a switch's effect is confined to its window, results/v7/flush_horizon7.md). Vectorised with
subprocess environments. Periodic evaluation on 20 held-out stories (unseen shares, counts, intensity sequences): mean
reward per step, mean penalty, switches per episode; logged to results/v7/ppo/<tag>_curve.json; model saved to
results/v7/ppo/<tag>.zip after every evaluation.
Usage: python3 overnight7/ppo7.py <upf|pcf> <seed> [n_envs=8] [total_steps=300000]"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("MKL_NUM_THREADS", "1")   # 5 Nov 00:50: a trainer was spinning 5 cores on a two-layer MLP
import json
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight7.rl_env7 as R                                     # noqa: E402

OUT = os.environ.get("RL_OUT7") or os.path.join(ROOT, "results", "v7", "ppo")   # 5 Nov 17:10: revision retrains write elsewhere (results/rev_nov5)
GAMMA = 0.9


def make(seed, pcf):
    def _f():
        return R.UpfEnv(seed=seed, pcf=pcf)
    return _f


def evaluate(model, pcf, stories, seed=0):
    env = R.UpfEnv(seed=seed, pcf=pcf, stories=stories)
    rews, pens, sw = [], [], []
    for _ in range(len(stories)):
        obs, _ = env.reset()
        done, n_sw, last = False, 0, None
        while not done:
            a, _ = model.predict(obs, deterministic=True)
            obs, r, term, trunc, info = env.step(a)
            rews.append(r); pens.append(info["penalty"])
            if last is not None and info["cid"] != last:
                n_sw += 1
            last = info["cid"]
            done = term or trunc
        sw.append(n_sw)
    return dict(reward=float(np.mean(rews)), penalty=float(np.mean(pens)), switches=float(np.mean(sw)))


def main(agent, seed, n_envs=8, total=300_000):
    from stable_baselines3 import PPO
    from stable_baselines3.common.vec_env import SubprocVecEnv
    os.makedirs(OUT, exist_ok=True)
    pcf = agent == "pcf"
    tag = f"ppo_{agent}_seed{seed}"
    venv = SubprocVecEnv([make(seed * 100 + i, pcf) for i in range(n_envs)], start_method="spawn")
    model = PPO("MlpPolicy", venv, n_steps=256, batch_size=512, n_epochs=10, learning_rate=3e-4, gamma=GAMMA, gae_lambda=0.95, ent_coef=0.01,
                clip_range=0.2, policy_kwargs=dict(net_arch=[128, 128]), seed=seed, verbose=0, device="cpu")
    stories = R.held_out_stories(8)
    curve, t0, done_steps = [], time.time(), 0
    chunk = n_envs * 256 * 8                                       # evaluate every 8 rollouts of the vector env
    while done_steps < total:
        model.learn(total_timesteps=chunk, reset_num_timesteps=False)
        done_steps = model.num_timesteps
        ev = evaluate(model, pcf, stories)
        curve.append(dict(steps=done_steps, hours_of_traffic=done_steps * 10 / 3600, **ev, wall_s=time.time() - t0))
        model.save(os.path.join(OUT, tag))
        if os.environ.get("CKPT_DIR"):                                 # 5 Nov 17:05 (revision task 2): keep every evaluation's checkpoint
            os.makedirs(os.environ["CKPT_DIR"], exist_ok=True); model.save(os.path.join(os.environ["CKPT_DIR"], f"{tag}_{done_steps}"))
        json.dump(dict(agent=agent, seed=seed, gamma=GAMMA, n_envs=n_envs, curve=curve), open(os.path.join(OUT, f"{tag}_curve.json"), "w"), indent=1)
        print(f"{tag} steps {done_steps} ({done_steps * 10 / 3600:.1f} h of traffic) held-out reward {ev['reward']:.3f} penalty {ev['penalty']:.1f} switches/episode {ev['switches']:.1f} wall {time.time() - t0:.0f}s", flush=True)
    venv.close()


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 8, int(sys.argv[4]) if len(sys.argv) > 4 else 300_000)
