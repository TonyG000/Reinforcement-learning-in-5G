#!/usr/bin/env python3
"""E4 - the burst axis (A4) at a fixed mean rate.

Gaming load 0.8 (8 flows, 16 Mbit/s on the wire). Each gaming flow's frame sizes (payload bytes per frame after the
3 s pre-phase) are scaled around the flow's mean by k in {0.5, 1, 1.5, 2, 2.5}: F' = max(0, mean + k (F - mean)), then
rescaled so the flow's total bytes are unchanged, then cut again into <= 1300 B fragments. Phase: the trace's own random
frame phase per flow ("random") or all 8 flows shifted to send their frames at the same instants ("aligned").
Strict priority and WFQ (guaranteed-rate weights), 1 queue per class, arrival order, drop when full, no token bucket.

usage: nice -n 19 python3 e4_burst.py [--reps 1 2 ...]
"""
import argparse
import csv
import json
import os
import sys

import numpy as np

import common as Q

S, P = Q.S, Q.P
KS = (0.5, 1.0, 1.5, 2.0, 2.5)
PHASES = ("random", "aligned")
CFGS = {"SP": Q.SP_1PC, "WFQ": Q.WFQ_1PC}
SCN = "g0.80"
D = 0.050
L = Q.L_max_bits()
R_V = 4 * P.VOICE_PPS * P.wire(P.VOICE_PAY) * 8
R_SP = Q.C - R_V
R_WFQ = 0.88 * Q.C
BUF = S.buffers(20e6)["gaming"]


def sched_of(k, phase, rep):
    return Q.transform_gaming(S.schedule(SCN, rep), SCN, k=k, align=(phase == "aligned"))


def job(a):
    k, phase, rep, rule = a
    r = Q.run_sim(SCN, rep, CFGS[rule], sched=sched_of(k, phase, rep))
    r.pop("gaming_flows")
    r.update(k=k, phase=phase, rule=rule)
    return r


def tq_job(a):
    k, phase, rep = a
    sc = sched_of(k, phase, rep)
    tg, bg = Q.class_arrivals(sc, SCN, "gaming")
    tv, bv = Q.class_arrivals(sc, SCN, "voice")
    off, _ = Q.offered(sc, SCN)
    b_v = Q.b_of_R(tv, bv, R_V)
    b_sp, b_wfq = Q.b_of_R(tg, bg, R_SP), Q.b_of_R(tg, bg, R_WFQ)
    lim_sp, lim_wfq = D * R_SP - b_v - L, (D - L / Q.C) * R_WFQ
    fr = [len(x[1]) for f, s in zip(S.flows_of(SCN), sc) if f["cls"] == "gaming" for x in Q.frames_of(s["pkts"], P.PRE_S)]
    return dict(k=k, phase=phase, rep=rep, lam_g=off["gaming"], b_v=b_v, b_g_sp=b_sp, b_g_wfq=b_wfq,
                limit_sp=lim_sp, limit_wfq=lim_wfq, bound_sp_ms=1e3 * (b_v + b_sp + L) / R_SP,
                bound_wfq_ms=1e3 * (b_wfq / R_WFQ + L / Q.C), ok_sp=b_sp <= lim_sp, ok_wfq=b_wfq <= lim_wfq,
                backlog_pkts_sp=Q.max_backlog_pkts(tg, bg, R_SP), backlog_pkts_wfq=Q.max_backlog_pkts(tg, bg, R_WFQ),
                max_frame_pkts=max(fr), mean_frame_pkts=float(np.mean(fr)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, nargs="*", default=list(range(1, 11)))
    a = ap.parse_args()
    print("seeds:", a.reps)
    Q.log("E4 start")
    if SCN not in S.MAXFRAME:
        S.MAXFRAME[SCN] = S.max_frame_pkts(SCN, range(1, 11))
    tq = Q.pool_run(tq_job, [(k, ph, rep) for k in KS for ph in PHASES for rep in a.reps])
    tq.sort(key=lambda t: (t["phase"], t["k"], t["rep"]))
    pred = dict(
        burst_scaling="per gaming flow, frames after the pre-phase: F' = max(0, mean + k (F - mean)), rescaled to the "
                      "flow's original total bytes, re-cut into <= 1300 B payload fragments (tail < 64 B carried to the "
                      "next frame, as the generator does); aligned = each flow's frame times shifted back by its own "
                      "phase so all 8 flows send at the same instants",
        formulas={"SP": "misses = 0 if b_g(C - lam_v) <= D (C - lam_v) - b_v - L  (task: 0.96 Mbit)",
                  "WFQ": "misses = 0 if b_g(0.88 C) <= (D - L/C) 0.88 C  (task: 0.87 Mbit)",
                  "buffer": "no tail drop if the largest packet backlog of the class drained at R <= 88 packets"},
        assumptions=["the bound is a sufficient condition: below the limit misses must be 0 (no late packet; losses "
                     "only if the 88-packet buffer overflows); above it the theorem predicts nothing",
                     "the threshold reading ('misses exceed 1 % once b passes the limit') is the task's hypothesis, "
                     "not a consequence of the theorem"],
        points=tq,
        prediction=dict(theorem="no run with b <= limit has gaming misses > 1 %",
                        threshold_hypothesis="the burst at which mean gaming misses cross 1 % is near 0.96 Mbit (SP) "
                                             "and 0.87 Mbit (WFQ)"),
        pass_criteria=dict(theorem="zero runs with b <= limit and misses > 1 %",
                           threshold="crossing burst within a factor 2 of the limit (0.5x to 2x)"),
    )
    Q.save_prediction("E4", pred)
    for t in tq:
        print(f"{t['phase']:7s} k {t['k']:.1f} seed {t['rep']:2d}: b_g(C-lam_v) {t['b_g_sp'] / 1e6:7.3f} Mbit  b_g(17.6) "
              f"{t['b_g_wfq'] / 1e6:7.3f}  ok SP {t['ok_sp']}  ok WFQ {t['ok_wfq']}  max frame {t['max_frame_pkts']} pkts")
    res = Q.pool_run(job, [(k, ph, rep, rule) for k in KS for ph in PHASES for rep in a.reps for rule in CFGS])
    res.sort(key=lambda r: (r["rule"], r["phase"], r["k"], r["rep"]))
    with open(os.path.join(Q.OUT, "e4_runs.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(res[0]))
        w.writeheader()
        w.writerows(res)
    with open(os.path.join(Q.OUT, "e4_trace.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(tq[0]))
        w.writeheader()
        w.writerows(tq)
    analyse()
    Q.log("E4 done")


def analyse():
    res = Q.read_csv(os.path.join(Q.OUT, "e4_runs.csv"))
    tq = Q.read_csv(os.path.join(Q.OUT, "e4_trace.csv"))
    tm = {(t["k"], t["phase"], t["rep"]): t for t in tq}
    rows, out = [], dict(rules={})
    for rule in CFGS:
        bk = "b_g_sp" if rule == "SP" else "b_g_wfq"
        lk = "limit_sp" if rule == "SP" else "limit_wfq"
        runs = []
        for r in res:
            if r["rule"] != rule:
                continue
            t = tm[(r["k"], r["phase"], r["rep"])]
            runs.append(dict(k=r["k"], phase=r["phase"], rep=r["rep"], b=t[bk] / 1e6, limit=t[lk] / 1e6,
                             miss=r["gaming_miss_pct"], lost=r["gaming_lost_pct"], late=r["gaming_late_pct"],
                             max_ms=r["gaming_soj_max_all_ms"], voice_miss=r["voice_miss_pct"], be=r["be_tx"]))
        limit = float(np.mean([x["limit"] for x in runs]))
        bad = [x for x in runs if x["b"] <= x["limit"] and x["miss"] > 1.0]
        fails = [x["b"] for x in runs if x["miss"] > 1.0]
        oks = [x["b"] for x in runs if x["miss"] <= 1.0]
        # crossing of the mean misses (per k and phase) on the mean-burst axis
        grp = []
        for ph in PHASES:
            for k in KS:
                xx = [x for x in runs if x["k"] == k and x["phase"] == ph]
                grp.append(dict(rule=rule, phase=ph, k=k, b_mean=np.mean([x["b"] for x in xx]), b_median=np.median([x["b"] for x in xx]),
                                miss_mean=np.mean([x["miss"] for x in xx]), miss_ci=Q.mean_ci([x["miss"] for x in xx])[1],
                                lost_mean=np.mean([x["lost"] for x in xx]), late_mean=np.mean([x["late"] for x in xx]),
                                n_ok_pred=sum(x["b"] <= x["limit"] for x in xx), n_miss_le1=sum(x["miss"] <= 1 for x in xx),
                                voice_miss=np.mean([x["voice_miss"] for x in xx]), be=np.mean([x["be"] for x in xx])))
        rows += grp
        cross = {}
        for ph in PHASES:
            gg = sorted([g for g in grp if g["phase"] == ph], key=lambda g: g["b_mean"])
            c = float("nan")
            for g0, g1 in zip(gg, gg[1:]):
                if g0["miss_mean"] <= 1.0 < g1["miss_mean"]:
                    c = float(np.exp(np.log(g0["b_mean"]) + (1.0 - g0["miss_mean"]) / (g1["miss_mean"] - g0["miss_mean"]) *
                                     (np.log(g1["b_mean"]) - np.log(g0["b_mean"]))))
                    break
            if c != c and gg[0]["miss_mean"] > 1.0:
                c = -1.0                                                     # already above 1 % at the smallest burst
            cross[ph] = c
        # agreement of the per-run sufficient condition
        agree = sum((x["b"] <= x["limit"]) == (x["miss"] <= 1.0) for x in runs)
        out["rules"][rule] = dict(limit_mbit=limit, n_runs=len(runs), theorem_violations=bad,
                                  smallest_b_with_miss_gt1=min(fails) if fails else None,
                                  largest_b_with_miss_le1=max(oks) if oks else None,
                                  crossing_b_mean_miss_1pct=cross, per_run_agreement=agree / len(runs),
                                  n_pred_ok=sum(x["b"] <= x["limit"] for x in runs), n_sim_ok=len(oks),
                                  theorem_pass=not bad,
                                  threshold_pass={ph: (cross[ph] > 0 and 0.5 <= cross[ph] / limit <= 2) for ph in PHASES})
        Q_runs = runs
        out["rules"][rule]["runs"] = Q_runs
    with open(os.path.join(Q.OUT, "e4_summary.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    json.dump(out, open(os.path.join(Q.OUT, "e4_verdict.json"), "w"), indent=1, default=float)
    for g in rows:
        print(f"{g['rule']:3s} {g['phase']:7s} k {g['k']:.1f}: b mean {g['b_mean']:7.3f} median {g['b_median']:6.3f} Mbit  "
              f"miss {g['miss_mean']:6.2f}% (lost {g['lost_mean']:.2f}, late {g['late_mean']:.2f})  pred ok {g['n_ok_pred']}/10  "
              f"sim ok {g['n_miss_le1']}/10  voice {g['voice_miss']:.2f}%  BE {g['be']:.2f}")
    for rule, v in out["rules"].items():
        print(rule, {k: v[k] for k in v if k not in ("runs",)})
    plot(out)


def plot(out):
    import matplotlib.pyplot as plt
    from plotstyle import RULE_COL, INK2
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    for i, rule in enumerate(("SP", "WFQ")):
        a_ = ax[i]
        v = out["rules"][rule]
        for ph, mk in (("random", "o"), ("aligned", "^")):
            rr = [x for x in v["runs"] if x["phase"] == ph]
            a_.scatter([x["b"] for x in rr], [max(x["miss"], 0.003) for x in rr], marker=mk, s=20,
                       facecolors=RULE_COL[rule] if ph == "random" else "white", edgecolors=RULE_COL[rule],
                       label=f"{ph} frame phases (one point per seed and k)")
        a_.axvline(v["limit_mbit"], color=INK2, ls="--", lw=1)
        a_.text(v["limit_mbit"] * 1.08, 60, f"predicted limit\n{v['limit_mbit']:.3f} Mbit", fontsize=7, color=INK2)
        a_.axhline(1.0, color=INK2, lw=0.8)
        a_.text(0.012, 1.2, "1 % misses", fontsize=7, color=INK2)
        a_.set_xscale("log"); a_.set_yscale("log")
        a_.set_ylim(0.002, 200)
        a_.set_xlabel(f"gaming burst b(R) of the scaled trace, R = {'C - lam_v' if rule == 'SP' else '0.88 C'} (Mbit, log)")
        a_.set_ylabel("gaming misses (%, log; 0 drawn at 0.003)")
        a_.set_title(("Strict priority" if rule == "SP" else "WFQ, guaranteed-rate weights") + ", gaming load 0.8")
        a_.legend(fontsize=7, loc="upper left")
    fig.tight_layout()
    fig.savefig(os.path.join(Q.OUT, "fig_burst.png"), bbox_inches="tight")


if __name__ == "__main__":
    if "--analyse" in sys.argv:
        analyse()
    else:
        main()
