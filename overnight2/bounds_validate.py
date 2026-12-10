#!/usr/bin/env python3
"""B2: bound validation. For the 1-queue-per-class setups with strict priority or WFQ (4 outer rules x drop when full /
drop late, no bucket) on the 12 grid cells x 3 seeds, compare the corrected analytic bounds (Eqs. 4 to 6, own packet size)
with the observed worst-case and 99th-percentile queueing delay of voice and gaming (per-packet delays from the simulator).
Validity = bound at least the observed maximum (when the bound is finite); tightness = observed p99 / bound.
Output results/bounds/validation.md, validation.csv. Usage: python3 overnight2/bounds_validate.py [procs]"""
import csv
import os
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import ps_study3 as S                                              # noqa: E402
import overnight.grid as G                                         # noqa: E402
import overnight.sla as sla                                        # noqa: E402
import overnight2.bounds as B                                      # noqa: E402

OUT = os.path.join(ROOT, "results", "bounds")
SETUPS = [f"1pc|-|{o}|FIFO|{d}|none" for o in ("SP", "WFQ-gbr", "WFQ-prio", "WFQ-pdb") for d in ("tail", "late")]
SEEDS = [1, 2, 3]
_delays = {}


def _group_metrics_capture(per_flow, flows, scn):
    g = B.MK.t1.S.group_metrics(per_flow, flows, scn) if False else S_group_orig(per_flow, flows, scn)
    for c in S.CLS:
        d = np.concatenate([per_flow[f["fid"]]["d"] for f in flows if f["cls"] == c and f["fid"] in per_flow] or [np.array([])])
        _delays[c] = (float(d.max()) if len(d) else float("nan"), float(np.percentile(d, 99)) if len(d) else float("nan"))
    return g


S_group_orig = S.group_metrics


def _init():
    S.PDB_MS = dict(S.PDB_MS)
    S.PDB_MS.update({"voice": 20, "gaming": 20})
    S.group_metrics = _group_metrics_capture


def job(a):
    scn, rep = a
    if scn not in S.MAXFRAME:
        S.MAXFRAME[scn] = S.max_frame_pkts(scn, range(1, 11))
    sched = S.schedule(scn, rep)
    out = []
    for c in SETUPS:
        S.sim_one(scn, rep, c, sched)
        out.append((scn, rep, c, dict(_delays)))
    return out


def main():
    procs = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    os.makedirs(OUT, exist_ok=True)
    J = G.register_all()
    cells = list(J["grid"])
    S.bucket_depths()
    lm = {k: B.max_pkt_bits(k, SEEDS) for k in cells}
    bounds = {(k, c): B.bounds_v2(k, c, J["grid_seeds"], lm[k]) for k in cells for c in SETUPS}
    jobs = [(k, r) for k in cells for r in SEEDS]
    with Pool(procs, initializer=_init) as pool:
        res = [x for rr in pool.map(job, jobs) for x in rr]
    obs = {}
    for scn, rep, c, d in res:
        o = obs.setdefault((scn, c), {"voice": [], "gaming": []})
        for cls in ("voice", "gaming"):
            o[cls].append(d[cls])
    rows = []
    L = ["# Bound validation (B2): corrected Eqs. 4 to 6 against observed voice and gaming delays (core20, 1 queue per class, no bucket, 12 cells x 3 seeds)", "",
         "Observed = max over seeds of the per-run maximum queueing delay and of the 99th percentile (ms). A bound is valid if it is at least the observed maximum; tightness = observed p99 / bound. inf = the bound does not apply (load above the class's share).", "",
         "| cell | setup | voice bound | voice max | voice p99 | valid | tight | gaming bound | gaming max | gaming p99 | valid | tight |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    stats = {"voice": [0, 0, []], "gaming": [0, 0, []]}
    for k in cells:
        for c in SETUPS:
            b = bounds[(k, c)]
            o = obs[(k, c)]
            cells_txt = [k, c]
            rec = dict(cell=k, setup=c)
            for cls in ("voice", "gaming"):
                bd = b[f"{cls}_ms"]
                mx = max(x[0] for x in o[cls])
                p99 = max(x[1] for x in o[cls])
                valid = (bd >= mx) if np.isfinite(bd) else None
                tight = (p99 / bd) if np.isfinite(bd) and bd > 0 else None
                if valid is not None:
                    stats[cls][0] += 1
                    stats[cls][1] += valid
                    stats[cls][2].append(tight)
                cells_txt += [f"{bd:.1f}" if np.isfinite(bd) else "inf", f"{mx:.1f}", f"{p99:.1f}", "yes" if valid else ("no" if valid is not None else "n/a"), f"{tight:.2f}" if tight is not None else "n/a"]
                rec.update({f"{cls}_bound": bd, f"{cls}_max": mx, f"{cls}_p99": p99, f"{cls}_valid": valid, f"{cls}_tightness": tight})
            L.append("| " + " | ".join(cells_txt) + " |")
            rows.append(rec)
    L += ["", f"Voice: bound finite in {stats['voice'][0]} of {len(cells) * len(SETUPS)} (cell, setup) pairs, valid in {stats['voice'][1]} of them; median tightness (p99 / bound) {np.median(stats['voice'][2]):.3f}.",
          f"Gaming: bound finite in {stats['gaming'][0]} pairs, valid in {stats['gaming'][1]}; median tightness {np.median(stats['gaming'][2]) if stats['gaming'][2] else float('nan'):.3f}."]
    open(os.path.join(OUT, "validation.md"), "w").write("\n".join(L) + "\n")
    with open(os.path.join(OUT, "validation.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("\n".join(L[-3:]))


if __name__ == "__main__":
    main()
