#!/usr/bin/env python3
"""E6 - lemma checks (A5).

 (i)  equal delay budgets inside a class => deadline order = arrival order. Checked on every seed's trace (deadline =
      send time + class budget) and in the simulator: the recommended queue setup with earliest-deadline-first order
      (deadline = send time + budget) against the same setup with arrival order; per-packet transmission times compared.
 (ii) oldest head of line across a class's queues = one global FIFO. In runs of 4 queues per class, dispatch round
      robin per flow, oldest head of line, every class's transmission order is compared with its arrival order.
 (iii) one gaming flow at 2x / 4x its guarantee, 7 at 0.8x (scenarios m2x, m4x): compliant flows hurt (loss > 1 %)
      under 1 queue per class / 4 queues per class with per-flow round-robin dispatch / 1 queue per flow, all with
      inner rule oldest head of line (where there is one), arrival order, drop when full, no token bucket; SP and WFQ.

usage: nice -n 19 python3 e6_lemmas.py [--reps 1 2 ...]
"""
import argparse
import csv
import json
import os

import numpy as np

import common as Q

S, P = Q.S, Q.P
SETUPS = {"1 queue per class": "1pc|-|{o}|FIFO|tail|none",
          "4 queues per class, per-flow round robin, oldest head of line": "4pc.RR-flow|OHOL|{o}|FIFO|tail|none",
          "1 queue per flow, oldest head of line": "1pf|OHOL|{o}|FIFO|tail|none"}
OUTER = {"SP": "SP", "WFQ": "WFQ-gbr"}
LEMMA2_SCNS = ("g0.70", "g0.80", "g0.90", "g1.10", "m2x", "m4x")


def ensure(scn):
    if scn not in S.MAXFRAME:
        S.MAXFRAME[scn] = S.max_frame_pkts(scn, range(1, 11))


def fifo_violations(res, ci):
    """packets of class ci transmitted before an earlier-arrived packet of the same class (arrival order = (time, input
    index)); -> (n violations, n delivered)"""
    m = (res.cls == ci) & res.delivered
    idx = np.where(m)[0]
    if len(idx) < 2:
        return 0, len(idx)
    o = idx[np.argsort(res.send_rank[idx], kind="stable")]
    key = res.arrival[o] * 1e9                                  # arrival time; ties broken by input index below
    # input index order equals generation order within equal times (rows are sorted by (time, fid, k))
    a = np.lexsort((o, res.arrival[o]))                         # rank of each transmitted packet in arrival order
    rank = np.empty(len(o), dtype=np.int64)
    rank[a] = np.arange(len(o))
    mx = np.maximum.accumulate(rank)
    return int((rank[1:] < mx[:-1]).sum()), len(o)


def job_l1(a):
    scn, rep, outer = a
    sc = S.schedule(scn, rep)
    base = f"4pc.RR-flow|OHOL|{outer}|FIFO|tail|flow"
    edf = f"4pc.RR-flow|OHOL|{outer}|EDFSEND|tail|flow"
    _, r1 = Q.run_sim(scn, rep, base, sc, keep_res=True)
    _, r2 = Q.run_sim(scn, rep, edf, sc, keep_res=True)
    d1 = np.where(np.isnan(r1.dequeue), -1, r1.dequeue)
    d2 = np.where(np.isnan(r2.dequeue), -1, r2.dequeue)
    diff = int((np.abs(d1 - d2) > 1e-12).sum())
    # trace check: deadline order vs arrival order inside each class
    inv = 0
    for c in S.CLS:
        t, _ = Q.class_arrivals(sc, scn, c)
        dl = t + Q.PDB[c]
        inv += int((np.diff(dl) < 0).sum())
    return dict(scn=scn, rep=rep, outer=outer, n_packets=len(d1), n_diff_tx_time=diff, trace_deadline_inversions=inv,
                drops_fifo=int(r1.dropped.sum()), drops_edf=int(r2.dropped.sum()))


def job_l2(a):
    scn, rep, outer = a
    sc = S.schedule(scn, rep)
    c = f"4pc.RR-flow|OHOL|{outer}|FIFO|tail|flow"
    _, res = Q.run_sim(scn, rep, c, sc, keep_res=True)
    out = dict(scn=scn, rep=rep, outer=outer)
    for ci, cn in enumerate(S.CLS):
        v, n = fifo_violations(res, ci)
        out[f"{cn}_violations"], out[f"{cn}_delivered"] = v, n
    # identity with 1 queue per class (same outer rule): transmission times equal where no packet was dropped in either
    _, r1 = Q.run_sim(scn, rep, f"1pc|-|{outer}|FIFO|tail|flow", sc, keep_res=True)
    d1 = np.where(np.isnan(r1.dequeue), -1, r1.dequeue)
    d2 = np.where(np.isnan(res.dequeue), -1, res.dequeue)
    out["n_diff_vs_1pc"] = int((np.abs(d1 - d2) > 1e-12).sum())
    out["drops_4pc"], out["drops_1pc"] = int(res.dropped.sum()), int(r1.dropped.sum())
    return out


def job_l3(a):
    scn, rep, rule, setup = a
    c = SETUPS[setup].format(o=OUTER[rule])
    r = Q.run_sim(scn, rep, c)
    pf = r["gaming_flows"]
    comp = [f for f in pf if not f["heavy"]]
    return dict(scn=scn, rep=rep, rule=rule, setup=setup, cfg=c,
                hurt_loss=sum(f["lost_pct"] > 1.0 for f in comp), hurt_miss=sum(f["miss_pct"] > 1.0 for f in comp),
                worst_loss=max(f["lost_pct"] for f in comp), mean_loss=float(np.mean([f["lost_pct"] for f in comp])),
                heavy_loss=[f["lost_pct"] for f in pf if f["heavy"]][0], be=r["be_tx"],
                per_flow_loss=json.dumps([round(f["lost_pct"], 3) for f in comp]))


def fluid_isolation(scn, rule, setup, rep_sched):
    """stationary fluid with global FIFO service (oldest head of line) and per-queue tail drop. -> predicted hurt count,
    per-queue loss, FIFO delay, and a burst-risk count (fluid occupancy + largest compliant frame > queue capacity)"""
    X = S.SCN[scn]
    rates = list(X["gaming"])                                    # per flow, bit/s wire, flow 0 = heavy
    voice = X["nv"] * S.VOICE_WIRE
    R = (Q.C - voice) if rule == "SP" else (Q.C - voice) * 8800 / 9744
    flows = S.flows_of(scn)
    kv, bk, gf, ex = S.settings(SETUPS[setup].format(o=OUTER[rule]), scn, flows)
    nq = ex["nq"]["gaming"]
    cap = max(1, S.buffers(20e6)["gaming"] // nq)
    sc = rep_sched
    fl = [f for f in flows if f["cls"] == "gaming"]
    mpk, fmax = {}, {}
    for f, s in zip(flows, sc):
        if f["cls"] == "gaming":
            p = [P.wire(x[1]) * 8 for x in s["pkts"] if x[0] >= P.PRE_S]
            mpk[f["j"]] = float(np.mean(p))
            fr = Q.frames_of(s["pkts"], P.PRE_S)
            fmax[f["j"]] = max(len(x[1]) for x in fr)
    # queue membership: per-flow dispatch in order of first arrival (round robin); 1pf: one flow each; 1pc: all in one
    if nq == 1:
        groups = [list(range(8))]
    else:
        first = sorted(range(8), key=lambda j: [s for f, s in zip(flows, sc) if f["cls"] == "gaming" and f["j"] == j][0]["pkts"][0][0])
        groups = [[] for _ in range(nq)]
        for i, j in enumerate(first):
            groups[i % nq].append(j)
    lam = [sum(rates[j] for j in g) for g in groups]
    m = [float(np.mean([mpk[j] for j in g])) for g in groups]
    if sum(lam) <= R:
        Dst, adm = 0.0, lam
    else:
        lo, hi = 1e-6, 10.0                                      # solve sum_q min(lam_q, cap m_q / D) = R for D
        for _ in range(200):
            mid = (lo + hi) / 2
            tot = sum(min(l, cap * mm / mid) for l, mm in zip(lam, m))
            lo, hi = (mid, hi) if tot > R else (lo, mid)
        Dst = hi
        adm = [min(l, cap * mm / Dst) for l, mm in zip(lam, m)]
    qloss = [100 * (1 - a / l) for a, l in zip(adm, lam)]
    hurt, risk = 0, 0
    for g, ql, l, mm in zip(groups, qloss, lam, m):
        for j in g:
            if j == 0:
                continue
            if ql > 1.0:
                hurt += 1
            occ = l * Dst / mm if ql <= 1.0 else cap
            if ql <= 1.0 and occ + sum(fmax[x] for x in g) > cap:
                risk += 1
    return dict(scn=scn, rule=rule, setup=setup, R=R, n_queues=nq, cap_pkts=cap, groups=groups, fifo_delay_ms=1e3 * Dst,
                queue_loss_pct=qloss, predicted_hurt=hurt, burst_risk_flows=risk)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, nargs="*", default=list(range(1, 11)))
    a = ap.parse_args()
    print("seeds:", a.reps)
    Q.log("E6 start")
    for s in LEMMA2_SCNS:
        ensure(s)
    fl_pred = []
    for scn in ("m2x", "m4x"):
        for rule in OUTER:
            for setup in SETUPS:
                per = [fluid_isolation(scn, rule, setup, S.schedule(scn, rep)) for rep in a.reps]
                p = per[0]
                p["predicted_hurt_by_seed"] = [x["predicted_hurt"] for x in per]
                p["burst_risk_by_seed"] = [x["burst_risk_flows"] for x in per]
                fl_pred.append(p)
    pred = dict(
        lemma_i=dict(statement="inside a class every packet has the same budget, so deadline = send time + budget is "
                               "ordered exactly as send time; earliest deadline first then transmits in arrival order",
                     prediction="0 deadline inversions on every trace; 0 packets whose transmission time differs between "
                                "earliest-deadline-first and arrival order (recommended setup, SP and WFQ, loads 0.7-1.1, "
                                "m2x, m4x)"),
        lemma_ii=dict(statement="each queue is FIFO and the inner rule always sends the oldest head, so the class leaves "
                                "in global arrival order (ties: arrival index, as the simulator breaks them)",
                      prediction="0 packets transmitted before an earlier-arrived packet of the same class"),
        lemma_iii=dict(task_prediction={"1 queue per class": 7, "4 queues per class, per-flow round robin, oldest head of line": 1,
                                        "1 queue per flow, oldest head of line": 0},
                       derived_prediction=fl_pred,
                       derivation="stationary fluid: the class is served at R (SP: C - lam_v = 19.54; WFQ: 17.65) in "
                                  "global FIFO order; if the class offers more than R, the FIFO delay D solves "
                                  "sum_q min(lam_q, cap_q m_q / D) = R and each queue loses 1 - admitted/offered, shared by "
                                  "its flows. m2x offers 16.72 < R under both rules, so no queue loses (0 hurt); m4x "
                                  "offers 21.12 > R. burst_risk counts compliant flows whose fluid occupancy plus the "
                                  "largest frames of their queue exceed the queue capacity (fluid ignores frame bursts)",
                       hurt_definition="compliant flow loss (dropped packets, measured window) > 1 %; counted per seed"),
        pass_criteria=dict(lemma_i="0 inversions and 0 differing packets", lemma_ii="0 violations",
                           lemma_iii="per scenario, rule and setup: the median over seeds of the hurt count equals the "
                                     "prediction (checked against the task's 7/1/0 and against the derived fluid count)"),
    )
    Q.save_prediction("E6", pred)
    for p in fl_pred:
        print(f"{p['scn']} {p['rule']:3s} {p['setup'][:30]:30s}: R {p['R'] / 1e6:.2f}  FIFO delay {p['fifo_delay_ms']:.1f} ms  queue loss "
              f"{[round(x, 1) for x in p['queue_loss_pct']]}  predicted hurt {p['predicted_hurt_by_seed']}  burst risk {p['burst_risk_by_seed']}")
    l1 = Q.pool_run(job_l1, [(s, r, o) for s in LEMMA2_SCNS for r in a.reps for o in ("SP", "WFQ-gbr")])
    l2 = Q.pool_run(job_l2, [(s, r, o) for s in LEMMA2_SCNS for r in a.reps for o in ("SP", "WFQ-gbr")])
    l3 = Q.pool_run(job_l3, [(s, r, rule, st) for s in ("m2x", "m4x") for r in a.reps for rule in OUTER for st in SETUPS])
    for nm, rows in (("e6_lemma1.csv", l1), ("e6_lemma2.csv", l2), ("e6_lemma3.csv", l3)):
        rows.sort(key=lambda r: tuple(str(r[k]) for k in list(r)[:4]))
        with open(os.path.join(Q.OUT, nm), "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    out = dict(lemma_i=dict(trace_inversions=sum(r["trace_deadline_inversions"] for r in l1),
                            packets_differing=sum(r["n_diff_tx_time"] for r in l1), runs=len(l1),
                            packets=sum(r["n_packets"] for r in l1)),
               lemma_ii=dict(violations={c: sum(r[f"{c}_violations"] for r in l2) for c in S.CLS},
                             delivered={c: sum(r[f"{c}_delivered"] for r in l2) for c in S.CLS}, runs=len(l2),
                             runs_identical_to_1pc=sum(r["n_diff_vs_1pc"] == 0 for r in l2),
                             runs_identical_to_1pc_when_no_drops=sum(r["n_diff_vs_1pc"] == 0 for r in l2 if r["drops_4pc"] == 0 and r["drops_1pc"] == 0),
                             runs_without_drops=sum(r["drops_4pc"] == 0 and r["drops_1pc"] == 0 for r in l2)),
               lemma_iii=[])
    for scn in ("m2x", "m4x"):
        for rule in OUTER:
            for setup in SETUPS:
                rr = [r for r in l3 if r["scn"] == scn and r["rule"] == rule and r["setup"] == setup]
                fp = next(p for p in fl_pred if p["scn"] == scn and p["rule"] == rule and p["setup"] == setup)
                hl = [r["hurt_loss"] for r in rr]
                out["lemma_iii"].append(dict(scn=scn, rule=rule, setup=setup, hurt_by_seed=hl, hurt_median=float(np.median(hl)),
                                             hurt_miss_median=float(np.median([r["hurt_miss"] for r in rr])),
                                             worst_compliant_loss=max(r["worst_loss"] for r in rr),
                                             mean_compliant_loss=float(np.mean([r["mean_loss"] for r in rr])),
                                             heavy_loss=float(np.mean([r["heavy_loss"] for r in rr])), be=float(np.mean([r["be"] for r in rr])),
                                             task_pred=pred["lemma_iii"]["task_prediction"][setup],
                                             derived_pred=float(np.median(fp["predicted_hurt_by_seed"])),
                                             match_task=float(np.median(hl)) == pred["lemma_iii"]["task_prediction"][setup],
                                             match_derived=float(np.median(hl)) == float(np.median(fp["predicted_hurt_by_seed"]))))
    out["verdicts"] = {"lemma i": out["lemma_i"]["trace_inversions"] == 0 and out["lemma_i"]["packets_differing"] == 0,
                       "lemma ii": sum(out["lemma_ii"]["violations"].values()) == 0,
                       "lemma iii vs task 7/1/0": all(x["match_task"] for x in out["lemma_iii"]),
                       "lemma iii vs derived fluid": all(x["match_derived"] for x in out["lemma_iii"])}
    json.dump(out, open(os.path.join(Q.OUT, "e6_verdict.json"), "w"), indent=1, default=float)
    print(json.dumps({k: v for k, v in out.items() if k != "lemma_iii"}, indent=1))
    for x in out["lemma_iii"]:
        print(f"{x['scn']} {x['rule']:3s} {x['setup'][:34]:34s}: hurt by seed {x['hurt_by_seed']} median {x['hurt_median']} "
              f"(task {x['task_pred']}, fluid {x['derived_pred']})  worst compliant loss {x['worst_compliant_loss']:.2f}%  "
              f"mean {x['mean_compliant_loss']:.2f}%  heavy {x['heavy_loss']:.1f}%  BE {x['be']:.2f}")
    Q.log("E6 done")


if __name__ == "__main__":
    main()
