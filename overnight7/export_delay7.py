#!/usr/bin/env python3
"""Export (5 Nov 15:00): per-class queueing delay (p99 and max, ms) per load level from stored testbed runs.
Queueing delay = one-way delay minus the run's baseline (10-s-bin minimum one-way delay over all flows, 3-point median),
as in live7.analyse7; packets later than the loss timeout (5 s) count as lost and are excluded; a packet belongs to the
load level of its send time. Output: results/v7/export/testbed_queueing_delay.csv
(distribution, arm, class, load, p99_ms, max_ms, n_packets). Usage: python3 overnight7/export_delay7.py [arm keys...]"""
import csv
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p_ in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p_))
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
import ps_testbed as P                                             # noqa: E402
import overnight7.multi as M                                       # noqa: E402
import summary7 as S                                               # noqa: E402

RUNS = os.path.join(ROOT, "results", "v7", "testbed", "runs")
OUT = os.path.join(ROOT, "results", "v7", "export")
DISTS = ["balanced", "gaming-heavy", "video-heavy", "voice-video"]
LAB = {"dqnpcf": "DQN RL-PCF", "dqn": "DQN RL-UPF", "fixed": "fixed", "rule": "rule", "ppo": "PPO RL-UPF", "ppopcf": "PPO RL-PCF"}
PRE, BIN = 3.0, 10.0


def run_delays(d):
    meta = json.load(open(os.path.join(d, "meta.json")))
    recs = P.load_meter(d)
    sz = np.load(os.path.join(d, "schedule.npz"))
    cls_of = {f["fid"]: f["cls"] for f in meta["flows"]}
    epoch = meta["epoch_s"]
    rhos = [p["rho"] for p in meta["periods"]]
    allp = {}
    for f in cls_of:
        st = sz[str(f)]
        if f not in recs:
            continue
        a = P.parse_meter(recs[f], len(st))
        _, first = np.unique(a["seq"], return_index=True)
        allp[f] = (st, a[first])
    binmin = {}
    for f, (st, u) in allp.items():
        owd = (u["rx"] - u["ns"]) / 1e6
        bi = (u["ns"] / 1e9 // BIN).astype(int)
        order = np.argsort(bi, kind="stable")
        bs, idx = np.unique(bi[order], return_index=True)
        for m, v in zip(bs, np.minimum.reduceat(owd[order], idx)):
            binmin[m] = min(binmin.get(m, v), float(v))
    ms = np.array(sorted(binmin)); base = np.array([binmin[m] for m in ms])
    sm = np.array([np.median(base[max(0, i - 1):i + 2]) for i in range(len(base))])
    basef = lambda t: np.interp(t / BIN, ms + 0.5, sm)
    rows = {}
    for f, (st, u) in allp.items():
        qd = (u["rx"] - u["ns"]) / 1e6 - basef(u["ns"] / 1e9)
        ok = qd <= P.LOSS_TIMEOUT_MS
        seg = np.clip(((st[u["seq"][ok], 0] - PRE) // epoch).astype(int), 0, len(rhos) - 1)
        for s in range(len(rhos)):
            m = seg == s
            if np.any(m):
                rows.setdefault((cls_of[f], rhos[s]), []).append(qd[ok][m])
    return {k: np.concatenate(v) for k, v in rows.items()}


def main():
    keys = sys.argv[1:] or ["dqnpcf", "dqn"]
    R = S.load_runs()
    os.makedirs(OUT, exist_ok=True)
    out = []
    for d in DISTS:
        for key in keys:
            if key not in R.get(d, {}):
                continue
            m = R[d][key][-1]
            dl = run_delays(os.path.join(RUNS, m["run"]))
            for c in M.NAMES:
                for rho in M.RHOS:
                    a = dl.get((c, rho))
                    if a is None or not len(a):
                        out.append([d, LAB.get(key, key), c, rho, "", "", 0]); continue
                    out.append([d, LAB.get(key, key), c, rho, f"{np.percentile(a, 99):.2f}", f"{a.max():.2f}", len(a)])
            print(d, LAB.get(key, key), m["run"], flush=True)
    with open(os.path.join(OUT, "testbed_queueing_delay.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["distribution", "arm", "class", "load", "p99_ms", "max_ms", "n_packets"]); w.writerows(out)
    print(len(out), "rows ->", os.path.join(OUT, "testbed_queueing_delay.csv"))


if __name__ == "__main__":
    main()
