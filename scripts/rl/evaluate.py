#!/usr/bin/env python3
"""
evaluate.py — run controllers (and a trained RL policy) on the simulator and
report the agreed metrics, then print a head-to-head comparison table.

Metrics per controller (averaged over N episodes):
  mean_reward      mean per-second min-min reward (the training objective)
  p10_reward       10th-percentile per-second reward (worst-case / SLA framing)
  sla_rate         mean fraction of flows meeting their SLA each second (PRIMARY)
  voice/gaming/nongbr_ok  per-flow SLA satisfaction rate
  mean_nongbr_mbps best-effort throughput delivered (so we see the trade-off)

Usage:
  python3 evaluate.py                      # baselines only (no RL libs needed)
  python3 evaluate.py --model ppo_full.zip # include a trained SB3 policy
"""

from __future__ import annotations
import argparse
import numpy as np

from simulator import SimConfig
from env import SliceEnv
from baselines import StaticNoPCF, HeuristicLadder, BestConstant, fit_best_constant


def run_controller(controller, cfg, obs_mode="full", horizon=80, episodes=30):
    rewards, sla_rates, nongbr_thr = [], [], []
    flow_ok = {"voice": [], "gaming": [], "nongbr": []}
    for ep in range(episodes):
        env = SliceEnv(cfg, obs_mode=obs_mode, horizon=horizon, seed=10_000 + ep)
        out = env.reset(seed=10_000 + ep)
        obs = out[0] if isinstance(out, tuple) else out
        controller.reset()
        info = {}
        done = False
        while not done:
            a = controller.act(obs, info, cfg)
            so = env.step([a])
            obs, r, done, info = so[0], so[1], so[2], so[-1]
            rewards.append(r)
            ok = info["per_flow_ok"]
            # PRIMARY: % of GBR flows (voice, gaming) meeting their SLA
            sla_rates.append(np.mean([ok["voice"], ok["gaming"]]))
            nongbr_thr.append(info["metrics"]["nongbr"]["throughput_mbps"])
            for f in flow_ok:
                flow_ok[f].append(1.0 if ok[f] else 0.0)
    return {
        "mean_reward": float(np.mean(rewards)),
        "p10_reward":  float(np.percentile(rewards, 10)),
        "sla_rate":    float(np.mean(sla_rates)),
        "voice_ok":    float(np.mean(flow_ok["voice"])),
        "gaming_ok":   float(np.mean(flow_ok["gaming"])),
        "nongbr_ok":   float(np.mean(flow_ok["nongbr"])),
        "mean_nongbr_mbps": float(np.mean(nongbr_thr)),
    }


class SB3Policy:
    """Wrap a trained stable-baselines3 model as a controller."""
    name = "rl_ppo"
    def __init__(self, model):
        self.model = model
    def reset(self): pass
    def act(self, obs, info, cfg):
        a, _ = self.model.predict(np.asarray(obs, dtype=np.float32), deterministic=True)
        return np.asarray(a, dtype=float).ravel()   # full per-flow MBR vector


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", help="path to a trained SB3 PPO .zip", default=None)
    ap.add_argument("--obs-mode", default="full", choices=["full", "upf", "realistic"])
    ap.add_argument("--episodes", type=int, default=30)
    args = ap.parse_args()

    cfg = SimConfig()
    print(f"\nEvaluating on {args.episodes} episodes (obs_mode={args.obs_mode})\n")

    best_a, _ = fit_best_constant(cfg)
    controllers = [StaticNoPCF(), HeuristicLadder(), BestConstant(best_a)]

    if args.model:
        try:
            from stable_baselines3 import PPO
            controllers.append(SB3Policy(PPO.load(args.model)))
        except Exception as e:
            print(f"[WARN] could not load model {args.model}: {e}")

    rows = []
    for c in controllers:
        res = run_controller(c, cfg, obs_mode=args.obs_mode, episodes=args.episodes)
        rows.append((getattr(c, "name", c.__class__.__name__), res))

    cols = ["mean_reward", "p10_reward", "sla_rate", "voice_ok", "gaming_ok", "nongbr_ok", "mean_nongbr_mbps"]
    print(f"{'controller':18s} " + " ".join(f"{c:>10s}" for c in cols))
    print("-" * (18 + 11 * len(cols)))
    for name, res in rows:
        print(f"{name:18s} " + " ".join(f"{res[c]:10.3f}" for c in cols))
    print("\nHigher is better for all except mean_nongbr_mbps is informational "
          "(the best-effort throughput the controller sacrificed).")


if __name__ == "__main__":
    main()
