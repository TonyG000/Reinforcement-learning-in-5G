#!/usr/bin/env python3
"""Revision task 2 (5 Nov 18:15): training-convergence figure on the checkpoint-selection ramps from the cache written by
rev_conv_eval7.py. x = training decisions, y = mean SLA penalty over the four testbed ramps (beta 0.2); RL-PCF and RL-UPF,
mean over seeds as a solid line, each seed as a thin line of the same colour; a marker where each agent converges (first
checkpoint after which the seed mean stays within 5 % of its final value). Second version: best checkpoint so far per
seed (the selection rule). Writes results/rev_nov5/fig_convergence_<algo>[_bestsofar].{pdf,png} and
convergence_points.csv. Usage: python3 overnight7/rev_conv_fig7.py [dqn|ppo] [beta]"""
import csv
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "results", "rev_nov5")
CACHE = os.path.join(OUT, "conv", "eval_cache.json")
COL = {"pcf": "#C9822B", "upf": "#1F4E79"}
LAB = {"pcf": "RL-PCF", "upf": "RL-UPF"}
XMAX = 300_000


def curves(algo, beta):
    c = json.load(open(CACHE))
    out = {}
    for v in c.values():
        if v["algo"] == algo and abs(v["beta"] - beta) < 1e-9 and v["steps"] <= XMAX and not v.get("variant"):
            out.setdefault(v["agent"], {}).setdefault(v["seed"], []).append((v["steps"], v["mean_penalty"]))
    for ag in out:
        for s in out[ag]:
            out[ag][s] = np.array(sorted(out[ag][s]))
    return out


def seed_mean(series):
    """mean over seeds on the common grid of steps (checkpoints every 12,288 for every run)"""
    grids = [set(a[:, 0].astype(int)) for a in series.values()]
    xs = np.array(sorted(set.intersection(*grids)))
    ys = np.array([[dict(zip(a[:, 0].astype(int), a[:, 1]))[x] for x in xs] for a in series.values()])
    return xs, ys


def converge_at(xs, m, tol=0.05):
    final = m[-1]
    for i in range(len(xs)):
        if np.all(np.abs(m[i:] - final) <= tol * abs(final)):
            return int(xs[i]), float(final)
    return int(xs[-1]), float(final)


def best_so_far(a):
    b = a.copy(); b[:, 1] = np.minimum.accumulate(a[:, 1]); return b


def draw(algo, beta, bsf, rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "serif", "font.size": 7.2, "pdf.fonttype": 42, "ps.fonttype": 42, "axes.linewidth": 0.5,
                         "xtick.major.width": 0.5, "ytick.major.width": 0.5, "legend.fontsize": 6.5, "axes.labelsize": 7.2})
    C = curves(algo, beta)
    if not C:
        print("no data for", algo, beta); return
    fig, ax = plt.subplots(figsize=(3.3, 1.9))
    for ag in ("pcf", "upf"):
        if ag not in C:
            continue
        series = {s: (best_so_far(a) if bsf else a) for s, a in C[ag].items()}
        for s, a in series.items():
            ax.plot(a[:, 0] / 1000, a[:, 1], color=COL[ag], lw=0.5, alpha=0.45)
        xs, ys = seed_mean(series); m = ys.mean(0)
        ax.plot(xs / 1000, m, color=COL[ag], lw=1.4, label=LAB[ag])
        cx, fin = converge_at(xs, m)
        ax.plot([cx / 1000], [m[list(xs).index(cx)]], marker="o", ms=3.5, mfc="white", mec=COL[ag], mew=0.9, ls="none")
        for s, a in series.items():
            sx, sf = converge_at(a[:, 0], a[:, 1])
            rows.append(dict(algorithm=algo.upper(), beta=beta, agent=LAB[ag], curve="best-so-far" if bsf else "raw", seed=s, decisions_to_converge=sx, rollouts_to_converge=sx // 48, final_penalty=f"{sf:.2f}", min_penalty=f"{a[:, 1].min():.2f}", at_decisions=int(a[np.argmin(a[:, 1]), 0]), n_checkpoints=len(a)))
        rows.append(dict(algorithm=algo.upper(), beta=beta, agent=LAB[ag], curve="best-so-far" if bsf else "raw", seed="mean", decisions_to_converge=cx, rollouts_to_converge=cx // 48, final_penalty=f"{fin:.2f}", min_penalty=f"{m.min():.2f}", at_decisions=int(xs[np.argmin(m)]), n_checkpoints=len(xs)))
    ax.set_xlim(0, XMAX / 1000); ax.set_xlabel("training decisions (thousands)"); ax.set_ylabel("SLA penalty (eval. ramps)")
    ax.grid(axis="y", lw=0.4, alpha=0.4); ax.grid(axis="x", visible=False)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.legend(frameon=False, loc="upper right", handlelength=1.6)
    fig.tight_layout(pad=0.3)
    name = f"fig_convergence_{algo}" + ("_bestsofar" if bsf else "") + (f"_beta{beta:g}" if abs(beta - 0.2) > 1e-9 else "")
    fig.savefig(os.path.join(OUT, name + ".pdf")); fig.savefig(os.path.join(OUT, name + ".png"), dpi=300); plt.close(fig)
    print("wrote", name)


def main():
    algo = sys.argv[1] if len(sys.argv) > 1 else "dqn"; beta = float(sys.argv[2]) if len(sys.argv) > 2 else 0.2
    rows = []
    for bsf in (False, True):
        draw(algo, beta, bsf, rows)
    fp = os.path.join(OUT, "convergence_points.csv")
    old = []
    if os.path.exists(fp):
        old = [r for r in csv.DictReader(open(fp)) if not (r["algorithm"] == algo.upper() and abs(float(r["beta"]) - beta) < 1e-9)]
    with open(fp, "w", newline="") as f:
        keys = ["algorithm", "beta", "agent", "curve", "seed", "decisions_to_converge", "rollouts_to_converge", "final_penalty", "min_penalty", "at_decisions", "n_checkpoints"]
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(old + rows)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
