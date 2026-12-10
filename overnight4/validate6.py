#!/usr/bin/env python3
"""T6 oracle validation on the 12 grid cells. V1: all 528 setups on 10 NEW seeds (16..25, table results/v4/gridv); selection
bias per cell = in-sample oracle score (seeds 1..10, run 1 table) minus the out-of-sample score of the same setup.
V2: oracle as a set (within 0.3 points of the best, or not distinguishable by a one-sided paired bootstrap at 95 % over
seeds), size and structures per cell, on both seed sets. V3: sensitivity (lambda 0/5/20/100; core20 vs legacy budgets;
best-effort floor 3/5/10 %; voice threshold 1/2 %): which structures win. V4: paired drop-late vs drop-when-full per
(outer, bucket, queue) per cell; strict-priority-to-WFQ switch against Eq. 3. V5 verdict.
Output results/v4/validation.md, validation.json. Usage: python3 overnight4/validate6.py"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import ps_study3 as S                                              # noqa: E402
import overnight.sla as sla                                        # noqa: E402
import overnight.analyse_grid as AG                                # noqa: E402
import overnight4.gen4 as G4                                       # noqa: E402

V4 = os.path.join(ROOT, "results", "v4")
SETUPS = sla.all_setups()


def structure(c):
    d = S.parse_cid(c)
    return f"{AG.outer_of(c)}|{d['drop']}|{d['tb']}|{d['setup']}"


def load(part_dir):
    R, _ = AG.load_runs(part_dir)
    return R


def score_variant(x, lam=20.0, floor=0.05, vthr=1.0, legacy=False):
    g = x["gaming_legacy"] if legacy else x["gaming"]
    v = x["voice_legacy"] if legacy else x["voice"]
    s = -g
    if x["backlogged"] and not np.isnan(x["be_bps"]):
        fl = min(floor * sla.C_BPS, x["be_off"] * 1e6) if x["be_off"] > 0 else floor * sla.C_BPS
        s -= lam * max(0.0, 1.0 - x["be_bps"] / fl) if fl > 0 else 0.0
    if v > vthr:
        s -= 100.0
    return s


def oracle_set(runs, seeds, key=lambda x: x["s20"], n_boot=1000):
    """setups within 0.3 of the best mean or not distinguishable from it (one-sided paired bootstrap over seeds)"""
    cands = [c for c in runs if c != sla.SHARED_QUEUE and all(r in runs[c] for r in seeds)]
    means = {c: float(np.mean([key(runs[c][r]) for r in seeds])) for c in cands}
    best = max(means, key=means.get)
    rng = np.random.default_rng(0)
    out = []
    for c in cands:
        if means[best] - means[c] <= 0.3:
            out.append(c); continue
        d = np.array([key(runs[best][r]) - key(runs[c][r]) for r in seeds])
        bs = [rng.choice(d, len(d)).mean() for _ in range(n_boot)]
        if np.percentile(bs, 5) <= 0:                               # cannot say best > c at 95 %
            out.append(c)
    return best, means, out


def main():
    J = G4.register_all()
    cells = list(J["gridv"])
    Rin = load(os.path.join(ROOT, "results", "grid_sweep", "grid"))
    Rout = load(os.path.join(V4, "gridv"))
    vg = {k: J["gridv"][k]["vg_ach"] for k in cells}
    reg = {k: J["gridv"][k]["regime"] for k in cells}
    L = ["# Oracle validation (T6) on the 12 grid cells", ""]
    V = {}
    # V1
    L += ["## V1 selection bias: in-sample oracle (seeds 1-10) scored on 10 new seeds (16-25)", "", "| cell | regime | in-sample oracle | in-sample score | out-of-sample score of the same setup | bias | out-of-sample oracle | same structure |", "|---|---|---|---|---|---|---|---|"]
    v1 = {}
    for k in cells:
        if k not in Rout or not Rout[k]:
            continue
        s_in = {c: float(np.mean([x["s20"] for x in Rin[k][c].values()])) for c in SETUPS if c in Rin[k]}
        s_out = {c: float(np.mean([x["s20"] for x in Rout[k][c].values()])) for c in SETUPS if c in Rout[k]}
        oi = max(s_in, key=s_in.get); oo = max(s_out, key=s_out.get)
        bias = s_in[oi] - s_out[oi]
        v1[k] = dict(oracle_in=oi, in_score=s_in[oi], out_score=s_out[oi], bias=bias, oracle_out=oo, out_best=s_out[oo], same_structure=structure(oi) == structure(oo))
        L.append(f"| {k} | {reg[k]} | {AG.words(oi)} | {s_in[oi]:.2f} | {s_out[oi]:.2f} | {bias:+.2f} | {AG.words(oo)} ({s_out[oo]:.2f}) | {'yes' if v1[k]['same_structure'] else 'no'} |")
    hard = [k for k in v1 if reg[k] != "light"]
    V["V1"] = dict(per_cell=v1, bias_hard_mean=float(np.mean([v1[k]["bias"] for k in hard])) if hard else float("nan"), bias_hard_max=float(np.max([abs(v1[k]["bias"]) for k in hard])) if hard else float("nan"))
    L.append(f"\nSelection bias over the hard cells: mean {V['V1']['bias_hard_mean']:+.2f}, max |bias| {V['V1']['bias_hard_max']:.2f} points.")
    # V2
    L += ["", "## V2 oracle as a set (within 0.3 of the best or not separable by a one-sided paired bootstrap at 95 %)", "", "| cell | set size (seeds 1-10) | structures (seeds 1-10) | set size (seeds 16-25) | structures (seeds 16-25) | structures agree |", "|---|---|---|---|---|---|"]
    v2 = {}
    for k in cells:
        if k not in Rout or not Rout[k]:
            continue
        b1, m1, s1 = oracle_set(Rin[k], list(range(1, 11)))
        b2, m2, s2 = oracle_set(Rout[k], list(range(16, 26)))
        st1, st2 = {structure(c) for c in s1}, {structure(c) for c in s2}
        agree = structure(b1) in st2 and structure(b2) in st1
        v2[k] = dict(size_in=len(s1), size_out=len(s2), structures_in=sorted(st1), structures_out=sorted(st2), agree=agree)
        L.append(f"| {k} | {len(s1)} | {len(st1)}: {', '.join(sorted(st1))[:160]} | {len(s2)} | {len(st2)}: {', '.join(sorted(st2))[:160]} | {'yes' if agree else 'no'} |")
    V["V2"] = v2
    # V3 sensitivity on the in-sample table
    L += ["", "## V3 sensitivity: oracle structure per cell under score variants (seeds 1-10)", "", "| variant | " + " | ".join(k.replace("grid-", "") for k in cells) + " |", "|---|" + "---|" * len(cells)]
    variants = {"lambda 0": dict(lam=0.0), "lambda 5": dict(lam=5.0), "lambda 20 (base)": dict(), "lambda 100": dict(lam=100.0), "legacy budgets": dict(legacy=True),
                "floor 3 %": dict(floor=0.03), "floor 10 %": dict(floor=0.10), "voice threshold 2 %": dict(vthr=2.0)}
    v3 = {}
    for name, kw in variants.items():
        row = []
        v3[name] = {}
        for k in cells:
            runs = Rin[k]
            means = {c: float(np.mean([score_variant(x, **kw) for x in runs[c].values()])) for c in SETUPS if c in runs}
            b = max(means, key=means.get)
            v3[name][k] = structure(b)
            row.append(structure(b))
        L.append(f"| {name} | " + " | ".join(row) + " |")
    V["V3"] = v3
    # V4 analytic cross-check
    L += ["", "## V4 analytic cross-check (seeds 1-10)", "", "| cell | load | pairs (outer, bucket, queue) where drop late beats drop when full / total | mean gain of drop late (points) | Eq. 3 predicts | oracle outer rule | agrees |", "|---|---|---|---|---|---|---|"]
    v4 = {}
    contra = []
    for k in cells:
        runs = Rin[k]
        means = {c: float(np.mean([x["s20"] for x in runs[c].values()])) for c in SETUPS if c in runs}
        pairs, wins, gains = 0, 0, []
        for c in SETUPS:
            d = S.parse_cid(c)
            if d["drop"] != "late":
                continue
            c2 = S.cid(d["setup"], d["inner"], d["outer"], d["wfq"], d["order"], "tail", d["tb"])
            if c2 in means:
                pairs += 1; wins += means[c] > means[c2]; gains.append(means[c] - means[c2])
        b = max(means, key=means.get)
        pred = "SP" if vg[k] <= 0.95 else "WFQ"
        oo = AG.outer_of(b)
        agree = (pred == "SP" and oo == "SP") or (pred == "WFQ" and oo.startswith("WFQ"))
        best_sp = max([c for c in means if AG.outer_of(c) == "SP"], key=means.get); best_wfq = max([c for c in means if AG.outer_of(c).startswith("WFQ")], key=means.get)
        tie = abs(means[best_sp] - means[best_wfq]) <= 0.05
        v4[k] = dict(pairs=pairs, late_wins=wins, late_gain_mean=float(np.mean(gains)), eq3_pred=pred, oracle_outer=oo, agree=agree, tie=tie)
        if not agree and not tie:
            contra.append(k)
        L.append(f"| {k} | {vg[k]:.3f} | {wins} / {pairs} | {np.mean(gains):+.2f} | {pred} | {oo} | {'tie' if tie else ('yes' if agree else 'NO')} |")
    V["V4"] = dict(per_cell=v4, contradictions=contra)
    L.append(f"\nCells where the oracle contradicts Eq. 3 (not a tie): {contra if contra else 'none'} (the knee lies between 0.88 and 0.92 on this traffic, B1 of run 2).")
    # V5
    agree_all = all(v["agree"] for v in v2.values()) if v2 else False
    passed = bool(V["V1"]["bias_hard_max"] < 0.3 and agree_all)
    flags = []
    if not V["V1"]["bias_hard_max"] < 0.3:
        flags.append(f"selection bias up to {V['V1']['bias_hard_max']:.2f} points in the hard cells")
    for k, v in v2.items():
        if not v["agree"]:
            flags.append(f"{k}: oracle-set structures differ across seed sets ({v['structures_in']} vs {v['structures_out']})")
    V["V5"] = dict(passed=passed, flags=flags)
    L += ["", f"## V5 verdict: **{'PASS' if passed else 'FLAG'}**", ""] + [f"- {f}" for f in flags]
    open(os.path.join(V4, "validation.md"), "w").write("\n".join(L) + "\n")
    json.dump(V, open(os.path.join(V4, "validation.json"), "w"), indent=1, default=float)
    print("\n".join(L[-6:]))


if __name__ == "__main__":
    main()
