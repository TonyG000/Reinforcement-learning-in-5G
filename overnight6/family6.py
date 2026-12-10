#!/usr/bin/env python3
"""Step 0.2: family F (cap 12) under score6 with the structure-first rule of overnight4.online4.build_family (copied, not
called): members of the oracle set (within 0.3 points of the best score6) in >= 5 % of training mixes, after the best
rule's picks and the best single safe setup, one per (outer rule, weights, drop rule, bucket) structure first.
Output results/v6/family_v6.json. Usage: python3 overnight6/family6.py"""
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
import overnight6.score6 as S6                                     # noqa: E402
import overnight4.gen4 as G4                                       # noqa: E402
import overnight4.rules4 as R4                                     # noqa: E402


def main():
    J = G4.register_all()
    Mt, descr = S6.training_tables(J)
    train = sorted(Mt)
    rs = json.load(open(os.path.join(S6.V4, "rstar.json")))
    rules = {n: f for n, f in R4.NONLEARNED.items() if f is not None}
    rules["R4"] = R4.r4(rs["r4_a"], rs["r4_b"])
    rule_score = {n: float(np.mean([Mt[k][f(*R4.feats(descr[k]))]["s6"] for k in train])) for n, f in rules.items()}
    rbest = max(rule_score, key=rule_score.get)
    f = rules[rbest]
    counts = {}
    for k in train:
        best = max(Mt[k][c]["s6"] for c in S6.SETUPS)
        for c in S6.SETUPS:
            if Mt[k][c]["s6"] >= best - 0.3:
                counts[c] = counts.get(c, 0) + 1
    n = len(train)
    fam = [c for c, v in sorted(counts.items(), key=lambda x: -x[1]) if v / n >= 0.05]
    picks = sorted({f(*R4.feats(descr[k])) for k in train})
    bss = S6.best_single_safe(Mt, train)
    F = []
    for c in picks + [bss]:
        if c not in F:
            F.append(c)
    seen = {(S.parse_cid(c)["outer"], S.parse_cid(c)["wfq"], S.parse_cid(c)["drop"], S.parse_cid(c)["tb"]) for c in F}
    for c in fam:
        d = S.parse_cid(c)
        key = (d["outer"], d["wfq"], d["drop"], d["tb"])
        if key not in seen and c not in F:
            F.append(c); seen.add(key)
    for c in fam:
        if len(F) >= 12:
            break
        if c not in F:
            F.append(c)
    F = F[:12]
    out = dict(F=F, rule_best=rbest, rule_picks=picks, best_single_safe=bss, oracle_set_share={c: counts.get(c, 0) / n for c in F}, n_training_mixes=n, score="score6")
    json.dump(out, open(os.path.join(S6.V6, "family_v6.json"), "w"), indent=1)
    print("F", len(F), F, "rule", rbest, "bss", bss)


if __name__ == "__main__":
    main()
