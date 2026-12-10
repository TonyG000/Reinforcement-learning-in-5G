#!/usr/bin/env python3
"""11 Nov 2026 (Tony): 95 % block-bootstrap CIs (blocks of 3 windows, 2000 resamples, summary7.block_boot) for the paper's
Fig 4a bars (mean testbed penalty per distribution and arm) and Fig 5 points (per traffic intensity), from the stored testbed
runs only (same runs as results/v7/export/*.csv, export_dqn7.py). Output: results/rev_nov5/testbed_mean_penalty_ci.csv,
results/rev_nov5/testbed_penalty_by_load_ci.csv. 'mean of four' pools the windows of the four distributions (440 per arm)."""
import csv
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import summary7 as S                                               # noqa: E402

OUT = os.path.join(ROOT, "results", "rev_nov5")
DISTS = ["balanced", "gaming-heavy", "video-heavy", "voice-video"]; RHOS = [0.6, 0.8, 1.0, 1.2, 1.4]
ARMS = [("fixed", "fixed"), ("rule", "rule"), ("dqnpcf", "DQN RL-PCF"), ("dqn", "DQN RL-UPF")]


def main():
    R = S.load_runs()
    W = {(d, k): S.ws_of(R[d][k][-1]) for d in DISTS for k, _ in ARMS if k in R.get(d, {})}
    pen = lambda ws: np.array([-w["score"] for w in ws], float)
    a, b = [], []
    for d in DISTS + ["mean of four"]:
        for k, lab in ARMS:
            ws = W.get((d, k)) if d != "mean of four" else sum((W[(x, k)] for x in DISTS if (x, k) in W), [])
            if not ws or (d == "mean of four" and any((x, k) not in W for x in DISTS)):
                continue
            p = pen(ws); lo, hi = S.block_boot(p)
            a.append([d, lab, len(p), f"{p.mean():.2f}", f"{lo:.2f}", f"{hi:.2f}"])
            for r in RHOS:
                q = pen([w for w in ws if abs(w["rho"] - r) < 1e-6]); lo, hi = S.block_boot(q)
                b.append([d, lab, r, len(q), f"{q.mean():.2f}", f"{lo:.2f}", f"{hi:.2f}"])
    with open(os.path.join(OUT, "testbed_mean_penalty_ci.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["distribution", "arm", "n_windows", "mean", "ci_lo", "ci_hi"]); w.writerows(a)
    with open(os.path.join(OUT, "testbed_penalty_by_load_ci.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["distribution", "arm", "rho", "n_windows", "mean", "ci_lo", "ci_hi"]); w.writerows(b)
    for r in a: print(r)
    for r in b: print(r)


if __name__ == "__main__":
    main()
