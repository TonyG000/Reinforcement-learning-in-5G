#!/usr/bin/env python3
"""train_scheduler_agent.py — PPO over the 54-pipeline catalogue (scheduler_env.SchedulerEnv).

    python3 scripts/rl/train_scheduler_agent.py --seed 0 --starve-pen 1.0 --out scripts/rl/ppo_sched_s0
Writes <out>.zip and <out>_train.json (learning curve + config)."""
import argparse, json, os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1")
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np


def make_env(seed, starve_pen, loss_floor_max, queues=False):
    def _f():
        from scheduler_env import SchedulerEnv
        return SchedulerEnv(seed=seed, starve_pen=starve_pen, loss_floor_max=loss_floor_max, queues=queues)
    return _f


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--steps", type=int, default=300_000)
    ap.add_argument("--envs", type=int, default=8)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--starve-pen", type=float, default=1.0)
    ap.add_argument("--loss-floor-max", type=float, default=0.0)
    ap.add_argument("--out", required=True)
    ap.add_argument("--queues", action="store_true", help="professor's structure: queue count per class is part of the choice "
                    "(needs SCHED_CATALOGUE=queues in the environment)")
    a = ap.parse_args()
    import torch; torch.set_num_threads(1)
    from stable_baselines3 import PPO
    from stable_baselines3.common.vec_env import SubprocVecEnv, VecMonitor
    from stable_baselines3.common.callbacks import BaseCallback
    env = VecMonitor(SubprocVecEnv([make_env(a.seed * 100 + i, a.starve_pen, a.loss_floor_max, a.queues) for i in range(a.envs)]))

    class Curve(BaseCallback):
        def __init__(self): super().__init__(); self.rows = []
        def _on_step(self):
            for info in self.locals.get("infos", []):
                if "episode" in info:
                    self.rows.append((self.num_timesteps, float(info["episode"]["r"])))
            return True

    cb = Curve()
    model = PPO("MlpPolicy", env, n_steps=256, batch_size=512, n_epochs=10, learning_rate=3e-4, gamma=0.9, gae_lambda=0.95,
                ent_coef=0.01, clip_range=0.2, policy_kwargs=dict(net_arch=[128, 128]), seed=a.seed, device="cpu", verbose=0)
    t0 = time.time(); model.learn(total_timesteps=a.steps, callback=cb); dt = time.time() - t0
    model.save(a.out)
    rows = np.array(cb.rows) if cb.rows else np.zeros((0, 2))
    curve = [(int(rows[i:i + 200, 0].max()), float(rows[i:i + 200, 1].mean())) for i in range(0, len(rows), 200)]
    json.dump(dict(steps=a.steps, envs=a.envs, seed=a.seed, starve_pen=a.starve_pen, loss_floor_max=a.loss_floor_max, queues=a.queues,
                   seconds=dt, curve=curve), open(a.out + "_train.json", "w"), indent=1)
    print(f"trained {a.steps} steps in {dt:.0f}s; last-window return {curve[-1][1] if curve else float('nan'):.3f}; saved {a.out}.zip")
