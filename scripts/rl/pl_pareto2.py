#!/usr/bin/env python3
"""
pl_pareto2.py — the SLA / best-effort Pareto plane for every comparison (checklist 1c): x = worst-flow SLA %, y =
best-effort delivered %, one point per design/controller/arm with its 95 % bootstrap CI over scenarios in both
directions (hardware: min–max over reps), the non-dominated front drawn, one panel per stratum (light vs stress are
never averaged together). Both objectives stay separate; nothing is collapsed to one number.

    python3 pl_pareto2.py      -> results/figures/pareto2_{controllers,contention,colour2698,admission,testbed}.png
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from pl_config import ROOT
from pl_stats import boot_ci

C = os.path.join(ROOT, "results", "csv")
F = os.path.join(ROOT, "results", "figures")
PAL = [matplotlib.colormaps["tab20"](i) for i in range(20)]      # 20 distinct colours, plus a marker cycle: no two series alike
MARK = ["o", "s", "^", "D", "v", "P", "X"]


def front(pts):
    """indices of non-dominated points (maximise both)."""
    idx = []
    for i, (x, y) in enumerate(pts):
        if not any((x2 >= x and y2 >= y and (x2 > x or y2 > y)) for j, (x2, y2) in enumerate(pts) if j != i):
            idx.append(i)
    return sorted(idx, key=lambda i: pts[i][0])


def panel(ax, groups, title, hw=False):
    pts, labs = [], []
    for k, (lab, g) in enumerate(groups):
        x, y = g.sla_worst_flow.values, g.be_delivered.values
        if hw:
            mx, lx, hx = x.mean(), x.min(), x.max(); my, ly, hy = y.mean(), y.min(), y.max()
        else:
            mx, lx, hx = boot_ci(x); my, ly, hy = boot_ci(y)
        c = PAL[(2 * k) % 20 if k < 10 else (2 * k + 1) % 20]
        ax.errorbar(mx, my, xerr=[[mx - lx], [hx - mx]], yerr=[[my - ly], [hy - my]], fmt=MARK[k % len(MARK)], color=c, ms=6, capsize=2,
                    lw=1, label=lab)
        pts.append((mx, my)); labs.append(lab)
    fi = front(pts)
    ax.plot([pts[i][0] for i in fi], [pts[i][1] for i in fi], "--", color="#9ca3af", lw=1, zorder=0)
    ax.set_title(title, fontsize=9)
    ax.set_xlabel("worst-flow SLA % (voice/gaming)", fontsize=8); ax.set_ylabel("best-effort delivered %", fontsize=8)
    ax.tick_params(labelsize=7); ax.grid(alpha=0.25)
    return labs


def figure(name, panels, ncol=2, hw=False, legend_cols=2):
    n = len(panels)
    rows = (n + ncol - 1) // ncol
    fig, axs = plt.subplots(rows, ncol, figsize=(6.2 * ncol, 4.3 * rows), squeeze=False)
    labs = None
    for ax, (title, groups) in zip(axs.flat, panels):
        labs = panel(ax, groups, title, hw=hw)
    for ax in list(axs.flat)[n:]:
        ax.axis("off")
    if name == "colour2698":
        fig.suptitle("CIR / PIR per best-effort flow in Mbps for each regime: results/csv/colour_rfc2698_tests.csv", fontsize=8, y=0.995)
    h, l = axs.flat[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=legend_cols, fontsize=7, frameon=False)
    fig.tight_layout(rect=(0, 0.04 + 0.025 * ((len(l) + legend_cols - 1) // legend_cols), 1, 1))
    os.makedirs(F, exist_ok=True)
    p = os.path.join(F, f"pareto2_{name}.png")
    fig.savefig(p, dpi=140); plt.close(fig)
    print("wrote", p)


def main():
    if os.path.exists(os.path.join(C, "gaps_controllers.csv")):
        d = pd.read_csv(os.path.join(C, "gaps_controllers.csv"))
        panels = [(f"controllers — {sp}, {st} (seeds 60–99)", [(u, g) for u, g in d[(d.seen_or_unseen == sp) & (d.feasibility == st)].groupby("controller")])
                  for sp in ("unseen", "seen") for st in ("feasible", "infeasible")]
        figure("controllers", panels)
    if os.path.exists(os.path.join(C, "colour_contention.csv")):
        d = pd.read_csv(os.path.join(C, "colour_contention.csv"))
        panels = []
        for ld in sorted(d.load.unique()):
            for gs in ("constant", "trace"):
                sub = d[(d.load == ld) & (d.gaming_shape == gs)]
                panels.append((f"contention — voice+gaming {100 * ld:.0f} % of link, gaming {gs}",
                               [(p, g) for p, g in sub.groupby("pipeline")]))
        figure("contention", panels, legend_cols=4)
    if os.path.exists(os.path.join(C, "colour_rfc2698.csv")):
        d = pd.read_csv(os.path.join(C, "colour_rfc2698.csv"))
        panels = []
        for sp in ("seen", "unseen"):
            for rg in ("light", "near-capacity", "overload"):
                sub = d[(d.seen_or_unseen == sp) & (d.regime == rg)]
                if len(sub):
                    grp = []
                    for p, g in sub.groupby("pipeline"):
                        arm = p.split("@")[0]; sweep = "" if p == "T0" else (" (CIR low)" if p.endswith("0.5/1") else " (CIR high)")
                        lab = {"T0": "no bucket", "T1": "two-colour at CIR", "T2": "two-colour at PIR", "T2-Q2": "two-colour at PIR, per-flow queues",
                               "T3": "three-colour, excess in green queue", "T4": "three-colour + excess queue, per-flow",
                               "T4-Q1": "three-colour + excess queue, per class"}[arm] + sweep
                        grp.append((lab, g))
                    panels.append((f"RFC 2698 arms — {sp}, {rg} regime", grp))
        figure("colour2698", panels, ncol=3, legend_cols=5)
    if os.path.exists(os.path.join(C, "admission_check.csv")):
        d = pd.read_csv(os.path.join(C, "admission_check.csv"))
        med = d.groupby(["admission", "cir_frac"]).cir_mbps.median()            # label arms by their median CIR in Mbps
        d["arm"] = [("no bucket" if a == "none" else f"{a}, CIR {med.loc[(a, f)]:.1f} Mbps (median)") for a, f in zip(d.admission, d.cir_frac)]
        panels = [(f"admission — {sn}, {st}", [(a, g) for a, g in d[(d.scheduler == sn) & (d.feasibility == st)].groupby("arm")])
                  for sn in ("RR3", "SP") for st in ("feasible", "infeasible")]
        figure("admission", panels, legend_cols=6)
    if os.path.exists(os.path.join(C, "testbed_live_runs.csv")):
        d = pd.read_csv(os.path.join(C, "testbed_live_runs.csv"))
        panels = [(f"testbed — {m}", [(u, g) for u, g in d[d.traffic_model == m].groupby("unit")]) for m in dict.fromkeys(d.traffic_model)]
        figure("testbed", panels, ncol=3, hw=True, legend_cols=4)


if __name__ == "__main__":
    main()
