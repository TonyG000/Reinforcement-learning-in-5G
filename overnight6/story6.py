#!/usr/bin/env python3
"""Step 0.6: the story (5 segments of 4 min) from T-A and T-W test mixes that the live controller can generate: calls +
gaming flows <= 18 slots, 6 best-effort flows, a mix as (calls, gaming flows, gaming load / C, heavy factor, best-effort
load / C) (the 5th element is honoured by overnight6/run_live6.py). Hard = best single safe setup at least 2 points behind
the approximate oracle under score6 (seeds B); at least one near capacity and one overload; 2 light ones. Order drawn
with the story seed with at least two jumps between light and overload. story_A: seed 20261020; story_B: seed 20261021,
different mixes. Also writes results/v6/phase1_validation.json and phase1_switch.json (Phase 1 specs from the grid cells).
Usage: python3 overnight6/story6.py"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p_ in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p_))
sys.path.insert(0, ROOT)
import ps_study3 as S                                              # noqa: E402
import overnight.sla as sla                                        # noqa: E402
import overnight.analyse_grid as AG                                # noqa: E402
import overnight4.gen4 as G4                                       # noqa: E402
import overnight6.score6 as S6                                     # noqa: E402

C = 20e6
N_SLOTS, N_BE = 18, 6


def candidates(J, bss):
    out = []
    for part in ("ta", "tw"):
        T = S6.Table6(part, J)
        for k in T.mixes:
            d = T.descr[k]
            if d["nv"] + d["ng"] > N_SLOTS or d["nb"] != N_BE:
                continue
            gap, unk = T.gap(k, bss)
            if np.isnan(gap):
                continue
            rates = d["rates"]
            heavy_k = (rates[0] / 2.2e6) if d.get("heavy") is not None else None
            # the live generator makes the compliant flows equal: use the compliant mean rate (T-A has equal compliant rates)
            g_load = sum(rates) / C
            out.append(dict(part=part, mix=k, regime=T.reg[k], vg=d["vg_ach"], gap_bss=gap, unkept=unk, oracle=T.oracle[k], oracle_gaming=T.MB[k][T.oracle[k]]["gaming"],
                            ep=[d["nv"], d["ng"], round(g_load, 4), (round(heavy_k, 3) if heavy_k else None), round(d["be_ach"], 4)]))
    return out


def pick_story(cands, seed, used, min_gap=2.0):
    rng = np.random.default_rng(seed)
    hard = [c for c in cands if c["gap_bss"] >= min_gap and c["regime"] != "light" and c["mix"] not in used]
    light = [c for c in cands if c["regime"] == "light" and c["gap_bss"] < 0.5 and c["mix"] not in used]
    near = [c for c in hard if c["regime"] == "near capacity"]
    over = [c for c in hard if c["regime"] == "overload"]
    if not near or not over or len(light) < 2:
        return None
    chosen = [near[int(rng.integers(len(near)))], over[int(rng.integers(len(over)))]]
    rest = [c for c in hard if c["mix"] not in {x["mix"] for x in chosen}]
    chosen.append(rest[int(rng.integers(len(rest)))] if rest else near[int(rng.integers(len(near)))])
    li = list(rng.choice(len(light), size=2, replace=False))
    chosen += [light[i] for i in li]
    # order: at least two light<->overload jumps
    for _ in range(1000):
        order = list(rng.permutation(5))
        segs = [chosen[i] for i in order]
        jumps = sum(1 for a, b in zip(segs, segs[1:]) if {a["regime"], b["regime"]} == {"light", "overload"})
        if jumps >= 2:
            break
    return segs


def main():
    J = G4.register_all()
    st0 = json.load(open(os.path.join(S6.V6, "step0.json")))
    bss = st0["best_single_safe"]
    cands = candidates(J, bss)
    used = set()
    out = {}
    for name, seed in (("story_A", 20261020), ("story_B", 20261021)):
        segs = pick_story(cands, seed, used)
        min_gap = 2.0
        if segs is None:                                           # not enough hard mixes left (every set is EASY under score6): relax to 1.0 and label it
            min_gap = 1.0
            segs = pick_story(cands, seed, used, min_gap=1.0)
        if segs is None:
            print(name, "no eligible mixes"); continue
        used |= {s["mix"] for s in segs}
        st = dict(seed=seed, score="score6", min_gap_bss=min_gap, source=f"T-A/T-W test mixes (simulator-chosen hardness: best single safe >= {min_gap} points behind the approximate oracle)",
                  segments=[dict(label=s["regime"], mix=s["mix"], part=s["part"], ep=s["ep"], vg=s["vg"], gap_bss_sim=s["gap_bss"], oracle_sim=s["oracle"]) for s in segs],
                  jumps_light_overload=sum(1 for a, b in zip(segs, segs[1:]) if {a["regime"], b["regime"]} == {"light", "overload"}))
        json.dump(st, open(os.path.join(S6.V6, f"{name}.json"), "w"), indent=1)
        out[name] = st
        print(name, [(s["regime"], s["mix"], s["ep"], round(s["gap_bss"], 2)) for s in segs])
    # Phase 1 specs from the grid cells (run 1 grid table rescored, seeds 1-10)
    R, _ = S6.load_runs6(os.path.join(ROOT, "results", "grid_sweep", "grid"))
    Gc = json.load(open(os.path.join(ROOT, "data", "grid_core20.json")))["grid"]
    cells = {"light": "grid-r0.6-g55", "near capacity": "grid-r1.0-g85", "overload": "grid-r1.2-g85"}
    rs = json.load(open(os.path.join(S6.V4, "rstar.json")))
    import overnight4.rules4 as R4
    rule_best = st0["rule_best"]
    rules = {n: f for n, f in R4.NONLEARNED.items() if f is not None}
    rules["R4"] = R4.r4(rs["r4_a"], rs["r4_b"])
    spec = {}
    for lab, cell in cells.items():
        M = S6.means(R[cell])
        ranked = sorted([c for c in M if c != sla.SHARED_QUEUE], key=lambda c: (-M[c]["s6"], M[c]["gaming"]))
        d = Gc[cell]
        setups = [ranked[0], ranked[1], rules[rule_best](*R4.feats(d)), bss, max(sla.PCF_STRICT, key=lambda c: M[c]["s6"]) if False else "1pc|-|SP|FIFO|tail|flow", "1pc|-|SP|FIFO|tail|none"]
        # PCF-reach strict with the drop-when-full default = best of the 4 on the cell
        pcf4 = [f"1pc|-|{o}|FIFO|tail|{tb}" for o in ("SP", "WFQ-gbr") for tb in ("none", "flow")]
        setups[4] = max(pcf4, key=lambda c: M[c]["s6"])
        uniq = []
        for c in setups:
            if c not in uniq:
                uniq.append(c)
        while len(uniq) < 6:
            for c in ("1pc|-|SP|FIFO|late|none", "1pc|-|WFQ-gbr|FIFO|late|none", ranked[2]):
                if c not in uniq and len(uniq) < 6:
                    uniq.append(c)
        spec[lab] = dict(cell=cell, ep=[d["nv"], d["ng"], round(d["gaming_ach"], 4), None, round(d["be_ach"], 4)], setups=uniq, sim_scores6={c: M[c]["s6"] for c in uniq}, oracle_sim=ranked[0])
    json.dump(dict(cells=spec, note="3 min per setup, random order per cell, settle 20 s, score after the first 60 s; score6; simulator scores from the run 1 grid table (seeds 1-10)"), open(os.path.join(S6.V6, "phase1_validation.json"), "w"), indent=1)
    pairs = [("1pc|-|SP|FIFO|late|none", "1pc|-|WFQ-gbr|FIFO|late|none"), ("1pc|-|SP|FIFO|late|none", "1pc|-|SP|FIFO|late|flow"),
             ("1pc|-|WFQ-gbr|FIFO|late|none", "4pc.JSQB-flow|OHOL|WFQ-gbr|FIFO|late|none"), ("1pc|-|SP|FIFO|tail|none", "1pc|-|SP|FIFO|late|none"),
             ("1pc|-|WFQ-gbr|FIFO|late|none", "1pc|-|WFQ-gbr|FIFO|late|class"), (bss, "1pc|-|SP|FIFO|late|none")]
    dn = Gc["grid-r1.0-g85"]
    json.dump(dict(pairs=pairs, ep=[dn["nv"], dn["ng"], round(dn["gaming_ach"], 4), None, round(dn["be_ach"], 4)], note="near-capacity cell held constant; alternate every 45 s (2 switches per direction) in one 225-s run per pair; per-second metrics from the meter"),
              open(os.path.join(S6.V6, "phase1_switch.json"), "w"), indent=1)
    print("phase 1 specs written")


if __name__ == "__main__":
    main()
