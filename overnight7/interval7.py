#!/usr/bin/env python3
"""Decision-interval sensitivity of the convergence experiment: both learners at 10, 20, 30 and 60 s (the interval sets
the number of decisions per 4-minute rollout: 24, 12, 8, 4), three seeds, 300 rollouts, same environment and criterion as
overnight7/learn7.py. Output: results/v7/interval_sensitivity7.{md,json}. Usage: python3 overnight7/interval7.py"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight7.learn7 as Lr                                     # noqa: E402
import overnight7.train7 as T7                                     # noqa: E402

mixes, T, Tt, pts = Lr.tables()
R = Lr.refs(mixes, T, Tt, pts)
out = {}
rows = ["| learner | decision interval | decisions per rollout | rollouts to converge (mean of 3 seeds) | hours of traffic | final gap to oracle |", "|---|---|---|---|---|---|"]
for name, actions in (("RL-UPF", None), ("RL-PCF", T7.PCF8)):
    for dec in (10.0, 20.0, 30.0, 60.0):
        Lr.ARMS[name] = dict(actions=actions, decide_s=dec, label=f"{name} {dec:.0f} s")
        cs = [Lr.run_curve(name, mixes, T, Tt, pts, 300, s) for s in (0, 1, 2)]
        conv = [Lr.converged(c) for c in cs]
        r = [a for a, _, _ in conv if a is not None]
        rr = float(np.mean(r)) if r else None
        fin = float(np.mean([f for _, _, f in conv]))
        out[f"{name}|{dec:.0f}"] = dict(rollouts=rr, steps=(rr * Lr.SEG_S / dec) if rr else None, final_gap=fin, per_seed=[dict(rollouts=a, steps=b, final=f) for a, b, f in conv])
        rows.append(f"| {name} | {dec:.0f} s | {int(Lr.SEG_S / dec)} | {rr if rr is None else f'{rr:.0f}'} | {'' if rr is None else f'{rr * Lr.SEG_S / 3600:.1f}'} | {fin:.2f} |")
json.dump(dict(results=out, references=R), open(os.path.join(Lr.OUT, "interval_sensitivity7.json"), "w"), indent=1)
L = ["# Decision-interval sensitivity of the convergence experiment", "", "Same environment and criterion as results/v7/convergence7.md (a rollout = one 4-minute segment on a random training mix; converged = within 1 point of the final level; three seeds). Only the decision interval changes, which sets how many decisions a rollout contains.", ""] + rows + ["", "References without learning: " + "; ".join(f"{k} {v:.2f}" for k, v in R.items()) + "."]
open(os.path.join(Lr.OUT, "interval_sensitivity7.md"), "w").write("\n".join(L) + "\n")
print("\n".join(rows))
