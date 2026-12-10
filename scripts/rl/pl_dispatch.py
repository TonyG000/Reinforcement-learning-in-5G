#!/usr/bin/env python3
"""
pl_dispatch.py — Section C: does the flow-to-queue DISPATCH policy matter when a class has fewer queues than flows
(K < n)? Round robin by flow index (flow i -> queue i mod K) was the only policy ever run; this adds demand-balanced
assignment (largest mean demand first, each flow to the queue with the least total demand) and compares them paired, on
the 200 shared scenarios, token bucket off, strict priority, K in {2, 3, 4}, split buffer.

    python3 pl_dispatch.py        -> results/csv/dispatch.csv (+ .meta.json)
"""
import json, os, sys
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pl_gaps
from pl_config import CFG, ROOT, config_hash, code_version, regime_of
from pl_metrics import compute, scenario_stats
from pl_sim import pcfg, run, FixedController
import pl_sim
from traffic_model import MODELS

OUT = os.path.join(ROOT, "results", "csv")
_build = pl_gaps.build_ext


def build_dispatch(cell, p):
    adm, sc = _build(cell, p)
    if p.get("dispatch") == "balanced":
        v, g, b = cell.sources()
        spec = {"voice": v, "gaming": g, "nongbr": b}
        nv, ng, nn = cell.mix
        sc.dispatch = "balanced"
        sc.flow_demand = {(c, i): spec[c].average_mbps() * cell.ue_scale(c, i) for c, n in (("voice", nv), ("gaming", ng), ("nongbr", nn))
                          for i in range(n)}
    return adm, sc


pl_sim.build = build_dispatch


def job(args):
    K, disp, model, seed = args
    p = dict(pcfg("ADM-0", f"K{K}", "O-SP", "split"), dispatch=disp)
    r = run(model, seed, FixedController(p))
    met = compute(r)
    st = scenario_stats(r["cell"], r["records"])
    return dict(K=K, dispatch=disp, pipeline=f"ADM-0|K{K}/split|O-SP|{disp}", traffic_model=model, regime=regime_of(model), seed=seed,
                heterogeneous=bool(r["cell"].heavy), **met, **st)


def main():
    jobs = [(K, d, m, s) for K in (2, 3, 4) for d in ("mod", "balanced") for m in MODELS for s in CFG["seeds"]]
    extra = dict(script="pl_dispatch.py", K=(2, 3, 4), dispatch=("mod", "balanced"), buffer="split", outer="O-SP", admission="off")
    h = config_hash(extra)
    cv = code_version()
    with Pool(8) as pool:
        rows = pool.map(job, jobs, chunksize=4)
    for r in rows:
        r.update(config_hash=h, **cv)
    pl_gaps.write(rows, "dispatch.csv", extra)
    json.dump(dict(config=CFG, extra=extra, config_hash=h, code_version=cv), open(os.path.join(OUT, "dispatch.meta.json"), "w"), indent=1, default=str)
    print("wrote dispatch.csv", len(rows), "runs; config", h)


if __name__ == "__main__":
    main()
