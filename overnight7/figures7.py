#!/usr/bin/env python3
"""Figures from the testbed ramp runs (results/v7/testbed/runs/*/metrics7.json):
  results/v7/fig_arms.png   : per distribution, mean objective per arm (scored windows) with a block-bootstrap 95 % CI of
                              the paired difference to the fixed arm drawn as error bars around each arm's mean
  results/v7/fig_ramp.png   : per distribution, the objective per 10-s window along the ramp for the four arms, with the
                              segment boundaries, plus the setup installed by the learned arms over time
  results/v7/fig_classes.png: per distribution and arm, late-or-lost % per class at each intensity (small multiples)
Usage: python3 overnight7/figures7.py"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight7.multi as M                                       # noqa: E402
import overnight7.summary7 as S7                                   # noqa: E402

V7 = M.OUT
COL = {"fixed": "gray", "rule": "tab:green", "upf": "tab:blue", "pcf": "tab:orange", "upfx": "tab:purple", "pcf10": "tab:brown", "fqi": "tab:red", "upfb": "tab:cyan", "pcfb": "tab:olive"}
LAB = {"fixed": "fixed (best single safe)", "rule": "threshold heuristic", "upf": "RL-UPF", "pcf": "RL-PCF", "upfx": "RL-UPF in-place + hysteresis (post-hoc)", "pcf10": "RL-PCF at 10 s (post-hoc)", "fqi": "FQI RL-UPF (post-hoc)", "upfb": "bandit RL-UPF (partial feedback)", "pcfb": "bandit RL-PCF (partial feedback)"}
COL.update({"ppo": "tab:pink", "dqn": "navy", "ppopcf": "goldenrod", "dqnpcf": "sienna"})   # 5 Nov 13:00: deep RL arms (figures7 crashed on KeyError ppo)
LAB.update({"ppo": "PPO RL-UPF", "dqn": "DQN RL-UPF", "ppopcf": "PPO RL-PCF", "dqnpcf": "DQN RL-PCF"})


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    R = S7.load_runs()
    if not R:
        print("no runs")
        return
    dists = [d for d in ("gaming-heavy", "video-heavy", "balanced") if d in R] + sorted(d for d in R if d not in ("gaming-heavy", "video-heavy", "balanced"))
    # 1. arms
    fig, axes = plt.subplots(1, len(dists), figsize=(4.2 * len(dists), 3.8), squeeze=False)
    for ax, dist in zip(axes[0], dists):
        runs = R[dist]
        keys = [k for k, _ in S7.ARMS if k in runs]
        means, lo, hi = [], [], []
        for k in keys:
            ws = S7.ws_of(runs[k][-1])
            m = float(np.mean([w["score"] for w in ws])) if ws else float("nan")
            p = S7.paired(runs, k, "fixed") if k != "fixed" else None
            means.append(m)
            lo.append(max(0.0, p["mean"] - p["ci"][0]) if p and p["n"] else 0.0)
            hi.append(max(0.0, p["ci"][1] - p["mean"]) if p and p["n"] else 0.0)
        err = np.array([lo, hi])
        ax.bar(range(len(keys)), means, color=[COL[k] for k in keys], yerr=err, capsize=4)
        ax.set_xticks(range(len(keys)))
        ax.set_xticklabels([LAB[k] for k in keys], rotation=20, ha="right", fontsize=8)
        ax.set_title(dist)
        ax.set_ylabel(f"mean {M.OBJ} per window (higher is better)")
        ax.grid(axis="y", alpha=0.3)
    fig.suptitle("Testbed ramp 0.6 -> 1.4: mean objective per arm (error bars: 95 % CI of the paired difference to the fixed arm)", fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(V7, "fig_arms.png"), dpi=150)
    # 2. ramp time series
    fig, axes = plt.subplots(len(dists), 1, figsize=(10, 3.2 * len(dists)), squeeze=False)
    for ax, dist in zip(axes[:, 0], dists):
        runs = R[dist]
        for k, _ in S7.ARMS:
            if k not in runs:
                continue
            ws = [w for w in runs[k][-1]["windows"] if not np.isnan(w["score"])]
            ax.plot([w["t"] / 60 for w in ws], [w["score"] for w in ws], color=COL[k], label=LAB[k], lw=1.2, alpha=0.9)
        for i, rho in enumerate(M.RHOS):
            x = (3.0 + i * 240.0) / 60
            ax.axvline(x, color="k", ls=":", lw=0.8)
            ax.text(x + 0.1, ax.get_ylim()[1] if ax.get_ylim()[1] < 0 else 0, f"rho {rho:.1f}", fontsize=7, va="top")
        ax.set_title(dist, fontsize=9)
        ax.set_xlabel("minutes")
        ax.set_ylabel(f"{M.OBJ} per 10-s window")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=7, loc="lower left")
    fig.suptitle("Objective per window along the ramp, four arms", fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(V7, "fig_ramp.png"), dpi=150)
    # 3. per-class misses
    cls = [c for c in M.NAMES if c != "be"]
    fig, axes = plt.subplots(len(dists), len(S7.ARMS), figsize=(3.5 * len(S7.ARMS), 3.0 * len(dists)), squeeze=False, sharey=True)
    for i, dist in enumerate(dists):
        runs = R[dist]
        for j, (k, _) in enumerate(S7.ARMS):
            ax = axes[i, j]
            if k not in runs:
                ax.set_axis_off(); continue
            m = runs[k][-1]
            X = np.arange(len(cls))
            for r_i, rho in enumerate(M.RHOS):
                ws = S7.ws_of(m, f"rho{rho:.1f}")
                vals = []
                for c in cls:
                    sent = sum(w[c]["sent"] for w in ws)
                    vals.append(100 * sum(w[c]["sent"] * (w[c]["lost_pct"] + w[c]["late_pct"]) / 100 for w in ws if w[c]["sent"]) / sent if sent else np.nan)
                ax.bar(X + (r_i - 2) * 0.16, vals, width=0.16, label=f"rho {rho:.1f}", color=plt.cm.viridis(r_i / 4))
            ax.set_xticks(X)
            ax.set_xticklabels(cls, rotation=30, fontsize=7)
            ax.set_title(f"{dist}: {LAB[k]}", fontsize=8)
            if j == 0:
                ax.set_ylabel("late-or-lost %")
            if i == 0 and j == 0:
                ax.legend(fontsize=6)
            ax.grid(axis="y", alpha=0.3)
    fig.suptitle("Per-class late-or-lost % by intensity (own budgets), testbed", fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(V7, "fig_classes.png"), dpi=150)
    print("figures written for", dists)


if __name__ == "__main__":
    main()
