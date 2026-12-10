#!/usr/bin/env python3
"""ps_sweep.py — analysis of the gaming-load sweeps (Task 1: outer SP; Task 2: outer WFQ W-PDB).

Per configuration x gaming load x class, mean over reps of:
  miss  = late or lost  (% of packets sent; the SLA view: a dropped packet is a miss, not a win)
  late  = delivered after the 3GPP PDB (% of packets sent)
  loss  = never delivered (% of packets sent), of which 'pre' = lost before the scheduler (UPF policer / path)
plus the paired difference against FIFO under the same outer rule (same traffic, rep by rep): mean, 95 % t-interval,
and the SPEC §10 verdict (same sign on every rep and >= 0.5 pp on each).

    ps_sweep.py sweep_sp.csv [sweep_wfq.csv]     -> results/pktsched/SWEEP.md + figures/sweep_*.png
"""
import csv
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import ps_testbed as P

R = os.path.join(P.ROOT, "results", "pktsched")
LOADS = ["g%.2f" % f for f in P.SWEEP_LOADS]
TCRIT = {1: 12.71, 2: 4.30, 3: 3.18, 4: 2.78, 5: 2.57, 6: 2.45, 7: 2.36, 8: 2.31, 9: 2.26, 10: 2.23, 11: 2.20, 12: 2.18,
         13: 2.16, 14: 2.14}
NAME = {"FIFO": "FIFO", "EDFVC": "EDF-VC", "EDFDROP": "FIFO + EDF-drop", "RED": "FIFO + RED", "CODEL": "FIFO + CoDel",
        "N4_RR_OHOL": "N=4 RR · OHOL", "N4_RR_RR": "N=4 RR · RR", "N4_JSQB_OHOL": "N=4 JSQ-b · OHOL", "N4_JSQB_RR": "N=4 JSQ-b · RR",
        "N4_LEW_OHOL": "N=4 LEW · OHOL", "N4_LEW_RR": "N=4 LEW · RR"}


def load(path):
    d = {}
    for r in csv.DictReader(open(path)):
        if r["valid"] != "1":
            continue
        r = dict(r)
        sent = float(r["sent"])
        r["pre_pct"] = 100.0 * float(r["lost_pre_qdisc"] or 0) / sent if sent else float("nan")
        d.setdefault((r["config"], r["regime"], r["cls"]), {})[int(r["rep"])] = r
    return d


def v(d, cfg, rg, c, k):
    return {rep: float(r[k]) for rep, r in d.get((cfg, rg, c), {}).items() if r.get(k) not in ("", None)}


def paired(d, cfg, ref, rg, c, k):
    a, b = v(d, cfg, rg, c, k), v(d, ref, rg, c, k)
    reps = sorted(set(a) & set(b))
    if len(reps) < 2:
        return None
    x = np.array([a[r] - b[r] for r in reps])
    m = float(x.mean())
    half = TCRIT.get(len(x) - 1, 2.0) * float(x.std(ddof=1)) / math.sqrt(len(x))
    if all(x >= 0.5):
        verdict = "+"
    elif all(x <= -0.5):
        verdict = "-"
    else:
        verdict = ""
    return m, half, verdict, len(x)


def fmt_cell(d, cfg, ref, rg, c):
    mv = v(d, cfg, rg, c, "miss_pct")
    if not mv:
        return "—"
    miss, late, loss = (np.mean(list(v(d, cfg, rg, c, k).values())) for k in ("miss_pct", "late_pct", "loss_pct"))
    s = f"{miss:.1f} / {late:.1f} / {loss:.1f}"
    if cfg != ref:
        p = paired(d, cfg, ref, rg, c, "miss_pct")
        if p and p[2] == "-":
            s = f"**{s}** ✓"
        elif p and p[2] == "+":
            s = f"{s} ✗"
    return s


def section(d, prefix, title):
    cfgs = sorted({k[0] for k in d if k[0].startswith(prefix + "_")}, key=lambda n: list(NAME).index(n.split("_", 1)[1]))
    ref = prefix + "_FIFO"
    n_runs = len({(k[0], k[1], rep) for k, reps in d.items() if k[0].startswith(prefix + "_") for rep in reps})
    out = [f"## {title}", "", f"{n_runs} valid runs. Cell = **miss / late / lost**, % of packets sent, mean over reps "
           f"(miss = late or lost against the 3GPP PDB: voice 100 ms, gaming 50 ms). **bold ✓** = fewer misses than FIFO "
           f"by the frozen rule (same sign in every rep, ≥ 0.5 pp in each); ✗ = more; no mark = no difference shown.", ""]
    for c in ("gaming", "voice"):
        out += [f"### {c}", "", "| configuration | " + " | ".join(l.replace("g", "gaming ") + " C" for l in LOADS) + " |",
                "|---|" + "---|" * len(LOADS)]
        for cfg in cfgs:
            out.append(f"| {NAME[cfg.split('_', 1)[1]]} | " + " | ".join(fmt_cell(d, cfg, ref, rg, c) for rg in LOADS) + " |")
        out.append("")
    # paired detail for gaming: miss difference vs FIFO with 95 % CI
    out += ["### gaming: paired difference to FIFO (miss pp, mean ± 95 % CI; late-only difference in brackets)", "",
            "| configuration | " + " | ".join(LOADS) + " |", "|---|" + "---|" * len(LOADS)]
    for cfg in cfgs:
        if cfg == ref:
            continue
        cells = []
        for rg in LOADS:
            p = paired(d, cfg, ref, rg, "gaming", "miss_pct")
            q = paired(d, cfg, ref, rg, "gaming", "late_pct")
            cells.append("—" if not p else f"{p[0]:+.1f} ± {p[1]:.1f} ({q[0]:+.1f})")
        out.append(f"| {NAME[cfg.split('_', 1)[1]]} | " + " | ".join(cells) + " |")
    out.append("")
    # best-effort and pre-scheduler loss
    out += ["### best-effort throughput (Mbit/s) and gaming loss before the scheduler (% of sent)", "",
            "| configuration | " + " | ".join(LOADS) + " |", "|---|" + "---|" * len(LOADS)]
    for cfg in cfgs:
        cells = []
        for rg in LOADS:
            t = v(d, cfg, rg, "be", "thr_mbps")
            pr = v(d, cfg, rg, "gaming", "pre_pct")
            cells.append("—" if not t else f"{np.mean(list(t.values())):.2f} · pre {np.mean(list(pr.values())):.2f}")
        out.append(f"| {NAME[cfg.split('_', 1)[1]]} | " + " | ".join(cells) + " |")
    out.append("")
    out.append(f"![{prefix}](figures/sweep_{prefix}.png)")
    fig_sweep(d, cfgs, prefix, title)
    return out


def fig_sweep(d, cfgs, prefix, title):
    os.makedirs(os.path.join(R, "figures"), exist_ok=True)
    x = [float(l[1:]) for l in LOADS]
    fig, axs = plt.subplots(1, 3, figsize=(13, 3.8))
    for ax, k, yl in zip(axs, ("miss_pct", "late_pct", "loss_pct"), ("gaming late or lost %", "gaming late only %", "gaming lost %")):
        for cfg in cfgs:
            y = [np.mean(list(v(d, cfg, rg, "gaming", k).values())) if v(d, cfg, rg, "gaming", k) else np.nan for rg in LOADS]
            n = cfg.split("_", 1)[1]
            ax.plot(x, y, marker="o", ms=3, lw=1.6 if n == "FIFO" else 1.0, color="black" if n == "FIFO" else None,
                    ls="-" if not n.startswith("N4") else "--", label=NAME[n])
        ax.set_xlabel("gaming load (fraction of C)")
        ax.set_ylabel(yl)
        ax.grid(alpha=0.3)
    axs[0].legend(fontsize=6.5, ncol=2)
    fig.suptitle(title, fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(R, "figures", f"sweep_{prefix}.png"), dpi=150)
    plt.close(fig)


def main():
    parts = ["# Gaming-load sweep (testbed)", "",
             "Gaming offered at 0.6–1.25 × C (C = 20 Mbit/s N3 wire), voice 4 × 50 packets/s, best-effort at 0.5 C; 10 "
             "paired reps per point (the same traffic for every configuration; within a rep only the gaming load changes). "
             "Generated by `scripts/rl/ps_sweep.py` from the run CSVs.", ""]
    for f, prefix, title in (("sweep_sp.csv", "S", "Task 1 — outer rule SP"), ("sweep_wfq.csv", "W", "Task 2 — outer rule WFQ (W-PDB)")):
        p = os.path.join(R, f)
        if os.path.exists(p):
            d = load(p)
            if d:
                parts += section(d, prefix, title)
    open(os.path.join(R, "SWEEP.md"), "w").write("\n".join(parts) + "\n")
    print("wrote", os.path.join(R, "SWEEP.md"))


if __name__ == "__main__":
    main()
