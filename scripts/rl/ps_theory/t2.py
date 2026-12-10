#!/usr/bin/env python3
"""T2 — feasibility map: for a sweep of gaming load (8 equal flows, 4 calls, best-effort topping up to 1.1 C) and for the
v3 mixes, the T1 bound of every guaranteed class under strict priority and under WFQ with guaranteed-rate weights, against
the class's delay budget. Three traffic assumptions per point:
  trace      — the class's own burst sigma at rho = Σ GFBR (no policing; what the v3 runs without a bucket saw)
  bucket:D   — a per-flow token bucket at GFBR with depth D bytes bounds each flow's burst by D (sigma_c = n_c × D)
A point is feasible for a rule when every guaranteed class's bound is at or below its budget (voice 100 ms, gaming 50 ms)
and the stability condition holds. Output: results/pktsched/theory/t2_map.csv"""
import csv
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import ps_study3 as S                                              # noqa: E402
import t1                                                          # noqa: E402

OUT = os.path.join(S.P.ROOT, "results", "pktsched", "theory")
PDB = {"voice": 100.0, "gaming": 50.0}
LOADS = [0.50, 0.60, 0.70, 0.75, 0.80, 0.85, 0.88, 0.90, 0.95, 1.00, 1.10]
DEPTHS = {"one frame": 13860, "4 frames": 4 * 13860, "0.1 s of GFBR": int(0.1 * 2_200_000 / 8), "zero-loss (v3)": 1855640}


def register_loads():
    for g in LOADS:
        k = f"g{g:.2f}"
        if k not in S.SCN:
            S.SCN[k] = S._scn(gaming=[g * 20e6 / 8] * 8)


def point(scn, reps):
    """-> rows: one per (assumption, rule, class) with the bound (max over reps of the per-seed bound = worst pattern)"""
    X = S.SCN[scn]
    C = float(X["C"])
    nv, ng = X["nv"], len(X["gaming"])
    rows = []
    per_seed = [t1.bounds(scn, r) for r in reps]
    for rule in ("SP", "WFQ_gbr"):
        for c in ("voice", "gaming"):
            vals = [b[1][rule][c]["delay_ms"] for b in per_seed]
            ok = all(b[1][rule][c]["valid"] for b in per_seed)
            rows.append([scn, "trace", rule, c, f"{max(vals):.2f}", f"{np.median(vals):.2f}", ok, max(vals) <= PDB[c] and ok])
    # bucketed: sigma per class = n × D, rho = Σ GFBR (the bucket rate)
    for name, D in DEPTHS.items():
        # voice is constant-rate: its burst through a bucket at GFBR is one packet per call, whatever the depth
        env = {"voice": dict(rho_bps=nv * S.GFBR["voice"], sigma_bits=nv * S.P.wire(S.P.VOICE_PAY) * 8),
               "gaming": dict(rho_bps=ng * S.GFBR["gaming"], sigma_bits=ng * D * 8),
               "be": dict(rho_bps=X["be"], sigma_bits=0.0)}
        w = {c: S.wfq_share("gbr", scn, c) for c in S.CLS}
        B = dict(SP=t1.bound_sp(env, C), WFQ_gbr=t1.bound_wfq(env, C, w))
        for rule in ("SP", "WFQ_gbr"):
            for c in ("voice", "gaming"):
                d = B[rule][c]["delay_ms"]
                ok = B[rule][c]["valid"]
                rows.append([scn, f"bucket:{name}", rule, c, f"{d:.2f}", f"{d:.2f}", ok, d <= PDB[c] and ok])
    return rows


def main(reps=range(1, 11)):
    register_loads()
    os.makedirs(OUT, exist_ok=True)
    scns = [f"g{g:.2f}" for g in LOADS] + ["m2x", "m4x", "mix-gaming-heavy-1.1", "mix-be-heavy-1.1", "mix-voice-heavy-1.1",
                                            "mix-balanced-1.1"]
    with open(os.path.join(OUT, "t2_map.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["scn", "assumption", "rule", "class", "bound_ms_worst_seed", "bound_ms_median_seed", "stable", "feasible"])
        for scn in scns:
            rows = point(scn, list(reps))
            w.writerows(rows)
            fh.flush()
            g = {(r[1], r[2]): r[7] for r in rows if r[3] == "gaming"}
            print(scn, "gaming feasible:", {k: v for k, v in g.items() if k[0] in ("trace", "bucket:one frame", "bucket:zero-loss (v3)")}, flush=True)


if __name__ == "__main__":
    reps = range(1, int(sys.argv[1]) + 1) if len(sys.argv) > 1 else range(1, 11)
    main(reps)
