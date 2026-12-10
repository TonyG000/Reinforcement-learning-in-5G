#!/usr/bin/env python3
"""Overnight 4 rule family and non-learned policies on any table. R0..R3 from brief 2; R4 = R1 plus per-flow features:
heavy-flow flag -> per-flow bucket; threshold theta = a - b * voice_share, (a, b) grid-searched on the training mixes.
A policy is a function (vg_load, voice_share, heavy_flag) -> setup. Tables are loaded with overnight.analyse_grid.load_runs
and summarised per (mix, setup) over the requested seeds. Also: oracle-A / scoring on B for halving tables."""
import glob
import json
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
import overnight2.rules as RU                                      # noqa: E402

V4 = os.path.join(ROOT, "results", "v4")
A_SEEDS, B_SEEDS = {1, 2, 3, 4, 5}, {6, 7, 8, 9, 10}


def load_table(part, seeds=None):
    """-> M[mix][setup] means over the given seeds (None = all seeds present)"""
    d = os.path.join(V4, part)
    if not os.path.isdir(d):
        d = os.path.join(ROOT, "results", "grid_sweep", part)
    R, _ = AG.load_runs(d)
    if seeds is not None:
        R2 = {k: {c: {r: x for r, x in runs.items() if r in seeds} for c, runs in v.items()} for k, v in R.items()}
        R = {k: {c: runs for c, runs in v.items() if runs} for k, v in R2.items()}
    return AG.summarise(R, [k for k in R if R[k]]), R


def feats(d):
    """(vg_load, voice_share of offered bytes, heavy flag) of a mix description"""
    vg = d["vg_ach"]
    tot = d["voice_ach"] + d["gaming_ach"] + max(d["be_ach"], 0)
    vshare = d["voice_ach"] / tot if tot > 0 else 0.05
    heavy = 1.0 if d.get("heavy") is not None else 0.0
    return vg, vshare, heavy


def r4(a, b):
    def f(vg, vshare, heavy):
        theta = a - b * vshare
        tb = "flow" if heavy else "none"
        return f"1pc|-|SP|FIFO|late|{tb}" if vg <= theta else f"1pc|-|WFQ-gbr|FIFO|late|{tb}"
    return f


NONLEARNED = {
    "best single safe setup": None,                                     # filled from the training table
    "strict priority": lambda vg, vs, h: sla.STRICT_PRIORITY,
    "shared queue": lambda vg, vs, h: sla.SHARED_QUEUE,
    "R0 (run 1 rule)": lambda vg, vs, h: sla.rule_cid(vg),
    "R1 (theta 0.91)": lambda vg, vs, h: RU.r1(0.91, vg),
    "R2 (strict priority + class policer)": lambda vg, vs, h: RU.r2(vg),
    "R3 (theta 0.95, class policer)": lambda vg, vs, h: RU.r3(0.95, vg),
}
PCF_SETS = {"PCF-reach strict, drop-when-full": RU.PCF_VARIANTS["PCF-reach strict, drop-when-full default"],
            "PCF-reach strict, drop-late": RU.PCF_VARIANTS["PCF-reach strict, drop-late default"],
            "PCF-reach generous, drop-when-full": RU.PCF_VARIANTS["PCF-reach generous, drop-when-full default"],
            "PCF-reach generous, drop-late": RU.PCF_VARIANTS["PCF-reach generous, drop-late default"]}


def tune_r4(M, mixes, descr):
    """grid search (a, b) on training mixes: a in 0.80..1.00 step 0.01, b in {0, 0.5, 1, 2, 4}"""
    best = None
    for a in [round(0.80 + 0.01 * i, 2) for i in range(21)]:
        for b in (0.0, 0.5, 1.0, 2.0, 4.0):
            f = r4(a, b)
            sc = float(np.mean([M[k][f(*feats(descr[k]))]["s20"] for k in mixes]))
            if best is None or sc > best[0]:
                best = (sc, a, b)
    return best[1], best[2], best[0]


def best_single_safe(M, mixes, setups):
    safe = [c for c in setups if all(M[k][c]["viol"] == 0 for k in mixes)]
    return max(safe or setups, key=lambda c: float(np.mean([M[k][c]["s20"] for k in mixes])))


if __name__ == "__main__":
    print(__doc__)
