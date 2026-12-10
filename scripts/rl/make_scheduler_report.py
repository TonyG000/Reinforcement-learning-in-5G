#!/usr/bin/env python3
"""make_scheduler_report.py — figures for the scheduling-stage study (figures/rr3/fig23..fig28_*_{light,dark}.png).

fig23  which pipeline family works for which traffic distribution (heat-map: share of draws within eps of the oracle)
fig24  per distribution: per-draw oracle vs the one global fixed pipeline vs the per-distribution best vs rr3 today
fig25  what each scheduling knob costs (regret by outer / inner policy / admission)
fig26  the starvation trade-off: unconstrained winner vs the best pipeline that never starves best-effort
fig27  hardware vs model for the tc twins (sla_compare_rr3/scheduler_hw)
fig28  the learned chooser vs fixed / lookup / best-fixed, train vs held-out distributions (sla_compare_rr3/scheduler_agent)
"""
from __future__ import annotations
import json, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
from make_rr3_report import THEMES, new_fig
from scheduler_grid import outer_family

OUT = os.path.join(ROOT, "figures", "rr3")
GRID = os.path.join(ROOT, "sla_compare_rr3", "scheduler_grid_queues", "grid_analysis.json")      # 162 pipelines, tightened traffic models
HW = os.path.join(ROOT, "sla_compare_rr3", "scheduler_hw", "scheduler_hw.json")
AG = os.path.join(ROOT, "sla_compare_rr3", "scheduler_agent", "eval_queues.json")
AG_FALLBACK = os.path.join(ROOT, "sla_compare_rr3", "scheduler_agent", "eval.json")
EPS = 0.02
FAMS = [("fifo", "fifo"), ("wrr", "fifo"), ("wrr", "wrr"), ("wrr", "pq"), ("pq", "fifo"), ("pq", "wrr"), ("pq", "pq")]
FAM_LABEL = {("fifo", "fifo"): "FIFO", ("wrr", "fifo"): "WRR\n/FIFO", ("wrr", "wrr"): "WRR\n/WRR", ("wrr", "pq"): "WRR\n/PQ",
             ("pq", "fifo"): "PQ\n/FIFO", ("pq", "wrr"): "PQ\n/WRR", ("pq", "pq"): "PQ\n/PQ"}


def load(p):
    return json.load(open(p)) if os.path.exists(p) else None


def style(ax, th, ylabel=None):
    ax.set_facecolor(th["surface"])
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color(th["grid"])
    ax.tick_params(colors=th["ink2"], labelsize=8.5)
    ax.yaxis.grid(True, color=th["grid"], linewidth=0.8, zorder=0)
    if ylabel:
        ax.set_ylabel(ylabel, color=th["ink2"], fontsize=9.5)


def family_of(p):
    a, s = p.split("|")
    of = outer_family(s)
    inner = s.split("/")[-1].partition("x")[0]          # any queue count K: the family's best member is shown
    return a, (of, inner if of != "fifo" else "fifo")


def seq_cmap(th):
    from matplotlib.colors import LinearSegmentedColormap
    return LinearSegmentedColormap.from_list("s", [th["surface"], th["rr3fifo"]])


def fig23_heat(th, A, S):
    models = list(A["models"])
    agg, cells = A["agg"], A["cells"]
    cols = [(adm, f) for adm in ("none", "yellow") for f in FAMS if not (f == ("fifo", "fifo") and False)]
    M = np.zeros((len(models), len(cols))); BE = np.zeros_like(M)
    for i, m in enumerate(models):
        cids = [c for c, v in cells.items() if v["model"] == m]
        for j, (adm, fam) in enumerate(cols):
            ok, be = [], []
            for c in cids:
                best = max(v["gbr_worst_ue"] for v in agg[c].values())
                mem = [p for p in agg[c] if family_of(p) == (adm, fam)]
                if not mem:
                    continue
                pb = max(mem, key=lambda p: (agg[c][p]["gbr_worst_ue"] >= best - EPS, agg[c][p]["be_frac"]))
                ok.append(agg[c][pb]["gbr_worst_ue"] >= best - EPS); be.append(agg[c][pb]["be_frac"])
            M[i, j] = np.mean(ok) if ok else np.nan; BE[i, j] = np.mean(be) if be else np.nan
    fig, axes = new_fig(th, 1, 1, 15.5, 7.2, "Which scheduler for which traffic: share of traffic draws where the pipeline meets the oracle's SLA",
                        "Simulator, 10 traffic distributions x 12 draws, worst-UE SLA score within 0.02 of the best of 162 pipelines. Each column is the best "
                        "member of a family (weights / order / floor / queues per class free). Number = best-effort delivered %.")
    ax = axes[0, 0]
    im = ax.imshow(M, cmap=seq_cmap(th), vmin=0, vmax=1, aspect="auto")
    for i in range(len(models)):
        for j in range(len(cols)):
            if M[i, j] == M[i, j]:
                ax.text(j, i, f"{100*M[i,j]:.0f}%\n{100*BE[i,j]:.0f}", ha="center", va="center", fontsize=7.4,
                        color=th["surface"] if M[i, j] > 0.6 else th["ink"])
    ax.set_yticks(range(len(models))); ax.set_yticklabels(models, color=th["ink2"], fontsize=9)
    ax.set_xticks(range(len(cols))); ax.set_xticklabels([("yellow +\n" if a == "yellow" else "") + FAM_LABEL[f] for a, f in cols], color=th["ink2"], fontsize=8)
    ax.axvline(len(FAMS) - 0.5, color=th["ink"], linewidth=1.5)
    ax.text((len(FAMS) - 1) / 2, -0.9, "no admission", ha="center", color=th["ink2"], fontsize=9)
    ax.text(len(FAMS) + (len(FAMS) - 1) / 2, -0.9, "yellow-tier bucket (0.5 x residual)", ha="center", color=th["ink2"], fontsize=9)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.tick_params(length=0)
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    S["fig23"] = dict(models=models, cols=[f"{a}|{f[0]}/{f[1]}" for a, f in cols], within_eps=M.tolist(), be=BE.tolist())
    return fig


def fig24_regret(th, A, S):
    models = list(A["models"])
    fig, axes = new_fig(th, 1, 2, 15.5, 5.6, "One fixed pipeline is as good as picking the best per traffic draw",
                        "Simulator, mean over each distribution's 12 draws. Oracle = best of 54 per draw; global fixed = yellow + PQ(voice>gaming>BE) + FIFO "
                        "within groups, never changed; rr3 = today's round robin, no admission.")
    x = np.arange(len(models)); w = 0.2
    series = [("oracle", "oracle (per draw)", th["ink"]), ("global", "global fixed", th["rr3fifo"]),
              ("model", "best fixed for this distribution", th["strict2"]), ("rr3", "rr3 today", th["muted"])]
    for ax, (key, ylabel, sc) in zip(axes.flat, (("gbr", "worst-UE SLA score", 1), ("be", "best-effort delivered (%)", 100))):
        for i, (sk, lbl, col) in enumerate(series):
            vals = []
            for m in models:
                v = A["models"][m]
                d = {"oracle": v["oracle"], "global": v["global_fixed_here"], "model": v["best_fixed"], "rr3": v["rr3_default"]}[sk]
                vals.append(d[key] * sc)
            ax.bar(x + (i - 1.5) * w, vals, w, color=col, edgecolor=th["surface"], linewidth=1, zorder=2, label=lbl)
        style(ax, th, ylabel)
        ax.set_xticks(x); ax.set_xticklabels([m.replace(", ", ",\n").replace(" hitter", "\nhitter") for m in models], color=th["ink2"], fontsize=7.4)
        ax.set_ylim(0, 1.08 if sc == 1 else 105)
    leg = fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.005, fig._y_legend), ncol=4, frameon=False, fontsize=9)
    for t_ in leg.get_texts():
        t_.set_color(th["ink2"])
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    S["fig24"] = {m: {k: A["models"][m][k] for k in ("oracle", "global_fixed_here", "best_fixed", "rr3_default")} for m in models}
    return fig


def fig25_knobs(th, A, S):
    sens = A["sensitivity"]
    groups = [("outer", ["fifo", "wrr", "pq"], "across groups"), ("inner", ["fifo", "wrr", "pq"], "within a group"),
              ("queues", ["1", "2", "3", "4", "per-UE"], "queues per class"), ("admission", ["none", "yellow"], "admission")]
    groups = [g for g in groups if g[0] in sens]
    fig, axes = new_fig(th, 1, len(groups), 17, 4.6, "What each scheduling choice costs",
                        "Simulator, 120 cells, 162 pipelines. Bars: mean worst-UE SLA regret vs the per-cell oracle, averaged over every other knob. Label: share of "
                        "cells where the best setting in that group still reaches the oracle.")
    for ax, (key, vals, title) in zip(axes.flat, groups):
        g = [sens[key][v]["gbr_gap"] for v in vals]; r = [sens[key][v]["best_in_group_within_eps"] for v in vals]
        cols = ([th["muted"], th["strict2"], th["rr3fifo"], th["rr3_w2"], th["rr3"]])[:len(vals)]
        ax.bar(range(len(vals)), g, 0.6, color=cols, edgecolor=th["surface"], zorder=2)
        for i, (gv, rv) in enumerate(zip(g, r)):
            ax.annotate(f"{gv:.3f}\n{100*rv:.0f}% reach", (i, gv), xytext=(0, 4), textcoords="offset points", ha="center", fontsize=8, color=th["ink2"])
        style(ax, th, "mean SLA regret" if key == "outer" else None)
        ax.set_xticks(range(len(vals))); ax.set_xticklabels([{"yellow": "yellow tier", "per-UE": "1 per\nphone"}.get(v, v.upper()) for v in vals], color=th["ink2"])
        ax.set_title(title, color=th["ink2"], fontsize=10, loc="left"); ax.set_ylim(0, max(0.4, max(g) * 1.35))
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    S["fig25"] = sens
    return fig


def fig26_starve(th, A, S):
    models = list(A["models"])
    fig, axes = new_fig(th, 1, 1, 15.5, 5.2, "The price of never starving best-effort",
                        "Simulator. Share of each distribution's draws within 0.02 of the oracle's SLA: the best fixed pipeline overall vs the best one whose worst "
                        "second still delivers >= 5% of best-effort. Where the bars part, no single safe pipeline exists: the case for adapting.")
    ax = axes[0, 0]; x = np.arange(len(models)); w = 0.36
    a = [A["models"][m]["best_fixed"]["within_eps"] for m in models]; b = [A["models"][m]["best_fixed_nostarve"]["within_eps"] for m in models]
    ax.bar(x - w / 2, [100 * v for v in a], w, color=th["rr3fifo"], edgecolor=th["surface"], label="best fixed, starvation allowed", zorder=2)
    ax.bar(x + w / 2, [100 * v for v in b], w, color=th["rr3"], edgecolor=th["surface"], label="best fixed, never starves best-effort", zorder=2)
    for xi, v in zip(x + w / 2, b):
        ax.annotate(f"{100*v:.0f}", (xi, 100 * v), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8, color=th["ink2"])
    style(ax, th, "draws meeting the oracle's SLA (%)"); ax.set_ylim(0, 110)
    ax.set_xticks(x); ax.set_xticklabels([m.replace(", ", ",\n").replace(" hitter", "\nhitter") for m in models], color=th["ink2"], fontsize=7.8)
    leg = fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.005, fig._y_legend), ncol=2, frameon=False, fontsize=9)
    for t_ in leg.get_texts():
        t_.set_color(th["ink2"])
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    S["fig26"] = {m: dict(allowed=A["models"][m]["best_fixed"], safe=A["models"][m]["best_fixed_nostarve"]) for m in models}
    return fig


def fig27_hw(th, H, S):
    if not H:
        return None
    keys = [k for k in H if H[k]["reps"]]
    if not keys:
        return None
    cells = list(dict.fromkeys(H[k]["cell"] for k in keys))
    fig, axes = new_fig(th, len(cells), 3, 15.5, 2.9 * len(cells) + 1.3, "The scheduler trees on the real UPF, against the model",
                        "Testbed: stock tc on N3 (prio / drr / htb), traffic replaying each grid cell (per-UE trace windows, in-phase on/off), 3 reps x 40 s. "
                        "Diamonds: the fluid model fed the same schedules.")
    for r, c in enumerate(cells):
        ks = [k for k in keys if H[k]["cell"] == c]
        labels = [H[k]["pipeline"].replace("|", "\n") for k in ks]
        for j, (mk, yl, sc) in enumerate((("gaming_thr_per_ue", "gaming Mbps / UE", 1), ("gaming_loss", "gaming loss %", 100), ("be_frac", "best-effort %", 100))):
            ax = axes[r, j]
            meas = [H[k]["measured"][mk] * sc for k in ks]; mod = [H[k]["model"][mk] * sc for k in ks]
            ax.bar(range(len(ks)), meas, 0.6, color=th["strict2"], edgecolor=th["surface"], zorder=2)
            ax.scatter(range(len(ks)), mod, marker="D", s=36, color=th["ink"], edgecolor=th["surface"], zorder=3)
            style(ax, th, yl); ax.set_xticks(range(len(ks))); ax.set_xticklabels(labels, fontsize=6.6, color=th["ink2"]); ax.set_ylim(bottom=0); ax.margins(y=0.25)
            if j == 0:
                ax.set_title(c.replace("__", " "), color=th["ink2"], fontsize=9, loc="left")
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    S["fig27"] = {k: dict(measured=H[k]["measured"], model=H[k]["model"]) for k in keys}
    return fig


def fig28_agent(th, E, S):
    if not E:
        return None
    summ = E["summary"]
    fbs = [n for n in summ["train"] if n.startswith("fb_")]
    chosen = max(fbs, key=lambda n: summ["train"][n]["reward"]) if fbs else None
    names = [n for n in summ["all"] if not n.startswith("agent:") and not n.startswith("fb_") and n != "lookup"] + ([chosen] if chosen else [])
    agents = [n for n in summ["all"] if n.startswith("agent:")]
    groups = {}
    for a in agents:
        base = a.split(":")[1].rsplit("_s", 1)[0]
        groups.setdefault(base, []).append(a)
    fig, axes = new_fig(th, 1, 2, 15.5, 5.4, "A learned pipeline chooser against fixed rules, a lookup table and a simple reacting rule",
                        "Simulator decision loop (5 s), 162-pipeline menu, fresh draws from all 10 distributions; held-out = 2 distributions never seen in training.\n"
                        "Reward = worst-UE SLA + 0.25 x best-effort - starvation penalty. Agent bars: mean over training seeds, whiskers = min / max seed.")
    for ax, split in zip(axes.flat, ("train", "heldout")):
        d = summ[split]
        labels, vals, lo, hi, cols = [], [], [], [], []
        pal = [th["muted"], th["strict2"], th["rr3_w2"], th["base"], th["rr3fifo"], th["ink"]]
        for i, n in enumerate(names):
            nice = {"lookup": "lookup per\ndistribution", "lookup_nostarve": "lookup,\nstarvation-safe", "bestfixed": "best fixed\nper episode",
                    "fixed:yellow|pq-vgb/fifo": "global winner\nyellow+PQ/FIFO", "fixed:none|wrr1-4-1/fifo": "safe fixed\nWRR 1:4:1/FIFO",
                    "fixed:none|wrr1-1-1/wrr": "rr3\ntoday"}.get(n, "reacting\nrule" if n.startswith("fb_") else n.replace("fixed:", "").replace("|", "\n"))
            labels.append(nice); vals.append(d[n]["reward"]); lo.append(d[n]["reward"]); hi.append(d[n]["reward"]); cols.append(pal[i % len(pal)])
        for g, ms in groups.items():
            rs = [d[m]["reward"] for m in ms if m in d]
            labels.append({"main": "agent", "nopen": "agent, no\nstarve penalty", "lf": "agent, loss-\nfloor rand."}.get(g, g)); vals.append(np.mean(rs)); lo.append(min(rs)); hi.append(max(rs)); cols.append(th["rr3"])
        x = np.arange(len(labels))
        ax.bar(x, vals, 0.65, color=cols, edgecolor=th["surface"], zorder=2)
        ax.errorbar(x, vals, yerr=[np.array(vals) - np.array(lo), np.array(hi) - np.array(vals)], fmt="none", ecolor=th["ink"], capsize=3, zorder=3)
        for xi, v in zip(x, vals):
            ax.annotate(f"{v:.3f}", (xi, v), xytext=(0, 4), textcoords="offset points", ha="center", fontsize=7.4, color=th["ink2"])
        style(ax, th, "mean reward per 5 s decision"); ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=6.8, color=th["ink2"])
        ax.set_title("training distributions" if split == "train" else "held-out distributions", color=th["ink2"], fontsize=10, loc="left")
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    S["fig28"] = summ
    return fig


def main():
    os.makedirs(OUT, exist_ok=True)
    A, H, E = load(GRID), load(HW), (load(AG) or load(AG_FALLBACK))
    S = {}
    makers = [("fig23_sched_heat", lambda th: fig23_heat(th, A, S)), ("fig24_sched_regret", lambda th: fig24_regret(th, A, S)),
              ("fig25_sched_knobs", lambda th: fig25_knobs(th, A, S)), ("fig26_sched_starve", lambda th: fig26_starve(th, A, S)),
              ("fig27_sched_hw", lambda th: fig27_hw(th, H, S)), ("fig28_sched_agent", lambda th: fig28_agent(th, E, S))]
    for mode, th in THEMES.items():
        plt.rcParams.update({"font.family": "DejaVu Sans", "figure.dpi": 150})
        for name, fn in makers:
            fig = fn(th)
            if fig is None:
                continue
            fig.savefig(os.path.join(OUT, f"{name}_{mode}.png"), facecolor=th["surface"], dpi=150)
            plt.close(fig)
            if mode == "light":
                print("wrote", f"figures/rr3/{name}_{mode}.png")
    json.dump(S, open(os.path.join(OUT, "scheduler_summary.json"), "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
