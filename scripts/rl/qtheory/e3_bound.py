#!/usr/bin/env python3
"""E3 - worst-case delay bound (A3, A4) against the simulator's MAXIMUM delay.

b(R) = max over s <= t of [A(s,t) - R (t - s)] from each seed's gaming trace (8 flows together, whole run, wire bits).
  strict priority:  D_g <= (b_v + b_g(C - lam_v) + L) / (C - lam_v)
  WFQ:              D_g <= b_g(0.88 C) / (0.88 C) + L / C                (Parekh-Gallager form, valid if lam_g <= 17.6)
Gaming loads 0.70, 0.80, 0.88, 0.90; 1 queue per class first, then the recommended setup, under both rules.
Measured delay = departure (last bit on the wire) - arrival, the maximum over every gaming packet of the run.

usage: nice -n 19 python3 e3_bound.py [--reps 1 2 ...]
"""
import argparse
import csv
import json
import os
import sys

import numpy as np

import common as Q

S, P = Q.S, Q.P
LOADS = (0.70, 0.80, 0.88, 0.90)
CFGS = [Q.SP_1PC, Q.WFQ_1PC, Q.REC_SP, Q.REC_WFQ]
D = 0.050
RHOS = np.round(np.arange(14.0, 19.6001, 0.2), 1)
L = Q.L_max_bits()
R_V = 4 * P.VOICE_PPS * P.wire(P.VOICE_PAY) * 8            # 457 600 bit/s, the voice calls' exact long-run rate
R_WFQ = 0.88 * Q.C


def scn_of(g):
    k = f"g{g:.2f}"
    if k not in S.SCN:
        Q.register(k, [g * 20e6 / 8] * 8)
    elif k not in S.MAXFRAME:
        S.MAXFRAME[k] = S.max_frame_pkts(k, range(1, 11))
    return k


def job(a):
    scn, rep, cfg = a
    r = Q.run_sim(scn, rep, cfg)
    r.pop("gaming_flows")
    return r


def trace_quantities(scn, rep):
    sc = S.schedule(scn, rep)
    tg, bg = Q.class_arrivals(sc, scn, "gaming")
    tv, bv = Q.class_arrivals(sc, scn, "voice")
    off, _ = Q.offered(sc, scn)
    lam_g_run = float(bg[tg >= P.PRE_S].sum() / (P.DUR_S - P.PRE_S))
    b_v = Q.b_of_R(tv, bv, R_V)
    Rsp = Q.C - R_V
    b_sp = Q.b_of_R(tg, bg, Rsp)
    b_wfq = Q.b_of_R(tg, bg, R_WFQ)
    curve = {f"{r:.1f}": Q.b_of_R(tg, bg, r * 1e6) for r in RHOS}
    # required rate: smallest R (0.01 Mbit/s grid) with b(R)/R + L/C <= D
    Rreq = None
    for r in np.arange(14.0, 20.0001, 0.01):
        if Q.b_of_R(tg, bg, r * 1e6) / (r * 1e6) + L / Q.C <= D:
            Rreq = float(r)
            break
    return dict(scn=scn, rep=rep, lam_g=off["gaming"], lam_g_run=lam_g_run / 1e6, lam_v=off["voice"], b_v_bits=b_v,
                b_g_sp_bits=b_sp, b_g_wfq_bits=b_wfq,
                bound_sp_ms=1e3 * (b_v + b_sp + L) / Rsp, bound_wfq_ms=1e3 * (b_wfq / R_WFQ + L / Q.C),
                valid_sp=lam_g_run <= Rsp, valid_wfq=lam_g_run <= R_WFQ,
                R_req_mbps=Rreq, burst_limit_sp_bits=D * Rsp - b_v - L, burst_limit_wfq_bits=(D - L / Q.C) * R_WFQ,
                backlog_pkts_sp=Q.max_backlog_pkts(tg, bg, Rsp), backlog_pkts_wfq=Q.max_backlog_pkts(tg, bg, R_WFQ),
                bound_voice_sp_ms=1e3 * (b_v + L) / Q.C, bound_voice_wfq_ms=1e3 * (b_v / (0.0256 * Q.C) + L / Q.C),
                b_curve_bits=curve)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, nargs="*", default=list(range(1, 11)))
    a = ap.parse_args()
    print("seeds:", a.reps)
    Q.log("E3 start")
    keys = [scn_of(g) for g in LOADS]
    tq = [trace_quantities(k, rep) for k in keys for rep in a.reps]
    with open(os.path.join(Q.OUT, "e3_b_of_rho.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["scn", "rep", "lam_g_mbps"] + [f"b_{r:.1f}_Mbit" for r in RHOS])
        for t in tq:
            w.writerow([t["scn"], t["rep"], f"{t['lam_g']:.4f}"] + [f"{t['b_curve_bits'][f'{r:.1f}'] / 1e6:.5f}" for r in RHOS])
    pred = dict(
        L_bits=L, L_bytes=L // 8, L_note="largest packet in the simulator input (1300 B payload + 86 B); the simulator's "
                                        "l_max_bytes=1514 only sets its link catch-up credit",
        voice_packet_wire_bytes=P.wire(P.VOICE_PAY), lam_v_bps=R_V,
        formulas={"A3": "b(R) = max_{s<=t} [A(s,t) - R (t-s)], A over the whole run, wire bits",
                  "A4_SP": "D_g <= (b_v + b_g(C - lam_v) + L) / (C - lam_v)",
                  "A4_WFQ": "D_g <= b_g(0.88 C)/(0.88 C) + L/C, valid if lam_g <= 17.6",
                  "voice (extra)": "SP: D_v <= (b_v + L)/C; WFQ: D_v <= b_v/(0.0256 C) + L/C",
                  "R_req": "smallest R with b(R)/R + L/C <= 50 ms",
                  "burst limits": "SP: b_g <= D (C - lam_v) - b_v - L; WFQ: b_g <= (D - L/C) 0.88 C"},
        assumptions=["b_v at the voice calls' exact long-run rate 457.6 kbit/s (4 calls x 50 packets/s x 286 B)",
                     "non-preemptive link: one lower-priority packet of at most L can delay gaming",
                     "the bound holds for the given trace for any lam_g because b(R) is computed on that trace; "
                     "the stated validity conditions are where it is finite for an unbounded trace",
                     "WFQ bound is Parekh-Gallager's for packet-by-packet GPS; the simulator runs start-time fair "
                     "queueing (Goyal, Vin, Cheng 1996), whose bound has (sum of the other classes' largest packets)/C "
                     "= (286 + 1386) x 8 / 20e6 = 0.67 ms instead of L/C = 0.55 ms, so a violation of up to about "
                     "0.12 ms beyond the P-G bound would be explained by that",
                     "4 queues per class with oldest head of line serves the class in global arrival order (lemma A5 ii), "
                     "so the same class bound applies; token-bucket and buffer drops only remove packets",
                     "measured delay = departure (last bit) - arrival; all gaming packets of the run"],
        points=[{k: v for k, v in t.items() if k != "b_curve_bits"} for t in tq],
        prediction="max simulated gaming delay <= bound at every valid (load, seed, configuration)",
        pass_criteria="no violation at any valid point; tightness = simulated max / bound reported",
    )
    Q.save_prediction("E3", pred)
    for t in tq:
        print(f"{t['scn']} seed {t['rep']:2d}: lam_g {t['lam_g']:.3f}  b_v {t['b_v_bits'] / 1e3:.2f} kbit  b_g(C-lam_v) "
              f"{t['b_g_sp_bits'] / 1e6:.3f} Mbit  b_g(17.6) {t['b_g_wfq_bits'] / 1e6:.3f} Mbit  bound SP {t['bound_sp_ms']:.2f} ms "
              f"WFQ {t['bound_wfq_ms']:.2f} ms (valid {t['valid_wfq']})  R_req {t['R_req_mbps']}")
    jobs = [(k, rep, c) for k in keys for rep in a.reps for c in CFGS]
    res = Q.pool_run(job, jobs)
    res.sort(key=lambda r: (r["cfg"], r["scn"], r["rep"]))
    with open(os.path.join(Q.OUT, "e3_runs.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(res[0]))
        w.writeheader()
        w.writerows(res)
    analyse(tq, res)
    Q.log("E3 done")


def analyse(tq, res):
    tm = {(t["scn"], t["rep"]): t for t in tq}
    rows, viol = [], []
    for r in res:
        t = tm[(r["scn"], r["rep"])]
        rule = "SP" if "|SP|" in r["cfg"] else "WFQ"
        bound = t["bound_sp_ms"] if rule == "SP" else t["bound_wfq_ms"]
        valid = t["valid_sp"] if rule == "SP" else t["valid_wfq"]
        vb = t["bound_voice_sp_ms"] if rule == "SP" else t["bound_voice_wfq_ms"]
        row = dict(scn=r["scn"], rep=r["rep"], cfg=r["cfg"], rule=rule, lam_g=t["lam_g"], bound_ms=bound, valid=valid,
                   max_all_ms=r["gaming_soj_max_all_ms"], max_win_ms=r["gaming_soj_max_ms"], max_wait_win_ms=r["gaming_wait_max_ms"],
                   p95_ms=r["gaming_d_p95"], tight=r["gaming_soj_max_all_ms"] / bound, gaming_miss=r["gaming_miss_pct"],
                   gaming_lost=r["gaming_lost_pct"], voice_bound_ms=vb, voice_max_ms=r["voice_soj_max_all_ms"],
                   voice_tight=r["voice_soj_max_all_ms"] / vb)
        rows.append(row)
        if row["max_all_ms"] > bound + 1e-9:
            viol.append(dict(row, valid=valid, excess_ms=row["max_all_ms"] - bound))
        if row["voice_max_ms"] > vb + 1e-9:
            viol.append(dict(row, kind="voice", excess_ms=row["voice_max_ms"] - vb))
    with open(os.path.join(Q.OUT, "e3_compare.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    summ = []
    for c in CFGS:
        for scn in sorted(set(r["scn"] for r in rows)):
            rr = [x for x in rows if x["cfg"] == c and x["scn"] == scn]
            summ.append(dict(cfg=c, scn=scn, lam_g=np.mean([x["lam_g"] for x in rr]), valid_all=all(x["valid"] for x in rr),
                             bound_mean=np.mean([x["bound_ms"] for x in rr]), bound_min=min(x["bound_ms"] for x in rr),
                             max_mean=np.mean([x["max_all_ms"] for x in rr]), max_max=max(x["max_all_ms"] for x in rr),
                             tight_mean=np.mean([x["tight"] for x in rr]), tight_max=max(x["tight"] for x in rr),
                             n_viol=sum(x["max_all_ms"] > x["bound_ms"] for x in rr),
                             n_viol_valid=sum(x["max_all_ms"] > x["bound_ms"] and x["valid"] for x in rr),
                             miss_mean=np.mean([x["gaming_miss"] for x in rr]), voice_tight_max=max(x["voice_tight"] for x in rr)))
    with open(os.path.join(Q.OUT, "e3_summary.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(summ[0]))
        w.writeheader()
        w.writerows(summ)
    vv = [v for v in viol if v.get("valid") and v.get("kind") != "voice"]
    out = dict(n_runs=len(rows), violations_valid=vv, violations_outside_validity=[v for v in viol if not v.get("valid")],
               voice_violations=[v for v in viol if v.get("kind") == "voice"],
               tightness_range_valid=[min(x["tight"] for x in rows if x["valid"]), max(x["tight"] for x in rows if x["valid"])],
               verdict_pass=not vv)
    json.dump(out, open(os.path.join(Q.OUT, "e3_verdict.json"), "w"), indent=1, default=float)
    for s in summ:
        print(f"{s['cfg']:38s} {s['scn']}: lam {s['lam_g']:.2f} valid {s['valid_all']}  bound {s['bound_mean']:6.2f} ms (min {s['bound_min']:.2f})"
              f"  sim max {s['max_mean']:6.2f} (worst {s['max_max']:.2f})  tightness {s['tight_mean']:.3f} (max {s['tight_max']:.3f})"
              f"  violations {s['n_viol']} (valid {s['n_viol_valid']})  miss {s['miss_mean']:.2f}%  voice tight {s['voice_tight_max']:.2f}")
    print("violations at valid points:", len(vv), " outside validity:", len(out["violations_outside_validity"]),
          " voice:", len(out["voice_violations"]))
    plot(summ, tq)


def plot(summ=None, tq=None):
    """per-run scatter: bound (x) vs simulated max delay (y); pass = on or below the diagonal. Reads the saved CSVs."""
    import matplotlib.pyplot as plt
    from plotstyle import RULE_COL, INK2, AQUA, BLUE, ORANGE, GREEN, VIOLET
    rows = Q.read_csv(os.path.join(Q.OUT, "e3_compare.csv"))
    fig, ax = plt.subplots(1, 3, figsize=(13, 4.2))
    loads = sorted(set(r["scn"] for r in rows))
    lcol = dict(zip(loads, (BLUE, ORANGE, GREEN, VIOLET)))
    for i, rule in enumerate(("SP", "WFQ")):
        a_ = ax[i]
        for c, mk in ((Q.SP_1PC if rule == "SP" else Q.WFQ_1PC, "o"), (Q.REC_SP if rule == "SP" else Q.REC_WFQ, "s")):
            for g in loads:
                rr = [r for r in rows if r["cfg"] == c and r["scn"] == g]
                valid = [r for r in rr if str(r["valid"]) == "True"]
                inval = [r for r in rr if str(r["valid"]) != "True"]
                a_.scatter([r["bound_ms"] for r in valid], [r["max_all_ms"] for r in valid], marker=mk, s=22,
                           facecolors=lcol[g] if mk == "o" else "white", edgecolors=lcol[g], linewidths=1.1,
                           label=f"load {g[1:]}, {'1 queue per class' if mk == 'o' else 'recommended setup'}")
                if inval:
                    a_.scatter([r["bound_ms"] for r in inval], [r["max_all_ms"] for r in inval], marker="x", s=18, color=lcol[g])
        lim = [3, 4000]
        a_.plot(lim, lim, color=INK2, lw=1.0, ls="--")
        a_.text(5.5, 4.0, "simulated max = bound", color=INK2, fontsize=7, rotation=33)
        a_.axhline(50, color=AQUA, lw=0.8)
        a_.text(3.3, 56, "50 ms budget", color=AQUA, fontsize=7)
        a_.set_xscale("log"); a_.set_yscale("log")
        a_.set_xlim(lim); a_.set_ylim(3, 200)
        a_.set_xlabel("delay bound from the trace (ms, log)")
        a_.set_ylabel("simulated maximum gaming delay (ms, log)")
        a_.set_title(("Strict priority" if rule == "SP" else "WFQ, guaranteed-rate weights") + ": one point per seed")
        a_.legend(fontsize=6, loc="lower right", ncol=1)
    ax[1].text(4, 120, "x = outside the validity\ncondition (lam_g > 17.6)", fontsize=7, color=INK2)
    bro = Q.read_csv(os.path.join(Q.OUT, "e3_b_of_rho.csv"))
    for g in loads:
        tt = [t for t in bro if t["scn"] == g]
        curve = np.mean([[t[f"b_{r:.1f}_Mbit"] for r in RHOS] for t in tt], axis=0)
        ax[2].plot(RHOS, curve, lw=1.6, color=lcol[g], label=f"load {g[1:]} ({np.mean([t['lam_g_mbps'] for t in tt]):.2f} Mbit/s)")
    ax[2].axhline(0.96, color=INK2, lw=0.8, ls="--")
    ax[2].axhline(0.87, color=INK2, lw=0.8, ls=":")
    ax[2].set_yscale("log")
    ax[2].set_xlabel("drain rate rho (Mbit/s)")
    ax[2].set_ylabel("b(rho), largest backlog (Mbit, log)")
    ax[2].set_title("Gaming burst b(rho), mean of 10 seeds")
    ax[2].legend(fontsize=7, loc="upper right")
    ax[2].text(14.05, 1.05, "SP burst limit 0.96", color=INK2, fontsize=7)
    ax[2].text(14.05, 0.66, "WFQ burst limit 0.87", color=INK2, fontsize=7)
    fig.tight_layout()
    fig.savefig(os.path.join(Q.OUT, "fig_bound_vs_sim.png"), bbox_inches="tight")


if __name__ == "__main__":
    if "--plot" in sys.argv:
        plot()
    else:
        main()
