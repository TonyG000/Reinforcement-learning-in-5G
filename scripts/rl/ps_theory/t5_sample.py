#!/usr/bin/env python3
"""T5 check on the phase-2 training mixes: 960 random configurations (uniform over the six stages) on random pool mixes and
training seeds, passed through the shield, simulated; counts gate failures by shield status. Output
results/pktsched/theory/t5_phase2_sample.json"""
import collections
import json
import os
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ps_agent"))
import ps_study3 as S                                              # noqa: E402
import phase2                                                      # noqa: E402
import space as X                                                  # noqa: E402
import t5                                                          # noqa: E402


def f(j):
    k, c, r, st, raw = j
    o = phase2.run_one(k, r, c)
    return dict(mix=k, raw=raw, executed=c, rep=r, status=st, fail=bool(o["fail"]), reason=o["reason"],
                raw_safe=t5.check(raw, k)[0])


def raw_run(j):
    k, c, r = j
    o = phase2.run_one(k, r, c)
    return bool(o["fail"])


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 960
    procs = int(sys.argv[2]) if len(sys.argv) > 2 else 16
    pool = [phase2.register(*m) for m in phase2.train_pool()]
    for k in pool:
        if k not in S.MAXFRAME:
            S.MAXFRAME[k] = S.max_frame_pkts(k, range(1, 11))
    rng = np.random.default_rng(11)
    jobs = []
    for _ in range(n):
        k = pool[int(rng.integers(len(pool)))]
        raw = X.to_cid([int(rng.integers(m)) for m in X.NVEC])
        c, st = t5.shield_or_flag(raw, k)
        jobs.append((k, c, int(rng.choice(X.TRAIN_REPS)), st, raw))
    with Pool(procs) as p:
        res = p.map(f, jobs)
        # the same raw (unshielded) configurations, for the comparison: how often would they have failed?
        raw_fail = p.map(raw_run, [(j[0], j[4], j[2]) for j in jobs])
    out = dict(n=n, by_status={}, raw_unshielded_failures=int(sum(raw_fail)),
               raw_unsafe_failures=int(sum(rf for rf, r in zip(raw_fail, res) if not r["raw_safe"])),
               raw_unsafe=int(sum(not r["raw_safe"] for r in res)))
    for st in ("safe", "shielded", "infeasible"):
        xs = [r for r in res if r["status"] == st]
        out["by_status"][st] = dict(runs=len(xs), failing=sum(r["fail"] for r in xs), reasons=dict(collections.Counter(r["reason"] for r in xs if r["fail"])))
    json.dump(out, open(os.path.join(S.P.ROOT, "results", "pktsched", "theory", "t5_phase2_sample.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))
