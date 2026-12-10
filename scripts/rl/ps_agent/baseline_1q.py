#!/usr/bin/env python3
"""Frozen simulator predictions for the stock-UPF baseline (14 Oct 2026): one shared first-in-first-out queue for all
traffic, no classes, no priority, drop when full (configuration 1q|-|-|FIFO|tail|none; buffer = the three class buffers
together). Next to it the standard 5G-priority baseline 1pc|-|SP|FIFO|tail|none. Scored as everywhere: voice and gaming
misses, best-effort delivered, the gate (voice misses <= 1 %, best-effort >= 5 % of the link while waiting).
  12 test mixes x seeds 1-10, and the confirm points g0.90 / g1.10 x seeds 1-3; scoring offsets 0 and 0.65 ms.
Output results/pktsched/baseline_1q/predictions.json (saved before any testbed run of 1q)"""
import json
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import ps_study3 as S                                              # noqa: E402
import ps_study3_an as A                                           # noqa: E402
import phase2b as B                                                # noqa: E402

CFGS = ("1q|-|-|FIFO|tail|none", "1pc|-|SP|FIFO|tail|none")
OUT = os.path.join(S.P.ROOT, "results", "pktsched", "baseline_1q")


def job(a):
    scn, rep, c, off = a
    S.SCORE_OFFSET_MS = off
    g, lf = S.sim_one(scn, rep, c)
    gk = "gaming_normal" if "gaming_normal" in g else "gaming"
    gg = dict(g, be=dict(g.get("be", {}), be_share_median=lf["be_share_median"]))
    return a, dict(voice=g["voice"]["miss_pct"], gaming=g[gk]["miss_pct"], heavy=g.get("gaming_heavy", {}).get("miss_pct"),
                   be=g["be"]["thr_mbps"], gate=A.gate_of(gg)[0], d95_gaming=g[gk].get("d_p95"))


def main():
    os.makedirs(OUT, exist_ok=True)
    keys = B.test_keys()
    S.bucket_depths()
    jobs = [(k, r, c, off) for k in keys for r in range(1, 11) for c in CFGS for off in (0.0, 0.65)]
    jobs += [(k, r, c, off) for k in ("g0.90", "g1.10") for r in (1, 2, 3) for c in CFGS for off in (0.0, 0.65)]
    with Pool(24) as pool:
        rr = pool.map(job, jobs, chunksize=2)
    res = {}
    for (k, r, c, off), v in rr:
        res.setdefault(c, {}).setdefault(f"off{off:g}", {}).setdefault(k, {})[r] = v
    summ = {}
    for c in CFGS:
        for o in ("off0", "off0.65"):
            xs = [v for k in keys for v in res[c][o][k].values()]
            summ[f"{c} {o}"] = dict(misses=sum(x["voice"] + x["gaming"] for x in xs) / len(xs), gate_failures=sum(not x["gate"] for x in xs),
                                    runs=len(xs), be=sum(x["be"] for x in xs) / len(xs))
    json.dump(dict(method=__doc__, saved_at=time.strftime("%Y-%m-%d %H:%M:%S"), summary=summ, runs=res), open(os.path.join(OUT, "predictions.json"), "w"), indent=1, default=float)
    print(json.dumps(summ, indent=1))
    for k in keys + ["g0.90", "g1.10"]:
        x = res[CFGS[0]]["off0"][k]
        print(k, "1q voice %.1f gaming %.1f be %.2f gate %d/%d" % (sum(v["voice"] for v in x.values()) / len(x), sum(v["gaming"] for v in x.values()) / len(x),
                                                               sum(v["be"] for v in x.values()) / len(x), sum(v["gate"] for v in x.values()), len(x)))


if __name__ == "__main__":
    main()
