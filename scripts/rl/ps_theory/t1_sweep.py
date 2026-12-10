#!/usr/bin/env python3
"""T1 empirical check with controlled bursts: per-flow token bucket at GFBR with depth D (one frame, 4 frames, 0.1 s of
GFBR, the v3 zero-loss depth), strict priority and WFQ with guaranteed-rate weights, 1 queue per class, arrival order, drop
when full; gaming 0.7 / 0.8 / 0.9 of the link; seeds 1-10. Records the class's maximum and p99 queueing delay and misses, and
the T1 bound for that depth. Output results/pktsched/theory/t1_sweep.csv"""
import csv
import os
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import ps_study3 as S                                              # noqa: E402
import t1                                                          # noqa: E402

OUT = os.path.join(S.P.ROOT, "results", "pktsched", "theory")
DEPTHS = {"one frame": 13860, "4 frames": 4 * 13860, "0.1 s of GFBR": int(0.1 * 2_200_000 / 8), "zero-loss (v3)": 1855640}
CFGS = {"SP": "1pc|-|SP|FIFO|tail|flow", "WFQ_gbr": "1pc|-|WFQ-gbr|FIFO|tail|flow"}
SCNS = ["g0.70", "g0.80", "g0.90"]
VOICE_D = S.P.wire(S.P.VOICE_PAY)                                  # voice bucket depth = one packet (constant-rate flow)


def job(a):
    scn, rep, name, D = a
    S.bucket_depths()
    S._DEPTH = dict(S._DEPTH)
    S._DEPTH["flow_gaming"] = D
    S._DEPTH["flow_voice"] = VOICE_D
    sched = S.schedule(scn, rep)
    X = S.SCN[scn]
    C = float(X["C"])
    nv, ng = X["nv"], len(X["gaming"])
    env = {"voice": dict(rho_bps=nv * S.GFBR["voice"], sigma_bits=nv * VOICE_D * 8),
           "gaming": dict(rho_bps=ng * S.GFBR["gaming"], sigma_bits=ng * D * 8), "be": dict(rho_bps=X["be"], sigma_bits=0.0)}
    w = {c: S.wfq_share("gbr", scn, c) for c in S.CLS}
    B = dict(SP=t1.bound_sp(env, C), WFQ_gbr=t1.bound_wfq(env, C, w))
    rows = []
    for rule, cid in CFGS.items():
        g, lf = S.sim_one(scn, rep, cid, sched)
        for c in ("voice", "gaming"):
            r = g[c]
            rows.append([scn, rep, name, D, rule, c, f"{r['d_max']:.3f}", f"{r['d_p99']:.3f}", f"{r['d_p95']:.3f}",
                         f"{r['late_pct']:.4f}", f"{r['lost_pct']:.4f}", f"{B[rule][c]['delay_ms']:.3f}", B[rule][c]["valid"]])
    return rows


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    jobs = [(s, r, n, D) for s in SCNS for r in range(1, 11) for n, D in DEPTHS.items()]
    with open(os.path.join(OUT, "t1_sweep.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["scn", "rep", "depth_name", "depth_bytes", "rule", "class", "d_max_ms", "d_p99_ms", "d_p95_ms", "late_pct",
                    "lost_pct", "bound_ms", "stable"])
        with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 4) as pool:
            for k, rows in enumerate(pool.imap_unordered(job, jobs)):
                w.writerows(rows)
                fh.flush()
    print("t1_sweep done:", len(jobs), "jobs")
