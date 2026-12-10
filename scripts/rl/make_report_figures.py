#!/usr/bin/env python3
"""make_report_figures.py — clean, publication-quality figures for the RL-PCF
testbed report, NUMBERED BY SIGNIFICANCE (fig1 = most important). Reads the
testbed_results.json schema. numpy + matplotlib only.

Significance order:
  fig1  protected gaming throughput vs GBR        (headline: RL meets the GBR)
  fig2  protected gaming packet loss              (headline: RL cuts loss)
  fig3  GBR protection score (concave & convex)   (RL scores highest)
  fig4  non-GBR throughput  (the resource RL trades away)
  fig5  where offered packets go (QER / link / air, per scenario)
  fig6  bottleneck link utilization              (context: link is saturated)

Usage: make_report_figures.py <results_dir> <out_dir>
"""
import os, sys, glob, json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

POLICIES = ["static", "heuristic", "rl"]
PLABEL = {"static": "Static", "heuristic": "Heuristic", "rl": "RL"}
COLORS = {"static": "#9e9e9e", "heuristic": "#ef8a3c", "rl": "#8e44ad"}
GBR_MBPS = 10.0
GAMING_LOSS_TARGET = 10.0  # % (emulated-radio gaming loss tolerance)

plt.rcParams.update({"font.size": 11, "axes.titlesize": 13, "axes.labelsize": 11,
                     "xtick.labelsize": 9.5, "ytick.labelsize": 10, "legend.fontsize": 9.5,
                     "figure.dpi": 150})


def load(base):
    paths = set(glob.glob(os.path.join(base, "**", "testbed_results.json"), recursive=True))
    if os.path.exists(os.path.join(base, "testbed_results.json")):
        paths.add(os.path.join(base, "testbed_results.json"))
    merged = {}
    for p in sorted(paths):
        for sc, byp in json.load(open(p)).items():
            merged.setdefault(int(sc), {}).update(byp)
    if not merged:
        sys.exit(f"no testbed_results.json under {base}")
    return dict(sorted(merged.items()))


def scen_label(byp):
    off = next(iter(byp.values())).get("offered", {})
    nv = off.get("voice", {}).get("n", "?"); ng = off.get("gaming", {}).get("n", "?")
    nn = off.get("nongbr", {}).get("n", "?")
    tot = sum(x for x in (nv, ng, nn) if isinstance(x, int))
    return f"{tot} UE\n{ng}G/{nn}BE"


def pols_present(D):
    return [p for p in POLICIES if any(p in D[s] for s in D)]


def grouped_bar(D, getter, ylabel, title, fname, fmt="%.1f",
                hline=None, hlabel=None, ylim=None):
    scens = list(D.keys()); pols = pols_present(D)
    x = np.arange(len(scens)); w = 0.78 / len(pols)
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    for i, p in enumerate(pols):
        vals = [getter(D[s].get(p)) if D[s].get(p) else np.nan for s in scens]
        off = x + (i - (len(pols) - 1) / 2) * w
        b = ax.bar(off, vals, w, label=PLABEL[p], color=COLORS[p], edgecolor="black", linewidth=0.5)
        ax.bar_label(b, fmt=fmt, fontsize=7.5, padding=1.5, rotation=0)
    if hline is not None:
        ax.axhline(hline, ls="--", lw=1.4, color="#b00020")
        ax.text(len(scens) - 0.5, hline, f" {hlabel}", color="#b00020", va="bottom", ha="right", fontsize=9)
    ax.set_xticks(x); ax.set_xticklabels([scen_label(D[s]) for s in scens])
    ax.set_ylabel(ylabel); ax.set_title(title)
    if ylim:
        ax.set_ylim(*ylim)
    ax.margins(y=0.16)
    ax.legend(ncol=len(pols), frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.13))
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", ls=":", alpha=0.4)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, fname), bbox_inches="tight"); plt.close(fig)
    print("wrote", fname)


def fig_scores(D):
    """GBR protection score (continuous, 0..1) — two panels (concave, convex utility),
    RL highest in every congested scenario."""
    scens = list(D.keys()); pols = pols_present(D)
    x = np.arange(len(scens)); w = 0.78 / len(pols)
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8), sharey=True)
    for ax, key, sub in ((axes[0], "score_concave", "Concave utility"),
                         (axes[1], "score_convex", "Convex utility")):
        for i, p in enumerate(pols):
            vals = [D[s][p].get(key, np.nan) if p in D[s] else np.nan for s in scens]
            off = x + (i - (len(pols) - 1) / 2) * w
            b = ax.bar(off, vals, w, label=PLABEL[p], color=COLORS[p], edgecolor="black", linewidth=0.5)
            ax.bar_label(b, fmt="%.2f", fontsize=7, padding=1.5)
        ax.set_xticks(x); ax.set_xticklabels([scen_label(D[s]) for s in scens])
        ax.set_title(sub); ax.set_ylim(0, 1.12)
        ax.spines[["top", "right"]].set_visible(False); ax.grid(axis="y", ls=":", alpha=0.4)
    axes[0].set_ylabel("GBR protection score  (1 = GBR served, 0 = flow collapsed)")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, ncol=len(pols), frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.02))
    fig.suptitle("Protected GBR-flow QoS score per policy  (higher = better protection)", y=1.08)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig3b_protection_score_robustness.png"), bbox_inches="tight"); plt.close(fig)
    print("wrote fig3b_protection_score_robustness.png")


def fig_drops(D):
    """Where offered packets go (% of offered): delivered / QER / link / air, per
    scenario, one stacked group per policy. Grid of scenarios."""
    scens = list(D.keys()); pols = pols_present(D)
    parts = [("delivered_bytes", "delivered", "#2e8b57"),
             ("qer_shaped_bytes", "DROPPED at per-flow shaper (best-effort excess)", "#ef8a3c"),
             ("tc_bottleneck_bytes", "DROPPED at shared link (hits GBR flow)", "#c0392b"),
             ("air_loss_bytes", "lost on radio", "#7f8c8d")]
    ncol = 4; nrow = int(np.ceil(len(scens) / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(3.3 * ncol, 3.4 * nrow), squeeze=False)
    for idx, s in enumerate(scens):
        ax = axes[idx // ncol][idx % ncol]; byp = D[s]
        pp = [p for p in pols if p in byp]; xs = np.arange(len(pp)); bottoms = np.zeros(len(pp))
        for key, lab, col in parts:
            vals = []
            for p in pp:
                da = byp[p].get("drop_attribution", {})
                off = da.get("offered_bytes", 0) or 1
                vals.append(100.0 * da.get(key, 0) / off)
            ax.bar(xs, vals, bottom=bottoms, color=col, edgecolor="black", linewidth=0.4,
                   label=lab if idx == 0 else None)
            bottoms += np.array(vals)
        ax.set_title(scen_label(byp).replace("\n", " "), fontsize=10)
        ax.set_xticks(xs); ax.set_xticklabels([PLABEL[p].replace(" ", "\n") for p in pp], fontsize=7.5)
        ax.set_ylim(0, 105); ax.spines[["top", "right"]].set_visible(False)
        if idx % ncol == 0:
            ax.set_ylabel("% of offered")
    for j in range(len(scens), nrow * ncol):
        axes[j // ncol][j % ncol].axis("off")
    fig.legend(loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(0.5, 1.04), fontsize=8)
    fig.suptitle("Where offered packets go: delivered vs. DROPPED (per scenario)\n"
                 "RL drops the best-effort excess EARLY at the per-flow shaper (orange) so almost nothing is "
                 "dropped at the shared link (red) — sparing the GBR flow", y=1.10, fontsize=10)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig5_where_packets_go.png"), bbox_inches="tight"); plt.close(fig)
    print("wrote fig5_where_packets_go.png")


def _convex_strict(thr, tgt=GBR_MBPS, k=0.12):
    if thr != thr or thr <= 0:
        return -1.0
    x = tgt / thr
    return 1.0 if x <= 1.0 else float(np.exp(-k * (x - 1.0)) - 1.0)


def fig_scenario(D, sc, idx):
    """One per-scenario dashboard: all metrics for scenario S{idx} as panels, one
    group of 3 bars (Static/Heuristic/RL) each, with the per-flow SLA references
    drawn (gaming GBR 10 Mbps & PDB 50 ms; voice GBR 64 kbps & PDB 100 ms; best-effort
    5QI-9 has no GBR/PDB). For presenting scenario-by-scenario."""
    byp = D[sc]
    pols = [p for p in POLICIES if p in byp]
    off = next(iter(byp.values()))["offered"]
    nv, ng, nn = off["voice"]["n"], off["gaming"]["n"], off["nongbr"]["n"]
    tc = next(iter(byp.values())).get("tc", {}).get("rate_bps", 0) / 1e6
    def gg(cls, key): return lambda r: r["agg"][cls][key]
    # (getter, title, fmt, hline, hline_label, ylim)  -- one row per flow + a system row
    panels = [
        (gg("gaming", "thr_mbps"), "Gaming (5QI-3) throughput (Mbps)", "%.1f", 10.0, "GBR = 10 Mbps", None),
        (lambda r: r["agg"]["gaming"]["loss_frac"] * 100, "Gaming (5QI-3) packet loss (%)", "%.0f", None, None, (0, 105)),
        (gg("gaming", "delay_ms"), "Gaming (5QI-3) one-way delay (ms)", "%.0f", 50.0, "PDB = 50 ms", None),
        (gg("voice", "thr_mbps"), "Voice (5QI-1) throughput (Mbps)", "%.3f", 0.064, "GBR = 64 kbps", None),
        (lambda r: r["agg"]["voice"]["loss_frac"] * 100, "Voice (5QI-1) packet loss (%)", "%.0f", None, None, (0, 105)),
        (gg("voice", "delay_ms"), "Voice (5QI-1) one-way delay (ms)", "%.0f", 100.0, "PDB = 100 ms", (0, 115)),
        (gg("nongbr", "thr_mbps"), "Best-effort (5QI-9) throughput (Mbps)", "%.1f", None, None, None),
        (lambda r: r["agg"]["nongbr"]["loss_frac"] * 100, "Best-effort (5QI-9) packet loss (%)", "%.0f", None, None, (0, 105)),
        (gg("nongbr", "delay_ms"), "Best-effort (5QI-9) one-way delay (ms)", "%.0f", None, None, None),
        (lambda r: _convex_strict(r["agg"]["gaming"]["thr_mbps"]), "Convex GBR protection score", "%+.2f", 0.0, "0 = SLA boundary", (-1.1, 1.1)),
        (lambda r: r["link_util"] * tc, "Aggregate RAN throughput (Mbps)", "%.1f", tc, f"link cap = {tc:.0f} Mbps", None),
        (lambda r: r["link_util"], "Link utilization", "%.2f", 1.0, "cap = 1.0", (0, 1.18)),
    ]
    fig, axes = plt.subplots(4, 3, figsize=(13.5, 12.5))
    x = np.arange(len(pols))
    for ax, (getter, title, fmt, hl, hlab, ylim) in zip(axes.flat, panels):
        vals = [getter(byp[p]) for p in pols]
        b = ax.bar(x, vals, 0.62, color=[COLORS[p] for p in pols], edgecolor="black", linewidth=0.6)
        ax.bar_label(b, fmt=fmt, fontsize=9, padding=2)
        if hl is not None:
            ax.axhline(hl, ls="--", lw=1.4, color="#b00020")
            if hlab:
                ax.text(len(pols) - 0.45, hl, " " + hlab, color="#b00020", va="bottom", ha="right", fontsize=8.5)
        ax.set_xticks(x); ax.set_xticklabels([PLABEL[p] for p in pols], fontsize=9.5)
        ax.set_title(title, fontsize=10.5)
        if ylim:
            ax.set_ylim(*ylim)
        else:
            ax.margins(y=0.20)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", ls=":", alpha=0.4)
    fig.suptitle(f"Scenario S{idx}   ({nv}V / {ng}G / {nn}BE,  N3 link = {tc:.0f} Mbps)",
                 fontsize=13, y=1.0)
    fig.tight_layout(rect=[0, 0, 1, 0.98])
    fig.savefig(os.path.join(OUT, f"scenario_S{idx}.png"), bbox_inches="tight"); plt.close(fig)
    print(f"wrote scenario_S{idx}.png")


if __name__ == "__main__":
    base = sys.argv[1] if len(sys.argv) > 1 else "sla_compare_testbed"
    OUT = sys.argv[2] if len(sys.argv) > 2 else "figures"
    os.makedirs(OUT, exist_ok=True)
    D = load(base)

    # per-scenario dashboards (one figure per scenario, all metrics + SLA references)
    for i, sc in enumerate(D, 1):
        fig_scenario(D, sc, i)

    # Gaming (5QI-3, protected)
    grouped_bar(D, lambda r: r["agg"]["gaming"]["thr_mbps"], "Gaming throughput (Mbps)",
                "Fig 1 — Gaming (5QI-3) throughput", "fig1_gaming_throughput.png", "%.1f",
                hline=GBR_MBPS, hlabel="GBR = 10 Mbps")
    grouped_bar(D, lambda r: r["agg"]["gaming"]["loss_frac"] * 100, "Gaming packet loss (%)",
                "Fig 2 — Gaming (5QI-3) packet loss", "fig2_gaming_loss.png", "%.0f", ylim=(0, 105))
    grouped_bar(D, lambda r: r["agg"]["gaming"]["delay_ms"], "Gaming one-way delay (ms)",
                "Fig 6 — Gaming (5QI-3) one-way delay", "fig6_gaming_delay.png", "%.0f",
                hline=50.0, hlabel="PDB = 50 ms")
    # Voice (5QI-1, light GBR)
    grouped_bar(D, lambda r: r["agg"]["voice"]["thr_mbps"], "Voice throughput (Mbps)",
                "Fig 10 — Voice (5QI-1) throughput", "fig10_voice_throughput.png", "%.3f",
                hline=0.064, hlabel="GBR = 64 kbps")
    grouped_bar(D, lambda r: r["agg"]["voice"]["loss_frac"] * 100, "Voice packet loss (%)",
                "Fig 11 — Voice (5QI-1) packet loss", "fig11_voice_loss.png", "%.0f", ylim=(0, 105))
    grouped_bar(D, lambda r: r["agg"]["voice"]["delay_ms"], "Voice one-way delay (ms)",
                "Fig 12 — Voice (5QI-1) one-way delay", "fig12_voice_delay.png", "%.0f",
                hline=100.0, hlabel="PDB = 100 ms", ylim=(0, 115))
    # Best-effort (5QI-9)
    grouped_bar(D, lambda r: r["agg"]["nongbr"]["thr_mbps"], "Best-effort throughput (Mbps)",
                "Fig 4 — Best-effort (5QI-9) throughput", "fig4_nongbr_throughput.png", "%.1f")
    grouped_bar(D, lambda r: r["agg"]["nongbr"]["loss_frac"] * 100, "Best-effort packet loss (%)",
                "Fig 5 — Best-effort (5QI-9) packet loss", "fig5_nongbr_loss.png", "%.0f", ylim=(0, 105))
    grouped_bar(D, lambda r: r["agg"]["nongbr"]["delay_ms"], "Best-effort one-way delay (ms)",
                "Fig 7 — Best-effort (5QI-9) one-way delay", "fig7_nongbr_delay.png", "%.0f")
    # Convex protection score (STRICT): 1 if SLA met (x=GBR/throughput<=1), else exp(-k(x-1))-1.
    SLA_K = 0.12
    def convex(thr, tgt=GBR_MBPS, k=SLA_K):
        if thr != thr or thr <= 0:
            return -1.0
        x = tgt / thr
        return 1.0 if x <= 1.0 else float(np.exp(-k * (x - 1.0)) - 1.0)
    grouped_bar(D, lambda r: convex(r["agg"]["gaming"]["thr_mbps"]), "Convex score (1=met, neg=violated)",
                "Fig 3 — Convex GBR protection score", "fig3_convex_score.png", "%+.2f",
                ylim=(-1.1, 1.12), hline=0.0, hlabel="0 = SLA boundary")
    # Aggregate
    grouped_bar(D, lambda r: r["link_util"] * (r.get("tc", {}).get("rate_bps", 0) / 1e6),
                "Aggregate RAN throughput (Mbps)", "Fig 8 — Aggregate delivered (RAN) throughput",
                "fig8_ran_throughput.png", "%.1f")
    grouped_bar(D, lambda r: r["link_util"], "Link utilization",
                "Fig 9 — Bottleneck link utilization", "fig9_link_utilization.png", "%.2f", ylim=(0, 1.15))
    try:
        fig_drops(D)   # optional drop-attribution (supplementary)
    except Exception as e:
        print("drop-attribution skipped:", e)
    print("DONE ->", os.path.abspath(OUT))
