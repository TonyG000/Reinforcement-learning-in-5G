#!/usr/bin/env python3
"""
make_admission_report.py — figures and the written conclusions for the admission-stage study.

Reads  sla_compare_rr3/admission_grid/grid_analysis.json        (default objective, 10% loss tolerance)
       sla_compare_rr3/admission_grid_strict/grid_analysis.json (1% loss tolerance)
       sla_compare_rr3/admission_police/admission_police.json   (testbed check, if present)
Writes figures/rr3/fig10_adm_value_{light,dark}.png     none / calculus / best fixed / oracle, mean and per-cell regret
       figures/rr3/fig11_adm_rules_{light,dark}.png     the oracle's choice per traffic cell (excess, rate, gate)
       figures/rr3/fig12_adm_pareto_{light,dark}.png    GBR score vs best-effort goodput, every config, three cells
       figures/rr3/fig13_adm_testbed_{light,dark}.png   measured vs model for the tc-police hardware check
       report/admission_conclusions.md
"""
from __future__ import annotations
import json, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
from make_rr3_report import THEMES, new_fig, style, ci

GRID = os.path.join(ROOT, "sla_compare_rr3", "admission_grid", "grid_analysis.json")
GRID_STRICT = os.path.join(ROOT, "sla_compare_rr3", "admission_grid_strict", "grid_analysis.json")
POLICE = os.path.join(ROOT, "sla_compare_rr3", "admission_police", "admission_police.json")
OUT = os.path.join(ROOT, "figures", "rr3")
MD = os.path.join(ROOT, "report", "admission_conclusions.md")

POL = [("none", "No admission (today)", "muted"), ("calc", "Network calculus (Silo point)", "strict2"),
       ("calcsafe", "Calculus, rate capped at guaranteed share", "rr3fifo"),
       ("bestfixed", "Best single fixed configuration", "rr3_w2"), ("oracle", "Oracle: best per traffic cell", "rr3")]
MIX_LABEL = {"1-4-1": "gaming-heavy 1:4:1", "1-2-2": "balanced 1:2:2", "1-1-4": "best-effort-heavy 1:1:4"}
SRC_LABEL = {"constant": "constant", "onoff": "on/off", "pareto": "Pareto-ON"}


def load(p):
    return json.load(open(p)) if os.path.exists(p) else None


def fig10_value(th, A, S):
    va = A["value_of_adaptation"]
    fig, axes = new_fig(th, 1, 3, 15, 4.9, "What the admission stage is worth: no admission, calculus, one fixed policy, the oracle",
                        "Simulator, 54 traffic cells (3 mixes x 3 loads x 3 best-effort sources x 2 gaming sources), 8 seeds per bursty cell. "
                        "GBR score = plan Section 3 SLA margin; best-effort as share of what it sends.")
    keys = [p[0] for p in POL]
    ax = axes[0, 0]
    x = np.arange(len(keys))
    g = [va[k + "_meanG"] for k in keys]
    gmin = [va[k + "_meanGmin"] for k in keys]
    ax.bar(x, g, 0.6, color=[th[p[2]] for p in POL], edgecolor=th["surface"], linewidth=1.5, zorder=2)
    ax.scatter(x, gmin, marker="_", s=400, color=th["ink"], zorder=3, linewidths=2)
    for xi, v, vm in zip(x, g, gmin):
        ax.annotate(f"{v:.2f}", (xi, v), xytext=(0, 5), textcoords="offset points", ha="center", fontsize=8.5, color=th["ink2"])
    style(ax, th, "Mean GBR SLA score over cells")
    ax.set_ylim(0, 1.12)
    ax.set_xticks(x)
    ax.set_xticklabels(["none", "calculus", "calc. safe", "best fixed", "oracle"], color=th["ink2"], fontsize=9)
    ax = axes[0, 1]
    b = [va[k + "_meanB"] * 100 for k in keys]
    ax.bar(x, b, 0.6, color=[th[p[2]] for p in POL], edgecolor=th["surface"], linewidth=1.5, zorder=2)
    for xi, v in zip(x, b):
        ax.annotate(f"{v:.0f}", (xi, v), xytext=(0, 5), textcoords="offset points", ha="center", fontsize=8.5, color=th["ink2"])
    style(ax, th, "Mean best-effort goodput, % of offered")
    ax.set_ylim(0, 100)
    ax.set_xticks(x)
    ax.set_xticklabels(["none", "calculus", "calc. safe", "best fixed", "oracle"], color=th["ink2"], fontsize=9)
    ax = axes[0, 2]
    for i, (k, lbl, col) in enumerate([p for p in POL if p[0] != "oracle"]):
        rg = np.array(va[k + "_regret_G"])
        rb = np.array(va[k + "_regret_B"]) * 100
        ax.scatter(rb + np.random.default_rng(i).uniform(-0.6, 0.6, len(rb)), rg, s=18, color=th[col], alpha=0.85,
                   edgecolor=th["surface"], linewidth=0.5, zorder=3, label=lbl)
    style(ax, th, "GBR score lost vs the oracle")
    ax.set_xlabel("best-effort goodput lost vs the oracle (points of %; negative = more than the oracle, paid for in GBR)",
                  color=th["ink2"], fontsize=9)
    ax.axhline(0, color=th["base"], linewidth=1)
    ax.axvline(0, color=th["base"], linewidth=1)
    handles = [Patch(facecolor=th[p[2]], label=p[1]) for p in POL] + \
              [Line2D([], [], marker="_", linestyle="none", markersize=14, markeredgewidth=2, color=th["ink"], label="worst seed")]
    leg = fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.005, fig._y_legend), ncol=6, frameon=False,
                     fontsize=8.5, handlelength=1.4, columnspacing=1.1)
    for t_ in leg.get_texts():
        t_.set_color(th["ink2"])
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    S["fig10"] = {k: dict(G=va[k + "_meanG"], Gmin=va[k + "_meanGmin"], B=va[k + "_meanB"]) for k in keys}
    S["fig10"]["bestfixed_config"] = va["bestfixed_config"]
    return fig


def fig11_rules(th, A, S, title_="What the oracle chooses, per traffic cell"):
    pc = A["cells"]
    bes = [b for b in ("constant", "onoff", "pareto", "trace_netflix", "trace_amazon", "trace_download") if any(v["be_source"] == b for v in pc.values())]
    gs = [g for g in ("constant", "onoff", "trace") if any(v["gaming_source"] == g for v in pc.values())]
    rows = [(b, g) for b in bes for g in gs]
    cols = [(m, r) for m in ("1-4-1", "1-2-2", "1-1-4") for r in (1.0, 1.2, 1.4)]
    fig, axes = new_fig(th, 1, 2, 15, 2.6 + 0.6 * len(rows), title_,
                        "Left: the simplest near-optimal best-effort admission (colour = how excess is handled; text = rate as a "
                        "fraction of the residual, bucket depth, gate). Right: the GBR score it reaches; hatched = no admission "
                        "policy reaches 0.98 (gaming's own bursts break the SLA). Mixes are voice : gaming : best-effort UEs.")
    excess_col = {"none": th["muted"], "police": th["strict2"], "shape": th["rr3"]}
    ax = axes[0, 0]
    for i, (b, g) in enumerate(rows):
        for j, (m, r) in enumerate(cols):
            lbl = f"mix{m}_rho{r:g}_be-{b}_g-{g}"
            v = pc.get(lbl)
            if not v:
                continue
            kn = v["oracle_knobs"]
            ex = kn.get("excess") or "none"
            ax.add_patch(plt.Rectangle((j, i), 1, 1, facecolor=excess_col[ex], edgecolor=th["surface"], linewidth=2))
            if kn.get("rate_frac") is None:
                txt = "none\nneeded"
            elif kn.get("calculus"):
                txt = "calculus\n(safe)" if v["oracle"] == "calculus_safe" else "calculus"
            else:
                free = v["free"] or {}
                rf = "r any" if len(free.get("rate_frac", [])) == 4 else f"r {kn['rate_frac']:g}"
                dp = "b any" if len(free.get("depth_s", [])) == 4 else f"b {kn['depth_s']:g}s"
                gt = {"none": "2-col", "self": "gate:self", "protected": "gate:prot", "protected10": "gate:prot10", "lowprio": "YELLOW\\nlow-prio"}.get(kn["gate"], kn["gate"])
                txt = f"{rf}\n{dp}\n{gt}"
            ax.text(j + 0.5, i + 0.5, txt, ha="center", va="center", fontsize=7.2, color=th["surface"] if ex != "none" else th["ink"])
    ax.set_xlim(0, len(cols))
    ax.set_ylim(len(rows), 0)
    ax.set_xticks(np.arange(len(cols)) + 0.5)
    ax.set_xticklabels([f"{m.replace('-', ':')}\nρ {r:g}" for m, r in cols], fontsize=8, color=th["ink2"])
    ax.set_yticks(np.arange(len(rows)) + 0.5)
    SRC_LABEL.update({"trace_netflix": "Netflix trace", "trace_amazon": "Amazon trace", "trace_download": "download trace", "trace": "cloud-gaming trace"})
    ax.set_yticklabels([f"BE {SRC_LABEL[b]}\ngaming {SRC_LABEL[g]}" for b, g in rows], fontsize=8, color=th["ink2"])
    ax.tick_params(length=0)
    for s_ in ax.spines.values():
        s_.set_visible(False)
    ax.set_facecolor(th["surface"])
    ax = axes[0, 1]
    for i, (b, g) in enumerate(rows):
        for j, (m, r) in enumerate(cols):
            lbl = f"mix{m}_rho{r:g}_be-{b}_g-{g}"
            v = pc.get(lbl)
            if not v:
                continue
            val = v["oracle_gbr"]
            shade = plt.matplotlib.colors.to_rgb(th["rr3"])
            alpha = 0.15 + 0.85 * max(0.0, (val - 0.6) / 0.4)
            ax.add_patch(plt.Rectangle((j, i), 1, 1, facecolor=(*shade, alpha), edgecolor=th["surface"], linewidth=2,
                                       hatch="///" if v["best_gbr"] < 0.98 else None))
            ax.text(j + 0.5, i + 0.35, f"{val:.2f}", ha="center", va="center", fontsize=8, color=th["ink"])
            ax.text(j + 0.5, i + 0.72, f"BE {v['oracle_be'] * 100:.0f}%", ha="center", va="center", fontsize=7, color=th["ink2"])
    ax.set_xlim(0, len(cols))
    ax.set_ylim(len(rows), 0)
    ax.set_xticks(np.arange(len(cols)) + 0.5)
    ax.set_xticklabels([f"{m.replace('-', ':')}\nρ {r:g}" for m, r in cols], fontsize=8, color=th["ink2"])
    ax.set_yticks([])
    ax.tick_params(length=0)
    for s_ in ax.spines.values():
        s_.set_visible(False)
    ax.set_facecolor(th["surface"])
    handles = [Patch(facecolor=th["muted"], label="no admission needed"), Patch(facecolor=th["strict2"], label="police (drop excess)"),
               Patch(facecolor=th["rr3"], label="shape (hold excess, release at the rate)"),
               Patch(facecolor=th["surface"], edgecolor=th["ink2"], hatch="///", label="SLA unreachable by best-effort admission")]
    leg = fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.005, fig._y_legend), ncol=4, frameon=False, fontsize=8.5)
    for t_ in leg.get_texts():
        t_.set_color(th["ink2"])
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    return fig


def fig12_pareto(th, A, S):
    agg = A["agg"]
    cells = ["mix1-2-2_rho1.4_be-constant_g-constant", "mix1-2-2_rho1.4_be-onoff_g-constant", "mix1-2-2_rho1.4_be-pareto_g-constant"]
    titles = ["constant best-effort", "on/off best-effort", "Pareto-ON best-effort"]
    fig, axes = new_fig(th, 1, 3, 15, 4.9, "Every admission configuration in one cell: the SLA / best-effort trade-off",
                        "Simulator, balanced mix 1:2:2 at rho 1.4 (the testbed's most congested point). Each dot is one of the 131 "
                        "configurations; colour = how excess is handled. Up and right is better.")
    bf = A["value_of_adaptation"]["bestfixed_config"]
    for ax, cell, title in zip(axes.flat, cells, titles):
        cfgs = agg.get(cell, {})
        for k, v in cfgs.items():
            kn = v["knobs"]
            col = th["muted"] if kn.get("excess") is None else (th["strict2"] if kn["excess"] == "police" else th["rr3"])
            ax.scatter(v["be_frac"] * 100, v["gbr_score"], s=14, color=col, alpha=0.7, edgecolor="none", zorder=2)
        for i, (k, mk, lbl) in enumerate((("none", "s", "none"), ("calculus", "^", "calculus"), (bf, "P", "best fixed"),
                                          (A["cells"][cell]["oracle"], "D", "oracle"))):
            if k in cfgs:
                v = cfgs[k]
                ax.scatter(v["be_frac"] * 100, v["gbr_score"], s=90, marker=mk, facecolor=th["surface"], edgecolor=th["ink"],
                           linewidth=1.6, zorder=4)
                dy = (-16, 8, -16, 8)[i] if v["gbr_score"] > 0.9 else -3       # stagger labels that share the top row
                ax.annotate(lbl, (v["be_frac"] * 100, v["gbr_score"]), xytext=(0, dy), textcoords="offset points", fontsize=8,
                            color=th["ink"], ha="center", va="top" if dy < 0 else "bottom")
        style(ax, th, "GBR SLA score", title)
        ax.set_xlabel("best-effort goodput, % of offered", color=th["ink2"], fontsize=9.5)
        ax.set_ylim(-0.03, 1.08)
        ax.set_xlim(-2, 100)
    handles = [Patch(facecolor=th["strict2"], label="police"), Patch(facecolor=th["rr3"], label="shape"),
               Patch(facecolor=th["muted"], label="no admission")]
    leg = fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.005, fig._y_legend), ncol=3, frameon=False, fontsize=9)
    for t_ in leg.get_texts():
        t_.set_color(th["ink2"])
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    return fig


def fig13_testbed(th, P, S):
    if not P:
        return None
    cases = list(P["results"])
    fig, axes = new_fig(th, 1, 3, 15, 4.9, "The admission model against the hardware: a tc policer in front of the rr3 queue",
                        f"Testbed, balanced mix at rho 1.4 (tc {P['tc']}), static policy, {P['reps']} reps x {P['dur']} s. "
                        f"Policer rate {P['residual_per_ue']:.2f} Mbps per best-effort UE. On/off: 40 Mbps for 1 s, off 1 s, both flows in phase.")
    labels = {"A_none": "constant\nnone", "A_b1.2": "constant\npolice 1.2 s", "B_none": "on/off\nnone",
              "B_b0.05": "on/off\npolice 0.05 s", "B_b1.2": "on/off\npolice 1.2 s"}
    x = np.arange(len(cases))
    for ax, (mkey, pkey, ylabel, scale) in zip(axes.flat, (("gaming_thr", "gaming_thr", "Gaming throughput per UE (Mbps)", 1),
                                                          ("gaming_loss", "gaming_loss", "Gaming packet loss (%)", 100),
                                                          ("be_frac", "be_frac", "Best-effort delivered, % of sent", 100))):
        meas = [P["results"][c]["measured"][mkey] * scale for c in cases]
        reps = [[(r["gaming"]["thr_per_ue"] if mkey == "gaming_thr" else r["gaming"]["loss"] if mkey == "gaming_loss" else r["be_frac"]) * scale
                 for r in P["results"][c]["reps"]] for c in cases]
        cis = [ci(v)[1] for v in reps]
        mod = [P["results"][c]["model"][pkey] * scale for c in cases]
        ax.bar(x, meas, 0.55, color=th["rr3"], edgecolor=th["surface"], linewidth=1.5, zorder=2)
        ax.errorbar(x, meas, yerr=cis, fmt="none", ecolor=th["ink"], elinewidth=1.2, capsize=3, zorder=3)
        ax.scatter(x, mod, marker="D", s=46, color=th["ink"], edgecolor=th["surface"], linewidth=1.2, zorder=4)
        for xi, m, c_, mv in zip(x, meas, cis, mod):
            ax.annotate(f"{m:.1f}" if scale == 1 else f"{m:.0f}", (xi, max(m + c_, mv)), xytext=(0, 6), textcoords="offset points",
                        ha="center", fontsize=8, color=th["ink2"])
        style(ax, th, ylabel)
        ax.set_xticks(x)
        ax.set_xticklabels([labels.get(c, c) for c in cases], fontsize=8.5, color=th["ink2"])
        ax.set_ylim(bottom=0)
        ax.margins(y=0.2)
    handles = [Patch(facecolor=th["rr3"], label="testbed, mean of reps"),
               Line2D([], [], marker="D", linestyle="none", markersize=7, markerfacecolor=th["ink"], markeredgecolor=th["surface"],
                      label="admission model prediction"),
               Line2D([], [], color=th["ink"], linewidth=1.2, label="95% confidence interval")]
    leg = fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.005, fig._y_legend), ncol=3, frameon=False, fontsize=9)
    for t_ in leg.get_texts():
        t_.set_color(th["ink2"])
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    S["fig13"] = {c: dict(measured=P["results"][c]["measured"], model=P["results"][c]["model"]) for c in cases}
    return fig


EVAL = os.path.join(ROOT, "sla_compare_rr3", "admission_agent", "eval.json")
PPS = os.path.join(ROOT, "sla_compare_rr3", "pps_ceiling")
CLOSED = os.path.join(ROOT, "sla_compare_rr3", "closed_loop", "closed_loop.json")
GRID_TRACES = os.path.join(ROOT, "sla_compare_rr3", "admission_grid_traces", "grid_analysis.json")
GRID_GTRACE = os.path.join(ROOT, "sla_compare_rr3", "admission_grid_traces_gtrace", "grid_analysis.json")
POLS14 = [("none", "No admission", "muted"), ("calculus", "Calculus (Silo)", "strict2"), ("best_fixed", "Best fixed", "rr3_w2"),
          ("feedback_shape", "Feedback + shape (EyeQ-style)", "rr3fifo"), ("agent", "PPO agent", "rr3"), ("oracle", "Oracle", "ink2")]


def fig14_agent(th, E, S):
    if not E:
        return None
    allc = list(E["results"].get("synthetic", {}).values()) + list(E["results"].get("traces", {}).values())
    groups = [("synthetic sources\n(54 cells)", [c for c in allc if c["grid"] == "synthetic"]),
              ("real traces\n(54 cells)", [c for c in allc if c["grid"] == "traces"]),
              ("held out: Pareto-ON\n(18 cells)", [c for c in allc if c["be_source"] == "pareto"]),
              ("held out: Amazon traces\n(18 cells)", [c for c in allc if c["be_source"] == "trace_amazon"])]
    fig, axes = new_fig(th, 1, 2, 13, 4.9, "The learned agent against the oracle and a hand-set feedback limiter",
                        "Simulator, one 5 s decision loop for every policy, 4 seeds per cell. Pareto-ON and Amazon traces were never seen in "
                        "training. Feedback = EyeQ-style limiter on gaming's loss and queue, plus shaping.")
    x = np.arange(len(groups))
    w = 0.13
    out = {}
    for ax, (key, ylabel, scale, ylim) in zip(axes.flat, (("gbr_score", "Mean GBR SLA score", 1, (0, 1.12)), ("be_frac", "Best-effort goodput, % of offered", 100, (0, 80)))):
        for i, (pk, lbl, col) in enumerate(POLS14):
            vals = [np.mean([c["policies"][pk][key] for c in cells]) * scale for _, cells in groups]
            ax.bar(x + (i - 2.5) * w, vals, w, color=th[col], edgecolor=th["surface"], linewidth=1, zorder=2)
            for xi, v in zip(x, vals):
                ax.annotate(f"{v:.2f}" if scale == 1 else f"{v:.0f}", (xi + (i - 2.5) * w, v), xytext=(0, 3), textcoords="offset points",
                            ha="center", fontsize=6.5, color=th["ink2"], rotation=90 if scale == 1 else 0)
            out.setdefault(pk, {})[key] = dict(zip([g[0].split("\n")[0] for g in groups], vals))
        style(ax, th, ylabel)
        ax.set_ylim(*ylim)
        ax.set_xticks(x)
        ax.set_xticklabels([g[0] for g in groups], color=th["ink2"], fontsize=8.5)
    handles = [Patch(facecolor=th[c], label=l) for _, l, c in POLS14]
    leg = fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.005, fig._y_legend), ncol=6, frameon=False, fontsize=8.5,
                     handlelength=1.4, columnspacing=1.0)
    for t_ in leg.get_texts():
        t_.set_color(th["ink2"])
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    S["fig14"] = dict(groups={g[0].split("\n")[0]: len(g[1]) for g in groups}, values=out, summary=E["summary"])
    return fig


def fig15_pps(th, S):
    """Packets vs bytes: assembled from the valid reps across runs (a flood wedges later reps; see the JSON files)."""
    import glob
    reps = {"P1400": [], "P512": [], "P128": [], "P128_bytes": [], "P128_pkts": []}
    for f in sorted(glob.glob(os.path.join(PPS, "pps_ceiling*.json"))):
        d = json.load(open(f))
        if "iperf" in f or d.get("be_rate") and "senders" not in json.dumps(d)[:200000] and "run1" in f:
            pass
        for case, r in d["results"].items():
            for rep in r["reps"]:
                up = rep["upf_packets"]
                # valid = the offered best-effort packets actually reached the UPF (a flood leaves later reps with dead senders)
                send_s = d["dur"] - 10 if "senders" in rep or rep.get("be_sent_bytes") is not None else d["dur"]
                expected = rep["be_pps_offered"] * send_s
                gaming_pkts = 2 * 12e6 / 8 / 512 * d["dur"]
                if up["arrived_n6"] >= 0.75 * expected + 0.5 * gaming_pkts and case in reps:
                    reps[case].append(rep)
    if not any(reps.values()):
        return None
    cases = [c for c in reps if reps[c]]
    labels = {"P1400": "1400 B", "P512": "512 B", "P128": "128 B", "P128_bytes": "128 B +\nbytes bucket", "P128_pkts": "128 B +\npacket bucket"}
    fig, axes = new_fig(th, 1, 3, 15, 4.9, "Bit-rate admission is blind to the packet-rate ceiling",
                        "Testbed, N3 shaper opened to 2000 Mbit, 1 voice + 2 gaming (512 B) + 4 best-effort UEs at the same best-effort bit "
                        "rate (60 Mbps) with three packet sizes; then a bytes bucket at that rate, then a packet bucket (4 x 6 k pkt/s).")
    x = np.arange(len(cases))
    for ax, (key, ylabel, fn) in zip(axes.flat, (("gaming_thr", "Gaming throughput per UE (Mbps)", lambda r: r["gaming_thr"]),
                                                  ("gaming_rtt", "Gaming RTT (ms, log)", lambda r: max(1.0, r["gaming_rtt"])),
                                                  ("pps", "Best-effort packets/s offered (thousands)", lambda r: r["be_pps_offered"] / 1000))):
        vals = [float(np.median([fn(r) for r in reps[c]])) for c in cases]          # median bar + every rep as a point
        cis = [0.0 for c in cases]
        cols = [th["rr3"] if "pkts" in c else th["strict2"] if "bytes" in c else th["muted"] for c in cases]
        ax.bar(x, vals, 0.6, color=cols, edgecolor=th["surface"], linewidth=1.5, zorder=2, alpha=0.55)
        for xi, c in zip(x, cases):
            pts = [fn(r) for r in reps[c]]
            jit = np.linspace(-0.18, 0.18, len(pts)) if len(pts) > 1 else [0.0]
            ax.scatter(xi + jit, pts, s=26, color=th["ink"], edgecolor=th["surface"], linewidth=0.8, zorder=4)
        for xi, v, c in zip(x, vals, cases):
            top = max(fn(r) for r in reps[c])
            ax.annotate(f"{v:.1f}" if key == "gaming_thr" else f"{v:.0f}", (xi, top), xytext=(0, 6), textcoords="offset points", ha="center",
                        fontsize=8, color=th["ink2"])
        style(ax, th, ylabel)
        ax.set_xticks(x)
        ax.set_xticklabels([f"{labels[c]}\nn={len(reps[c])}" for c in cases], color=th["ink2"], fontsize=8)
        if key == "gaming_rtt":
            ax.set_yscale("log")
            ax.set_ylim(1, 20000)
        else:
            ax.set_ylim(bottom=0)
            ax.margins(y=0.2)
    handles = [Patch(facecolor=th["muted"], label="no admission (median)"), Patch(facecolor=th["strict2"], label="bytes bucket at the offered rate"),
               Patch(facecolor=th["rr3"], label="packet bucket (6 k pkt/s per UE)"),
               Line2D([], [], marker="o", linestyle="none", markersize=6, markerfacecolor=th["ink"], markeredgecolor=th["surface"], label="one valid rep")]
    leg = fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.005, fig._y_legend), ncol=3, frameon=False, fontsize=9)
    for t_ in leg.get_texts():
        t_.set_color(th["ink2"])
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    S["fig15"] = {c: dict(n=len(reps[c]), gaming_thr=float(np.mean([r["gaming_thr"] for r in reps[c]])),
                          gaming_rtt=float(np.mean([r["gaming_rtt"] for r in reps[c]])), be_goodput=float(np.mean([r["be_goodput"] for r in reps[c]])),
                          tun_drop=float(np.mean([r["upf_packets"]["dropped_tun"] for r in reps[c]])),
                          upf_cores=float(np.mean([r["upf_cores"] for r in reps[c]]))) for c in cases}
    return fig


def fig16_stage(th, P, S):
    """All hardware admission cases: n3 policer and ogstun policer / shaper, measured vs model."""
    if not P:
        return None
    order = ["A_none", "A_b1.2", "B_none", "B_b0.05", "B_b1.2", "B_police0.05@ogstun", "B_shape0.05@ogstun", "B_shape1.2@ogstun"]
    cases = [c for c in order if c in P["results"]]
    labels = {"A_none": "const\nnone", "A_b1.2": "const\npolice\n1.2 s", "B_none": "on/off\nnone", "B_b0.05": "on/off\npolice\n.05 s",
              "B_b1.2": "on/off\npolice\n1.2 s", "B_police0.05@ogstun": "on/off\npolice\n.05 s*",
              "B_shape0.05@ogstun": "on/off\nSHAPE\n.05 s*", "B_shape1.2@ogstun": "on/off\nSHAPE\n1.2 s*"}
    fig, axes = new_fig(th, 1, 3, 17, 5.4, "Policing and shaping on the real UPF, against the model",
                        f"Testbed, balanced mix at rho 1.4 (tc {P['tc']}), static policy, 3 reps x 40 s, rate 0.95 x residual. "
                        "Stage: tc police on the N3 root, or (*) the HTB / police tree on the UPF's ogstun device, which can also shape.")
    x = np.arange(len(cases))
    for ax, (mkey, ylabel, scale) in zip(axes.flat, (("gaming_thr", "Gaming throughput per UE (Mbps)", 1), ("gaming_loss", "Gaming packet loss (%)", 100),
                                                     ("be_frac", "Best-effort delivered, % of sent", 100))):
        meas = [P["results"][c]["measured"][mkey] * scale for c in cases]
        mod = [P["results"][c]["model"][mkey] * scale for c in cases]
        cols = [th["rr3"] if "shape" in c else th["strict2"] if ("b" in c.split("_")[1] or "police" in c) and "none" not in c else th["muted"] for c in cases]
        ax.bar(x, meas, 0.6, color=cols, edgecolor=th["surface"], linewidth=1.5, zorder=2)
        ax.scatter(x, mod, marker="D", s=46, color=th["ink"], edgecolor=th["surface"], linewidth=1.2, zorder=4)
        for xi, m, mv in zip(x, meas, mod):
            ax.annotate(f"{m:.1f}" if scale == 1 else f"{m:.0f}", (xi, max(m, mv)), xytext=(0, 6), textcoords="offset points", ha="center", fontsize=8, color=th["ink2"])
        style(ax, th, ylabel)
        ax.set_xticks(x)
        ax.set_xticklabels([labels[c] for c in cases], color=th["ink2"], fontsize=7.5)
        ax.set_ylim(bottom=0)
        ax.margins(y=0.25)
    handles = [Patch(facecolor=th["muted"], label="no admission"), Patch(facecolor=th["strict2"], label="police"), Patch(facecolor=th["rr3"], label="shape"),
               Line2D([], [], marker="D", linestyle="none", markersize=7, markerfacecolor=th["ink"], markeredgecolor=th["surface"], label="model prediction")]
    leg = fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.005, fig._y_legend), ncol=4, frameon=False, fontsize=9)
    for t_ in leg.get_texts():
        t_.set_color(th["ink2"])
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    S["fig16"] = {c: dict(measured=P["results"][c]["measured"], model=P["results"][c]["model"]) for c in cases}
    return fig


def fig17_closed(th, C, S):
    if not C:
        return None
    pols = [p for p in ("none", "best_fixed", "feedback_shape", "agent") if any(r["policy"] == p for r in C["results"])]
    cells = [c for c in ("onoff", "netflix") if any(r["cell"] == c for r in C["results"])]
    fig, axes = new_fig(th, 1, 3, 15, 4.9, "Closed-loop admission control on the real UPF",
                        f"Testbed, balanced mix at rho 1.4, decisions every {C['period_s']:.0f} s from N3 and ogstun counters, applied to the ogstun stage live. "
                        f"{C['reps']} reps x {C['dur']} s. Best-effort: on/off bursts, or two real Netflix sessions replayed at 20 Mbps mean.")
    x = np.arange(len(cells))
    w = 0.8 / len(pols)
    colmap = {"none": "muted", "best_fixed": "rr3_w2", "feedback_shape": "rr3fifo", "agent": "rr3"}
    for ax, (key, ylabel, scale) in zip(axes.flat, (("gaming_thr", "Gaming throughput per UE (Mbps)", 1), ("gaming_loss", "Gaming packet loss (%)", 100),
                                                    ("be_frac", "Best-effort delivered, % of sent", 100))):
        for i, p in enumerate(pols):
            vals, cis = [], []
            for c in cells:
                rs = [r[key] * scale for r in C["results"] if r["policy"] == p and r["cell"] == c]
                vals.append(np.mean(rs)); cis.append(ci(rs)[1] if len(rs) > 1 else 0)
            ax.bar(x + (i - (len(pols) - 1) / 2) * w, vals, w, color=th[colmap[p]], edgecolor=th["surface"], linewidth=1.5, zorder=2)
            ax.errorbar(x + (i - (len(pols) - 1) / 2) * w, vals, yerr=[c_ if c_ == c_ else 0 for c_ in cis], fmt="none", ecolor=th["ink"], elinewidth=1, capsize=2, zorder=3)
            for xi, v, c_ in zip(x + (i - (len(pols) - 1) / 2) * w, vals, cis):
                ax.annotate(f"{v:.1f}" if scale == 1 else f"{v:.0f}", (xi, v + (c_ if c_ == c_ else 0)), xytext=(0, 4), textcoords="offset points", ha="center", fontsize=7.5, color=th["ink2"])
        style(ax, th, ylabel)
        ax.set_xticks(x)
        ax.set_xticklabels(["on/off best-effort", "Netflix-trace best-effort"][:len(cells)], color=th["ink2"], fontsize=9)
        ax.set_ylim(bottom=0)
        ax.margins(y=0.2)
    handles = [Patch(facecolor=th[colmap[p]], label={"none": "no admission", "best_fixed": "best fixed (0.5 x residual, shape)",
                                                     "feedback_shape": "feedback + shape", "agent": "PPO agent"}[p]) for p in pols]
    leg = fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.005, fig._y_legend), ncol=4, frameon=False, fontsize=9)
    for t_ in leg.get_texts():
        t_.set_color(th["ink2"])
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    S["fig17"] = {p: {c: {k: float(np.mean([r[k] for r in C["results"] if r["policy"] == p and r["cell"] == c]))
                          for k in ("gaming_thr", "gaming_loss", "gaming_rtt", "be_frac")} for c in cells} for p in pols}
    return fig


YELLOW = os.path.join(ROOT, "figures", "rr3", "yellow_tier_summary.json")
EVAL_LF0 = os.path.join(ROOT, "sla_compare_rr3", "admission_agent", "eval_lf0.json")
EVAL_LF015 = os.path.join(ROOT, "sla_compare_rr3", "admission_agent", "eval_lf015.json")


def fig20_yellow(th, Y, S):
    """The lowest-priority yellow tier across the four grids: oracle vs best fixed 2/3-colour vs one fixed yellow config."""
    if not Y:
        return None
    grids = [("admission_grid", "synthetic"), ("admission_grid_strict", "synthetic,\nstrict 1% loss"),
             ("admission_grid_traces", "best-effort\ntraces"), ("admission_grid_traces_gtrace", "cloud-gaming\ntraces")]
    grids = [(k, l) for k, l in grids if k in Y]
    fig, axes = new_fig(th, 1, 2, 13, 5.2, "One fixed bucket with a lowest-priority yellow tier matches the per-cell oracle",
                        "Simulator, every grid: the oracle picks the best of 163 configs per cell; the fixed configs never change. Yellow tier = the "
                        "excess over the bucket goes to a fourth queue the round robin serves only when the others are empty (gate=lowprio).")
    x = np.arange(len(grids)); w = 0.26
    series = [("oracle", "oracle (per cell)", th["ink"]), ("no_lowprio", "best fixed, 2/3-colour bucket", th["strict2"]),
              ("lowprio", "fixed: 0.5 x residual, 0.01 s, yellow tier, shape", th["rr3"])]
    for ax, (key, ylabel, scale) in zip(axes.flat, (("gbr", "GBR SLA score (mean over cells)", 1), ("be", "Best-effort delivered, % of offered", 100))):
        for i, (sk, lbl, col) in enumerate(series):
            vals = [(Y[g]["oracle"][key] if sk == "oracle" else Y[g]["best_fixed"][sk][key]) * scale for g, _ in grids]
            ax.bar(x + (i - 1) * w, vals, w, color=col, edgecolor=th["surface"], linewidth=1.2, zorder=2, label=lbl)
            for xi, v in zip(x + (i - 1) * w, vals):
                ax.annotate(f"{v:.2f}" if scale == 1 else f"{v:.0f}", (xi, v), xytext=(0, 4), textcoords="offset points", ha="center",
                            fontsize=7.5, color=th["ink2"])
        style(ax, th, ylabel)
        ax.set_xticks(x); ax.set_xticklabels([l for _, l in grids], color=th["ink2"], fontsize=8.5)
        ax.set_ylim(0, 1.12 if scale == 1 else 100)
    for i, (g, _) in enumerate(grids):
        n = Y[g]["n_cells"]
        axes.flat[0].annotate(f"in-eps {100*Y[g]['best_fixed']['lowprio']['within_eps_cells']:.0f}% vs {100*Y[g]['best_fixed']['no_lowprio']['within_eps_cells']:.0f}%",
                              (x[i], 1.04), ha="center", fontsize=7.2, color=th["ink2"])
    leg = fig.legend(loc="upper left", bbox_to_anchor=(0.005, fig._y_legend), ncol=3, frameon=False, fontsize=9)
    for t_ in leg.get_texts():
        t_.set_color(th["ink2"])
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    S["fig20"] = {g: dict(oracle=Y[g]["oracle"], best_fixed=Y[g]["best_fixed"], attains=Y[g]["lowprio_attains_oracle_cells"], n=Y[g]["n_cells"]) for g, _ in grids}
    return fig


def fig21_gate_hw(th, P, S):
    """The gate on hardware: bursty gaming (on/off and the cloud-gaming trace), rate 0.5 x residual, five stages."""
    if not P:
        return None
    kinds = [("none", "none", th["muted"]), ("police0.05", "police\n(N3)", th["strict2"]), ("shape0.05@ogstun", "shape\n(ogstun)", th["rr3"]),
             ("lowprio0.05@n3colour", "YELLOW tier\nshape", th["rr3fifo"]), ("lowpriop0.05@n3colour", "yellow tier\npolice", th["rr3_w2"])]
    panels = [("g-onoff", "gaming ON 12 Mbps for 0.5 s of every 1 s"), ("g-trace", "cloud-gaming trace, 10 ms frame bursts")]
    rows = []
    for gs, _ in panels:
        rows.append([(f"B_{k}_{gs}_r0.5", lbl, col) for k, lbl, col in kinds if f"B_{k}_{gs}_r0.5" in P["results"]])
    if not any(rows):
        return None
    fig, axes = new_fig(th, 2, 3, 15, 8.6, "The three-colour gate on the real UPF: a yellow tier at lowest priority",
                        "Testbed, mix 1:2:2 at rho 1.4, best-effort on/off in phase, rate 0.5 x residual, 3 reps x 40 s. Yellow tier = stock tc on the rr3 queue:\n"
                        "police conform-exceed continue -> a DRR class with a 2-byte quantum (admission_testbed.N3Colour). Diamonds: the fluid model.")
    for r, ((gs, ptitle), cases) in enumerate(zip(panels, rows)):
        x = np.arange(len(cases))
        for c_, (mkey, ylabel, scale) in enumerate((("gaming_thr", "Gaming delivered per UE (Mbps)", 1), ("gaming_loss", "Gaming packet loss (%)", 100),
                                                    ("be_frac", "Best-effort delivered, % of sent", 100))):
            ax = axes[r, c_]
            meas = [P["results"][k]["measured"][mkey] * scale for k, _, _ in cases]
            mod = [P["results"][k]["model"][mkey] * scale for k, _, _ in cases]
            ax.bar(x, meas, 0.6, color=[col for _, _, col in cases], edgecolor=th["surface"], linewidth=1.5, zorder=2)
            ax.scatter(x, mod, marker="D", s=40, color=th["ink"], edgecolor=th["surface"], linewidth=1.2, zorder=4)
            for xi, m, mv in zip(x, meas, mod):
                ax.annotate(f"{m:.1f}" if scale == 1 else f"{m:.0f}", (xi, max(m, mv)), xytext=(0, 5), textcoords="offset points", ha="center", fontsize=8, color=th["ink2"])
            style(ax, th, ylabel if r == 1 or True else "")
            ax.set_xticks(x); ax.set_xticklabels([lbl for _, lbl, _ in cases], color=th["ink2"], fontsize=7.5)
            ax.set_ylim(bottom=0); ax.margins(y=0.3)
            if c_ == 0:
                ax.set_title(ptitle, fontsize=9.5, color=th["ink2"], loc="left")
    handles = [Line2D([], [], marker="D", linestyle="none", markersize=7, markerfacecolor=th["ink"], markeredgecolor=th["surface"], label="model prediction")]
    leg = fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.005, fig._y_legend), ncol=1, frameon=False, fontsize=9)
    for t_ in leg.get_texts():
        t_.set_color(th["ink2"])
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    S["fig21"] = {k: dict(measured=P["results"][k]["measured"], model=P["results"][k]["model"]) for cases in rows for k, _, _ in cases}
    return fig


def fig22_lossfloor(th, E0, E1, S):
    """Sim-to-real: the agents and the feedback limiter with and without a 1.5% residual GBR loss outside the queue."""
    if not (E0 and E1):
        return None
    pols = [("feedback_shape", "feedback\n+ shape", th["strict2"]), ("agent", "agent\n(clean sim)", th["rr3"]),
            ("agent2", "agent\n(loss-floor\nrandomised)", th["rr3fifo"]), ("yellow_fixed", "yellow tier\nfixed", th["rr3_w2"]), ("oracle", "oracle\n(2/3-colour)", th["ink"])]
    fig, axes = new_fig(th, 1, 2, 13, 5.2, "A residual loss the simulator never had: what each controller does with it",
                        "Simulator decision loop (5 s decisions), all 108 grid cells x 4 seeds. Right-hand bars: every cell carries a 1.5% gaming/voice loss "
                        "OUTSIDE the queue, as the testbed's emulated radio does. A controller that reads it as congestion tightens for nothing.")
    for ax, (key, ylabel, scale) in zip(axes.flat, (("meanG", "GBR SLA score (mean over cells)", 1), ("meanB", "Best-effort delivered, % of offered", 100))):
        x = np.arange(len(pols)); w = 0.36
        for i, (E, lbl, hatch) in enumerate(((E0, "clean cells", None), (E1, "1.5% residual loss", "//"))):
            vals = [np.mean([E["summary"][g][pk][key] for g in E["summary"]]) * scale for pk, _, _ in pols]
            ax.bar(x + (i - 0.5) * w, vals, w, color=[c for _, _, c in pols], edgecolor=th["surface"], linewidth=1.2, hatch=hatch, alpha=1.0 if i == 0 else 0.75, zorder=2)
            for xi, v in zip(x + (i - 0.5) * w, vals):
                ax.annotate(f"{v:.3f}" if scale == 1 else f"{v:.0f}", (xi, v), xytext=(0, 4), textcoords="offset points", ha="center", fontsize=7.2, color=th["ink2"])
        style(ax, th, ylabel)
        ax.set_xticks(x); ax.set_xticklabels([l for _, l, _ in pols], color=th["ink2"], fontsize=8)
        ax.set_ylim(0, 1.12 if scale == 1 else 100)
    handles = [Patch(facecolor=th["muted"], label="clean cells"), Patch(facecolor=th["muted"], hatch="//", alpha=0.75, label="1.5% residual loss on every cell")]
    leg = fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.005, fig._y_legend), ncol=2, frameon=False, fontsize=9)
    for t_ in leg.get_texts():
        t_.set_color(th["ink2"])
    fig.tight_layout(rect=[0, 0, 1, fig._top])
    S["fig22"] = {cond: {pk: {g: E["summary"][g][pk] for g in E["summary"]} for pk, _, _ in pols} for cond, E in (("clean", E0), ("loss_floor_0.015", E1))}
    return fig


def main():
    os.makedirs(OUT, exist_ok=True)
    A, AS, P = load(GRID), load(GRID_STRICT), load(POLICE)
    if A is None:
        print("no grid analysis yet")
        return
    S = {}
    E, C, AT, AG = load(EVAL), load(CLOSED), load(GRID_TRACES), load(GRID_GTRACE)
    makers = [("fig10_adm_value", lambda th: fig10_value(th, A, S)), ("fig11_adm_rules", lambda th: fig11_rules(th, A, S)),
              ("fig12_adm_pareto", lambda th: fig12_pareto(th, A, S)), ("fig13_adm_testbed", lambda th: fig13_testbed(th, P, S)),
              ("fig14_adm_agent", lambda th: fig14_agent(th, E, S)), ("fig15_adm_pps", lambda th: fig15_pps(th, S)),
              ("fig16_adm_stage", lambda th: fig16_stage(th, P, S)), ("fig17_adm_closed", lambda th: fig17_closed(th, C, S)),
              ("fig18_adm_rules_traces", lambda th: fig11_rules(th, AT, S, "What the oracle chooses on real best-effort traces") if AT else None),
              ("fig19_adm_rules_gaming", lambda th: fig11_rules(th, AG, S, "What the oracle chooses with real cloud-gaming traces (10 ms frame bursts)") if AG else None),
              ("fig20_adm_yellow", lambda th: fig20_yellow(th, load(YELLOW), S)),
              ("fig21_adm_gate_hw", lambda th: fig21_gate_hw(th, P, S)),
              ("fig22_adm_lossfloor", lambda th: fig22_lossfloor(th, load(EVAL_LF0), load(EVAL_LF015), S))]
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
    with open(os.path.join(OUT, "admission_summary.json"), "w") as f:
        json.dump(S, f, indent=1, default=float)


if __name__ == "__main__":
    main()
