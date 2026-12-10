#!/usr/bin/env python3
"""Does the 0.65 ms scoring offset bring the simulator closer to the testbed on the confirm campaign (13 Oct)?
For each configuration of confirm_plan.json and seeds 1-3: the simulator's voice + gaming misses with the default
scoring (offset 0) and with PS_SCORE_OFFSET_MS = 0.65, against the testbed score in confirm_summary.json.
The offset changes the simulator's scoring only (late if queueing delay + offset > budget); the scheduler is unchanged.
Output results/pktsched/testbed2/confirm_offset.json"""
import json
import os
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import ps_study3 as S                                              # noqa: E402
import testbed2 as T                                               # noqa: E402

OFFSETS = (0.0, 0.65)


def job(a):
    scn, cfg, rep, off = a
    S.SCORE_OFFSET_MS = off
    g, lf = S.sim_one(scn, rep, cfg)
    gk = "gaming_normal" if "gaming_normal" in g else "gaming"
    return a, float(g.get("voice", {}).get("miss_pct", 0)) + float(g.get(gk, {}).get("miss_pct", 0))


def main():
    plan = json.load(open(os.path.join(T.OUT, "confirm_plan.json")))
    summ = json.load(open(os.path.join(T.OUT, "confirm_summary.json")))["rows"]
    tb = {(r["point"], r["cfg"]): r for r in summ}
    jobs = [(scn, c, rep, off) for scn, roles in plan.items() for c in sorted(set(roles.values())) for rep in (1, 2, 3) for off in OFFSETS]
    S.bucket_depths()
    with Pool(8) as pool:
        rr = dict(pool.map(job, jobs, chunksize=1))
    rows = []
    for scn, roles in plan.items():
        for c in sorted(set(roles.values())):
            sim = {off: sum(rr[(scn, c, rep, off)] for rep in (1, 2, 3)) / 3 for off in OFFSETS}
            t = tb[(scn, c)]
            rows.append(dict(point=scn, cfg=c, roles=[r for r, x in roles.items() if x == c], testbed=t["score"], testbed_fails=t["fails"],
                             sim_off0=sim[0.0], sim_off065=sim[0.65], gap_off0=t["score"] - sim[0.0], gap_off065=t["score"] - sim[0.65]))
    rank = {}
    for scn in plan:
        xs = [r for r in rows if r["point"] == scn]
        rank[scn] = {k: [r["cfg"] for r in sorted(xs, key=lambda r: r[k])] for k in ("testbed", "sim_off0", "sim_off065")}
    out = dict(method=__doc__, rows=rows, ranking_low_to_high=rank)
    json.dump(out, open(os.path.join(T.OUT, "confirm_offset.json"), "w"), indent=1, default=float)
    for r in rows:
        print(f"{r['point']} {r['cfg']:45s} testbed {r['testbed']:6.2f}  sim0 {r['sim_off0']:6.2f}  sim0.65 {r['sim_off065']:6.2f}  gap {r['gap_off0']:+.2f} -> {r['gap_off065']:+.2f}")
    print(json.dumps(rank, indent=1))


if __name__ == "__main__":
    main()
