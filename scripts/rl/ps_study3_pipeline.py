#!/usr/bin/env python3
"""ps_study3_pipeline.py — the remaining testbed stages of plan v3, in order, each selection made by the fixed ranking rule
and written to results/pktsched/v3/plan_<stage>.json before the stage runs:

  1. Grid 1 reps 1-3 (resumes)                               tb_grid1.csv
  2. Grid 1 reps 4-5 for the leaders                         tb_grid1.csv
  3. token bucket, 16 configurations x m2x, m4x x 5 reps     tb_tbucket.csv
  4. Grid 2: 3 orders x 4 drop policies on (a) 1 queue per class with its best outer rule, (b) the best Grid 1
     configuration; 6 points x 5 reps                         tb_grid2.csv
  5. traffic mixes: per type the baseline, the overall winner and the simulator's top 3 for that type; 2 loads x 5 reps;
     one voice-only run                                       tb_mix.csv
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np

import ps_study3 as S
import ps_study3_an as A

PTS = ["g0.70", "g0.80", "g0.90", "g1.10", "m2x", "m4x"]
OPEN = ["g0.70", "g0.80", "g0.90", "m2x"]
MIXES = ["gaming-heavy", "be-heavy", "balanced", "gaming-only", "voice-heavy"]


def J(name, obj=None):
    p = os.path.join(S.OUT, name)
    if obj is None:
        return json.load(open(p))
    json.dump(obj, open(p, "w"), indent=1)
    return obj


def mean_rank(D, cfgs, pts, reps=None):
    """-> {cfg: (n points passed, mean rank over pts)}; rank among all cfgs at each point by the ranking rule"""
    out = {c: [0, []] for c in cfgs}
    for p in pts:
        R = A.rank(D, p, cfgs, reps)
        for k, (c, s) in enumerate(R):
            out[c][0] += s["pass"]
            out[c][1].append(k + 1)
    return {c: (v[0], float(np.mean(v[1])) if v[1] else 1e9) for c, v in out.items()}


def winner(D, cfgs, pts, reps=None):
    mr = mean_rank(D, cfgs, pts, reps)
    return sorted(cfgs, key=lambda c: (-mr[c][0], mr[c][1]))


def sim_check():
    """the 5 check configurations against their simulator representative, on the testbed (3 reps): the simulator's
    equivalence holds if no group's miss % (or best-effort rate, voice/gaming p95 delay) differs by the rule. Every class
    whose check fails is run in full ("the wider set")."""
    D = A.load(os.path.join(S.OUT, "tb_grid1.csv"))
    cl = J("grid1_sim_classes.json")
    plan = J("grid1_tb_plan.json")
    res, wider = [], []
    for c in plan["check"]:
        rep = next(r for r, m in cl["members"].items() if c in m)
        rep_tb = rep if rep in plan["selected"] else None
        if rep_tb is None:                                  # representative is a per-packet setup not run: compare with
            d = S.parse_cid(c)                              # the per-packet reference of the same outer rule
            rep_tb = S.cid("4pc.JSQB-pkt", "OHOL", d["outer"], d["wfq"])
        eq = A.equivalent(D, PTS, rep_tb, c)
        res.append(dict(check=c, sim_representative=rep, compared_with=rep_tb, equivalent_on_testbed=eq))
        if not eq:
            wider += [m for m in cl["members"][rep] if m not in plan["selected"] + plan["check"]]
    return J("plan_simcheck.json", dict(checks=res, wider=sorted(set(wider))))


def leaders():
    D = A.load(os.path.join(S.OUT, "tb_grid1.csv"))
    plan = J("grid1_tb_plan.json")
    cfgs = plan["selected"]
    L = {S.BASELINE}
    for p in PTS:                                                    # top 5 at every point
        for c, s in A.rank(D, p, cfgs)[:5]:
            L.add(c)
    order = winner(D, cfgs, OPEN)
    best = order[0]
    bd = S.parse_cid(best)
    for c in cfgs:                                                   # stage tables: every queue setup under the winner's
        d = S.parse_cid(c)                                           # outer rule, every outer rule under the winner's setup
        if (d["outer"], d["wfq"]) == (bd["outer"], bd["wfq"]):
            L.add(c)
        if (d["setup"], d["inner"]) == (bd["setup"], bd["inner"]) or d["setup"] == "1pc":
            L.add(c)
    L = sorted(L)
    return J("plan_grid1_leaders.json", dict(winner_after_3_reps=best, leaders=L, ranking=order[:15]))


def grid2_plan():
    D = A.load(os.path.join(S.OUT, "tb_grid1.csv"))
    cfgs = J("grid1_tb_plan.json")["selected"]
    order = winner(D, cfgs, OPEN, reps={1, 2, 3, 4, 5})
    order5 = [c for c in order if all(len(D.get((p, c), {})) >= 5 for p in OPEN)]
    best = order5[0]
    one = [c for c in order5 if S.parse_cid(c)["setup"] == "1pc"][0]
    out = []
    for base in dict.fromkeys([one, best]):
        d = S.parse_cid(base)
        for od in S.ORDERS:
            for dr in S.DROPS:
                out.append(S.cid(d["setup"], d["inner"], d["outer"], d["wfq"], od, dr, "none"))
    return J("plan_grid2.json", dict(best_grid1=best, best_1pc=one, cfgs=list(dict.fromkeys(out))))


def mix_plan():
    Dm = A.load(os.path.join(S.OUT, "sim_mix.csv"))
    D1 = A.load(os.path.join(S.OUT, "tb_grid1.csv"))
    D2 = A.load(os.path.join(S.OUT, "tb_grid2.csv"))
    cand = J("mix_sim_cfgs.json")
    g1 = J("grid1_tb_plan.json")["selected"]
    g2 = J("plan_grid2.json")["cfgs"]
    # overall winner: best of Grid 1 and Grid 2 on the testbed (5 reps) by mean rank over the open points
    allc = [c for c in dict.fromkeys(g1 + g2)]
    Dall = {**D1, **D2}
    ok5 = [c for c in allc if all(len(Dall.get((p, c), {})) >= 5 for p in OPEN)]
    overall = winner(Dall, ok5, OPEN)[0]
    plan = {}
    for m in MIXES:
        pts = [f"mix-{m}-0.9", f"mix-{m}-1.1"]
        # extra candidates only where the simulator can tell them from both the baseline and the winner (a mix where
        # every configuration behaves alike is forced by arithmetic: only the baseline and the winner run, as evidence)
        top = []
        for c in winner(Dm, cand, pts):
            if len(top) == 3:
                break
            if c in (S.BASELINE, overall) or A.equivalent(Dm, pts, S.BASELINE, c) or A.equivalent(Dm, pts, overall, c):
                continue
            if any(A.equivalent(Dm, pts, t, c) for t in top):
                continue
            if A.summary(Dm, pts[0], c)["pass"] and A.summary(Dm, pts[1], c)["pass"]:
                top.append(c)
        plan[m] = list(dict.fromkeys([S.BASELINE, overall] + top))
    return J("plan_mix.json", dict(overall_winner=overall, per_type=plan))


def main():
    stage = sys.argv[1] if len(sys.argv) > 1 else "all"
    pl = J("grid1_tb_plan.json")
    g1cfgs = pl["selected"] + pl["check"]
    if stage in ("all", "grid1"):
        S.tb_run([(p, c, r) for p in PTS for c in g1cfgs for r in (1, 2, 3)], "grid1")
    if stage in ("all", "grid1"):
        SC = sim_check()
        print("simulator check:", json.dumps(SC["checks"]), "wider set:", len(SC["wider"]), flush=True)
        if SC["wider"]:
            S.tb_run([(p, c, r) for p in PTS for c in SC["wider"] for r in (1, 2, 3)], "grid1")
    if stage in ("all", "grid1", "leaders"):
        L = leaders()
        print("leaders:", len(L["leaders"]), "winner after 3 reps:", L["winner_after_3_reps"], flush=True)
        S.tb_run([(p, c, r) for p in PTS for c in L["leaders"] for r in (4, 5)], "grid1")
    if stage in ("all", "grid1", "leaders", "tbucket"):
        S.tb_run([(p, c, r) for p in ("m2x", "m4x") for c in J("tbucket_cfgs.json") for r in range(1, 6)], "tbucket")
    if stage in ("all", "grid1", "leaders", "tbucket", "grid2"):
        G = grid2_plan()
        print("grid2 on", G["best_1pc"], "and", G["best_grid1"], flush=True)
        S.tb_run([(p, c, r) for p in PTS for c in G["cfgs"] for r in range(1, 6)], "grid2")
    if stage in ("all", "grid1", "leaders", "tbucket", "grid2", "mix"):
        M = mix_plan()
        print("mix plan:", json.dumps(M), flush=True)
        jobs = []
        for m, cf in M["per_type"].items():
            for T in ("0.9", "1.1"):
                jobs += [(f"mix-{m}-{T}", c, r) for c in cf for r in range(1, 6)]
        jobs.append(("mix-voice-only", S.BASELINE, 1))
        S.tb_run(jobs, "mix")
    print("PIPELINE DONE", flush=True)


if __name__ == "__main__":
    main()
