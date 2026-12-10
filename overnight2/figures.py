#!/usr/bin/env python3
"""T5 figures (regenerable): (i) main figure: gain over the best single safe setup against voice+gaming load, one marker
per cell and policy, line at 0.95, C = 20 Mbit/s; (ii) regime map 3x4 (oracle family and gaps); (iii) regret vs decisions
is drawn by online_analysis.py; (iv) decisions to within epsilon by action set and start. Missing inputs are skipped.
Usage: python3 overnight2/figures.py  -> results/master/fig_main_gain.png/.csv, fig_regime_map.png, results/online/fig_steps.png"""
import csv
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import ps_study3 as S                                              # noqa: E402
import overnight.sla as sla                                        # noqa: E402
import overnight.grid as G                                         # noqa: E402
import overnight.analyse_grid as AG                                # noqa: E402
import overnight2.metrics as MT                                    # noqa: E402

MASTER = os.path.join(ROOT, "results", "master")
ONLINE = os.path.join(ROOT, "results", "online")


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    T = MT.Table()
    J = T.J
    gates = json.load(open(os.path.join(ROOT, "results", "grid_sweep", "gates.json")))
    bss = gates["best_single_safe"]
    rules = json.load(open(os.path.join(ROOT, "results", "rules", "rules.json")))
    best_rule = rules["best_rule"]
    pol = {"oracle": {k: [T.oracle["s20"][k]] for k in T.cells},
           f"tuned rule ({best_rule.split(' (')[0]})": {k: rules["policies"][best_rule][k] for k in T.cells},
           "PCF-reach (generous, drop-late default)": {k: rules["policies"]["PCF-reach generous, drop-late default"][k] for k in T.cells},
           "PCF-reach (drop-when-full default)": {k: rules["policies"]["PCF-reach generous, drop-when-full default"][k] for k in T.cells}}
    # offline selector picks (best selector, per-state picks on the grid) if T3 wrote them
    sp = os.path.join(ROOT, "results", "offline", "selector_grid_picks.json")
    if os.path.exists(sp):
        pol["offline selector (best, 100 states per cell)"] = json.load(open(sp))
    # online RL after 360 decisions: the installed setups in the last 10 decisions of each cell block, M3 at G0 and at G1:1.8
    import glob
    for gap, label in (("G0", "online RL (M3) after 360 decisions, no gap"), ("G1:1.8", "online RL (M3) after 360 decisions, gap G1(1.8) ASSUMED")):
        files = glob.glob(os.path.join(ONLINE, "sessions", f"M3__{gap.replace(':', '')}__H360__sch*_s*.json"))
        if files:
            picks = {k: [] for k in T.cells}
            for f in files:
                d = json.load(open(f))
                for b in range(0, 360, 30):
                    cell = T.cells[d["cell"][b]]
                    picks[cell] += [T.setups[i] for i in d["installed"][b + 20:b + 30]]
            pol[label] = picks
    res = {n: T.policy_metrics(p) for n, p in pol.items()}
    base = T.policy_metrics({k: [bss] for k in T.cells})
    # (i) main figure: gain over the best single safe setup = bss score gap - policy score gap (positive = better than bss)
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    markers = ["*", "s", "^", "v", "o", "D", "P", "X"]
    rows = []
    for (n, r), mk in zip(res.items(), markers):
        xs = [T.vg[k] for k in T.cells]
        ys = [base["per_cell"][k]["score_gap_20"] - r["per_cell"][k]["score_gap_20"] for k in T.cells]
        ax.scatter(xs, ys, marker=mk, s=70 if mk == "*" else 42, label=n, alpha=0.85)
        for k, x, y in zip(T.cells, xs, ys):
            rows.append([n, k, f"{x:.3f}", f"{y:.3f}"])
    ax.axvline(0.95, color="k", ls="--", lw=1)
    ax.text(0.952, ax.get_ylim()[1] * 0.95, "Eq. 3 line 0.95", fontsize=8, va="top")
    for k in T.cells:
        ax.annotate(k.replace("grid-", ""), (T.vg[k], base["per_cell"][k]["score_gap_20"] - res["oracle"]["per_cell"][k]["score_gap_20"]), fontsize=6, xytext=(2, 3), textcoords="offset points")
    ax.axhline(0, color="grey", lw=0.8)
    ax.set_xlabel("voice + gaming offered load / link (achieved; C = 20 Mbit/s)")
    ax.set_ylabel("SLA score gain over the best single safe setup (points, lambda = 20)")
    ax.set_title("Gain over the best fixed setup per grid cell (core20 SLA; online RL markers under an ASSUMED gap where stated)", fontsize=9)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7, loc="upper left")
    fig.tight_layout()
    fig.savefig(os.path.join(MASTER, "fig_main_gain.png"), dpi=140)
    with open(os.path.join(MASTER, "fig_main_gain.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["policy", "cell", "vg_load", "gain_over_best_single_safe"])
        w.writerows(rows)
    # (ii) regime map
    fig, ax = plt.subplots(figsize=(13, 7.5))
    col = {"SP": "#9e9e9e", "WFQ-gbr": "#1f77b4", "WFQ-prio": "#9467bd", "WFQ-pdb": "#2ca02c"}
    import textwrap
    for i, rho in enumerate(G.RHOS):
        for jx, (vs, gs, bs) in enumerate(G.SPLITS):
            k = f"grid-r{rho:.1f}-g{gs}"
            orc = T.oracle["s20"][k]
            pc = S.parse_cid(orc)
            ax.add_patch(plt.Rectangle((i, jx), 1, 1, facecolor=col.get(AG.outer_of(orc), "#ffffff"), alpha=0.35 if pc["drop"] == "tail" else 0.7, edgecolor="k"))
            txt = f"{T.reg[k]} (v+g {T.vg[k]:.2f})\n{AG.words(orc)}\noracle gaming {T.M[k][orc]['gaming']:.2f} %\n" + "\n".join(
                f"{n.split(' (')[0]}: {r['per_cell'][k]['score_gap_20']:.2f} / {r['per_cell'][k]['gaming_gap']:+.2f}" for n, r in res.items() if not n.startswith("oracle")) + f"\nbest single safe: {base['per_cell'][k]['score_gap_20']:.2f} / {base['per_cell'][k]['gaming_gap']:+.2f}"
            txt = "\n".join(textwrap.fill(line, 40) for line in txt.split("\n"))
            ax.text(i + 0.5, jx + 0.5, txt, ha="center", va="center", fontsize=6.0)
    ax.set_xlim(0, 4); ax.set_ylim(0, 3)
    ax.set_xticks([i + 0.5 for i in range(4)]); ax.set_xticklabels([f"rho = {r}" for r in G.RHOS])
    ax.set_yticks([j + 0.5 for j in range(3)]); ax.set_yticklabels(["/".join(map(str, s)) for s in G.SPLITS])
    ax.set_xlabel("total offered load / link (C = 20 Mbit/s)"); ax.set_ylabel("byte split voice / gaming / best effort (%)")
    ax.set_title("Regime map (core20, lambda = 20): oracle setup per cell; per policy: SLA score gap / gaming pp gap to the oracle\ncolour = oracle outer rule (grey strict priority, blue WFQ guaranteed-rate, purple priority-level, green delay-budget); darker = drop late", fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(MASTER, "fig_regime_map.png"), dpi=130)
    # (iv) decisions to epsilon by action set and start
    p = os.path.join(ONLINE, "online_results.json")
    if os.path.exists(p):
        R = json.load(open(p))["rows"]
        gaps = sorted({k.split("|")[1] for k in R if k.endswith("|360")})
        fig, ax = plt.subplots(figsize=(8, 4))
        width = 0.13
        series = [("M2", "cold, UPF 528 masked"), ("M3", "warm, UPF 528 masked"), ("M3nomask", "warm, UPF 528 unmasked"), ("M5", "warm, PCF-reach 8"), ("M1", "frozen selector"), ("M6", "LinUCB")]
        for si, (m, lab) in enumerate(series):
            ys = [R.get(f"{m}|{g}|360", {}).get("t_eps_mean", np.nan) for g in gaps]
            ax.bar(np.arange(len(gaps)) + (si - len(series) / 2) * width, ys, width, label=lab)
        ax.set_xticks(range(len(gaps))); ax.set_xticklabels(gaps)
        ax.set_ylabel("decisions to within epsilon (mean)"); ax.set_xlabel("reality gap level (ASSUMED)")
        ax.set_title("Decisions until the 20-decision moving regret stays below 0.3 (H = 360; 361 = not reached)", fontsize=9)
        ax.legend(fontsize=7); ax.grid(alpha=0.3, axis="y")
        fig.tight_layout()
        fig.savefig(os.path.join(ONLINE, "fig_steps.png"), dpi=140)
    print("figures written")


if __name__ == "__main__":
    main()
