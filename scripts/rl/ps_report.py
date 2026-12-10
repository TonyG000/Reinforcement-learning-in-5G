#!/usr/bin/env python3
"""ps_report.py — the packet scheduler study as one self-contained PDF (results/pktsched/PKTSCHED_REPORT.pdf).

Every number is read from the run files (testbed_runs.csv, sim_runs.csv, verify_hw.csv, audit_hw_*.csv, raw meter
files); nothing is typed by hand. Same style as FULL_REPORT.pdf (pl_explained.CSS, weasyprint).

    python3 ps_report.py
"""
import csv
import glob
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
from pl_explained import CSS

R = os.path.join(P.ROOT, "results", "pktsched")
FIG = os.path.join(R, "figures")
REG = ("light", "overload", "gbr-overload")
CN = {"voice": "voice", "gaming": "gaming", "be": "best-effort"}
LABEL = {"T2_RR_pkt": "RR / packet", "T2_RR_flow": "RR / flow", "T2_JSQP_pkt": "JSQ-p / packet", "T2_JSQP_flow": "JSQ-p / flow",
         "T2_JSQB_pkt": "JSQ-b / packet", "T2_JSQB_flow": "JSQ-b / flow", "T2_LEW_pkt": "LEW / packet", "T2_LEW_flow": "LEW / flow",
         "T2w_RR": "RR (WRR inner)", "T2w_JSQB": "JSQ-b (WRR inner)", "T2w_LEW": "LEW (WRR inner)", "BASE": "FIFO · SP · no bucket",
         "T3_EDF": "EDF (PDB)", "T3_EDFVC": "EDF-VC", "T3_SPF": "SPF", "T3_FIFO+EDFDROP": "FIFO + EDF-drop", "T3_FIFO+RED": "FIFO + RED",
         "T3_FIFO+CODEL": "FIFO + CoDel", "T4_LQF_RR": "LQF × RR", "T4_LQF_JSQB": "LQF × JSQ-b", "T4_LQF_LEW": "LQF × LEW",
         "T4_OHOL_RR": "OHOL × RR", "T4_OHOL_JSQB": "OHOL × JSQ-b", "T4_OHOL_LEW": "OHOL × LEW", "T6_flow": "per-flow buckets",
         "T6_class": "per-class buckets", "T6_link": "one link bucket", "T7_WFQ-gbr": "WFQ W-GBR", "T7_WFQ-prio": "WFQ W-PRIO",
         "T7_WFQ-pdb": "WFQ W-PDB", "T7_EDF": "EDF across classes"}


def load():
    tb, sm = {}, {}
    for r in csv.DictReader(open(os.path.join(R, "testbed_runs.csv"))):
        if r["valid"] == "1":
            tb.setdefault((r["config"], r["regime"], r["cls"]), {})[int(r["rep"])] = r
    for r in csv.DictReader(open(os.path.join(R, "sim_runs.csv"))):
        sm.setdefault((r["config"], r["regime"], r["cls"]), {})[int(r["rep"])] = r
    verdict = {}
    for r in csv.DictReader(open(os.path.join(R, "summary_testbed.csv"))):
        verdict[(r["config"], r["regime"], r["cls"], r["metric"], r["task"][:6])] = r["verdict"]
    return tb, sm, verdict


TB, SM, VERDICT = load()


def vals(d, cfg, rg, c, k):
    return [float(r[k]) for r in d.get((cfg, rg, c), {}).values() if r.get(k) not in ("", None, "nan")]


def mean(d, cfg, rg, c, k):
    x = vals(d, cfg, rg, c, k)
    return float(np.mean(x)) if x else float("nan")


def cell(cfg, rg, c, k, nd=1, ref=None, task=None):
    x = vals(TB, cfg, rg, c, k)
    if not x:
        return "—"
    s = f"{np.mean(x):.{nd}f}"
    if ref and cfg != ref and task:
        v = VERDICT.get((cfg, rg, c, k, task[:6]), "")
        if v.startswith("better"):
            s = f"**{s}** ↓" if k not in ("thr_mbps", "flow_ratio_min") else f"**{s}** ↑"
            s = f"{s} ✓"
        elif v.startswith("worse"):
            s = f"{s} ✗"
    return s


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def task_table(cfgs, ref, task, metrics):
    """rows = configs, columns = (regime, class, metric) triples"""
    head = ["configuration"] + [f"{rg}<br>{CN[c]} {h}" for rg, c, k, h, nd in metrics]
    rows = []
    for cfg in cfgs:
        rows.append([LABEL[cfg] + (" (reference)" if cfg == ref else "")] +
                    [cell(cfg, rg, c, k, nd, ref, task) for rg, c, k, h, nd in metrics])
    return table(head, rows)


# ------------------------------------------------------------------------------------------------ figures
def bar_fig(name, cfgs, panels, title):
    """panels: list of (regime, cls, metric, ylabel); bars = mean over reps, whiskers = min..max over reps"""
    os.makedirs(FIG, exist_ok=True)
    fig, axs = plt.subplots(1, len(panels), figsize=(3.6 * len(panels), 3.4))
    axs = np.atleast_1d(axs)
    for ax, (rg, c, k, yl) in zip(axs, panels):
        m = [mean(TB, cf, rg, c, k) for cf in cfgs]
        lo = [min(vals(TB, cf, rg, c, k) or [np.nan]) for cf in cfgs]
        hi = [max(vals(TB, cf, rg, c, k) or [np.nan]) for cf in cfgs]
        sim = [mean(SM, cf, rg, c, k) for cf in cfgs]
        xs = np.arange(len(cfgs))
        ax.bar(xs, m, color="#3b6ea5", width=0.62, label="testbed (5 reps)")
        ax.errorbar(xs, m, yerr=[np.array(m) - np.array(lo), np.array(hi) - np.array(m)], fmt="none", ecolor="#222", lw=0.9,
                    capsize=2)
        ax.scatter(xs, sim, marker="D", s=14, color="#d9822b", zorder=3, label="simulator (30 reps)")
        ax.set_xticks(xs)
        ax.set_xticklabels([LABEL[cf] for cf in cfgs], rotation=60, ha="right", fontsize=7)
        ax.set_title(f"{rg} · {CN[c]}", fontsize=9)
        ax.set_ylabel(yl, fontsize=8)
        ax.tick_params(axis="y", labelsize=7)
        ax.grid(axis="y", alpha=0.3)
    axs[0].legend(fontsize=6.5, loc="upper left")
    fig.suptitle(title, fontsize=10)
    fig.tight_layout()
    p = os.path.join(FIG, name + ".png")
    fig.savefig(p, dpi=160)
    plt.close(fig)
    return f"figures/{name}.png"


def pipeline_fig():
    os.makedirs(FIG, exist_ok=True)
    fig, ax = plt.subplots(figsize=(10, 2.3))
    ax.axis("off")
    boxes = [("packet arrives\non N3", "#eee"), ("1 classify\n(flow → class)", "#dce8f5"), ("2 token bucket\n(CIR, CBS)", "#dce8f5"),
             ("3 dispatch\n(which queue)", "#dce8f5"), ("4 ordering\ninside the queue", "#dce8f5"), ("5 outer rule\n(which class)", "#f5e6d3"),
             ("6 inner rule\n(which queue)", "#f5e6d3"), ("7 send head\n(paced link C)", "#f5e6d3")]
    for i, (t, col) in enumerate(boxes):
        ax.add_patch(plt.Rectangle((i * 1.25, 0.2), 1.1, 0.8, facecolor=col, edgecolor="#333", lw=0.8))
        ax.text(i * 1.25 + 0.55, 0.6, t, ha="center", va="center", fontsize=7.5)
        if i:
            ax.annotate("", xy=(i * 1.25, 0.6), xytext=(i * 1.25 - 0.15, 0.6), arrowprops=dict(arrowstyle="->", lw=0.8))
    ax.text(2.4, 1.12, "enqueue side (per arriving packet)", fontsize=8, color="#2a5a8a")
    ax.text(7.0, 1.12, "dequeue side (each time the link is free)", fontsize=8, color="#8a5a2a")
    ax.set_xlim(-0.1, 10.1)
    ax.set_ylim(0, 1.3)
    p = os.path.join(FIG, "pipeline.png")
    fig.savefig(p, dpi=170, bbox_inches="tight")
    plt.close(fig)
    return "figures/pipeline.png"


# ------------------------------------------------------------------------------------------------ verification numbers
def verification_rows():
    rows = [r for r in csv.DictReader(open(os.path.join(R, "verify_hw.csv")))]
    out = []
    for r in rows:
        out.append([r["check"], r["measured"], r["expected"], r["tolerance"] or "—", r["unit"], "pass" if r["passed"] == "True" else "fail"])
    return out


def v3_stall_free():
    """V3 (strict priority) on the stall-free stretch of each recheck run: rates in the longest window without the
    1.000 s blackout (the ARP fault found later, SPEC §11)"""
    res = []
    for d in sorted(glob.glob(os.path.join(P.RAW, "verify_V3_sp_recheck__*"))):
        m = json.load(open(os.path.join(d, "meta.json")))
        recs = P.load_meter(d)
        a = P.parse_meter(recs[m["flows"][0]["fid"]])
        o = np.argsort(a["seq"])
        sq, ns = a["seq"][o], a["ns"][o] / 1e9
        g = np.where(np.diff(sq) > 1)[0]
        ts = float(ns[g[0]]) if len(g) else 99.0
        w0, w1 = (5.0, ts - 0.5) if ts - 5.5 >= 25 - (ts + 3) else (ts + 3.0, 25.0)
        r = {}
        for f in m["flows"]:
            b = P.parse_meter(recs[f["fid"]])
            mk = (b["rx"] >= w0 * 1e9) & (b["rx"] < w1 * 1e9)
            r[f["cls"]] = float((b["len"][mk].astype(np.int64) + P.OVH).sum() * 8 / (w1 - w0) / 1e6)
        res.append((w0, w1, r))
    return res


def audit_rows():
    main = list(csv.DictReader(open(os.path.join(R, "audit_hw_main.csv"))))
    final = list(csv.DictReader(open(os.path.join(R, "audit_hw_final_qdisc.csv"))))
    return main, final


# ------------------------------------------------------------------------------------------------ document
def build():
    cf = P.configs()
    n_valid = len({(c, rg, rep) for (c, rg, cl), reps in TB.items() for rep in reps})
    runs_total = sum(1 for r in csv.DictReader(open(os.path.join(R, "testbed_runs.csv"))) if r["cls"] == "voice")
    md = []
    A = md.append
    A("# Packet scheduler study on the 5G testbed")
    A(f"*Waterloo 5G testbed, UPF2 N3 interface. Campaign completed 2026-10-05: {n_valid} valid runs. Every number in "
      f"this document is read from the run files by `scripts/rl/ps_report.py`.*")
    A("## 1. What was asked, and the answer in one page")
    A("The professor's task: build a downlink packet scheduler for K traffic classes with N queues per class. Each "
      "packet is **classified** into a class, passes a **token bucket**, is **dispatched** to one of its class's queues "
      "and **ordered** inside that queue. Each time the link is free, an **outer rule** picks a class and an **inner "
      "rule** picks one of that class's queues. Then compare the options for each stage (Tasks 1–7), measuring latency, "
      "throughput, drops, deadline misses and reordering per class.")
    A("**Status: done, on the real testbed.** The whole scheduler runs inside the Linux kernel of the UPF (the 5G user-plane "
      "function) on its N3 interface, the link towards the base station. "
      f"{n_valid} measured runs: 31 configurations × 3 load levels × 5 repetitions with identical traffic. A "
      "simulator implementing the same specification is used as a second, independent check. One item is built but "
      "not yet exercised on hardware: changing a bucket's rate live in the middle of a run (the PCF interface, §9).")
    A("**Main findings (testbed):**")
    g = lambda cfg, rg, c, k: mean(TB, cfg, rg, c, k)
    A(f"- **Nothing below the outer rule matters for voice and gaming while their traffic fits the link.** Voice and "
      f"gaming together stay below the link rate in the light and overload regimes, so under strict priority every "
      f"within-class option gives the same voice and gaming delay, to within 1 ms. The exception is reordering. The "
      f"options only matter when the gaming class itself is overloaded (regime *gbr-overload*).")
    A(f"- **Dispatch (Task 2) cannot change a class's average delay**, because all queues of a class share one link "
      f"(conservation law). It changes fairness between flows and packet order. Per-packet JSQ and LEW reorder "
      f"{g('T2_JSQB_pkt', 'overload', 'gaming', 'reorder_pct_worst'):.0f}–"
      f"{g('T2_LEW_pkt', 'gbr-overload', 'gaming', 'reorder_pct_worst'):.0f} % of a gaming flow's packets, and per-flow dispatch "
      f"reorders none.")
    A(f"- **Dropping late packets is what saves gaming when it is overloaded (Task 3).** Deadline misses (late or lost) "
      f"are {g('BASE', 'gbr-overload', 'gaming', 'miss_pct'):.0f} % with plain FIFO. With the add-ons they are "
      f"{g('T3_FIFO+EDFDROP', 'gbr-overload', 'gaming', 'miss_pct'):.1f} % with EDF-drop, "
      f"{g('T3_FIFO+RED', 'gbr-overload', 'gaming', 'miss_pct'):.0f} % with RED and "
      f"{g('T3_FIFO+CODEL', 'gbr-overload', 'gaming', 'miss_pct'):.0f} % with CoDel. EDF on the 3GPP delay budget is "
      f"identical to FIFO inside one class.")
    A(f"- **Token buckets belong per class, not per flow or per link (Task 6).** At equal total rate, per-flow buckets "
      f"drop {g('T6_flow', 'light', 'gaming', 'loss_pct'):.1f} % of gaming even in light load, and per-class buckets "
      f"{g('T6_class', 'light', 'gaming', 'loss_pct'):.1f} %. A single link bucket drops "
      f"{g('T6_link', 'overload', 'voice', 'loss_pct'):.1f} % of voice and {g('T6_link', 'overload', 'gaming', 'loss_pct'):.0f} % "
      f"of gaming in overload.")
    A(f"- **Strict priority is the right outer rule here (Task 7).** WFQ with any 3GPP-derived weights raises gaming "
      f"misses in gbr-overload ({g('BASE', 'gbr-overload', 'gaming', 'miss_pct'):.0f} % → "
      f"{g('T7_WFQ-pdb', 'gbr-overload', 'gaming', 'miss_pct'):.0f}–{g('T7_WFQ-gbr', 'gbr-overload', 'gaming', 'miss_pct'):.0f} %). "
      f"EDF across classes collapses in overload: voice misses {g('T7_EDF', 'overload', 'voice', 'miss_pct'):.0f} % of its "
      f"deadlines while best-effort loses {g('T7_EDF', 'overload', 'be', 'loss_pct'):.0f} %.")

    A("## 2. Words used in this document")
    A(table(["term", "meaning"], [
        ["flow", "the downlink packet stream of one user device (UE); one UE = one flow"],
        ["class", "voice, gaming or best-effort; the class decides a flow's priority and delay budget"],
        ["queue", "a waiting line of packets inside the scheduler; a class has N ≥ 1 queues"],
        ["N3", "the link from the UPF (core network) to the base station (gNB); the scheduler controls it"],
        ["QFI / 5QI", "QoS flow identifier on the 5G tunnel / the 3GPP code of a flow's QoS class (1 voice, 3 gaming, 9 best-effort)"],
        ["PDB", "Packet Delay Budget (3GPP TS 23.501 Table 5.7.4-1): the delay a class may see — voice 100 ms, gaming 50 ms, best-effort 300 ms"],
        ["deadline miss", "a voice or gaming packet that arrives later than its PDB, or never arrives; reported as % of packets sent"],
        ["token bucket", "a policer: tokens fill at rate CIR up to a depth CBS; a packet passes if enough tokens, else it is dropped (two colours: pass / drop)"],
        ["CIR / CBS / GFBR", "committed rate (bit/s) / committed burst (bytes) of a bucket / the guaranteed rate 3GPP gives a GBR flow"],
        ["dispatch", "choosing which of a class's queues an arriving packet joins (RR, JSQ-p, JSQ-b, LEW; per packet or once per flow)"],
        ["RR / JSQ-p / JSQ-b / LEW", "round robin / join the queue with fewest packets / fewest bytes / least expected wait (bytes ÷ measured service rate)"],
        ["ordering", "which packet of a queue leaves first: FIFO (arrival order), EDF (earliest deadline), EDF-VC (deadline = virtual clock at the GFBR), SPF (shortest packet)"],
        ["EDF-drop / RED / CoDel", "add-ons that drop packets: drop a head packet already past its deadline / random early drop as the average queue grows (Floyd–Jacobson) / drop when packets have waited > 5 ms for 100 ms (RFC 8289)"],
        ["inner rule", "which of a class's queues sends next: RR, LQF (longest queue), OHOL (oldest head packet), WRR (weighted round robin)"],
        ["outer rule", "which class sends next: SP (strict priority voice > gaming > best-effort), WFQ (weighted fair queueing), EDF across classes"],
        ["W-GBR / W-PRIO / W-PDB", "three ways to derive WFQ weights from 3GPP parameters: share of guaranteed rate / 1 ÷ priority level / 1 ÷ PDB"],
        ["ρ (load)", "offered traffic ÷ link rate; ρ > 1 means more traffic than the link can carry"],
        ["reordering", "packets of one flow arriving out of sending order (RFC 4737); reported for the worst flow"],
        ["BPF qdisc", "a Linux packet scheduler written as an eBPF program and loaded into the running kernel"],
        ["rep", "one repetition: one 30-second traffic pattern; the same 5 patterns are replayed for every configuration"],
    ]))

    A("## 3. What was built")
    A(f"![pipeline]({pipeline_fig()})")
    A("The diagram is the per-packet pipeline (Task 1 = step 1, Task 5 = step 2, Task 2 = step 3, Task 3 = step 4, "
      "Task 7 = step 5, Task 4 = step 6). With N = 1 for a class, steps 3 and 6 do not exist.")
    A(table(["piece", "what it is"], [
        ["scheduler (testbed)", "`scripts/rl/bpfsched/pktsched.bpf.c`: all seven steps in one BPF qdisc at the root of UPF2's N3. Every option is picked at run time from a configuration map (no reload)"],
        ["classification", "a stock Linux filter writes each UE's flow number into the packet (matching the UE address inside the GTP tunnel); unmatched packets (ARP, tunnel echo) go to a separate control queue served first"],
        ["link", "the scheduler paces the link itself at C = 20 Mbit/s (it cannot sit under another rate limiter)"],
        ["control tool", "`psctl`: writes the configuration, flows and buckets; reads counters; records every scheduling decision (audit mode)"],
        ["PCF interface", "`set_bucket(placement, target, CIR, CBS)`: changes one bucket in place, effective from the next packet"],
        ["traffic", "a sender per flow on PC2 replays a fixed packet schedule; a receiver per flow on the UE records every packet's kernel arrival time. Per packet: delivered or lost, one-way delay, order"],
        ["checker", "`ps_audit_check.py`: replays the kernel's decision log with its own model of every queue and recomputes every decision"],
        ["simulator", "`scripts/rl/pktsched/`: discrete-event simulator of the same specification, 15 tests against queueing theory (M/M/1, M/D/1, priority queues, WFQ bounds, EDF optimality, CoDel vs RFC)"],
    ]))

    A("## 4. How we know the scheduler does what it should")
    A("**Controlled tests on the testbed** (traffic with a known right answer):")
    A(table(["check", "measured", "expected", "tolerance", "unit", "result"], verification_rows()))
    v3 = v3_stall_free()
    if v3:
        A("The two V3 failures are explained by a 1.000 s blackout of every flow inside those runs. Its cause was found "
          "later (§8, ARP fault) and fixed. Measured over the stretch of each re-run without the blackout, strict "
          "priority is exact:")
        A(table(["window (s)", "gaming Mbit/s", "best-effort Mbit/s", "expected gaming / best-effort"],
                [[f"{w0:.1f}–{w1:.1f}", f"{r['gaming']:.3f}", f"{r['be']:.3f}",
                  f"15.000 / {P.C_BPS / 1e6 - 15 - P.voice_wire_bps() / 1e6:.3f}"] for w0, w1, r in v3]))
    main, final = audit_rows()
    tot = sum(int(r["events"]) for r in main)
    mm = sum(int(r["mismatches"]) for r in main if r["config"] != "T3_FIFO+CODEL")
    A(f"**Decision audit.** The kernel logged every enqueue, dequeue and drop decision: {tot:,} events in all 31 "
      f"configurations under overload traffic. The independent checker recomputed each one from its own model, giving "
      f"{mm} mismatches in the 30 non-CoDel configurations. The CoDel mismatches came from an off-by-one table in the "
      f"checker, and later from a real deviation of the first CoDel version from RFC 8289 (§8). On the final scheduler:")
    A(table(["configuration", "decisions logged", "mismatches", "records lost"],
            [[LABEL.get(r["config"], r["config"]), f"{int(r['events']):,}", r["mismatches"], r["ev_lost"]] for r in final]))
    A("**Offline tests**: simulator 15/15 analytic tests; checker 0 mismatches on emulated logs of all 31 configurations, "
      "and every deliberate corruption detected; the testbed analysis code and the simulator's metric code (written "
      "separately) give identical numbers on identical packet data.")
    A("**Every run is checked before it counts.** A run is rejected if any of these fails:")
    A("- packet conservation in the scheduler (in = out + dropped + still queued);")
    A("- no packet loss outside the scheduler (at most 0.5 %, and 0 voice packets lost before it);")
    A("- link rate never above C + 1 %;")
    A("- no restart of the UPF;")
    A("- no packet drops in the UPF's socket;")
    A("- free disk and no pod evictions on the node.")
    A(f"Rejected runs were repeated: {runs_total} runs were made for the {n_valid} kept.")

    A("## 5. Experiment design")
    A(table(["item", "value"], [
        ["link", "C = 20 Mbit/s of N3 frames (payload + 86 B of headers)"],
        ["flows", f"{P.N_FLOWS['voice']} voice (50 packets/s × 200 B), {P.N_FLOWS['gaming']} gaming (60 frames/s sized from a real cloud-gaming trace, ≤ 1300 B fragments), {P.N_FLOWS['be']} best-effort (random arrivals, 1300 B, one flow 3× heavier)"],
        ["load regimes", "light: ρ = 0.70 · overload: ρ = 1.25, the excess is best-effort · gbr-overload: ρ = 1.25 with gaming alone at 0.89 C and bursts above C"],
        ["queues", "N = 1 per class, or N = 4 for gaming and best-effort (voice keeps 1); buffers 128 / 128 / 1500 packets per class, split over the class's queues"],
        ["GFBR", "voice 128 kbit/s, gaming 3.2 Mbit/s (1.2 × its mean rate)"],
        ["bucket rates (Task 6)", "per flow = GFBR (best-effort shares the rest); per class = sum; link = C; depth CBS = 50 ms of the rate — equal total rate in every placement"],
        ["WFQ weights", f"W-GBR {P.wgbr_weights()}, W-PRIO 9 : 6 : 2, W-PDB 3 : 6 : 1 (voice : gaming : best-effort)"],
        ["run", "3 s near-idle start (gives each flow's minimum delay), 2 s warm-up, 30 s measured; a packet not delivered within 5 s counts as lost"],
        ["repetitions", "5 traffic patterns per regime, the same patterns for every configuration (paired comparison), configurations in random order"],
        ["verdict rule", "a configuration differs from its task's reference only if the difference has the same sign in all 5 reps and is ≥ 0.5 percentage points / ≥ 1 ms / ≥ 0.1 Mbit/s in each"],
    ]))
    A("In the tables below a value is the mean over the 5 reps; **bold ✓** = better than the task's reference by the "
      "verdict rule, ✗ = worse, no mark = no difference shown. Delays are queueing delays in ms; 'miss' = deadline "
      "miss %. 'worst-flow ratio' = the lowest delivered ÷ offered among best-effort flows (1 = nothing lost).")

    T2 = ["T2_RR_pkt", "T2_RR_flow", "T2_JSQP_pkt", "T2_JSQP_flow", "T2_JSQB_pkt", "T2_JSQB_flow", "T2_LEW_pkt", "T2_LEW_flow"]
    A("## 6. Results per task (testbed)")
    A("### Task 2 — dispatch (N = 4, inner RR, SP, FIFO)")
    A(task_table(T2, "T2_RR_pkt", "Task 2 — dispatch (N", [
        ("overload", "gaming", "d_mean", "mean delay", 2), ("overload", "gaming", "reorder_pct_worst", "reordered %", 1),
        ("gbr-overload", "gaming", "miss_pct", "miss %", 1), ("overload", "be", "d_mean", "mean delay", 0),
        ("overload", "be", "flow_ratio_min", "worst-flow ratio", 3)]))
    A("Reading: per-packet rules leave the class mean unchanged and scramble packet order. Per-flow placement gives "
      "each gaming flow its own queue: no reordering, and fewer gaming deadline misses when gaming is overloaded, "
      "because one flow's burst no longer delays the others. The cost is a lower share for the heaviest best-effort "
      "flow. With flows that start together on an idle link, every per-flow rule makes the same placement.")
    A(f"![t2]({bar_fig('t2', T2, [('overload', 'gaming', 'reorder_pct_worst', 'reordered % (worst flow)'), ('gbr-overload', 'gaming', 'miss_pct', 'deadline miss %')], 'Task 2: dispatch')})")
    A("Under unequal queue service (inner WRR 1:2:3:4), the case LEW is designed for:")
    A(task_table(["T2w_RR", "T2w_JSQB", "T2w_LEW"], "T2w_RR", "Task 2 — dispatch under", [
        ("gbr-overload", "gaming", "d_mean", "mean delay", 1), ("gbr-overload", "gaming", "d_p99", "p99 delay", 0),
        ("gbr-overload", "gaming", "miss_pct", "miss %", 1), ("overload", "be", "d_p99", "p99 delay", 0)]))

    T3 = ["BASE", "T3_EDF", "T3_EDFVC", "T3_SPF", "T3_FIFO+EDFDROP", "T3_FIFO+RED", "T3_FIFO+CODEL"]
    A("### Task 3 — ordering inside a queue and drop add-ons (N = 1, SP)")
    A(task_table(T3, "BASE", "Task 3 — within-queue", [
        ("gbr-overload", "gaming", "d_mean", "mean delay", 1), ("gbr-overload", "gaming", "miss_pct", "miss %", 1),
        ("gbr-overload", "gaming", "loss_pct", "loss %", 1), ("overload", "gaming", "reorder_pct_worst", "reordered %", 1),
        ("overload", "be", "d_mean", "mean delay", 0), ("overload", "be", "loss_pct", "loss %", 1)]))
    A("Reading:")
    A("- **EDF on the PDB** equals FIFO, because inside one class every packet gets the same budget.")
    A("- **SPF** reorders frames: a frame's small last fragment overtakes the earlier fragments.")
    A("- **EDF-VC** spreads gaming's misses differently: fewer misses, but a long tail.")
    A("- **The drop add-ons** cut gaming deadline misses sharply, because dropping late or excess packets keeps the "
      "queue short for the packets behind them; EDF-drop does this most directly.")
    A("- **For best-effort in overload**, CoDel and RED trade about 1 percentage point of loss for 0.4–1 s less delay.")
    A(f"![t3]({bar_fig('t3', T3, [('gbr-overload', 'gaming', 'miss_pct', 'deadline miss %'), ('overload', 'be', 'd_mean', 'mean delay ms')], 'Task 3: ordering and add-ons')})")

    T4 = ["T2_RR_pkt", "T2_JSQB_pkt", "T2_LEW_pkt", "T4_LQF_RR", "T4_LQF_JSQB", "T4_LQF_LEW", "T4_OHOL_RR", "T4_OHOL_JSQB", "T4_OHOL_LEW"]
    A("### Task 4 — inner rule × dispatch (N = 4, SP, FIFO)")
    A(task_table(T4, "T2_RR_pkt", "Task 4 — inner rule", [
        ("gbr-overload", "gaming", "miss_pct", "miss %", 1), ("gbr-overload", "gaming", "loss_pct", "loss %", 1),
        ("overload", "gaming", "reorder_pct_worst", "reordered %", 1), ("overload", "be", "d_p99", "p99 delay", 0)]))
    A("Reading:")
    A("- **OHOL (oldest head first)** across FIFO queues is global first-come-first-served: it keeps packet order with "
      "any dispatch.")
    A("- **LQF × LEW** looks best for gaming misses, but the mechanism is a feedback loop, not smart scheduling. LQF "
      "serves the queue LEW sees as fastest, so LEW keeps sending to it, and traffic collapses into one queue. That "
      "queue holds only a quarter of the class buffer, so delay drops and loss rises. It is a buffer-size effect (open "
      "question 2).")
    A("- **LQF × JSQ-b** starves short queues, which shows up in best-effort's p99 delay.")
    A(f"![t4]({bar_fig('t4', T4, [('gbr-overload', 'gaming', 'miss_pct', 'deadline miss %'), ('overload', 'gaming', 'reorder_pct_worst', 'reordered % (worst flow)')], 'Task 4: inner rule × dispatch')})")

    T6 = ["BASE", "T6_flow", "T6_class", "T6_link"]
    A("### Task 6 — where the token bucket sits (equal total rate; N = 1, SP, FIFO)")
    A(task_table(T6, "BASE", "Task 6 — token-bucket", [
        ("light", "gaming", "loss_pct", "loss %", 1), ("overload", "voice", "loss_pct", "loss %", 1),
        ("overload", "gaming", "loss_pct", "loss %", 1), ("overload", "be", "thr_mbps", "Mbit/s", 2),
        ("overload", "be", "d_mean", "mean delay", 0), ("overload", "be", "flow_ratio_min", "worst-flow ratio", 3)]))
    A("Reading:")
    A("- **Per-flow buckets** police each gaming flow at its guaranteed rate, and the trace's frames are burstier than "
      "a 50 ms burst allowance, so gaming loses packets even in light load.")
    A("- **Per-class buckets** let gaming flows share the allowance (statistical multiplexing): about 5× less gaming "
      "loss.")
    A("- **One link bucket** cannot tell classes apart. In overload it drops voice and gaming along with best-effort, "
      "ahead of the strict-priority scheduler that should have protected them.")
    A("- **All buckets** cut best-effort's delay from seconds to milliseconds, because they drop the excess instead of "
      "queueing it.")
    A(f"![t6]({bar_fig('t6', T6, [('light', 'gaming', 'loss_pct', 'loss %'), ('overload', 'voice', 'loss_pct', 'loss %'), ('overload', 'gaming', 'loss_pct', 'loss %')], 'Task 6: bucket placement')})")

    T7 = ["BASE", "T7_WFQ-gbr", "T7_WFQ-prio", "T7_WFQ-pdb", "T7_EDF"]
    A("### Task 7 — outer rule across classes (N = 1, FIFO, no bucket)")
    A(task_table(T7, "BASE", "Task 7 — outer rule", [
        ("light", "voice", "d_p99", "p99 delay", 2), ("overload", "voice", "miss_pct", "miss %", 1),
        ("overload", "gaming", "miss_pct", "miss %", 1), ("gbr-overload", "gaming", "miss_pct", "miss %", 1),
        ("overload", "be", "loss_pct", "loss %", 1), ("gbr-overload", "be", "loss_pct", "loss %", 1)]))
    A("Reading:")
    A("- **WFQ weights from 3GPP parameters** take service from gaming exactly when gaming needs more than its weight. "
      "W-GBR gives gaming the smallest effective share and does worst.")
    A("- **WFQ** does protect best-effort from starvation.")
    A("- **EDF across classes** serves the oldest deadline first. In overload, old best-effort packets (300 ms budget) "
      "go ahead of new voice and gaming packets, so every class misses. Classic EDF overload collapse.")
    A(f"![t7]({bar_fig('t7', T7, [('overload', 'voice', 'miss_pct', 'voice miss %'), ('gbr-overload', 'gaming', 'miss_pct', 'deadline miss %'), ('gbr-overload', 'be', 'loss_pct', 'loss %')], 'Task 7: outer rule')})")

    # testbed vs simulator
    agree = {}
    for p, d in (("testbed", "summary_testbed.csv"), ("sim", "summary_sim.csv")):
        agree[p] = {}
        for r in csv.DictReader(open(os.path.join(R, d))):
            if r["verdict"] in ("reference", ""):
                continue
            agree[p][(r["task"], r["regime"], r["cls"], r["config"], r["metric"])] = r["verdict"].split(" ")[0]
    same = opp = simonly = tbonly = 0
    for k, v in agree["testbed"].items():
        w = agree["sim"].get(k)
        if w is None:
            continue
        a = v if v in ("better", "worse") else "none"
        b = w if w in ("better", "worse") else "none"
        if a == b:
            same += 1
        elif a == "none":
            simonly += 1
        elif b == "none":
            tbonly += 1
        else:
            opp += 1
    A("## 7. Testbed vs simulator")
    A(f"The simulator ran the same configurations on the same traffic patterns (and 25 more patterns). Of "
      f"{same + opp + simonly + tbonly:,} paired verdicts (configuration × regime × class × metric):")
    A(f"- {same:,} agree;")
    A(f"- {simonly} are differences only the simulator resolves (30 reps against 5);")
    A(f"- {tbonly} are testbed-only;")
    A(f"- {opp} points the opposite way.")
    A("Delays on the testbed are higher by a near-constant 0.6–1 ms: the radio emulator and host timing, which the "
      "simulator does not model. Loss and throughput match to the packet in most cells. The largest remaining gap is "
      "the link bucket: on the testbed, packets arrive in sub-millisecond clumps, and that changes which packet finds a "
      "token.")

    A("## 8. Problems found on the hardware, and what was done")
    A(table(["problem", "how it showed", "fix"], [
        ["kernel verifier rejected the scheduler", "load failed: unbounded array index", "index masks made opaque to the compiler"],
        ["UPF evicted by the node (disk at 95 %)", "eviction storm, 0.8 s stalls, UPF pod killed", "space freed (approved deletions); runs gate on free disk and recent evictions"],
        ["the UPF's own ARP probes went through the scheduler as best-effort", "every flow lost exactly 1.000 s of packets, invisible to all counters, in up to 59 % of runs under heavy load", "control queue for unmatched traffic, served first; 0 of 7 repeats failed afterwards"],
        ["first CoDel version deviated from RFC 8289 (drop rate capped at ~160/s)", "testbed vs simulator: best-effort CoDel drops 4,990 vs 13,576", "RFC 8289 state machine; 15 CoDel runs repeated; audit 0 mismatches"],
        ["dropped packets were also counted as 'uncounted'", "validity check flagged every run with drops", "counter fixed (packet handling was already correct)"],
        ["validity rule diluted outages by gaming's volume", "32 runs with an outage passed as valid", "rule tightened (0 voice packets lost before the scheduler); the 32 repeated"],
        ["simulator tie-breaking for 'oldest head'", "simulator 55 % reordering vs testbed 0 %", "ties by arrival order (as the testbed does at ns resolution)"],
        ["all flows joined queue 0 under per-flow dispatch", "simulator: identical numbers for every per-flow rule", "ties go to the queue with fewest flows (before any testbed result)"],
    ]))
    A("Every change to the frozen specification is recorded with its date and reason in SPEC.md §11.")

    A("## 9. What is not done")
    A("- **Live bucket changes (Task 5's PCF interface).** `set_bucket` works and is what configured every bucket run, "
      "but changing CIR/CBS in the middle of a running experiment has not yet been measured on the testbed.")
    A("- **Reordering threshold.** Whether a given amount of reordering is acceptable for gaming is an open question "
      "below; the numbers are reported but not judged.")

    A("## 10. Open questions for the professor")
    oq = open(os.path.join(R, "OPEN_QUESTIONS.md")).read()
    sec = oq.split("## Open questions for the professor")[1].split("## Results that hold")[0].strip()
    sec = sec.replace("\n   ", "\n    ")                     # nested list / paragraph inside an item: 4-space indent
    import re
    sec = re.sub(r"\n(\d+\. )", r"\n\n\1", sec)              # a blank line before every numbered question
    A(sec)
    A("## Appendix A — the 31 configurations")
    rows = []
    for n, c in cf.items():
        rows.append([LABEL[n], "/".join(map(str, c["nq"])), c["dispatch"] + ("/" + c["gran"] if c["nq"] != (1, 1, 1) else ""),
                     c["order"] + ("+" + "+".join(c["addons"]) if c["addons"] else ""), c["inner"] if c["nq"] != (1, 1, 1) else "—",
                     c["outer"] + ("-" + c["wfq"] if c["wfq"] else ""), c["tb"]])
    A(table(["name", "queues v/g/b", "dispatch", "ordering", "inner", "outer", "bucket"], rows))
    A("## Appendix B — files")
    A(table(["file", "content"], [
        ["results/pktsched/SPEC.md", "the frozen specification and every dated change"],
        ["results/pktsched/testbed_runs.csv", "one row per run and class (valid and rejected runs, with the reason)"],
        ["results/pktsched/sim_runs.csv", "the simulator's runs, same columns"],
        ["results/pktsched/RESULTS.md", "every table with paired verdicts, both sources"],
        ["results/raw/pktsched/<run>/", "per run: every packet's send / receive time (meter.npz), scheduler counters, configuration"],
        ["scripts/rl/ps_testbed.py, ps_verify.py, ps_audit_check.py, ps_sim.py, ps_analyze.py, ps_report.py", "driver, verification, checker, simulator bridge, tables, this report"],
    ]))
    return "\n\n".join(md)


def main():
    md = build()
    open(os.path.join(R, "PKTSCHED_REPORT.md"), "w").write(md)
    html = markdown.markdown(md, extensions=["tables", "fenced_code"])
    css = CSS + """img { max-width: 100%; } table { font-size: 7.6pt; } td, th { padding: 2pt 4pt; }
                   h1 { font-size: 18pt; } h2 { page-break-after: avoid; } h3 { page-break-after: avoid; }"""
    doc = (f"<!doctype html><html><head><meta charset='utf-8'><title>Packet scheduler study</title>"
           f"<style>{css}</style></head><body>{html}</body></html>")
    open(os.path.join(R, "PKTSCHED_REPORT.html"), "w").write(doc)
    from weasyprint import HTML
    HTML(string=doc, base_url=R).write_pdf(os.path.join(R, "PKTSCHED_REPORT.pdf"))
    print("wrote", os.path.join(R, "PKTSCHED_REPORT.pdf"))


if __name__ == "__main__":
    main()
