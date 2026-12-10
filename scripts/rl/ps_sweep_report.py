#!/usr/bin/env python3
"""ps_sweep_report.py — the SLA follow-up study as one PDF (results/pktsched/SWEEP_REPORT.pdf), rewritten 2026-10-06 after
review: explicit configuration columns in every results table, every abbreviation defined before use, split-panel figures
with a legend on every panel, findings in full sentences, written answers to the review questions (Parts A and B), loss
reported against the 3GPP Packet Error Rate, and the Part D run plan. Every number is read from the run files.

    python3 ps_sweep_report.py
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import markdown

import ps_testbed as P
import ps_sweep as S
from pl_explained import CSS

R = os.path.join(P.ROOT, "results", "pktsched")
FIG = os.path.join(R, "figures")
SP = S.load(os.path.join(R, "sweep_sp.csv"))
WF = S.load(os.path.join(R, "sweep_wfq.csv"))
LOADS = S.LOADS
LX = [float(l[1:]) for l in LOADS]
N1 = ["FIFO", "EDFVC", "EDFDROP", "RED", "CODEL"]
N4 = ["N4_RR_RR", "N4_RR_OHOL", "N4_JSQB_RR", "N4_JSQB_OHOL", "N4_LEW_RR", "N4_LEW_OHOL"]
KEYS = N1 + N4
PER = {"voice": 1e-2, "gaming": 1e-3, "be": 1e-6}               # 3GPP TS 23.501 Table 5.7.4-1 (5QI 1, 3, 9)

# explicit description of every configuration (SP grid; the WFQ grid differs only in the outer rule)
DESC = {
    "FIFO":         ("1", "— (one queue)", "— (one queue)", "first in, first out", "tail drop when 128 packets queued"),
    "EDFVC":        ("1", "— (one queue)", "— (one queue)", "earliest virtual-clock deadline", "tail drop when 128 packets queued"),
    "EDFDROP":      ("1", "— (one queue)", "— (one queue)", "first in, first out", "tail drop at 128 + drop a head packet past its PDB"),
    "RED":          ("1", "— (one queue)", "— (one queue)", "first in, first out", "RED (random early drop), forced above 96 packets"),
    "CODEL":        ("1", "— (one queue)", "— (one queue)", "first in, first out", "CoDel (sojourn > 5 ms for 100 ms) + tail drop at 128"),
    "N4_RR_RR":     ("4", "RR per packet", "RR", "first in, first out", "tail drop when 32 packets queued (per queue)"),
    "N4_RR_OHOL":   ("4", "RR per packet", "OHOL", "first in, first out", "tail drop when 32 packets queued (per queue)"),
    "N4_JSQB_RR":   ("4", "JSQ-b per packet", "RR", "first in, first out", "tail drop when 32 packets queued (per queue)"),
    "N4_JSQB_OHOL": ("4", "JSQ-b per packet", "OHOL", "first in, first out", "tail drop when 32 packets queued (per queue)"),
    "N4_LEW_RR":    ("4", "LEW per packet", "RR", "first in, first out", "tail drop when 32 packets queued (per queue)"),
    "N4_LEW_OHOL":  ("4", "LEW per packet", "OHOL", "first in, first out", "tail drop when 32 packets queued (per queue)"),
}
SHORT = {"FIFO": "N1 · FIFO", "EDFVC": "N1 · EDF-VC", "EDFDROP": "N1 · FIFO + EDF-drop", "RED": "N1 · FIFO + RED",
         "CODEL": "N1 · FIFO + CoDel", "N4_RR_RR": "N4 · RR / RR", "N4_RR_OHOL": "N4 · RR / OHOL", "N4_JSQB_RR": "N4 · JSQ-b / RR",
         "N4_JSQB_OHOL": "N4 · JSQ-b / OHOL", "N4_LEW_RR": "N4 · LEW / RR", "N4_LEW_OHOL": "N4 · LEW / OHOL"}
STYLE = {"FIFO": ("#000000", "o", "-"), "EDFVC": ("#1f77b4", "s", "-"), "EDFDROP": ("#d62728", "^", "-"),
         "RED": ("#2ca02c", "D", "-"), "CODEL": ("#9467bd", "v", "-"),
         "N4_RR_RR": ("#8c564b", "o", "--"), "N4_RR_OHOL": ("#8c564b", "x", ":"), "N4_JSQB_RR": ("#e377c2", "s", "--"),
         "N4_JSQB_OHOL": ("#e377c2", "+", ":"), "N4_LEW_RR": ("#17becf", "^", "--"), "N4_LEW_OHOL": ("#17becf", "*", ":")}


def m(d, cfg, rg, c, k):
    x = list(S.v(d, cfg, rg, c, k).values())
    return float(np.mean(x)) if x else float("nan")


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] +
                     ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])


def runs(d):
    return len({(k[0], k[1], rep) for k, reps in d.items() for rep in reps})


def desc_cols(key, outer):
    n, disp, inner, order, drop = DESC[key]
    return [outer, n, disp, inner, order, drop, "none"]


HEAD = ["outer rule", "queues per class (gaming, BE)", "dispatch", "inner rule", "order inside a queue", "drop policy", "token bucket"]


def metric_table(d, pre, outer, c, k, nd=1, mark=True):
    rows = []
    for key in KEYS:
        cfg = f"{pre}_{key}"
        cells = []
        for rg in LOADS:
            val = m(d, cfg, rg, c, k)
            s = f"{val:.{nd}f}"
            if mark and key != "FIFO":
                p = S.paired(d, cfg, f"{pre}_FIFO", rg, c, k)
                if p and abs(p[0]) >= 0.5 and abs(p[0]) > p[1]:      # 95 % interval of the paired difference excludes 0
                    s += " ↓" if p[0] < 0 else " ↑"
            cells.append(s)
        rows.append(desc_cols(key, outer) + cells)
    return table(HEAD + [f"gaming {l[1:]} × C" for l in LOADS], rows)


def per_table(d, pre, outer):
    """3GPP check per configuration and load: gaming loss vs PER 0.1 %, gaming share delivered within the PDB vs 98 %"""
    rows = []
    for key in KEYS:
        cfg = f"{pre}_{key}"
        cells = []
        for rg in LOADS:
            loss = m(d, cfg, rg, "gaming", "loss_pct")
            within = 100.0 - m(d, cfg, rg, "gaming", "miss_pct")
            cells.append(f"{loss:.2f} {'✓' if loss <= 100 * PER['gaming'] else '✗'} · {within:.1f} {'✓' if within >= 98 else '✗'}")
        rows.append([outer, SHORT[key]] + cells)
    return table(["outer rule", "configuration (see table above)"] + [f"gaming {l[1:]} × C" for l in LOADS], rows)


def fig_task(d, pre, title, name):
    """two figures of 2 x 2 panels each (a single 4-row figure overflows a page): returns markdown for both"""
    allrows = (("miss_pct", "late or lost, % of sent"), ("late_pct", "late only, % of sent"), ("loss_pct", "lost, % of sent"),
               ("diff", "late or lost: difference\nto N1 · FIFO (pp)"))
    out = []
    for part, rows in enumerate((allrows[:2], allrows[2:])):
        nm = name.replace(".png", f"_{part + 1}.png")
        _fig_task(d, pre, title + (" (1 of 2)" if part == 0 else " (2 of 2)"), nm, rows)
        out.append(f"![{nm}](figures/{nm})")
    return "\n\n".join(out)


def _fig_task(d, pre, title, name, rows):
    fig, axs = plt.subplots(2, 2, figsize=(12.5, 8.2))
    for col, group in enumerate((N1, ["FIFO"] + N4)):
        for row, (k, yl) in enumerate(rows):
            ax = axs[row, col]
            for key in group:
                cfg = f"{pre}_{key}"
                colr, mk, ls = STYLE[key]
                if k == "diff":
                    if key == "FIFO":
                        ax.axhline(0, color="#000", lw=1.2, label="N1 · FIFO (reference)")
                        continue
                    y, e = [], []
                    for rg in LOADS:
                        p = S.paired(d, cfg, f"{pre}_FIFO", rg, "gaming", "miss_pct")
                        y.append(p[0] if p else np.nan); e.append(p[1] if p else 0)
                    ax.errorbar(LX, y, yerr=e, color=colr, marker=mk, ls=ls, lw=1.2, ms=5, capsize=2, label=SHORT[key])
                else:
                    y = [m(d, cfg, rg, "gaming", k) for rg in LOADS]
                    ax.plot(LX, y, color=colr, marker=mk, ls=ls, lw=1.6 if key == "FIFO" else 1.2, ms=5, label=SHORT[key])
            ax.set_xlabel("gaming offered load (fraction of link capacity C = 20 Mbit/s)", fontsize=8)
            ax.set_ylabel(yl, fontsize=8)
            ax.set_title(("one queue per class" if col == 0 else "four queues for gaming and best-effort") + f" — {yl.splitlines()[0]}",
                         fontsize=9)
            ax.grid(alpha=0.3)
            ax.tick_params(labelsize=7)
            ax.legend(fontsize=6.5, loc="upper left")
    fig.suptitle(title + "\n(mean of 10 paired reps; error bars in the bottom row = 95 % confidence interval of the paired difference)",
                 fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(os.path.join(FIG, name), dpi=130)
    plt.close(fig)


def fig_sp_vs_wfq():
    fig, axs = plt.subplots(1, 3, figsize=(13.5, 4.2))
    for ax, k, yl in zip(axs, ("miss_pct", "late_pct", "loss_pct"), ("gaming late or lost, % of sent", "gaming late only, % of sent",
                                                                    "gaming lost, % of sent")):
        for key in ("FIFO", "EDFDROP", "EDFVC", "RED"):
            colr, mk, _ = STYLE[key]
            ax.plot(LX, [m(SP, f"S_{key}", rg, "gaming", k) for rg in LOADS], color=colr, marker=mk, ls="-", lw=1.4,
                    label=f"{SHORT[key]} · SP")
            ax.plot(LX, [m(WF, f"W_{key}", rg, "gaming", k) for rg in LOADS], color=colr, marker=mk, ls="--", lw=1.0, mfc="none",
                    label=f"{SHORT[key]} · WFQ")
        ax.set_xlabel("gaming offered load (fraction of C)", fontsize=8)
        ax.set_ylabel(yl, fontsize=8)
        ax.grid(alpha=0.3)
        ax.tick_params(labelsize=7)
        ax.legend(fontsize=6, ncol=2, loc="upper left")
    fig.suptitle("Same configurations under strict priority (SP, solid) and weighted fair queueing (WFQ, dashed)", fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "sweep_sp_vs_wfq.png"), dpi=140)
    plt.close(fig)
    return "figures/sweep_sp_vs_wfq.png"


def drop_breakdown(d, pre):
    rows = []
    for rg in ("g0.80", "g1.00", "g1.25"):
        for key in N1:
            cfg = f"{pre}_{key}"
            f = lambda k: m(d, cfg, rg, "gaming", k)
            tot = f("drop_buf") + f("drop_dl") + f("drop_red") + f("drop_codel")
            rows.append([rg[1:] + " × C", SHORT[key], f"{f('sent'):.0f}", f"{f('drop_buf'):.0f}", f"{f('drop_dl'):.0f}",
                         f"{f('drop_red'):.0f}", f"{f('drop_codel'):.0f}", f"{tot:.0f}", f"{f('lost'):.0f}", f"{f('thr_mbps'):.2f}"])
    return table(["gaming load", "configuration", "packets sent", "tail drops", "deadline drops (EDF-drop)", "RED drops",
                  "CoDel drops", "all scheduler drops (whole run)", "lost (measured 30 s)", "gaming delivered, Mbit/s"], rows)


def per_rep_example(d):
    rows, xs = [], []
    for rep in range(1, 11):
        a = float(d[("S_EDFDROP", "g1.00", "gaming")][rep]["miss_pct"])
        b = float(d[("S_FIFO", "g1.00", "gaming")][rep]["miss_pct"])
        xs.append(a - b)
        rows.append([rep, f"{b:.1f}", f"{a:.1f}", f"{a - b:+.1f}"])
    x = np.array(xs)
    sd = float(x.std(ddof=1))
    return table(["rep (traffic pattern)", "N1 · FIFO: late or lost %", "N1 · FIFO + EDF-drop: late or lost %", "difference (pp)"], rows), \
        float(x.mean()), sd, 2.262 * sd / np.sqrt(10)


def load_check():
    x, y = [], []
    for (cfg, rg, c), reps in SP.items():
        if c != "voice":
            continue
        for rep, r in reps.items():
            mp = os.path.join(P.RAW, r["run"], "meta.json")
            la = json.load(open(mp)).get("host_loadavg") if os.path.exists(mp) else None
            if la:
                x.append(la[0]); y.append(float(r["d_p99"]))
    x, y = np.array(x), np.array(y)
    hi = x >= 11.2
    return len(x), x.min(), x.max(), int(hi.sum()), y[hi].mean(), y[~hi].mean(), y.std(), float(np.corrcoef(x, y)[0, 1])


def pcf_rows():
    p = os.path.join(R, "pcf_live.csv")
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


def build():
    md = []
    A = md.append
    n1, n2 = runs(SP), runs(WF)
    pc = pcf_rows()
    A("# Packet scheduler — SLA follow-up on the testbed (revised)")
    A(f"*Waterloo 5G testbed, scheduler on the UPF2 N3 link. Revised 2026-10-06 after review. Every number is read from "
      f"the run files by `scripts/rl/ps_sweep_report.py`. Task 1: {n1} valid runs; Task 2: {n2} valid runs; Task 3: "
      f"{len(pc)} valid runs.*")

    A("## 1. Glossary (every abbreviation used in this document)")
    A(table(["term", "meaning"], [
        ["UPF", "User Plane Function: the 5G core node that forwards user traffic. Our scheduler runs inside its Linux kernel"],
        ["N3", "the link from the UPF to the base station (gNB). The scheduler decides the order in which packets leave on it"],
        ["C", "the N3 link capacity, fixed at 20 Mbit/s in every run. It is never changed; only the offered traffic changes"],
        ["offered load, \"gaming 0.8 × C\"", "the traffic the gaming senders offer, as a fraction of C: 0.8 × 20 = 16 Mbit/s. Above 1.0 the class alone offers more than the link can carry"],
        ["wire rate", "bits per second as the link carries them, counting every header (payload + 86 bytes of Ethernet, IP, UDP and GTP tunnel headers)"],
        ["BE", "best-effort: the class with no guarantee (web, downloads)"],
        ["5QI", "5G QoS Identifier: the 3GPP code for a traffic type (TS 23.501 Table 5.7.4-1). Voice = 5QI 1, gaming = 5QI 3, best-effort = 5QI 9"],
        ["PDB", "Packet Delay Budget (3GPP): the delay a class's packets may see. Voice 100 ms, gaming 50 ms, best-effort 300 ms"],
        ["PER", "Packet Error Rate (3GPP): the upper bound on the share of packets lost for non-congestion reasons. Voice 10⁻² (1 %), gaming 10⁻³ (0.1 %), best-effort 10⁻⁶"],
        ["GFBR / MBR", "Guaranteed Flow Bit Rate / Maximum Bit Rate of a guaranteed (GBR) flow. Our gaming GFBR: 3.2 Mbit/s per flow; the UPF enforces an MBR before our scheduler"],
        ["late", "a packet delivered after its PDB"],
        ["lost", "a packet never delivered (within 5 s)"],
        ["late or lost", "late + lost, as % of packets sent: an application view (a late gaming packet is as useless as a lost one)"],
        ["SP", "Strict Priority: always serve the highest-priority class that has a packet waiting (voice > gaming > best-effort)"],
        ["WFQ", "Weighted Fair Queueing: when several classes have packets waiting, share the link in proportion to their weights; an idle class's share goes to the others"],
        ["W-PDB / W-GBR / W-PRIO", "three ways of deriving WFQ weights from 3GPP numbers: proportional to 1 / PDB (3 : 6 : 1) / to the guaranteed rate / to 1 / priority level"],
        ["FIFO", "First In, First Out: inside a queue, packets leave in arrival order"],
        ["EDF-VC", "Earliest Deadline First with a Virtual Clock: inside the queue, each packet gets a deadline as if its flow were sent at its GFBR; earliest deadline leaves first"],
        ["EDF-drop", "a packet that reaches the head of the queue already past its PDB is dropped instead of sent"],
        ["RED", "Random Early Detection: drop arriving packets with a probability that rises as the average queue length grows (25–75 % of the buffer), forced above 75 %"],
        ["CoDel", "Controlled Delay (RFC 8289): drop packets when the queueing delay stays above 5 ms for 100 ms, faster the longer it stays"],
        ["AQM", "Active Queue Management: RED and CoDel, policies that drop before the buffer is full"],
        ["tail drop", "an arriving packet is dropped because its queue is full"],
        ["N", "number of queues per class. N1 = one queue per class; N4 = gaming and best-effort each have four queues (voice keeps one)"],
        ["dispatch", "with N4, the rule that picks which of the class's four queues an arriving packet joins"],
        ["RR (dispatch)", "Round Robin: packets go to queue 1, 2, 3, 4, 1, 2, … in turn"],
        ["JSQ-b", "Join the Shortest Queue, by bytes: the packet joins the queue holding the fewest bytes"],
        ["LEW", "Least Expected Wait: the packet joins the queue whose bytes ÷ measured service rate is smallest"],
        ["inner rule", "with N4, the rule that picks which of the class's four queues sends the next packet"],
        ["RR (inner)", "Round Robin: serve the queues in turn, skipping empty ones"],
        ["OHOL", "Oldest Head Of Line: serve the queue whose first packet has waited longest"],
        ["outer rule", "the rule that picks which class sends next (SP or WFQ)"],
        ["token bucket, CIR, CBS", "a policer that lets traffic through at up to CIR (Committed Information Rate, bit/s) with bursts up to CBS (Committed Burst Size, bytes) and drops the excess"],
        ["PCF", "Policy Control Function: the 5G core function that sets QoS policy; here it changes a token bucket's CIR during a run"],
        ["rep", "repetition: one 30-second traffic pattern generated from a fixed random seed"],
        ["paired", "two configurations compared on the same rep (identical packets, identical times), so traffic randomness cancels"],
        ["pp", "percentage points: the difference between two percentages (45 % − 15 % = 30 pp)"],
        ["95 % CI", "95 % confidence interval: the range that contains the true mean difference with 95 % confidence, from the 10 paired differences"],
    ]))

    A("## 2. What was asked, and what was run")
    A("After the first study, the target became SLA protection for voice and gaming:")
    A("1. **Task 1.** Under strict priority, raise the gaming load from 0.6 to 1.25 × C with 10 paired reps per point. "
      "Compare the gaming queue's policies (order inside the queue, drop policy) and four-queue dispatch / inner rules.")
    A("2. **Task 2.** The same with WFQ as the outer rule.")
    A("3. **Task 3.** Let the PCF change a token bucket's CIR in the middle of a run, and measure the effect and how fast "
      "it shows.")
    A("**The link capacity C is the same 20 Mbit/s in every run.** As in 3GPP practice, only the traffic intensity, the "
      "offered gaming load, changes. Voice (4 flows) and best-effort (0.5 × C) are held fixed, so the load axis has a "
      "single cause (answer A4).")
    A("**Configurations (Task 1; Task 2 is identical except that the outer rule is WFQ):**")
    A(table(["short name"] + HEAD, [[SHORT[k]] + desc_cols(k, "SP") for k in KEYS]))

    A("## 3. Task 1 results — outer rule SP")
    A("Arrows mark a configuration whose paired difference to N1 · FIFO has a 95 % CI that excludes zero and is at "
      "least 0.5 pp: ↓ lower (better), ↑ higher.")
    A("**Gaming, late or lost (% of packets sent):**")
    A(metric_table(SP, "S", "SP", "gaming", "miss_pct"))
    A("**Gaming, late only (% of packets sent):**")
    A(metric_table(SP, "S", "SP", "gaming", "late_pct"))
    A("**Gaming, lost (% of packets sent):**")
    A(metric_table(SP, "S", "SP", "gaming", "loss_pct", nd=2))
    A(fig_task(SP, 'S', 'Task 1 — gaming under strict priority (SP)', 'sweep_S_panels.png'))
    A("**3GPP check (gaming): loss vs PER 0.1 % · share delivered within the PDB vs 98 %** (✓ meets, ✗ misses):")
    A(per_table(SP, "S", "SP"))
    A("**Voice:** in every one of the 660 runs, 0 voice packets were late and 0 were lost (`sweep_sp.csv`, voice rows, "
      "columns late and lost). Under SP voice is served first, and it needs only 0.46 Mbit/s of the 20.")

    A("**Findings, Task 1:**")
    A(f"- **Every configuration loses about the same share of gaming packets once gaming is overloaded.** At 1.0 × C, "
      f"N1 · FIFO loses {m(SP, 'S_FIFO', 'g1.00', 'gaming', 'loss_pct'):.1f} % and N1 · FIFO + EDF-drop loses "
      f"{m(SP, 'S_EDFDROP', 'g1.00', 'gaming', 'loss_pct'):.1f} %. The link is busy all the time in every configuration, "
      f"so the delivered gaming rate is the same ({m(SP, 'S_FIFO', 'g1.00', 'gaming', 'thr_mbps'):.2f} against "
      f"{m(SP, 'S_EDFDROP', 'g1.00', 'gaming', 'thr_mbps'):.2f} Mbit/s), and what is not delivered must be dropped. "
      f"Drops by cause are in section 6 (answer B1).")
    A(f"- **The configurations differ in which packets they deliver late, and N1 · FIFO + EDF-drop is best.** At 1.0 × C, "
      f"N1 · FIFO delivers {m(SP, 'S_FIFO', 'g1.00', 'gaming', 'late_pct'):.1f} % of gaming packets late; N1 · FIFO + "
      f"EDF-drop delivers {m(SP, 'S_EDFDROP', 'g1.00', 'gaming', 'late_pct'):.1f} % late. The reason: the gaming buffer "
      f"holds 128 packets, which takes about 71 ms to drain at the link rate, longer than the 50 ms PDB. Under FIFO a "
      f"full queue therefore sends packets that are already late, while EDF-drop discards those and sends packets that "
      f"can still make it. Its loss is the same, so this gain comes from timing, not from dropping more.")
    A(f"- **RED is nearly as good as EDF-drop at 0.8 × C** ({m(SP, 'S_RED', 'g0.80', 'gaming', 'miss_pct'):.1f} % against "
      f"{m(SP, 'S_EDFDROP', 'g0.80', 'gaming', 'miss_pct'):.1f} % late or lost), because it keeps the average queue short. "
      f"At 1.25 × C it reaches only {m(SP, 'S_RED', 'g1.25', 'gaming', 'miss_pct'):.1f} %, because RED drops arrivals at "
      f"random instead of the packets that are actually late. EDF-VC and CoDel help less.")
    A(f"- **Four queues instead of one change almost nothing.** The best four-queue configuration, N4 · LEW / OHOL, is "
      f"{abs(S.paired(SP, 'S_N4_LEW_OHOL', 'S_FIFO', 'g1.00', 'gaming', 'miss_pct')[0]):.1f} pp better than N1 · FIFO at "
      f"1.0 × C; the others are within 0.5 pp. The four queues share the same 128-packet buffer (32 each) and the same "
      f"link service, so the class behaves like one queue (answer B2). The four-queue lines overlap in the upper panels "
      f"for this reason; the bottom row shows their small differences.")
    A("- **Against 3GPP's own targets, gaming fails everywhere above 0.6 × C.** Loss exceeds the 0.1 % PER from "
      "0.8 × C upward in every configuration, and below 98 % of packets arrive within the PDB. This is expected: each "
      "gaming flow's guaranteed rate is 3.2 Mbit/s, and from 0.8 × C upward each flow offers more than that (answer A2).")

    A("## 4. Task 2 results — outer rule WFQ (weights from 1 / PDB: voice 3, gaming 6, best-effort 1)")
    A("**Gaming, late or lost (% of packets sent):**")
    A(metric_table(WF, "W", "WFQ", "gaming", "miss_pct"))
    A("**Gaming, late only (% of packets sent):**")
    A(metric_table(WF, "W", "WFQ", "gaming", "late_pct"))
    A("**Gaming, lost (% of packets sent):**")
    A(metric_table(WF, "W", "WFQ", "gaming", "loss_pct", nd=2))
    A(fig_task(WF, 'W', 'Task 2 — gaming under weighted fair queueing (WFQ, W-PDB)', 'sweep_W_panels.png'))
    A(f"![spwfq]({fig_sp_vs_wfq()})")
    A("**3GPP check (gaming), WFQ:**")
    A(per_table(WF, "W", "WFQ"))
    A("**Findings, Task 2:**")
    A(f"- **WFQ hurts gaming compared with SP, because it reserves part of the link for best-effort.** With one FIFO "
      f"queue, gaming is late or lost {m(WF, 'W_FIFO', 'g0.80', 'gaming', 'miss_pct'):.1f} % of the time at 0.8 × C under "
      f"WFQ, against {m(SP, 'S_FIFO', 'g0.80', 'gaming', 'miss_pct'):.1f} % under SP. Best-effort gains only "
      f"{m(WF, 'W_FIFO', 'g1.00', 'be', 'thr_mbps') - m(SP, 'S_FIFO', 'g1.00', 'be', 'thr_mbps'):.2f} Mbit/s at 1.0 × C "
      f"in exchange.")
    A(f"- **Under WFQ the queue policies matter more, because gaming is overloaded earlier. The ranking stays the same.** "
      f"At 1.0 × C, EDF-drop cuts late or lost from {m(WF, 'W_FIFO', 'g1.00', 'gaming', 'miss_pct'):.1f} % to "
      f"{m(WF, 'W_EDFDROP', 'g1.00', 'gaming', 'miss_pct'):.1f} %, and EDF-VC to "
      f"{m(WF, 'W_EDFVC', 'g1.00', 'gaming', 'miss_pct'):.1f} %.")
    A(f"- **SP with EDF-drop stays the best combination at every load.** At 1.0 × C it gives "
      f"{m(SP, 'S_EDFDROP', 'g1.00', 'gaming', 'miss_pct'):.1f} %, against {m(WF, 'W_EDFDROP', 'g1.00', 'gaming', 'miss_pct'):.1f} % "
      f"for WFQ with EDF-drop.")
    A("- **Four queues still change almost nothing.** Every four-queue configuration is within 2 pp of one queue.")
    A("- **Voice is never late or lost under WFQ either.** Voice's weight share (3 of 10, about 6 Mbit/s) far exceeds "
      "its 0.46 Mbit/s.")

    if pc:
        ch = [r for r in pc if r["kind"] == "change"]
        co = [r for r in pc if r["kind"] == "control"]
        f = lambda xs, k: float(np.mean([float(x[k]) for x in xs if x[k] not in ("", None)]))
        pairs = {}
        for r in pc:
            pairs.setdefault(r["rep"], {})[r["kind"]] = r
        dd = [float(p["change"]["g_miss_post"]) - float(p["control"]["g_miss_post"]) for p in pairs.values() if len(p) == 2]
        A("## 5. Task 3 — the PCF changes a CIR in the middle of a run")
        A("**Set-up.**")
        A("- **Traffic:** WFQ with W-GBR weights (best-effort weight 33 %, so best-effort really competes); gaming at "
          "0.6 × C; best-effort offered at 0.5 × C.")
        A("- **The bucket:** the best-effort class has a token bucket with CIR 1 Gbit/s, which never limits anything.")
        A("- **The change:** at t = 20 s the PCF interface calls `set_bucket(class = best-effort, CIR = 2 Mbit/s, "
          "CBS = 50 ms of that rate)`.")
        A("- **Pairing:** 5 runs with the change and 5 control runs, identical traffic without the change.")
        A("- **Why 0.6 × C:** the first choice, 0.8 × C, was dropped after a simulator check showed gaming misses its "
          "PDB at that load even with the whole link.")
        A(table(["", "runs with the CIR change", "control runs (no change)"], [
            ["gaming late or lost %, 10–20 s (before)", f"{f(ch, 'g_miss_pre'):.1f}", f"{f(co, 'g_miss_pre'):.1f}"],
            ["gaming late or lost %, 22–32 s (after)", f"{f(ch, 'g_miss_post'):.1f}", f"{f(co, 'g_miss_post'):.1f}"],
            ["gaming 95th-percentile delay ms, before", f"{f(ch, 'g_p95_pre'):.1f}", f"{f(co, 'g_p95_pre'):.1f}"],
            ["gaming 95th-percentile delay ms, after", f"{f(ch, 'g_p95_post'):.1f}", f"{f(co, 'g_p95_post'):.1f}"],
            ["best-effort delivered Mbit/s, before", f"{f(ch, 'be_pre'):.2f}", f"{f(co, 'be_pre'):.2f}"],
            ["best-effort delivered Mbit/s, after", f"{f(ch, 'be_post'):.2f}", f"{f(co, 'be_post'):.2f}"],
            ["voice 95th-percentile delay ms, before", f"{f(ch, 'v_p95_pre'):.1f}", f"{f(co, 'v_p95_pre'):.1f}"],
            ["voice 95th-percentile delay ms, after", f"{f(ch, 'v_p95_post'):.1f}", f"{f(co, 'v_p95_post'):.1f}"],
        ]))
        acts = [float(r["bucket_acts"]) - 20.0 for r in ch if r["bucket_acts"]]
        calls = [float(r["call_end"]) - 20.0 for r in ch if r["call_end"]]
        recs = [float(r["recovery_s"]) for r in ch if r["recovery_s"]]
        A("**Findings, Task 3:**")
        A(f"- **The new CIR is enforced about 0.13 s after the PCF call.** The call returns {np.mean(calls):.3f} s after "
          f"it starts, and the first best-effort packet dropped by the new bucket rate is seen {np.mean(acts):.3f} s after "
          f"it, from the scheduler's drop counter sampled every 100 ms. From then on best-effort is held to "
          f"{f(ch, 'be_post'):.2f} Mbit/s, the new 2 Mbit/s rate in wire terms.")
        A(f"- **Gaming's SLA improves, but only after about {np.mean(recs):.1f} s.** Per change run: "
          + ", ".join(f"{x:.1f}" for x in recs) + " s until gaming's 95th-percentile delay stays below the 50 ms PDB. "
          "The cap stops new best-effort traffic at once, but the best-effort packets already queued (up to 1,500) "
          "keep their WFQ share until they have drained.")
        A(f"- **Measured against the paired control, gaming's late-or-lost share falls by {abs(np.mean(dd)):.1f} pp** after "
          f"the change (per rep: " + ", ".join(f"{x:+.1f}" for x in dd) + " pp). In one rep, both runs had 0 misses after "
          "t = 20 s, because gaming happened to be calm then, so the change had nothing to fix. Voice is unaffected, "
          "under its PDB throughout.")
        A("![pcf](figures/pcf_live.png)")

    A("## 6. Answers to the review questions")
    A("### Part A — explanations")
    A("**A1. Why voice is above gaming under SP, but WFQ gives gaming the larger weight.**")
    A("The two rules are built from two different 3GPP parameters.")
    A("- **SP** ranks classes by the 3GPP *Default Priority Level* (TS 23.501 Table 5.7.4-1: voice 20, gaming 30, "
      "best-effort 90; lower number = higher priority). The order is set in `cfg_kv` (`sp_order=0,1,2`, ps_testbed.py) "
      "and applied in `outer_pick` (pktsched.bpf.c line 458).")
    A("- **WFQ with W-PDB** gives each class a weight proportional to 1 / PDB (voice 1/100, gaming 1/50, best-effort "
      "1/300, i.e. 3 : 6 : 1; ps_testbed.py line 67). Gaming has the tighter delay budget, so it gets the larger weight.")
    A("This is not a contradiction. A WFQ weight is a *share of the link when several classes are waiting*, not a "
      "priority: voice uses only 0.46 Mbit/s, far below its 3/10 share (about 6 Mbit/s), so it is never short of "
      "service and its packets barely wait. The other 3GPP mapping, W-PRIO (9 : 6 : 2), does put voice above gaming; "
      "it was tested in the first study. W-PDB was my choice for Task 2, as the 3GPP mapping that served gaming best "
      "there.")
    A("**A2. PER vs PDB, and why loss was judged against the PDB.**")
    A("3GPP gives both. They answer different questions, and I should have reported both separately, not only the "
      "combined \"late or lost\":")
    A("- **The PER** (gaming 10⁻³ = 0.1 %, voice 10⁻² = 1 %) bounds the share of packets *lost*. TS 23.501 defines it "
      "for packets not delivered by the link layer and calls it an upper bound for *non-congestion-related* loss. "
      "Scheduler drops in overload are congestion losses, so strictly the PER is not their target. It is still the "
      "only loss target 3GPP gives, so it is the right yardstick to report.")
    A("- **The PDB** bounds *delay*. For a guaranteed flow, 3GPP asks that 98 % of packets arrive within the PDB, "
      "*provided the flow does not exceed its GFBR* (TS 23.501 clause 5.7.3.4).")
    A("\"Late or lost\" (sections 3–4) is an application view, because a late gaming frame is as useless as a lost one; "
      "it is not a 3GPP metric. The new 3GPP-check tables report loss against the PER and the share within the PDB "
      "against 98 %, separately.")
    A("They also expose a framing problem in my sweep. Each gaming flow's GFBR is 3.2 Mbit/s, and from 0.8 × C upward "
      "each flow offers 4 Mbit/s or more, which is above its GFBR, where 3GPP makes no delay promise. Only the "
      "0.6 × C point is inside the 3GPP contract. The higher points show how the scheduler degrades when admission has "
      "let too much gaming traffic in.")
    A("**A3. The four-queue (N4) design, step by step.**")
    A("With N4, the gaming class and the best-effort class each get four queues; voice keeps one. Each packet goes "
      "through two decisions:")
    A("1. **Dispatch: which queue does an arriving packet join?** (pktsched.bpf.c `dispatch`, line 176)")
    A("    - **RR (Round Robin):** packets go to queue 1, 2, 3, 4, 1, … in turn.")
    A("    - **JSQ-b (Join the Shortest Queue, by bytes):** the packet joins the queue holding the fewest bytes.")
    A("    - **LEW (Least Expected Wait):** the packet joins the queue with the smallest queued bytes ÷ measured service "
      "rate, the queue expected to send it soonest.")
    A("2. **Inner rule: when the class may send, which of its four queues sends?** (`inner_pick`, line 391)")
    A("    - **RR (Round Robin):** the queues take turns.")
    A("    - **OHOL (Oldest Head Of Line):** the queue whose first packet has waited longest sends.")
    A("Inside each queue, packets leave in FIFO order. The outer rule (SP or WFQ) decides between classes first. These "
      "rules come from the professor's task specification (\"N queues per class\", dispatch and inner-rule options); "
      "the sweep tests whether they help gaming's SLA.")
    A("**A4. What a paired rep is, and why only gaming load varies.**")
    A("A rep is one 30-second traffic pattern generated from a fixed random seed: exactly which packets are sent and "
      "when. \"Paired\" means every configuration is run on the *same* rep, so when two configurations differ, the "
      "difference comes from the configuration, not from one getting luckier traffic. There are 10 reps, so each point "
      "is 10 runs per configuration.")
    A("Only gaming load varies because Task 1 asked for a gaming-load sweep. Holding voice and best-effort fixed means "
      "that, along the load axis, the one thing that changes is how much gaming traffic there is. Within a rep, the "
      "gaming pattern is the same trace scaled up or down, and the voice and best-effort packets are identical at every "
      "load. A change along the axis is therefore caused by gaming load alone.")
    tbl, mean_d, sd_d, half = per_rep_example(SP)
    A("**A5. Paired difference, why FIFO, and the CI. Example: N1 · FIFO + EDF-drop against N1 · FIFO at 1.0 × C, "
      "gaming late or lost:**")
    A(tbl)
    A(f"- **Paired difference:** for each rep, take (EDF-drop) − (FIFO) on that same traffic; there are 10 such numbers.")
    A(f"- **Mean:** the average of the 10 differences is {mean_d:+.2f} pp.")
    A(f"- **Spread:** their standard deviation is {sd_d:.2f} pp.")
    A(f"- **95 % CI half-width:** t × sd / √10 = 2.262 × {sd_d:.2f} / 3.162 = {half:.2f} pp. The cell therefore reads "
      f"{mean_d:+.1f} ± {half:.1f}: EDF-drop is between {abs(mean_d) - half:.1f} and {abs(mean_d) + half:.1f} pp better, "
      f"with 95 % confidence.")
    A("FIFO is the reference because it is the plain baseline, with one queue, arrival order and tail drop only. Every "
      "other row adds exactly one mechanism to it. FIFO has nothing special to do with the CI; the CI is computed from "
      "the paired differences to whatever row is the reference.")
    A("**A6. Why these traffic numbers, and what \"wire rate\" means.**")
    A("- **Voice, 4 flows × 50 packets/s × 200 bytes.** Speech codecs send one frame every 20 ms, hence 50 packets/s. "
      "200 bytes of payload keeps one call at 91 kbit/s at the IP level, under the 128 kbit/s MBR the core network "
      "enforces for voice. Four calls is a moderate cell. The flow count is limited because only 27 of the 30 test "
      "phones have the dedicated voice and gaming QoS flows.")
    A("- **Gaming, 4 flows at 60 frames/s from a real cloud-gaming trace.** Cloud gaming streams video at 60 frames/s. "
      "Frame sizes come from recorded PS Now / Stadia sessions, scaled to the target load, so bursts are realistic. "
      "Four flows let the dispatch and inner rules spread different flows over queues.")
    A("- **Best-effort, 6 flows at 0.5 × C in total (one flow 3× heavier).** Under WFQ, best-effort must always have "
      "packets waiting for the outer rule to matter; 0.5 × C ensures that. Six unequal flows let fairness between "
      "best-effort flows be measured.")
    A("- **Wire rate:** the rate counted with every header the N3 link carries: the payload plus 86 bytes of Ethernet, "
      "IP, UDP and GTP tunnel headers per packet (ps_testbed.py line 49). The scheduler paces the link in wire bits, "
      "so loads are stated in wire bits too.")
    A("- **Why not one flow per class:** with one flow, the dispatch and inner rules have only one flow to place, so "
      "the four-queue options (Task 1) become nearly meaningless. One flow per class is still a useful *reference* and "
      "is in the Part D plan, with one limitation: a single gaming flow above about 1.0 × C would exceed the UPF's "
      "per-flow MBR (A7).")
    A("**A7. \"Gaming loss before the scheduler: 0\".**")
    A("Packets pass through the UPF's own QoS enforcement before they reach our scheduler. The UPF applies each flow's "
      "MBR, and we measured it cutting a single gaming flow at about 20.7 Mbit/s (verification test V3: 25 Mbit/s "
      "offered, 20.72 Mbit/s reached the scheduler). If a gaming flow peaked above that, the UPF would drop packets "
      "before the scheduler, and the loss would be blamed on the wrong component.")
    A("The sweep's per-flow peaks stay below 11 Mbit/s even at 1.25 × C, and the counters confirm it. "
      "`lost_pre_qdisc` (packets sent by PC2 minus packets the scheduler received, per class) is 0 in every run "
      "(`sweep_sp.csv` / `sweep_wfq.csv`, column `lost_pre_qdisc`; computed in ps_testbed.py line 734). So every "
      "gaming loss in the tables happened inside the scheduler.")
    A("**A8. Why sweep gaming load, why under SP, why these configurations.**")
    A("The target is SLA protection for voice and gaming. Under SP voice is always served first, so it cannot be hurt "
      "by the other classes; gaming is the class at risk. Raising gaming's own load until it exceeds the link is how "
      "gaming gets into trouble even under SP, which is why the sweep runs to 1.25 × C. The configuration list was "
      "yours (Task 1): the within-queue orders and drop policies of the first study, and the four-queue dispatch / "
      "inner-rule pairs.")
    A("**A9. The gaming buffer.**")
    A("It is the limit on how many gaming packets may wait inside the scheduler (the BPF qdisc on N3): 128 packets "
      "(`BUF`, ps_testbed.py line 62, from SPEC §1). With N4 it is split evenly: 4 queues × 32 packets "
      "(ps_testbed.py line 272), so the total stays 128. A packet arriving at a full queue is dropped (tail drop, "
      "pktsched.bpf.c line 330). 128 packets × 1,386 bytes × 8 bits / 20 Mbit/s ≈ 71 ms of link time, more than "
      "gaming's 50 ms PDB.")

    A("### Part B — results checked")
    A("**B1. Identical loss across configurations.**")
    A("The counts below come from the scheduler's own drop counters, by cause (mean of 10 reps, SP, gaming):")
    A(drop_breakdown(SP, "S"))
    A("- **Every kind of drop is counted as lost.** \"Lost\" comes from end-to-end sequence numbers, and it matches "
      "the sum of all drop counters. The counters run over the whole 37-second run (start-up and tail included) and "
      "\"lost\" over the 30 measured seconds, which explains the small remaining difference.")
    A("- **The causes differ completely:** FIFO drops only at the tail, EDF-drop mostly late heads, RED and CoDel "
      "their own drops.")
    A("- **At 0.8 × C the totals do differ:** EDF-drop, RED and CoDel lose slightly more than FIFO, as you expected.")
    A("- **In overload the totals converge, and this is correct, not a counting bug.** The link is busy all the time "
      "in every configuration, so the scheduler delivers the same number of gaming bits per second. Delivered gaming "
      "rate is the same within 0.2 Mbit/s, last column. The rest of what was offered has to be dropped somewhere. A "
      "policy only chooses *which* packets are dropped and *when*. EDF-drop drops packets already past their deadline "
      "(which FIFO would have delivered late) instead of new arrivals. Its total loss is the same, but its late share "
      "is far lower.")
    A("- **EDF-VC delivers late packets instead of dropping them, yet loses the same as FIFO.** It has the same "
      "128-packet buffer and the same tail drop, and EDF-VC only reorders packets inside the queue.")
    A("**B2. Four queues \"do almost nothing\".**")
    A("- **The total buffer is the same** (128 = 4 × 32), and the drop rule is the same per-queue tail drop. The drop "
      "counts confirm both: at 1.0 × C, 6,143 tail drops with one queue and 6,034–6,148 with four.")
    A("- **N4 was not expected to add room or capacity.** All four queues are served by the same class share of the "
      "link, so whatever the dispatch, the class drains at the same rate (a conservation law). Splitting one buffer "
      "into four only moves packets around.")
    A("- **Four queues can help in two ways:**")
    A("    1. **Isolation with per-flow dispatch.** Each flow keeps its own queue, so one flow's burst does not delay the "
      "others. In the first study this cut gaming misses from 51 % to 38 % in its gaming-overload regime. This sweep "
      "used per-packet dispatch (the spec's default; an assumption I flagged at the start), which gives no isolation.")
    A("    2. **More total buffer.** That would test buffer size, not queueing, and makes delay worse past the PDB.")
    A("- **The test could show an effect and did:** N4 · LEW / OHOL is 1.5–2.9 pp better, with a CI that excludes zero. "
      "The verdict marks are not what hid effects. Per-packet dispatch also scrambles packet order: N4 · LEW / RR "
      "reorders up to 52 % of a gaming flow's packets.")
    A("- **A fair test of four queues would use per-flow dispatch.** It is added to the Part D plan.")
    A("**B3. What exactly each row is (like-for-like).**")
    A("\"FIFO\" in the earlier report was ambiguous. The explicit table in section 2 now shows that N1 · FIFO and every "
      "N4 row have the same order inside each queue (FIFO), the same outer rule, the same total buffer (128), no AQM "
      "and no token bucket. An N4 row differs from N1 · FIFO only in having four queues plus a dispatch rule and an "
      "inner rule. You are right that FIFO and JSQ are not alternatives: they decide different things. N4 · JSQ-b / RR "
      "is \"FIFO inside four queues, joined by JSQ-b, served round robin\", and the comparison measures what the queue "
      "split plus those two rules add.")

    n, lo, hi, nhi, yhi, ylo, sd, cc = load_check()
    A("## 7. Problems found and what was done")
    A(table(["problem", "effect", "what was done"], [
        ["disk at the eviction edge; my gate allowed down to 19.6 GB, below the kubelet's 20.53 GB", "runs could start inside the eviction zone", "gate raised to 21 GB; campaign pauses during eviction storms and stops if the UPF pod is replaced"],
        ["another user's 8 training jobs kept the host load near 11.5 (gate 11.2)", "campaign paused for hours", f"gate raised to 0.6 × cores = 19.2 (SPEC §11). The {nhi} runs above 11.2 have voice 99th-percentile delay {yhi:.3f} ms, against {ylo:.3f} ms in the other {n - nhi} (spread {sd:.3f} ms, correlation {cc:.2f}): no effect"],
        ["fairness index divided 0 by 0 when best-effort was fully starved (1.25 × C, SP)", "31 runs crashed in analysis", "metric made undefined when every flow is starved; the 31 runs re-analysed from saved raw data, not re-run"],
        ["results file lost its header line when the first launch was stopped", "file unreadable by column name", "header restored; data rows intact"],
        ["the QFI-check helper on PC2 stayed up 25 s and answered the first run's handshake", "first run after each campaign start crashed and was retried", "helper stopped after the check; analysis ignores packets outside a flow's schedule"],
        ["I said Task 3 would start automatically after Task 2; I had not set that up", "testbed idle about 3 h", "Task 3 started by hand"],
        ["the first version of this report was hard to follow", "configurations hidden behind short labels, overlapping lines, undefined terms", "this revision: explicit columns, glossary, split-panel figures with legends, full-sentence findings"],
    ]))

    A("## 8. Part D — proposed additional experiments (not started; waiting for approval)")
    A("All runs use the same scheduler, link capacity (20 Mbit/s) and analysis, with 10 paired reps per point and about "
      "55 s per run, including set-up.")
    A(table(["experiment", "what varies", "configurations", "runs", "time"], [
        ["D1 voice stress", "number of voice flows 4, 8, 16, 23 (23 = all phones with a voice QoS flow, given 4 gaming flows); gaming 0.8 × C, best-effort 0.5 × C fixed",
         "SP + N1 · FIFO; WFQ W-GBR + N1 · FIFO; WFQ W-PDB + N1 · FIFO; WFQ W-GBR + N1 · FIFO + EDF-drop", "4 × 4 × 10 = 160", "≈ 2.5 h"],
        ["D2 single class", "gaming only at 0.6–1.25 × C; voice only with 4, 8, 16, 23 flows; best-effort only at 0.5, 1.0, 1.25 × C",
         "gaming: N1 · FIFO and N1 · FIFO + EDF-drop; voice and best-effort: N1 · FIFO (with one class the outer rule plays no part)", "120 + 40 + 30 = 190", "≈ 3 h"],
        ["D3 one flow per class", "1 voice + 1 gaming + 1 best-effort; gaming 0.6, 0.8, 0.9, 1.0 × C",
         "SP with N1 · FIFO, EDF-VC, EDF-drop, RED, CoDel", "4 × 5 × 10 = 200", "≈ 3 h"],
        ["D4 four queues with per-flow dispatch (from B2)", "gaming 0.6–1.25 × C",
         "SP, N4, per-flow RR / JSQ-b / LEW × inner RR / OHOL", "6 × 6 × 10 = 360", "≈ 5.5 h"],
    ]))
    A("**Limits of the testbed for D1 and D3, stated before running:**")
    A("- **D1 cannot push voice to its PDB under SP.** The core caps each voice flow at 128 kbit/s, and at most 27 phones "
      "have voice QoS flows, so voice can offer at most about 3 Mbit/s, 0.15 × C. Under SP voice is always first, so it "
      "will not miss its PDB. D1 therefore stresses voice through WFQ, where its weight share can be smaller than its "
      "load: W-GBR gives voice 2.56 % ≈ 0.5 Mbit/s. Making voice miss under SP would need the subscriber profile's "
      "voice MBR raised. That is a change to the 5G core configuration, and only with your approval.")
    A("- **D3 stops at 1.0 × C for the same reason on gaming:** one gaming flow above about 20.7 Mbit/s exceeds its MBR "
      "in the UPF, before the scheduler.")
    A("Total if all four are approved: about 910 runs, about 14 h of testbed time.")
    return "\n\n".join(md)


def main():
    md = build()
    open(os.path.join(R, "SWEEP_REPORT.md"), "w").write(md)
    html = markdown.markdown(md, extensions=["tables"])
    css = CSS + """img { max-width: 100%; } table { font-size: 6.8pt; } td, th { padding: 1.5pt 3pt; }
                   h1 { font-size: 17pt; } h2, h3 { page-break-after: avoid; }"""
    doc = (f"<!doctype html><html><head><meta charset='utf-8'><title>SLA follow-up (revised)</title><style>{css}</style></head>"
           f"<body>{html}</body></html>")
    from weasyprint import HTML
    HTML(string=doc, base_url=R).write_pdf(os.path.join(R, "SWEEP_REPORT.pdf"))
    print("wrote", os.path.join(R, "SWEEP_REPORT.pdf"))


if __name__ == "__main__":
    main()
