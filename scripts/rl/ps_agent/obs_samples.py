#!/usr/bin/env python3
"""The agent's observations as the live controller sees them, computed from simulated traffic (14 Oct 2026).
Live, the controller estimates the mix from the UPF's counters: every DECIDE_S s it takes the per-flow offered rates
since the last session change (the PCF knows when QoS flows are set up or released) and turns them into the 8-number
observation with live_cont.estimate (same formula as space.descriptor; heavy flow = largest gaming flow > 1.8 x the
median of the others). Training so far used the exact nominal descriptor instead; on the testbed the short-term swings
of the video traces then made the observation, and the agent's pick, change inside a stationary period.
Here: for each mix, a 5-minute stretch of traffic is generated exactly as for the live run (live_cont._schedule, one
period), and the observation is computed at the decision times 10, 20, ..., 290 s from the packets' send times.
  training mixes x seeds 11-15 and test mixes x seeds 1-10.
Output results/pktsched/phase2d/obs_samples.json: {mix key: [[obs at 10 s, 20 s, ...] per seed]}"""
import json
import os
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import live_cont as L                                              # noqa: E402
import phase2 as P2                                                # noqa: E402
import phase2b as B                                                # noqa: E402

S, P = L.S, L.P
OUT = os.path.join(P.ROOT, "results", "pktsched", "phase2d")
TIMES = [L.DECIDE_S * i for i in range(1, int(L.EPOCH_S // L.DECIDE_S))]


def obs_series(pk, p, times=TIMES):
    """observations at t0 + each time, from packets of the period (send time, payload), window since the period start"""
    cls = {int(f): c for f, c in p["classes"].items()}
    arr = {f: np.array(pk[f], dtype=float).reshape(-1, 2) for f in cls}
    wb = {f: np.array([P.wire(int(x)) * 8 for x in a[:, 1]]) for f, a in arr.items()}
    out = []
    for t in times:
        hi = p["t0"] + t
        rates = {f: float(wb[f][(a[:, 0] >= p["t0"]) & (a[:, 0] < hi)].sum()) / t for f, a in arr.items()}
        est = L.estimate(rates, cls, rates, sessions=True)
        out.append([float(x) for x in est["obs"]])
    return out


def job(a):
    mix, seed = a
    pk, plan = L._schedule(seed, [tuple(mix)], L.EPOCH_S)
    return a, obs_series(pk, plan[0])


def main():
    os.makedirs(OUT, exist_ok=True)
    train = [tuple(m) for m in B.train_pool()]
    test = [tuple(m) for m in B.TEST_EPOCHS]
    jobs = [(m, s) for m in train for s in range(11, 16)] + [(m, s) for m in test for s in range(1, 11)]
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 16) as pool:
        rr = pool.map(job, jobs, chunksize=4)
    res = {}
    for (m, s), ob in rr:
        res.setdefault(P2.mix_key(*m), {})[s] = ob
    json.dump(dict(method=__doc__, times=TIMES, samples={k: [v[s] for s in sorted(v)] for k, v in res.items()},
                   seeds={k: sorted(v) for k, v in res.items()}), open(os.path.join(OUT, "obs_samples.json"), "w"))
    for m in test:
        k = P2.mix_key(*m)
        o = np.array(res[k][1])
        import space as X
        print(k, "exact", np.round(X.descriptor(P2.register(*m)), 3), "\n   seed1 t=10", np.round(o[0], 3), " t=290", np.round(o[-1], 3),
              " heavy flags", int(o[:, 7].sum()), "/", len(o))


if __name__ == "__main__":
    main()
