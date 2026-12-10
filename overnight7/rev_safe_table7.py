#!/usr/bin/env python3
"""27 Nov 2026: safe-RL comparison from the ramp cache (rev_conv_eval7.py): plain DQN (beta0.2) vs Lagrangian DQN (beta0.2_lag) vs
shielded DQN (beta0.2_mask), RL-UPF, seeds 0-2. Per checkpoint: mean ramp penalty over the four distributions and the interactive-class
cost = share of windows where gaming late-or-lost > 2 % or cvideo > 3 % (the constraint the safe variants train against; the same
definition as safe_dqn7.cost_of). Checkpoint per seed selected by the paper's rule (lowest mean ramp penalty); also reported at the
last checkpoint. Writes results/rev_nov5/safe/table.md. Usage: python3 overnight7/rev_safe_table7.py"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
CACHE = os.path.join(ROOT, "results", "rev_nov5", "conv", "eval_cache.json"); OUT = os.path.join(ROOT, "results", "rev_nov5", "safe", "table.md")
DISTS = ["balanced", "gaming-heavy", "video-heavy", "voice-video"]
CLS = ["ptt", "voice", "gaming", "cvideo", "bvideo", "tcp", "igame", "be"]
THR = {"gaming": 2.0, "cvideo": 3.0}
VARIANTS = [("", "plain DQN"), ("lag", "Lagrangian DQN"), ("mask", "shielded DQN")]


def cost(info):
    """share of ramp windows (all four distributions) with an interactive-class SLA violation"""
    bad = n = 0
    for d in DISTS:
        for w in info["dists"][d]["lol"]:
            n += 1
            bad += any(w[CLS.index(c)] is not None and w[CLS.index(c)] > t for c, t in THR.items())
    return bad / n


def main():
    cache = json.load(open(CACHE))
    md = ["# Safe RL on the selection ramps (27 Nov 2026)", "", "RL-UPF, beta 0.2, 300,000 decisions, 3 seeds. Penalty = mean SLA penalty per window over the four ramps (lower is better). Cost = share of ramp windows where gaming late-or-lost exceeds 2 % or conversational video exceeds 3 % (the constraint; the Lagrangian target was 0.10 per training window).", ""]
    md += ["| variant | seed | selected checkpoint | penalty | cost | last checkpoint penalty | last cost |", "|---|---|---|---|---|---|---|"]
    summ = {}
    for v, name in VARIANTS:
        rows = []
        for seed in (0, 1, 2):
            ck = [i for i in cache.values() if i["agent"] == "upf" and i["algo"] == "dqn" and i["beta"] == 0.2 and i.get("variant", "") == v and i["seed"] == seed]
            if not ck:
                continue
            best = min(ck, key=lambda i: i["mean_penalty"]); last = max(ck, key=lambda i: i["steps"])
            rows.append((best["mean_penalty"], cost(best), last["mean_penalty"], cost(last)))
            md.append(f"| {name} | {seed} | {best['steps']:,} | {best['mean_penalty']:.1f} | {cost(best):.3f} | {last['mean_penalty']:.1f} | {cost(last):.3f} |")
        if rows:
            a = np.array(rows); summ[name] = a.mean(0)
            md.append(f"| **{name}** | mean | | **{a[:, 0].mean():.1f}** | **{a[:, 1].mean():.3f}** | {a[:, 2].mean():.1f} | {a[:, 3].mean():.3f} |")
    md += ["", "## per distribution, selected checkpoints, mean of 3 seeds", "", "| variant | " + " | ".join(f"{d} penalty / cost" for d in DISTS) + " |", "|---|" + "---|" * len(DISTS)]
    for v, name in VARIANTS:
        cells = []
        for d in DISTS:
            ps, cs = [], []
            for seed in (0, 1, 2):
                ck = [i for i in cache.values() if i["agent"] == "upf" and i["algo"] == "dqn" and i["beta"] == 0.2 and i.get("variant", "") == v and i["seed"] == seed]
                if ck:
                    b = min(ck, key=lambda i: i["mean_penalty"]); ps.append(np.mean(b["dists"][d]["penalty"]))
                    L = b["dists"][d]["lol"]; cs.append(np.mean([any(w[CLS.index(c)] is not None and w[CLS.index(c)] > t for c, t in THR.items()) for w in L]))
            cells.append(f"{np.mean(ps):.1f} / {np.mean(cs):.3f}" if ps else "-")
        md.append(f"| {name} | " + " | ".join(cells) + " |")
    os.makedirs(os.path.dirname(OUT), exist_ok=True); open(OUT, "w").write("\n".join(md) + "\n"); print("\n".join(md))


if __name__ == "__main__":
    main()
