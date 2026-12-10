#!/usr/bin/env python3
"""make_testbed_figures.py — publication figures from REAL-testbed results
(testbed_results.json). Clean grouped bars, value labels in black, no
improvement annotations. Adds aggregate-RAN throughput, link utilization (with
under-utilization marker), per-class/per-UE throughput with GBR+MBR overlays,
and drop-point attribution. numpy+matplotlib only (no simulator imports).

Usage: make_testbed_figures.py <results_dir> [out_dir]
  <results_dir> may contain testbed_results.json directly, or s3/ s5/ s30/
  subdirectories each with a testbed_results.json (the orchestrator layout).
"""
import os, sys, glob, json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sla


def gbr_qos(r):
    """Continuous QoS satisfaction of the protected GBR gaming flow (see gen_report.py)."""
    a = (r or {}).get("agg", {}).get("gaming")
    if not a:
        return float("nan")
    return sla.flow_satisfaction("gaming", delay_ms=a.get("delay_ms", float("nan")),
                                 loss_frac=a.get("loss_frac", float("nan")),
                                 thr_mbps=a.get("thr_mbps", float("nan")))


POLICIES = ["static", "heuristic", "rl_concave", "rl_convex"]
PLABEL = {"static": "static", "heuristic": "heuristic", "rl_concave": "RL-concave", "rl_convex": "RL-convex"}
COLORS = {"static": "#9e9e9e", "heuristic": "#ef8a3c", "rl_concave": "#2e8b57", "rl_convex": "#1f6feb"}
CLASSES = ["gaming", "nongbr", "voice"]


def load_results(base):
    """Merge every testbed_results.json under base into {scenario:{policy:res}}."""
    paths = glob.glob(os.path.join(base, "**", "testbed_results.json"), recursive=True)
    if os.path.exists(os.path.join(base, "testbed_results.json")):
        paths.append(os.path.join(base, "testbed_results.json"))
    merged = {}
    for p in sorted(set(paths)):
        with open(p) as f:
            d = json.load(f)
        for sc, byp in d.items():
            merged.setdefault(int(sc), {}).update(byp)
    if not merged:
        sys.exit(f"no testbed_results.json found under {base}")
    return dict(sorted(merged.items()))


def policies_in(DATA):
    seen = [p for p in POLICIES if any(p in DATA[s] for s in DATA)]
    return seen or POLICIES


def scen_label(DATA, s, multiline=True):
    """Label a scenario by its TRUE total UE count + voice/gaming/nongbr split
    (the dict key is just an ID, not the UE count — e.g. scenario '6' is 5 UE)."""
    r = next(iter(DATA[s].values()))
    off = r.get("offered", {})
    nv = off.get("voice", {}).get("n", "?"); ng = off.get("gaming", {}).get("n", "?")
    nn = off.get("nongbr", {}).get("n", "?")
    tot = sum(x for x in (nv, ng, nn) if isinstance(x, int))
    sep = "\n" if multiline else " "
    return f"{tot}UE{sep}{nv}/{ng}/{nn}"


def grouped(DATA, getter, ylabel, title, fname, fmt="%.2f", mark_under=False):
    scens = list(DATA.keys()); pols = policies_in(DATA)
    x = np.arange(len(scens)); w = 0.8 / max(1, len(pols))
    fig, ax = plt.subplots(figsize=(7.2, 4.3))
    for i, pol in enumerate(pols):
        vals, under = [], []
        for s in scens:
            r = DATA[s].get(pol)
            vals.append(getter(r) if r else np.nan)
            under.append(bool(r and r.get("under_utilized")))
        b = ax.bar(x + (i - (len(pols) - 1) / 2) * w, vals, w, label=PLABEL[pol],
                   color=COLORS[pol], edgecolor="black", linewidth=0.6)
        ax.bar_label(b, fmt=fmt, color="black", fontsize=8, padding=2)
        if mark_under:
            for xi, (v, u) in enumerate(zip(vals, under)):
                if u and v == v:
                    ax.text(x[xi] + (i - (len(pols) - 1) / 2) * w, v, "▼",
                            ha="center", va="bottom", color="black", fontsize=9)
    ax.set_xticks(x); ax.set_xticklabels([scen_label(DATA, s) for s in scens], fontsize=7)
    ax.set_ylabel(ylabel); ax.set_title(title)
    ax.legend(frameon=False, ncol=len(pols), loc="upper center", bbox_to_anchor=(0.5, 1.0), fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, fname), dpi=150); plt.close(fig)
    print("wrote", fname)


def per_class_with_qos(DATA, sc, fname):
    """Per-class throughput per policy at one scenario, with GBR & MBR overlay lines."""
    if sc not in DATA:
        return
    byp = DATA[sc]; pols = [p for p in POLICIES if p in byp]
    fig, axes = plt.subplots(1, len(CLASSES), figsize=(11, 4.0))
    for ci, cls in enumerate(CLASSES):
        ax = axes[ci]
        vals = [byp[p]["agg"][cls]["thr_mbps"] for p in pols]
        b = ax.bar(range(len(pols)), vals, color=[COLORS[p] for p in pols],
                   edgecolor="black", linewidth=0.6)
        ax.bar_label(b, fmt="%.2f", color="black", fontsize=8, padding=2)
        # GBR / MBR overlay from qer_config (same across policies; use first)
        q = byp[pols[0]].get("qer_config", {}).get(cls, {})
        if q.get("gbr_dl_mbps"):
            ax.axhline(q["gbr_dl_mbps"], ls="--", color="black", lw=1)
            ax.text(len(pols) - 0.5, q["gbr_dl_mbps"], " GBR", va="bottom", ha="right", fontsize=7)
        if q.get("mbr_dl_mbps"):
            ax.axhline(q["mbr_dl_mbps"], ls=":", color="black", lw=1)
            ax.text(len(pols) - 0.5, q["mbr_dl_mbps"], " MBR", va="bottom", ha="right", fontsize=7)
        ax.set_xticks(range(len(pols))); ax.set_xticklabels([PLABEL[p] for p in pols], rotation=30, ha="right", fontsize=7)
        ax.set_title(cls); ax.spines[["top", "right"]].set_visible(False)
        if ci == 0:
            ax.set_ylabel("throughput (Mbps per UE)")
    fig.suptitle(f"Per-class throughput with GBR/MBR — {scen_label(DATA, sc, multiline=False)}")
    fig.tight_layout(); fig.savefig(os.path.join(OUT, fname), dpi=150); plt.close(fig)
    print("wrote", fname)


def drop_attribution(DATA, sc, fname):
    """Where the offered packets go, per policy: the 3 physical drop sinks +
    delivered, as a % of offered (stacked). delivered / dropped@UPF-QER (per-flow
    MBR shaper — the PCF actuator) / dropped@n3-tc (shared bottleneck, indiscriminate)
    / lost@air. The throttle's effect is visible as RL moving the red tc-bottleneck
    slice DOWN (less indiscriminate loss that would hit the GBR flow) and the orange
    QER slice UP (targeted non-GBR shaping)."""
    if sc not in DATA:
        return
    byp = DATA[sc]; pols = [p for p in POLICIES if p in byp]
    parts = [("delivered_bytes", "delivered", "#2e8b57"),
             ("qer_shaped_bytes", "dropped @ UPF per-flow MBR (QER)", "#ef8a3c"),
             ("tc_bottleneck_bytes", "dropped @ n3 tc bottleneck", "#c0392b"),
             ("air_loss_bytes", "lost @ air/RAN", "#7f8c8d")]
    fig, ax = plt.subplots(figsize=(8.0, 4.5))
    x = np.arange(len(pols)); bottoms = np.zeros(len(pols))
    for key, lab, col in parts:
        vals = []
        for p in pols:
            da = byp[p].get("drop_attribution", {})
            off = da.get("offered_bytes", 0) or 1
            vals.append(100.0 * da.get(key, 0) / off)
        ax.bar(x, vals, bottom=bottoms, label=lab, color=col, edgecolor="black", linewidth=0.5)
        bottoms += np.array(vals)
    off_tot = byp[pols[0]].get("offered", {}).get("total_mbps", float("nan"))
    cap = (byp[pols[0]].get("tc", {}).get("rate_bps", 0) or 0) / 1e6
    ax.set_ylim(0, 118)
    ax.set_xticks(x); ax.set_xticklabels([PLABEL[p] for p in pols])
    ax.set_ylabel("% of offered traffic")
    ax.set_title(f"Where offered packets go — {scen_label(DATA, sc, multiline=False)}  "
                 f"(offered ~{off_tot:.0f} Mbps, link {cap:.0f} Mbps)")
    ax.legend(frameon=False, fontsize=7, ncol=2, loc="upper center", bbox_to_anchor=(0.5, 1.0))
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, fname), dpi=150); plt.close(fig)
    print("wrote", fname)


if __name__ == "__main__":
    base = sys.argv[1] if len(sys.argv) > 1 else "sla_compare_testbed"
    OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "figures")
    os.makedirs(OUT, exist_ok=True)
    DATA = load_results(base)

    grouped(DATA, lambda r: r["aggregate_ran_thr"]["total_mbps"], "throughput (Mbps)",
            "Aggregate RAN throughput (all flows)", "fig_testbed_ran_throughput.png", "%.1f")
    grouped(DATA, lambda r: r["link_util"], "link utilization (n3)",
            "Bottleneck link utilization", "fig_testbed_link_util.png", "%.2f", mark_under=True)
    grouped(DATA, lambda r: r["agg"]["gaming"]["thr_mbps"], "throughput (Mbps/UE)",
            "Gaming (GBR) throughput", "fig_testbed_gaming_throughput.png", "%.1f")
    grouped(DATA, lambda r: r["agg"]["nongbr"]["thr_mbps"], "throughput (Mbps/UE)",
            "Non-GBR throughput", "fig_testbed_nongbr_throughput.png", "%.1f")
    grouped(DATA, lambda r: r["agg"]["gaming"]["loss_frac"] * 100, "packet loss (%)",
            "Gaming packet loss", "fig_testbed_gaming_loss.png", "%.0f")
    grouped(DATA, lambda r: r["agg"]["gaming"]["delay_ms"], "delay (ms)",
            "Gaming delay", "fig_testbed_gaming_delay.png", "%.0f")
    grouped(DATA, gbr_qos, "gaming (GBR) QoS satisfaction [0-1]",
            "GBR-QoS: protected gaming-flow satisfaction (higher = better)",
            "fig_testbed_gbr_qos.png", "%.2f")
    grouped(DATA, lambda r: r["sla_rate"], "strict all-flow min-min SLA [0-1]",
            "Strict SLA (harsh: one sub-target flow zeros it)", "fig_testbed_qos_satisfaction.png", "%.2f")
    grouped(DATA, lambda r: r["reward_concave"], "shaped reward",
            "Reward (concave)", "fig_testbed_reward_concave.png", "%.2f")
    grouped(DATA, lambda r: r["reward_convex"], "shaped reward",
            "Reward (convex)", "fig_testbed_reward_convex.png", "%.2f")
    for sc in DATA:
        per_class_with_qos(DATA, sc, f"fig_testbed_per_class_{sc}UE.png")
        drop_attribution(DATA, sc, f"fig_testbed_drops_{sc}UE.png")
    print("DONE ->", os.path.abspath(OUT))
