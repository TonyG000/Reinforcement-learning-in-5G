#!/usr/bin/env python3
"""B1: finer knee map. Cells at voice+gaming load 0.70 to 1.00 (split 5/85/10, exact loads, DECISIONS2 14), 528 setups x
10 seeds (results/grid_sweep/knee). Per cell: the oracle's setup family (outer rule, drop rule, queues, bucket), the gap of
the best single safe setup (the grid's), of the tuned rule R1 (theta 0.91), of PCF-reach (drop-late default) and of strict
priority. Output results/master/knee.md, knee.csv, fig_knee.png."""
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
import overnight2.rules as RU                                      # noqa: E402

OUT = os.path.join(ROOT, "results", "master")


def main():
    J = G.register_all()
    cells = list(J["knee"])
    R, n_err = AG.load_runs(os.path.join(ROOT, "results", "grid_sweep", "knee"))
    cells = [k for k in cells if R.get(k)]
    M = AG.summarise(R, cells)
    setups = sorted(set.intersection(*[set(M[k]) for k in cells]) - {sla.SHARED_QUEUE})
    best = lambda cands, k: max(cands, key=lambda c: (M[k][c]["s20"], -M[k][c]["gaming"], M[k][c]["be_thr"]))
    bss = json.load(open(os.path.join(ROOT, "results", "grid_sweep", "gates.json")))["best_single_safe"]
    vg = {k: J["knee"][k]["vg_ach"] for k in cells}
    pol = {"best single safe setup (grid)": lambda k: bss, "tuned rule R1 (theta 0.91)": lambda k: RU.r1(0.91, vg[k]), "run 1 rule R0": lambda k: sla.rule_cid(vg[k]),
           "PCF-reach (drop-late default, best of 8)": lambda k: best(RU.PCF_VARIANTS["PCF-reach generous, drop-late default"], k),
           "PCF-reach (drop-when-full default, best of 8)": lambda k: best(RU.PCF_VARIANTS["PCF-reach generous, drop-when-full default"], k),
           "strict priority (vendor default)": lambda k: sla.STRICT_PRIORITY,
           "best strict-priority setup": lambda k: best([c for c in setups if AG.outer_of(c) == "SP"], k),
           "best WFQ setup": lambda k: best([c for c in setups if AG.outer_of(c).startswith("WFQ")], k)}
    L = ["# Knee map (B1): split 5/85/10, voice+gaming load 0.70 to 1.00 (exact), 528 setups x 10 seeds, core20 lambda 20", "",
         f"Runs: {sum(len(v) for k in cells for v in R[k].values())}, errors {n_err}. Per-flow rate 2.04 to 2.40 Mbit/s (guarantee 2.2).", "",
         "| cell | voice+gaming | calls | flows | flow rate Mbit/s | oracle setup | oracle gaming % | oracle BE Mbit/s | " + " | ".join(f"{n}: score gap / gaming gap" for n in pol) + " |",
         "|---|---|---|---|---|---|---|---|" + "---|" * len(pol)]
    rows = []
    for k in cells:
        orc = best(setups, k)
        d = J["knee"][k]
        row = [k, f"{vg[k]:.2f}", d["nv"], d["ng"], f"{d['flow_rate'] / 1e6:.2f}", AG.words(orc), f"{M[k][orc]['gaming']:.2f}", f"{M[k][orc]['be_thr']:.2f}"]
        rec = dict(cell=k, vg=vg[k], oracle=orc, oracle_outer=AG.outer_of(orc), oracle_drop=S.parse_cid(orc)["drop"], oracle_tb=S.parse_cid(orc)["tb"], oracle_gaming=M[k][orc]["gaming"])
        for n, f in pol.items():
            c = f(k)
            sg, gg = M[k][orc]["s20"] - M[k][c]["s20"], M[k][c]["gaming"] - M[k][orc]["gaming"]
            row.append(f"{sg:.2f} / {gg:+.2f}")
            rec[n] = sg
        L.append("| " + " | ".join(map(str, row)) + " |")
        rows.append(rec)
    open(os.path.join(OUT, "knee.md"), "w").write("\n".join(L) + "\n")
    with open(os.path.join(OUT, "knee.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8, 4.2))
    xs = [r["vg"] for r in rows]
    for n in ("best single safe setup (grid)", "tuned rule R1 (theta 0.91)", "PCF-reach (drop-late default, best of 8)", "PCF-reach (drop-when-full default, best of 8)", "best strict-priority setup", "best WFQ setup"):
        ax.plot(xs, [r[n] for r in rows], marker="o", label=n)
    for r in rows:
        ax.annotate(f"{r['oracle_outer']}, {r['oracle_drop']}, {r['oracle_tb']}", (r["vg"], 0), fontsize=6, rotation=90, va="bottom", ha="center")
    ax.axvline(0.95, color="k", ls="--", lw=1)
    ax.set_xlabel("voice + gaming offered load / link (exact; split 5/85/10; C = 20 Mbit/s)")
    ax.set_ylabel("SLA score gap to the oracle (points, lambda = 20)")
    ax.set_title("Knee map (B1): oracle family (text at the axis) and gaps of fixed policies; 10 seeds per cell", fontsize=9)
    ax.grid(alpha=0.3); ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_knee.png"), dpi=140)
    print("\n".join(L))


if __name__ == "__main__":
    main()
