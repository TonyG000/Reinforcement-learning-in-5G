#!/usr/bin/env python3
"""results/v7/sim_vs_testbed7.md: where the simulator misleads. For every testbed run and intensity segment: the setups the
arm had installed (share of the segment's scored windows), the simulator's objective for those setups on the same
distribution and intensity (results/v7/sweep.jsonl, mean of two seeds, window-share weighted) and the testbed's mean
objective over the segment; the difference is the simulator-to-testbed gap of that arm at that intensity. Also the
simulator's own oracle for the point, so the reader sees what the policy was aiming at.
Usage: python3 overnight7/sim_vs_tb7.py"""
import json
import os
import sys
from collections import Counter

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight7.multi as M                                       # noqa: E402
import overnight7.summary7 as S7                                   # noqa: E402


def sim_table():
    R, _ = M.load()
    T = {}
    for r in R:
        T.setdefault((r["dist"], round(r["rho"], 1)), {}).setdefault(r["cid"], []).append(M.obj_of(r))
    return {k: {c: float(np.mean(v)) for c, v in d.items()} for k, d in T.items()}


def running_of(m):
    """running setup per window, forward-filled from the decision log (the initial setup before the first decision)"""
    cur = m.get("policy", "").split("fixed:")[-1] if m.get("arm") == "fixed" else None
    out = []
    for w in m["windows"]:
        if w.get("running"):
            cur = w["running"]
        out.append(cur)
    return out


def main():
    T = sim_table()
    R = S7.load_runs()
    pol = json.load(open(os.path.join(M.OUT, "policy7.json")))
    L = ["# Simulator against testbed, per arm and intensity (objective `%s`)" % M.OBJ, "",
         "sim = the simulator's objective of the setups the arm had installed during the segment (weighted by their share of the scored windows); testbed = the mean objective of the same windows; gap = testbed - sim (negative: the testbed is worse than the simulator promised). oracle = the simulator's best setup for the point and its value.", "",
         "| distribution | rho | arm | installed setups (share) | sim | testbed | gap | simulator oracle |", "|---|---|---|---|---|---|---|---|"]
    J = {}
    for dist, runs in R.items():
        for key, name in S7.ARMS:
            if key not in runs:
                continue
            m = runs[key][-1]
            run = running_of(m)
            if key != "fixed" and all(r is None for r in run):
                run = [pol["bss"] if r is None else r for r in run]
            for rho in M.RHOS:
                idx = [i for i, w in enumerate(m["windows"]) if not w["settle"] and not np.isnan(w["score"]) and w["label"] == f"rho{rho:.1f}"]
                if not idx:
                    continue
                cnt = Counter(run[i] or pol["bss"] for i in idx)
                d = T.get((dist, rho), {})
                sim = sum(d.get(c, np.nan) * n for c, n in cnt.items()) / len(idx)
                tb = float(np.mean([m["windows"][i]["score"] for i in idx]))
                orc = max(d, key=d.get) if d else None
                J[f"{dist}|{rho}|{key}"] = dict(sim=sim, testbed=tb, gap=tb - sim, setups=dict(cnt), oracle=orc, oracle_value=d.get(orc))
                L.append(f"| {dist} | {rho:.1f} | {name.split(' (')[0]} | " + ", ".join(f"`{c}` {100 * n / len(idx):.0f} %" for c, n in cnt.most_common(3)) + f" | {sim:.1f} | {tb:.1f} | {tb - sim:+.1f} | `{orc}` {d.get(orc, float('nan')):.1f} |")
    json.dump(J, open(os.path.join(M.OUT, "sim_vs_testbed7.json"), "w"), indent=1)
    open(os.path.join(M.OUT, "sim_vs_testbed7.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
