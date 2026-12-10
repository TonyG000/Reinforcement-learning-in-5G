#!/usr/bin/env python3
"""Convergence of the deep RL agents (4 Nov evening): held-out SLA penalty per window against training decisions
(bottom axis: decisions = 10-s windows; top axis: rollouts = 8-minute episodes of 48 decisions) for PPO and DQN, RL-UPF
against RL-PCF, one line per seed, with the fixed setup and the threshold rule as flat lines (same held-out stories,
results/v7/ppo/baselines.json). Steps to converge = first evaluation after which the curve stays within TOL points of its
final level (mean of the last 5 evaluations). Output: results/v7/fig/rl_convergence7.png, rl_convergence7.csv,
results/v7/rl_convergence7.md. Usage: python3 overnight7/rl_curves7.py"""
import glob
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "results", "v7", "ppo")
FIG = os.path.join(ROOT, "results", "v7", "fig")
TOL, LAST = 2.0, 5
EPISODE = 48                                                      # decisions per 8-minute rollout


def steps_to_converge(curve):
    p = np.array([c["penalty"] for c in curve]); s = np.array([c["steps"] for c in curve])
    if len(p) < LAST:
        return None, None
    final = p[-LAST:].mean()
    ok = np.abs(p - final) <= TOL
    for i in range(len(p)):
        if ok[i:].all():
            return int(s[i]), float(final)
    return None, float(final)


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    base = json.load(open(os.path.join(OUT, "baselines.json")))
    fixed, rule = base["best single safe (fixed)"]["penalty"], base["threshold rule"]["penalty"]
    runs = {}
    for p in sorted(glob.glob(os.path.join(OUT, "*_curve.json"))):
        tag = os.path.basename(p)[:-11]
        m = re.match(r"(ppo|dqn)_(upf|pcf)_seed(\d+)$", tag)
        if not m:
            continue
        d = json.load(open(p))
        fin = os.path.join(OUT, f"{tag}_final.json")
        runs[tag] = dict(algo=m.group(1), agent=m.group(2), seed=int(m.group(3)), curve=d["curve"],
                         final=json.load(open(fin)) if os.path.exists(fin) else None)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    colors = {"upf": "tab:blue", "pcf": "tab:red"}
    rows = []
    for ax, algo in zip(axes, ("ppo", "dqn")):
        for tag, r in runs.items():
            if r["algo"] != algo:
                continue
            s = [c["steps"] for c in r["curve"]]; p = [c["penalty"] for c in r["curve"]]
            ax.plot(s, p, color=colors[r["agent"]], alpha=0.8, lw=1.2, label=f"RL-{r['agent'].upper()}" if r["seed"] == 0 else None)
            k, final = steps_to_converge(r["curve"])
            if k is not None:
                ax.plot([k], [p[s.index(k)]], "o", color=colors[r["agent"]], ms=5)
            best = min(p)
            rows.append((algo.upper(), r["agent"].upper(), r["seed"], s[-1], k, None if k is None else k / EPISODE, None if k is None else k * 10 / 3600,
                         final, best, "converged" if (r["final"] and r["final"].get("converged")) else "running"))
        ax.axhline(fixed, color="k", ls="--", lw=1, label="fixed setup")
        ax.axhline(rule, color="gray", ls=":", lw=1.2, label="threshold rule")
        ax.set_title(algo.upper()); ax.set_xlabel("training decisions (10-s windows)"); ax.grid(alpha=0.3)
        top = ax.secondary_xaxis("top", functions=(lambda x: x / EPISODE, lambda x: x * EPISODE)); top.set_xlabel("rollouts (8-min episodes)")
    axes[0].set_ylabel("held-out SLA penalty per window (lower is better)"); axes[0].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "rl_convergence7.png"), dpi=150)
    hdr = "algorithm,agent,seed,steps_trained,steps_to_converge,rollouts_to_converge,hours_of_traffic_to_converge,final_penalty,best_penalty,status"
    with open(os.path.join(FIG, "rl_convergence7.csv"), "w") as f:
        f.write(hdr + "\n")
        for r in rows:
            f.write(",".join("" if x is None else (f"{x:.1f}" if isinstance(x, float) else str(x)) for x in r) + "\n")
    L = ["# Deep RL convergence (held-out stories; penalty per window, lower is better)", "",
         f"Fixed setup {fixed:.1f}, threshold rule {rule:.1f} on the same stories. Converged = within {TOL} points of the final level (mean of the last {LAST} evaluations) from that point on.", "",
         "| algorithm | agent | seed | decisions trained | decisions to converge | rollouts to converge | hours of traffic | final penalty | best penalty | status |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append("| " + " | ".join("-" if x is None else (f"{x:.1f}" if isinstance(x, float) else str(x)) for x in r) + " |")
    for algo in ("PPO", "DQN"):
        for ag in ("UPF", "PCF"):
            ks = [r[4] for r in rows if r[0] == algo and r[1] == ag and r[4] is not None]
            if ks:
                L.append(f"\n{algo} RL-{ag}: decisions to converge {np.mean(ks):.0f} (seeds: {', '.join(str(k) for k in ks)}) = {np.mean(ks) / EPISODE:.0f} rollouts = {np.mean(ks) * 10 / 3600:.0f} h of traffic")
    open(os.path.join(ROOT, "results", "v7", "rl_convergence7.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
