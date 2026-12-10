#!/usr/bin/env python3
"""T1 check against the exhaustive-truth runs (results/pktsched/agent1/truth_<model>.csv.gz): for the unpoliced
configurations (no bucket) the bound uses each seed's own trace envelope at rho = Σ GFBR; for the per-flow-bucket
configurations the burst is min(trace envelope, bucket depth). Compares the bound with the measured maximum queueing delay
of voice and gaming, seed by seed. Output results/pktsched/theory/t1_check.csv and a summary print."""
import csv
import gzip
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import ps_study3 as S                                              # noqa: E402
import t1                                                          # noqa: E402

AG = os.path.join(S.P.ROOT, "results", "pktsched", "agent1")
OUT = os.path.join(S.P.ROOT, "results", "pktsched", "theory")
CFGS = {("SP", "none"): "1pc|-|SP|FIFO|tail|none", ("WFQ_gbr", "none"): "1pc|-|WFQ-gbr|FIFO|tail|none",
        ("SP", "flow"): "1pc|-|SP|FIFO|tail|flow", ("WFQ_gbr", "flow"): "1pc|-|WFQ-gbr|FIFO|tail|flow"}
MODELS = ["g0.70", "g0.90", "g1.10", "m2x", "m4x", "mix-gaming-heavy-1.1", "mix-be-heavy-1.1", "mix-voice-heavy-1.1"]


def truth_rows(model, cids):
    out = defaultdict(dict)
    p = os.path.join(AG, f"truth_{model}.csv.gz")
    if not os.path.exists(p):
        return None
    with gzip.open(p, "rt") as fh:
        for r in csv.DictReader(fh):
            if r["cfg"] in cids and r["group"] in ("voice", "gaming", "gaming_normal"):
                out[(r["cfg"], int(r["rep"]))][r["group"]] = r
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    D = S.bucket_depths()
    rows = []
    for model in MODELS:
        T = truth_rows(model, set(CFGS.values()))
        if not T:
            continue
        X = S.SCN[model]
        C = float(X["C"])
        for rep in range(1, 11):
            env, B, w = t1.bounds(model, rep)
            for (rule, tb), cid in CFGS.items():
                g = T.get((cid, rep))
                if not g:
                    continue
                if tb == "flow":
                    e2 = {c: dict(env[c]) for c in S.CLS}
                    e2["voice"]["sigma_bits"] = min(env["voice"]["sigma_bits"], X["nv"] * D["flow_voice"] * 8)
                    e2["gaming"]["sigma_bits"] = min(env["gaming"]["sigma_bits"], len(X["gaming"]) * D["flow_gaming"] * 8)
                    Bx = t1.bound_sp(e2, C) if rule == "SP" else t1.bound_wfq(e2, C, w)
                else:
                    Bx = B[rule]
                buf = S.buffers(int(C))                                    # class buffer, packets (one delay budget at C)
                for c in ("voice", "gaming"):
                    gk = "gaming_normal" if (c == "gaming" and "gaming_normal" in g) else c
                    if gk not in g:
                        continue
                    r = g[gk]
                    b = Bx[c]
                    rate = b.get("rate_bps", float("nan"))
                    cap_ms = 1e3 * buf[c] * 1514 * 8 / rate if rate and rate > 0 else float("inf")
                    eff = min(b["delay_ms"], cap_ms) if b["valid"] else cap_ms
                    rows.append([model, rep, rule, tb, c, f"{env[c]['sigma_bits'] / 8e3:.1f}", f"{b['delay_ms']:.2f}", b["valid"],
                                 f"{cap_ms:.2f}", f"{eff:.2f}", r["d_max"], r["d_p99"], r["late_pct"], r["lost_pct"],
                                 float(r["d_max"]) <= eff])
    with open(os.path.join(OUT, "t1_check.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["model", "rep", "rule", "bucket", "class", "sigma_kB_trace", "bound_ms", "stable", "buffer_cap_ms", "effective_bound_ms",
                    "d_max_ms", "d_p99_ms", "late_pct", "lost_pct", "bound_holds"])
        w.writerows(rows)
    # summary
    agg = defaultdict(lambda: [0, 0, 0.0, 0.0])
    for r in rows:
        k = (r[0], r[2], r[3], r[4])
        a = agg[k]
        a[0] += 1
        a[1] += int(bool(r[14]))
        a[2] = max(a[2], float(r[10]))
        a[3] = max(a[3], float(r[9]))
    for k, a in sorted(agg.items()):
        print(f"{k[0]:22s} {k[1]:8s} bucket={k[2]:5s} {k[3]:7s} bound holds {a[1]}/{a[0]} seeds; worst measured max {a[2]:8.1f} ms; "
              f"worst effective bound (min of burst bound, buffer cap) {a[3]:9.1f} ms")


if __name__ == "__main__":
    main()
