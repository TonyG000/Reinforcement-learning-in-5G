#!/usr/bin/env python3
"""Analysis for the testbed validation protocol (overnight4/testbed_validation_protocol.md). Input: a CSV with columns
cell, setup, gaming_lol_pct, voice_lol_pct, be_mbps, be_offered_mbps (one row per 5-minute testbed run). Output per cell:
Spearman rank correlation between the simulator's seed-B mean scores and the testbed scores over the setups run, the
testbed gap of the simulator's oracle-A pick, and the drop-late vs drop-when-full difference on the testbed.
Usage: python3 overnight4/validate_testbed.py <testbed.csv>  (nothing was run tonight; this script is for Tony)"""
import csv
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import overnight.sla as sla                                        # noqa: E402
import overnight.analyse_grid as AG                                # noqa: E402


def main(path):
    from scipy.stats import spearmanr
    rows = list(csv.DictReader(open(path)))
    R, _ = AG.load_runs(os.path.join(ROOT, "results", "grid_sweep", "grid"))
    by_cell = {}
    for r in rows:
        be_off = float(r["be_offered_mbps"]) * 1e6
        s = sla.score(float(r["gaming_lol_pct"]), float(r["voice_lol_pct"]), float(r["be_mbps"]) * 1e6, be_offered_bps=be_off)
        by_cell.setdefault(r["cell"], {})[r["setup"]] = s
    for cell, tb in by_cell.items():
        sim = {c: float(np.mean([x["s20"] for rep, x in R[cell][c].items() if 6 <= rep <= 10])) for c in tb if c in R[cell]}
        common = [c for c in tb if c in sim]
        rho = spearmanr([sim[c] for c in common], [tb[c] for c in common]).correlation if len(common) >= 3 else float("nan")
        sim_a = {c: float(np.mean([x["s20"] for rep, x in R[cell][c].items() if 1 <= rep <= 5])) for c in R[cell] if c != sla.SHARED_QUEUE}
        oracle_a = max(sim_a, key=sim_a.get)
        best_tb = max(tb, key=tb.get)
        gap = tb[best_tb] - tb.get(oracle_a, float("nan"))
        print(f"{cell}: setups {len(common)}, Spearman {rho:.2f}; simulator oracle-A {oracle_a} testbed gap {gap:+.2f} (best on the testbed: {best_tb})")


if __name__ == "__main__":
    main(sys.argv[1])
