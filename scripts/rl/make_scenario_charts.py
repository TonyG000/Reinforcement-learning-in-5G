#!/usr/bin/env python3
"""make_scenario_charts.py — standalone single-scenario bar charts for the DOCX
report (one chart per metric per class), matching the exact style of Scenario 1's
throughput charts already in the document: gray=Static / orange=Heuristic /
purple=RL, black edges, title with units, value labels on top, red dashed
GBR/PDB reference line where applicable, top/right spines removed.

Outputs to <out_dir>:  s{S}_{class}_{metric}.png  and  s{S}_sla.png
"""
import os, sys, json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

POLICIES = ["static", "heuristic", "rl"]
PLABEL = {"static": "Static", "heuristic": "Heuristic", "rl": "RL"}
COLORS = {"static": "#9e9e9e", "heuristic": "#ef8a3c", "rl": "#8e44ad"}
GBR = 10.0

plt.rcParams.update({"font.size": 12, "axes.titlesize": 13.5, "xtick.labelsize": 11.5,
                     "ytick.labelsize": 11, "figure.dpi": 150})


def chart(vals, title, fname, fmt, hline=None, hlabel=None, ylim=None):
    fig, ax = plt.subplots(figsize=(5.2, 3.37))   # aspect 1.543 == S1 figure extent
    x = np.arange(3)
    b = ax.bar(x, vals, 0.62, color=[COLORS[p] for p in POLICIES],
               edgecolor="black", linewidth=0.8)
    labels = [fmt % v for v in vals]
    if fmt == "%.1f" and max(abs(v) for v in vals) < 1:   # tiny values -> show 2 decimals
        labels = ["%.2f" % v for v in vals]
    ax.bar_label(b, labels=labels, fontsize=11, padding=3)
    if hline is not None:
        ax.axhline(hline, ls="--", lw=1.6, color="#b00020")
        if hlabel:
            ax.text(2.45, hline, " " + hlabel, color="#b00020", va="bottom",
                    ha="right", fontsize=10)
    ax.set_xticks(x); ax.set_xticklabels([PLABEL[p] for p in POLICIES])
    ax.set_title(title)
    if ylim:
        ax.set_ylim(*ylim)
    else:
        ax.margins(y=0.22)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, fname), bbox_inches="tight")
    plt.close(fig)


def _convex(thr, tgt=GBR, k=0.12):
    if thr != thr or thr <= 0:
        return -1.0
    x = tgt / thr
    return 1.0 if x <= 1.0 else float(np.exp(-k * (x - 1.0)) - 1.0)


def main(results_dir, out_dir):
    global OUT
    OUT = out_dir
    os.makedirs(OUT, exist_ok=True)
    D = json.load(open(os.path.join(results_dir, "testbed_results.json")))
    for sc in sorted(D, key=int):
        byp = D[sc]
        g = lambda p, c, k: byp[p]["agg"][c][k]
        # throughput
        chart([g(p, "gaming", "thr_mbps") for p in POLICIES], "Gaming (5QI-3) throughput (Mbps)",
              f"s{sc}_gaming_thr.png", "%.1f", hline=10.0, hlabel="GBR = 10 Mbps")
        chart([g(p, "voice", "thr_mbps") for p in POLICIES], "Voice (5QI-1) throughput (Mbps)",
              f"s{sc}_voice_thr.png", "%.3f", hline=0.064, hlabel="GBR = 64 kbps")
        chart([g(p, "nongbr", "thr_mbps") for p in POLICIES], "Best-effort (5QI-9) throughput (Mbps)",
              f"s{sc}_be_thr.png", "%.1f")
        # loss (%)
        chart([g(p, "gaming", "loss_frac") * 100 for p in POLICIES], "Gaming (5QI-3) packet loss (%)",
              f"s{sc}_gaming_loss.png", "%.0f", ylim=(0, 105))
        chart([g(p, "voice", "loss_frac") * 100 for p in POLICIES], "Voice (5QI-1) packet loss (%)",
              f"s{sc}_voice_loss.png", "%.0f", ylim=(0, 105))
        chart([g(p, "nongbr", "loss_frac") * 100 for p in POLICIES], "Best-effort (5QI-9) packet loss (%)",
              f"s{sc}_be_loss.png", "%.0f", ylim=(0, 105))
        # delay (ms)
        chart([g(p, "gaming", "delay_ms") for p in POLICIES], "Gaming (5QI-3) one-way delay (ms)",
              f"s{sc}_gaming_delay.png", "%.0f", hline=50.0, hlabel="PDB = 50 ms")
        chart([g(p, "voice", "delay_ms") for p in POLICIES], "Voice (5QI-1) one-way delay (ms)",
              f"s{sc}_voice_delay.png", "%.0f", hline=150.0, hlabel="PDB = 150 ms", ylim=(0, 165))
        chart([g(p, "nongbr", "delay_ms") for p in POLICIES], "Best-effort (5QI-9) one-way delay (ms)",
              f"s{sc}_be_delay.png", "%.0f")
        # SLA convex score (single)
        chart([_convex(g(p, "gaming", "thr_mbps")) for p in POLICIES], "Convex GBR protection score",
              f"s{sc}_sla.png", "%+.2f", hline=0.0, hlabel="0 = SLA boundary", ylim=(-1.1, 1.1))
    print(f"wrote charts for {len(D)} scenarios -> {OUT}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "sla_compare_testbed",
         sys.argv[2] if len(sys.argv) > 2 else "figures_scenarios")
