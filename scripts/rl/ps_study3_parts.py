#!/usr/bin/env python3
"""ps_study3_parts.py — tables, figures and numbers for the plan v3 report, read from the run files.

Writes results/pktsched/v3/parts/<name>.md (tables), v3/figures/<name>.png (graphs) and v3/parts/numbers.json. The
report text (ps_study3_report.py) is written around them. Every configuration is named in full; rates are delivered
application data (payload) in Mbit/s; buffer sizes and wire rates are never shown.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import ps_study3 as S
import ps_study3_an as A

V3 = S.OUT
PARTS = os.path.join(V3, "parts")
FIG = os.path.join(V3, "figures")
PAL = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#4a3aa7", "#e34948"]   # validated, fixed order
MARK = ["o", "s", "^", "D", "v", "P", "X", "*"]
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
POINT_NAME = {"g0.60": "gaming 0.6 × link", "g0.70": "gaming 0.7 × link", "g0.80": "gaming 0.8 × link",
              "g0.85": "gaming 0.85 × link", "g0.90": "gaming 0.9 × link", "g0.95": "gaming 0.95 × link",
              "g1.00": "gaming 1.0 × link", "g1.10": "gaming 1.1 × link (overload reference)",
              "m2x": "one flow at 2 × its guaranteed rate", "m4x": "one flow at 4 × its guaranteed rate (overload reference)"}
CLS_NAME = {"voice": "voice", "gaming": "gaming", "gaming_normal": "gaming, 7 normal flows", "gaming_heavy": "gaming, misbehaving flow",
            "be": "best-effort"}
NUM = {}


def plt_style():
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
                         "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
                         "figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb", "savefig.facecolor": "#fcfcfb"})


def f(x, d=2):
    return "–" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{d}f}"


def ci(m, hw, d=2):
    if m is None or math.isnan(m):
        return "–"
    if math.isinf(hw) or math.isnan(hw):
        return f"{m:+.{d}f}"
    return f"{m:+.{d}f} ± {hw:.{d}f}"


def common_and_diff(cfgs):
    """split full names into the stages all share and, per configuration, the stages that differ"""
    parts = [S.full_name(c).split("; ") for c in cfgs]
    n = min(len(p) for p in parts)
    same = [i for i in range(n) if all(p[i] == parts[0][i] for p in parts)]
    common = "; ".join(parts[0][i] for i in same)
    diff = ["; ".join(x for i, x in enumerate(p) if i not in same) or "(all the same)" for p in parts]
    return common, diff


def class_cells(s, grp):
    g = s.get(grp)
    if not g:
        return ["–"] * 5
    return [f(g.get("d_p95"), 1), f(g.get("late_pct")), f(g.get("lost_pct")), f(g.get("thr_mbps")), f(g.get("reorder_mean"), 1)]


def stage_table(D, name, cfgs, ref, pts, title_note=""):
    """one row per (point, configuration): per class p95 delay, late %, lost %, delivered Mbit/s; 95 % interval of the
    paired difference to the reference in score (voice + gaming miss %) and in best-effort rate"""
    common, diff = common_and_diff(cfgs)
    rows = [f"All rows: {common}.", "", "| test point | configuration (stages that differ) | reps | pass | voice miss % | gaming: p95 delay ms | gaming late % | gaming lost % | gaming Mbit/s | gaming reordered % | best-effort Mbit/s | score − reference (pp, 95 % interval) | best-effort − reference (Mbit/s, 95 % interval) |",
            "|" + "---|" * 13]
    out = {}
    for p in pts:
        for c, dname in zip(cfgs, diff):
            if (p, c) not in D:
                continue
            s = A.summary(D, p, c)
            gg = "gaming_normal" if "gaming_normal" in s else "gaming"
            sm, shw, sn = A.paired(D, p, ref, c, None, "score")
            bm, bhw, bn = A.paired(D, p, ref, c, "be", "thr_mbps")
            mark = " **(differs)**" if c != ref and A.differs(sm, shw) else ""
            g = s.get(gg, {})
            rows.append(f"| {POINT_NAME[p]} | {dname}{' (reference)' if c == ref else ''} | {s['n']} | {'yes' if s['pass'] else 'no: ' + s['fail_reason']} | "
                        f"{f(s.get('voice', {}).get('miss_pct'))} | {f(g.get('d_p95'), 1)} | {f(g.get('late_pct'))} | {f(g.get('lost_pct'))} | "
                        f"{f(g.get('thr_mbps'))} | {f(g.get('reorder_mean'), 1)} | {f(s.get('be', {}).get('thr_mbps'))} | "
                        f"{'–' if c == ref else ci(sm, shw) + mark} | {'–' if c == ref else ci(bm, bhw)} |")
            out[(p, c)] = dict(summary=s, score_diff=(sm, shw, sn), be_diff=(bm, bhw, bn))
    open(os.path.join(PARTS, name + ".md"), "w").write("\n".join(rows) + "\n")
    return out


def line_figure(D, name, cfgs, pts, metric_fn, ylabel, title, errfn=None):
    """one marker series per configuration; load-sweep points (gX) joined by lines in one panel, the misbehaving-flow
    points (mX) in a second panel without lines (they are not on one axis). Every series is offset sideways a little so
    no marker hides another; the legend sits below the panels."""
    plt_style()
    sweep = [p for p in pts if p.startswith("g")]
    mis = [p for p in pts if p.startswith("m")]
    panels = [x for x in (sweep, mis) if x]
    widths = [max(len(x), 2) for x in panels]
    fig, axes = plt.subplots(1, len(panels), figsize=(9.5, 3.6), squeeze=False, gridspec_kw=dict(width_ratios=widths))
    common, diff = common_and_diff(cfgs)
    n = len(cfgs)
    for ax, P_ in zip(axes[0], panels):
        for k, c in enumerate(cfgs):
            x = np.arange(len(P_)) + (k - (n - 1) / 2) * min(0.08, 0.6 / n)
            y = np.array([metric_fn(A.summary(D, p, c)) if (p, c) in D else float("nan") for p in P_], float)
            e = np.array([errfn(D, p, c) if errfn and (p, c) in D else 0.0 for p in P_], float) if errfn else None
            ax.errorbar(x, y, yerr=e, color=PAL[k % 8], marker=MARK[k % 8], ms=6, lw=(2 if P_ is sweep else 0),
                        elinewidth=0.8, capsize=2, markeredgecolor="#fcfcfb", markeredgewidth=0.8,
                        label=diff[k] if ax is axes[0][0] else None)
        ax.set_xticks(range(len(P_)))
        ax.set_xticklabels([POINT_NAME[p].replace(" (overload reference)", "\n(overload reference)").replace("one flow at", "1 flow at")
                            .replace(" its guaranteed rate", "\nits guaranteed rate") for p in P_], fontsize=7.5)
        ax.set_ylabel(ylabel)
        ax.set_xlabel("gaming load sweep (8 equal flows)" if P_ is sweep else "one misbehaving gaming flow, 7 normal flows")
        ax.set_xlim(-0.5, len(P_) - 0.5)
    fig.legend(loc="lower center", ncol=1 if max(len(d) for d in diff) > 60 else 2, fontsize=7.3, bbox_to_anchor=(0.5, 0.0))
    import textwrap
    fig.suptitle("\n".join(textwrap.wrap(title, 120)), fontsize=9, color=INK)
    fig.tight_layout(rect=(0, 0.06 + 0.045 * (n if max(len(d) for d in diff) > 60 else (n + 1) // 2), 1, 1))
    fig.savefig(os.path.join(FIG, name + ".png"), dpi=170)
    plt.close(fig)
    return common


def bar_figure(name, groups, series, values, ylabel, title, errs=None):
    """grouped bars: groups (x), series (bars per group, fixed colour order), values[s][g]"""
    plt_style()
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    n = len(series)
    w = 0.8 / n
    for k, sname in enumerate(series):
        x = np.arange(len(groups)) + (k - (n - 1) / 2) * w
        ax.bar(x, values[k], width=w * 0.92, color=PAL[k % 8], label=sname, edgecolor="#fcfcfb", linewidth=1.0,
               yerr=(errs[k] if errs else None), capsize=2, error_kw=dict(ecolor=INK2, lw=0.8))
    ax.set_xticks(range(len(groups)))
    ax.set_xticklabels(groups, fontsize=8)
    ax.set_ylabel(ylabel)
    ax.legend(fontsize=7.5)
    import textwrap
    ax.set_title("\n".join(textwrap.wrap(title, 100)), fontsize=9, color=INK)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, name + ".png"), dpi=170)
    plt.close(fig)


os.makedirs(PARTS, exist_ok=True)
os.makedirs(FIG, exist_ok=True)
