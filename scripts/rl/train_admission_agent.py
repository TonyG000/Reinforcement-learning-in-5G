#!/usr/bin/env python3
"""
train_admission_agent.py — PPO on the admission action space (rate fraction, police/shape, depth, and the
yellow-tier gate -- see admission_env.py's docstring for why the gate was added to the action space).

Training distribution: continuous cells (sample_cell) over the families in --families; the held-out families
(default: pareto and trace_amazon) are never seen. 16 parallel environments, reward J = gbr_score + 0.25 be_frac
per 5 s decision, 12 decisions per episode.

    python3 scripts/rl/train_admission_agent.py --steps 400000
Writes scripts/rl/ppo_admission.zip and scripts/rl/ppo_admission_train.json (curve + config).
"""
import argparse, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np


def make_env(seed, families, gaming_families, loss_floor_max=0.0, class_buckets=False, colour_mode="learned"):
    def _f():
        from admission_env import AdmissionEnv
        return AdmissionEnv(seed=seed, families=families, gaming_families=gaming_families, loss_floor_max=loss_floor_max,
                            class_buckets=class_buckets, colour_mode=colour_mode)
    return _f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--steps", type=int, default=400_000)
    ap.add_argument("--envs", type=int, default=16)
    ap.add_argument("--families", nargs="+", default=["constant", "onoff", "trace_netflix", "trace_download"])
    ap.add_argument("--gaming-families", nargs="+", default=["constant", "onoff"])
    ap.add_argument("--loss-floor-max", type=float, default=0.0, help="domain randomisation: residual GBR loss floor ~ U(0, max) in half the cells")
    ap.add_argument("--class-buckets", action="store_true", help="give voice and gaming their own admission bucket too (item 2/3)")
    ap.add_argument("--colour-mode", choices=["learned", "2colour", "3colour"], default="learned",
                    help="item 4's ablation: fix the gate off (2colour), on (3colour), or let the agent choose it (learned, default)")
    ap.add_argument("--out", default=os.path.join(HERE, "ppo_admission"))
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    from stable_baselines3 import PPO
    from stable_baselines3.common.vec_env import SubprocVecEnv, VecMonitor
    from stable_baselines3.common.callbacks import BaseCallback

    env = VecMonitor(SubprocVecEnv([make_env(a.seed * 100 + i, tuple(a.families), tuple(a.gaming_families), a.loss_floor_max,
                                             a.class_buckets, a.colour_mode) for i in range(a.envs)]))

    class Curve(BaseCallback):
        def __init__(self):
            super().__init__()
            self.rows = []

        def _on_step(self):
            for info in self.locals.get("infos", []):
                if "episode" in info:
                    self.rows.append((self.num_timesteps, float(info["episode"]["r"]), float(info["episode"]["l"])))
            return True

    cb = Curve()
    model = PPO("MlpPolicy", env, n_steps=256, batch_size=1024, n_epochs=10, learning_rate=3e-4, gamma=0.9, gae_lambda=0.95,
                ent_coef=0.005, clip_range=0.2, policy_kwargs=dict(net_arch=[128, 128]), seed=a.seed, device="cpu", verbose=0)
    t0 = time.time()
    model.learn(total_timesteps=a.steps, callback=cb)
    dt = time.time() - t0
    model.save(a.out)
    rows = np.array(cb.rows) if cb.rows else np.zeros((0, 3))
    curve = []
    if len(rows):
        edges = np.linspace(0, a.steps, 41)
        for lo, hi in zip(edges[:-1], edges[1:]):
            m = (rows[:, 0] > lo) & (rows[:, 0] <= hi)
            if m.any():
                curve.append(dict(steps=int(hi), mean_return=float(rows[m, 1].mean()), n=int(m.sum())))
    with open(a.out + "_train.json", "w") as f:
        json.dump(dict(steps=a.steps, envs=a.envs, families=a.families, gaming_families=a.gaming_families, seed=a.seed, loss_floor_max=a.loss_floor_max,
                       class_buckets=a.class_buckets, colour_mode=a.colour_mode,
                       wall_s=dt, episodes=len(rows), curve=curve,
                       hyper=dict(n_steps=256, batch_size=1024, n_epochs=10, lr=3e-4, gamma=0.9, gae_lambda=0.95, ent_coef=0.005,
                                  net_arch=[128, 128])), f, indent=1)
    print(f"trained {a.steps} steps in {dt:.0f}s, {len(rows)} episodes; last-window mean return {curve[-1]['mean_return']:.3f} "
          f"(per-step J x 12)" if curve else "no episodes recorded")
    print("saved", a.out + ".zip")


if __name__ == "__main__":
    main()
