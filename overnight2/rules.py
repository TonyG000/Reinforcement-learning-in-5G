#!/usr/bin/env python3
"""T2: rule family tuned on the 48 training mixes (training table), scored on the 12 grid cells; PCF-reach variants.
  R0  run 1's rule: strict priority below 0.95 else WFQ guaranteed-rate; drop late; 1 queue per class; bucket per flow
  R1(theta)  strict priority below theta else WFQ guaranteed-rate; drop late; 1 queue per class; no bucket
  R2  strict priority + the aggregate class policer (bucket per class at the class's sum of guaranteed rates, the oracle's
      policer of run 1); drop late; 1 queue per class. The policer rate phi*C cannot be swept from the tables: the space
      has one class-bucket rate (sum of GFBR), so phi is the cell's own voice+gaming load (DECISIONS2 9).
  R3(theta)  R2 below theta, WFQ guaranteed-rate + class policer above
theta from 0.80 to 1.00 in steps of 0.01, chosen on the training mixes (mean SLA score at lambda 20); also with theta
chosen on the grid (optimistic). PCF-reach: strict / generous x vendor default drop-when-full / drop-late.
Output results/rules/rules.md, rules.json. Usage: python3 overnight2/rules.py"""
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
import overnight.grid as G                                         # noqa: E402
import overnight.analyse_grid as AG                                # noqa: E402
import overnight2.metrics as MT                                    # noqa: E402

OUT = os.path.join(ROOT, "results", "rules")
THETAS = [round(0.80 + 0.01 * i, 2) for i in range(21)]


def r1(theta, vg):
    return "1pc|-|SP|FIFO|late|none" if vg <= theta else "1pc|-|WFQ-gbr|FIFO|late|none"


def r2(vg):
    return "1pc|-|SP|FIFO|late|class"


def r3(theta, vg):
    return "1pc|-|SP|FIFO|late|class" if vg <= theta else "1pc|-|WFQ-gbr|FIFO|late|class"


PCF_VARIANTS = {
    "PCF-reach strict, drop-when-full default": [f"1pc|-|{o}|FIFO|tail|{tb}" for o in ("SP", "WFQ-gbr") for tb in ("none", "flow")],
    "PCF-reach strict, drop-late default": [f"1pc|-|{o}|FIFO|late|{tb}" for o in ("SP", "WFQ-gbr") for tb in ("none", "flow")],
    "PCF-reach generous, drop-when-full default": [f"1pc|-|{o}|FIFO|tail|{tb}" for o in ("SP", "WFQ-gbr", "WFQ-prio", "WFQ-pdb") for tb in ("none", "flow")],
    "PCF-reach generous, drop-late default": [f"1pc|-|{o}|FIFO|late|{tb}" for o in ("SP", "WFQ-gbr", "WFQ-prio", "WFQ-pdb") for tb in ("none", "flow")],
}


def main():
    os.makedirs(OUT, exist_ok=True)
    T = MT.Table()
    J = T.J
    train = list(J["train"])
    Rt, _ = AG.load_runs(os.path.join(ROOT, "results", "grid_sweep", "train"))
    Mt = AG.summarise(Rt, train)
    vgt = {k: J["train"][k]["vg_ach"] for k in train}
    best_t = {k: max(Mt[k][c]["s20"] for c in T.setups) for k in train}

    def train_gap(rule):
        return float(np.mean([best_t[k] - Mt[k][rule(vgt[k])]["s20"] for k in train]))

    def grid_gap(rule):
        return T.policy_metrics({k: [rule(T.vg[k])] for k in T.cells})["agg"]["hard"]["score_gap_20"]

    fam = {}
    fam["R0 (run 1 rule, per-flow bucket)"] = dict(rule=lambda vg: sla.rule_cid(vg), params="theta 0.95 fixed")
    fam["R2 (strict priority + class policer, drop late)"] = dict(rule=r2, params="none")
    for name, fn in (("R1", r1), ("R3", r3)):
        tg = {th: train_gap(lambda vg, th=th: fn(th, vg)) for th in THETAS}
        gg = {th: grid_gap(lambda vg, th=th: fn(th, vg)) for th in THETAS}
        th_t = min(THETAS, key=lambda th: (tg[th], abs(th - 0.95)))
        th_g = min(THETAS, key=lambda th: (gg[th], abs(th - 0.95)))
        fam[f"{name} (theta tuned on training mixes = {th_t:.2f})"] = dict(rule=lambda vg, th=th_t, fn=fn: fn(th, vg), params=f"theta {th_t:.2f}", sweep_train=tg, sweep_grid=gg)
        fam[f"{name} (theta chosen on the grid = {th_g:.2f}, optimistic)"] = dict(rule=lambda vg, th=th_g, fn=fn: fn(th, vg), params=f"theta {th_g:.2f}")
    P = {n: {k: [d["rule"](T.vg[k])] for k in T.cells} for n, d in fam.items()}
    for n, cands in PCF_VARIANTS.items():
        P[n] = {k: [T.best(cands, k)] for k in T.cells}
    P["best single safe setup (reference)"] = {k: [json.load(open(os.path.join(ROOT, "results", "grid_sweep", "gates.json")))["best_single_safe"]] for k in T.cells}
    res = {n: T.policy_metrics(p) for n, p in P.items()}
    L = ["# Rule family and PCF-reach variants (T2): core20, lambda 20, grid cells; regimes by achieved load", "",
         "Values: SLA score gap to the oracle / gaming pp gap / best-effort-starving runs / voice-violating runs. Hard cells = near capacity + overload (6).", "",
         "| policy | light (6) | near capacity (5) | overload (1) | hard (6) | all (12) | training-mix score gap (mean over 48) |", "|---|---|---|---|---|---|---|"]
    for n, r in res.items():
        a = r["agg"]
        tgap = f"{train_gap(fam[n]['rule']):.2f}" if n in fam else ""
        L.append(f"| {n} | " + " | ".join(f"{a[g]['score_gap_20']:.2f} / {a[g]['gaming_gap']:+.2f} / {a[g]['be_starved_runs_total']:.0f} / {a[g]['voice_viol_runs_total']:.0f}" for g in MT.GROUPS) + f" | {tgap} |")
    L += ["", "## theta sweeps (score gap: training mixes mean / grid hard cells)", "", "| theta | R1 train | R1 grid hard | R3 train | R3 grid hard |", "|---|---|---|---|---|"]
    r1d = [d for n, d in fam.items() if n.startswith("R1 (theta tuned")][0]
    r3d = [d for n, d in fam.items() if n.startswith("R3 (theta tuned")][0]
    for th in THETAS:
        L.append(f"| {th:.2f} | {r1d['sweep_train'][th]:.2f} | {r1d['sweep_grid'][th]:.2f} | {r3d['sweep_train'][th]:.2f} | {r3d['sweep_grid'][th]:.2f} |")
    L += ["", "## PCF-reach picks per cell", "", "| cell | load | " + " | ".join(PCF_VARIANTS) + " |", "|---|---|" + "---|" * len(PCF_VARIANTS)]
    for k in T.cells:
        L.append(f"| {k} | {T.vg[k]:.3f} | " + " | ".join(f"{AG.words(P[n][k][0])} ({res[n]['per_cell'][k]['score_gap_20']:.2f})" for n in PCF_VARIANTS) + " |")
    best_rule = min([n for n in fam if "optimistic" not in n], key=lambda n: res[n]["agg"]["hard"]["score_gap_20"])
    L += ["", f"Best tuned rule (not optimistic) on the hard cells: **{best_rule}**, score gap {res[best_rule]['agg']['hard']['score_gap_20']:.2f}."]
    open(os.path.join(OUT, "rules.md"), "w").write("\n".join(L) + "\n")
    json.dump(dict(policies=P, hard=dict((n, r["agg"]["hard"]) for n, r in res.items()), best_rule=best_rule,
                   best_rule_hard_gap=res[best_rule]["agg"]["hard"]["score_gap_20"],
                   sweeps=dict(R1=dict(train=r1d["sweep_train"], grid=r1d["sweep_grid"]), R3=dict(train=r3d["sweep_train"], grid=r3d["sweep_grid"]))),
              open(os.path.join(OUT, "rules.json"), "w"), indent=1, default=str)
    print("\n".join(L[:len(res) + 7]))
    print(L[-1])


if __name__ == "__main__":
    main()
