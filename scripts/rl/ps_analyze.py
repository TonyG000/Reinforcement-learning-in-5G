#!/usr/bin/env python3
"""ps_analyze.py — results tables of the packet scheduler study, generated from the run CSVs (no hand-typed numbers).

Inputs : results/pktsched/testbed_runs.csv (primary; valid runs only) and results/pktsched/sim_runs.csv (secondary).
Output : results/pktsched/RESULTS.md, results/pktsched/summary_testbed.csv, results/pktsched/summary_sim.csv

Per task, regime and class: the mean over reps of each metric, and the paired difference of every configuration against
the task's reference configuration (same schedule = same rep). Verdict rule (SPEC §10):
  testbed  : a difference counts only if it has the same sign on EVERY rep and is >= 0.5 pp (rates, shares) or >= 1 ms
             (delays) on each rep; otherwise "no difference shown".
  simulator: paired mean difference with a 95 % t-interval over reps; counts if the interval excludes 0 and the mean is
             >= 0.5 pp / 1 ms.
"""
import csv
import math
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
D = os.path.join(ROOT, "results", "pktsched")

TASKS = [
    ("Task 2 — dispatch (N = 4 gaming and best-effort queues, inner RR, SP, FIFO)", "T2_RR_pkt",
     ["T2_RR_pkt", "T2_RR_flow", "T2_JSQP_pkt", "T2_JSQP_flow", "T2_JSQB_pkt", "T2_JSQB_flow", "T2_LEW_pkt", "T2_LEW_flow"]),
    ("Task 2 — dispatch under unequal queue service (inner WRR 1:2:3:4)", "T2w_RR", ["T2w_RR", "T2w_JSQB", "T2w_LEW"]),
    ("Task 3 — within-queue ordering and add-ons (N = 1, SP)", "BASE",
     ["BASE", "T3_EDF", "T3_EDFVC", "T3_SPF", "T3_FIFO+EDFDROP", "T3_FIFO+RED", "T3_FIFO+CODEL"]),
    ("Task 4 — inner rule × dispatch (N = 4, SP, FIFO)", "T2_RR_pkt",
     ["T2_RR_pkt", "T2_JSQB_pkt", "T2_LEW_pkt", "T4_LQF_RR", "T4_LQF_JSQB", "T4_LQF_LEW", "T4_OHOL_RR", "T4_OHOL_JSQB", "T4_OHOL_LEW"]),
    ("Task 6 — token-bucket placement at equal total rate (N = 1, SP, FIFO)", "BASE", ["BASE", "T6_flow", "T6_class", "T6_link"]),
    ("Task 7 — outer rule (N = 1, FIFO, no bucket)", "BASE", ["BASE", "T7_WFQ-gbr", "T7_WFQ-prio", "T7_WFQ-pdb", "T7_EDF"]),
]
LABEL = {"T2_RR_pkt": "RR / packet", "T2_RR_flow": "RR / flow", "T2_JSQP_pkt": "JSQ-p / packet", "T2_JSQP_flow": "JSQ-p / flow",
         "T2_JSQB_pkt": "JSQ-b / packet", "T2_JSQB_flow": "JSQ-b / flow", "T2_LEW_pkt": "LEW / packet", "T2_LEW_flow": "LEW / flow",
         "T2w_RR": "RR", "T2w_JSQB": "JSQ-b", "T2w_LEW": "LEW", "BASE": "FIFO · SP · no bucket", "T3_EDF": "EDF (PDB)",
         "T3_EDFVC": "EDF-VC", "T3_SPF": "SPF", "T3_FIFO+EDFDROP": "FIFO + EDF-drop", "T3_FIFO+RED": "FIFO + RED",
         "T3_FIFO+CODEL": "FIFO + CoDel", "T4_LQF_RR": "LQF × RR", "T4_LQF_JSQB": "LQF × JSQ-b", "T4_LQF_LEW": "LQF × LEW",
         "T4_OHOL_RR": "OHOL × RR", "T4_OHOL_JSQB": "OHOL × JSQ-b", "T4_OHOL_LEW": "OHOL × LEW", "T6_flow": "per-flow buckets",
         "T6_class": "per-class buckets", "T6_link": "one link bucket", "T7_WFQ-gbr": "WFQ W-GBR", "T7_WFQ-prio": "WFQ W-PRIO",
         "T7_WFQ-pdb": "WFQ W-PDB", "T7_EDF": "EDF across classes"}
# metric, header, unit kind (ms / pp / mbps), lower is better
MET = {
    "voice": [("d_mean", "mean delay ms", "ms", True), ("d_p99", "p99 delay ms", "ms", True), ("miss_pct", "deadline miss %", "pp", True)],
    "gaming": [("d_mean", "mean delay ms", "ms", True), ("d_p99", "p99 delay ms", "ms", True), ("miss_pct", "deadline miss %", "pp", True),
               ("loss_pct", "loss %", "pp", True), ("reorder_pct_worst", "reordered % (worst flow)", "pp", True)],
    "be": [("thr_mbps", "throughput Mbit/s", "mbps", False), ("loss_pct", "loss %", "pp", True), ("d_mean", "mean delay ms", "ms", True),
           ("d_p99", "p99 delay ms", "ms", True), ("flow_ratio_min", "worst flow delivered/offered", "ratio", False),
           ("flow_p95_worst", "worst flow p95 delay ms", "ms", True), ("reorder_pct_worst", "reordered % (worst flow)", "pp", True)],
}
THRESH = {"ms": 1.0, "pp": 0.5, "mbps": 0.1, "ratio": 0.005}       # 0.1 Mbit/s = 0.5 % of C; ratio 0.5 pp
CNAME = {"voice": "voice", "gaming": "gaming", "be": "best-effort"}
TCRIT = {1: 12.71, 2: 4.30, 3: 3.18, 4: 2.78, 5: 2.57, 6: 2.45, 7: 2.36, 8: 2.31, 9: 2.26, 10: 2.23, 15: 2.13, 20: 2.09, 29: 2.05}


def tcrit(df):
    if df in TCRIT:
        return TCRIT[df]
    return 2.0 if df > 29 else TCRIT[max(k for k in TCRIT if k <= df)]


def load(path, testbed):
    if not os.path.exists(path):
        return None
    data = defaultdict(dict)                     # (config, regime, cls) -> {rep: row}
    for r in csv.DictReader(open(path)):
        if testbed and r.get("valid") != "1":
            continue
        data[(r["config"], r["regime"], r["cls"])][int(r["rep"])] = r
    return data


def val(r, k):
    try:
        x = float(r[k])
        return x if not math.isnan(x) else None
    except (ValueError, TypeError, KeyError):
        return None


def verdict(diffs, kind, testbed, lower_better):
    """diffs: config - reference, per rep. -> (text, counts)"""
    th = THRESH[kind]
    if not diffs:
        return "—"
    m = float(np.mean(diffs))
    if testbed:
        if all(d >= th for d in diffs):
            s = +1
        elif all(d <= -th for d in diffs):
            s = -1
        else:
            return "no difference shown"
    else:
        if len(diffs) < 2:
            return "—"
        half = tcrit(len(diffs) - 1) * float(np.std(diffs, ddof=1)) / math.sqrt(len(diffs))
        if abs(m) < th or (m - half <= 0 <= m + half):
            return "no difference shown"
        s = 1 if m > 0 else -1
    better = (s < 0) == lower_better
    return ("better" if better else "worse") + f" ({m:+.2f})"


def fmt(x, kind):
    if x is None:
        return "—"
    if kind == "ratio":
        return f"{x:.3f}"
    if abs(x) >= 100:
        return f"{x:.0f}"
    return f"{x:.2f}"


def task_tables(data, testbed, regimes=("light", "overload", "gbr-overload")):
    md, rows = [], []
    for title, ref, names in TASKS:
        md.append(f"\n### {title}\n")
        for rg in regimes:
            for c in ("voice", "gaming", "be"):
                mets = MET[c]
                present = [n for n in names if (n, rg, c) in data]
                if not present:
                    continue
                reps_ref = data.get((ref, rg, c), {})
                common = set(reps_ref)
                for n in present:
                    common &= set(data[(n, rg, c)])
                nrep = len(common)
                md.append(f"\n**{rg}, {CNAME[c]}** — {nrep} paired reps; reference = {LABEL[ref]}\n")
                md.append("| configuration | " + " | ".join(h for _, h, _, _ in mets) + " |")
                md.append("|---|" + "---|" * len(mets))
                for n in present:
                    cells = []
                    for k, h, kind, lb in mets:
                        xs = [val(data[(n, rg, c)][r], k) for r in sorted(common)]
                        xs = [x for x in xs if x is not None]
                        mean = float(np.mean(xs)) if xs else None
                        if n == ref or not common:
                            cells.append(fmt(mean, kind))
                            rows.append(dict(task=title, regime=rg, cls=c, config=n, metric=k, mean=mean, n=len(xs), verdict="reference" if n == ref else ""))
                            continue
                        diffs = []
                        for r in sorted(common):
                            a, b = val(data[(n, rg, c)][r], k), val(reps_ref[r], k)
                            if a is not None and b is not None:
                                diffs.append(a - b)
                        v = verdict(diffs, kind, testbed, lb)
                        cells.append(f"{fmt(mean, kind)} · {v}" if v not in ("no difference shown", "—") else f"{fmt(mean, kind)}")
                        rows.append(dict(task=title, regime=rg, cls=c, config=n, metric=k, mean=mean, n=len(xs), verdict=v,
                                         diff_min=min(diffs) if diffs else None, diff_max=max(diffs) if diffs else None))
                    md.append(f"| {LABEL[n]} | " + " | ".join(cells) + " |")
    return md, rows


def main():
    tb = load(os.path.join(D, "testbed_runs.csv"), True)
    sm = load(os.path.join(D, "sim_runs.csv"), False)
    out = ["# Packet scheduler study — results", "",
           "Generated by `scripts/rl/ps_analyze.py` from `testbed_runs.csv` (primary) and `sim_runs.csv` (secondary). "
           "Definitions: SPEC.md. A cell shows the mean over paired reps; where the configuration differs from the "
           "task's reference by the frozen rule, the verdict and the mean paired difference follow it (testbed: same "
           "sign on every rep and ≥ 0.5 pp / ≥ 1 ms / ≥ 0.1 Mbit/s on each; simulator: 95 % paired interval excludes 0). "
           "No verdict = no difference shown.", ""]
    if tb:
        out.append("## Testbed (primary evidence: BPF qdisc on UPF2's N3)")
        md, rows = task_tables(tb, True)
        out += md
        write_csv(os.path.join(D, "summary_testbed.csv"), rows)
    else:
        out.append("## Testbed\n\nNo testbed runs yet.")
    if sm:
        out.append("\n## Simulator (secondary: same schedules, configurations and metric definitions)")
        md, rows = task_tables(sm, False)
        out += md
        write_csv(os.path.join(D, "summary_sim.csv"), rows)
    if tb and sm:
        out += compare(tb, sm)
    open(os.path.join(D, "RESULTS.md"), "w").write("\n".join(out) + "\n")
    print("wrote", os.path.join(D, "RESULTS.md"))


CMP = [("d_mean", "ms"), ("d_p99", "ms"), ("loss_pct", "pp"), ("miss_pct", "pp"), ("thr_mbps", "mbps"), ("reorder_pct_worst", "pp")]


def compare(tb, sm):
    """testbed vs simulator on the SAME reps (identical schedules): per (configuration, regime, class, metric) the two
    means and their difference; summary = median and maximum absolute difference per metric and class."""
    rows = []
    for (n, rg, c), reps in tb.items():
        sreps = sm.get((n, rg, c), {})
        common = sorted(set(reps) & set(sreps))
        if not common:
            continue
        for k, kind in CMP:
            a = [val(reps[r], k) for r in common]
            b = [val(sreps[r], k) for r in common]
            pairs = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
            if not pairs:
                continue
            ta, sa = float(np.mean([p[0] for p in pairs])), float(np.mean([p[1] for p in pairs]))
            rows.append(dict(config=n, regime=rg, cls=c, metric=k, testbed=ta, sim=sa, diff=ta - sa, n=len(pairs)))
    write_csv(os.path.join(D, "testbed_vs_sim.csv"), rows)
    md = ["\n## Testbed vs simulator on the same schedules\n",
          "Same reps (identical packet schedules), same configuration; difference = testbed − simulator. The simulator has "
          "no radio emulator, no host timing noise and no kernel; the differences measure what the testbed adds.\n",
          "| class | metric | median abs. difference | max abs. difference | at |", "|---|---|---|---|---|"]
    for c in ("voice", "gaming", "be"):
        for k, kind in CMP:
            xs = [r for r in rows if r["cls"] == c and r["metric"] == k]
            if not xs:
                continue
            ad = [abs(r["diff"]) for r in xs]
            j = int(np.argmax(ad))
            md.append(f"| {CNAME[c]} | {k} | {np.median(ad):.3f} | {ad[j]:.3f} | {xs[j]['config']} / {xs[j]['regime']} |")
    return md


def write_csv(path, rows):
    if not rows:
        return
    order = ["task", "config", "regime", "cls", "metric", "mean", "testbed", "sim", "diff", "n", "verdict", "diff_min", "diff_max"]
    keys = sorted({k for r in rows for k in r}, key=order.index)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
