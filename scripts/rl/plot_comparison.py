#!/usr/bin/env python3
"""
plot_comparison.py — presentation figure: RL vs heuristic vs static vs best-constant.

Left:  bar chart of SLA-satisfaction rate + mean reward per controller.
Right: one same-seed episode — non-GBR MBR chosen over time (RL adapts finely,
       the heuristic steps coarsely) and the resulting per-second SLA rate.

Usage:
  python3 plot_comparison.py --model ppo_full.zip --out rl_vs_heuristic.png
"""
from __future__ import annotations
import argparse
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from simulator import SimConfig, action_to_mbr
from env import SliceEnv
from baselines import StaticNoPCF, HeuristicLadder, BestConstant, fit_best_constant
from evaluate import run_controller, SB3Policy


def episode_trace(controller, cfg, obs_mode="full", seed=777, horizon=80):
    """Run one episode, record per-second non-GBR MBR and GBR SLA rate."""
    env = SliceEnv(cfg, obs_mode=obs_mode, horizon=horizon, seed=seed)
    out = env.reset(seed=seed); obs = out[0] if isinstance(out, tuple) else out
    controller.reset()
    info = {}; mbr, sla, done = [], [], False
    while not done:
        a = controller.act(obs, info, cfg)
        so = env.step([a]); obs, _, done, info = so[0], so[1], so[2], so[-1]
        mbr.append(info["nongbr_mbr_mbps"])
        sla.append(np.mean([info["per_flow_ok"]["voice"], info["per_flow_ok"]["gaming"]]))
    return np.array(mbr), np.array(sla)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="ppo_full.zip")
    ap.add_argument("--out", default="rl_vs_heuristic.png")
    ap.add_argument("--obs-mode", default="full", choices=["full", "upf", "realistic"])
    ap.add_argument("--episodes", type=int, default=50)
    args = ap.parse_args()

    cfg = SimConfig()
    from stable_baselines3 import PPO
    rl = SB3Policy(PPO.load(args.model))

    controllers = [("static", StaticNoPCF()), ("heuristic", HeuristicLadder()),
                   ("RL (PPO)", rl)]
    colors = ["#9e9e9e", "#ef6c00", "#2e7d32"]

    # --- aggregate metrics ---
    names, sla_rates, rewards = [], [], []
    for name, c in controllers:
        res = run_controller(c, cfg, obs_mode=args.obs_mode, episodes=args.episodes)
        names.append(name); sla_rates.append(res["sla_rate"]); rewards.append(res["mean_reward"])

    fig, (axb, axt) = plt.subplots(1, 2, figsize=(14, 5.2))

    x = np.arange(len(names)); w = 0.38
    axb.bar(x - w/2, sla_rates, w, label="SLA-satisfaction rate", color=colors, alpha=0.95)
    axb.bar(x + w/2, rewards,  w, label="mean reward", color=colors, alpha=0.5, hatch="//")
    for i, (s, r) in enumerate(zip(sla_rates, rewards)):
        axb.text(i - w/2, s + 0.01, f"{s:.2f}", ha="center", fontsize=9, fontweight="bold")
        axb.text(i + w/2, r + 0.01, f"{r:.2f}", ha="center", fontsize=9)
    axb.set_xticks(x); axb.set_xticklabels(names)
    axb.set_ylim(0, 1.05); axb.set_ylabel("score")
    axb.set_title("RL vs baselines (avg over %d episodes)" % args.episodes)
    axb.legend(loc="upper left"); axb.grid(axis="y", alpha=0.3)
    rl_i, heur_i = names.index("RL (PPO)"), names.index("heuristic")
    axb.text(heur_i, 0.72, "RL: %.0f%% SLA\nvs heuristic %.0f%%" % (sla_rates[rl_i]*100, sla_rates[heur_i]*100),
             ha="center", fontsize=11, color="#2e7d32", fontweight="bold")

    # --- same-seed episode trace ---
    mbr_h, sla_h = episode_trace(HeuristicLadder(), cfg, obs_mode=args.obs_mode)
    mbr_r, sla_r = episode_trace(rl, cfg, obs_mode=args.obs_mode)
    t = np.arange(len(mbr_h))
    axt.plot(t, mbr_h, color="#ef6c00", lw=2, label="heuristic MBR", drawstyle="steps-post")
    axt.plot(t, mbr_r, color="#2e7d32", lw=2, label="RL MBR")
    axt.set_xlabel("second"); axt.set_ylabel("non-GBR MBR (Mbps)")
    axt.set_title("One episode: control signal (RL adapts; heuristic steps)")
    axt.grid(alpha=0.3)
    ax2 = axt.twinx()
    ax2.plot(t, sla_h, color="#ef6c00", lw=1, ls=":", alpha=0.7)
    ax2.plot(t, sla_r, color="#2e7d32", lw=1, ls=":", alpha=0.7)
    ax2.set_ylabel("GBR SLA rate (dotted)", color="#555"); ax2.set_ylim(-0.05, 1.1)
    axt.legend(loc="upper right")

    fig.suptitle("RL PCF beats the reactive heuristic (simulation)", fontsize=13, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(args.out, dpi=130)
    print(f"saved {args.out}")
    print(f"  SLA rate  — heuristic {sla_rates[heur_i]:.3f}  RL {sla_rates[rl_i]:.3f}")
    print(f"  mean rew  — heuristic {rewards[heur_i]:.3f}  RL {rewards[rl_i]:.3f}")


if __name__ == "__main__":
    main()
