#!/usr/bin/env python3
"""
pl_admission_check.py — Section D: the admission-stage claims (Aly's `report/admission_conclusions.md` R1–R5, from the
54-cell `admission_grid.py` grid) re-derived on the SHARED scenario set (10 traffic models x seeds 0–19, seen and
unseen = 400 scenarios), with the shared metrics, CIs, and every bucket reported as CIR / CBS per best-effort flow in
Mbps / bytes.

Schedulers (the claims depend on it, so both are run):
  RR3   round robin across the three classes, equal weights, one queue per flow inside (= the rr3 design the grid used:
        best-effort competes with gaming for service, so admission can protect gaming)
  SP    strict priority, one queue per flow (the frozen candidate: best-effort is served last, so admission cannot
        change voice/gaming SLA — admission then only trades best-effort against best-effort delay / starvation)
Admission arms: no bucket; two-colour POLICE and SHAPE (1 s shaper) with CIR = f x residual per best-effort flow,
f in {0.25, 0.5, 0.75, 1.0, 1.5}, CBS = 0.05 s at CIR (the sweep is generated from the residual; every table reports the
resulting CIR in Mbps).

Also writes the mapping of Aly's 54 grid cells onto the shared feasibility strata (feasible = mean voice + gaming demand
<= link, pl_metrics.scenario_stats) and marks his R5 "unfixable" cells.

    python3 pl_admission_check.py        -> results/csv/admission_check.csv, admission_grid_mapping.csv (+ .meta.json)
"""
import itertools, json, os, sys
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np

import pl_gaps
from admission import AdmissionConfig, Cell
from pl_config import CFG, ROOT, config_hash, code_version, regime_of
from pl_metrics import scenario_stats
from pl_sim import pcfg, scenario
import pl_colour2
from traffic_model import MODELS

OUT = os.path.join(ROOT, "results", "csv")
FRACS = (0.25, 0.5, 0.75, 1.0, 1.5)
CBS_S = 0.05


def sched_p(name):
    if name == "RR3":
        return dict(pcfg("ADM-0", "Q2", "O-WRR", "split"), equal_weights=True)
    return pcfg("ADM-0", "Q2", "O-SP", "split")


_build = pl_gaps.build_ext


def build_eq(cell, p):
    adm, sc = _build(cell, p)
    if p.get("equal_weights"):
        sc.weight = {"voice": 1.0, "gaming": 1.0, "be": 1.0}
    return adm, sc


pl_gaps.build_ext = build_eq                      # pl_colour2.simulate builds the scheduler through pl_gaps.build_ext


def job(args):
    sname, kind, f, model, seed, split = args
    cell = scenario(model, seed, split)
    R = max(1e-3, max(0.0, cell.residual_mbps()) / max(1, cell.mix[2]))
    if kind == "none":
        adm = AdmissionConfig(rate_mbps=None)
    else:
        adm = AdmissionConfig(rate_mbps=f * R, depth_s=CBS_S, gate="none", excess="police" if kind == "police" else "shape", shaper_s=1.0)
    met, st, cn, pf, ex = pl_colour2.simulate(cell, adm, sched_p(sname), seed, f"{sname}|{kind}@{f:g}")
    return dict(scheduler=sname, admission=kind, cir_frac=f if kind != "none" else None, cir_mbps=f * R if kind != "none" else None,
                cbs_bytes=f * R * CBS_S * 1e6 / 8 if kind != "none" else None, residual_per_be_flow_mbps=R,
                traffic_model=model, regime=regime_of(model), seed=seed, seen_or_unseen=split,
                gaming_bursty=cell.gaming_source != "constant", be_bursty=cell.be_source != "constant",
                **met, **st, **cn, **{k: v for k, v in ex.items() if k.startswith("be_")})


def grid_mapping():
    """Aly's 54 cells -> shared feasibility strata; R5 = mix 1:4:1 with on/off gaming (report/admission_conclusions.md)."""
    rows = []
    for m, r, b, g in itertools.product([(1, 4, 1), (1, 2, 2), (1, 1, 4)], [1.0, 1.2, 1.4], ["constant", "onoff", "pareto"], ["constant", "onoff"]):
        c = Cell(mix=m, rho=r, be_source=b, gaming_source=g)
        st = scenario_stats(c, [])
        rows.append(dict(mix=":".join(map(str, m)), rho=r, be_source=b, gaming_source=g, feasibility=st["feasibility"],
                         gbr_load=st["gbr_load"], residual_per_be_flow_mbps=max(0.0, c.residual_mbps()) / m[2],
                         aly_R5_unfixable=bool(m == (1, 4, 1) and g == "onoff")))
    return rows


def main():
    jobs = []
    for sn in ("RR3", "SP"):
        for m in MODELS:
            for s in CFG["seeds"]:
                for sp in ("seen", "unseen"):
                    jobs.append((sn, "none", 1.0, m, s, sp))
                    for kind in ("police", "shape"):
                        for f in FRACS:
                            jobs.append((sn, kind, f, m, s, sp))
    extra = dict(script="pl_admission_check.py", fracs=FRACS, cbs_s=CBS_S, schedulers=["RR3 (equal-weight round robin across classes, per-flow inner)",
                 "SP (strict priority, per-flow inner)"], shaper_s=1.0, seeds=CFG["seeds"], splits=["seen", "unseen"])
    h = config_hash(extra)
    cv = code_version()
    with Pool(12) as pool:
        rows = pool.map(job, jobs, chunksize=4)
    for r in rows:
        r.update(config_hash=h, **cv)
    pl_gaps.write(rows, "admission_check.csv", extra)
    mp = grid_mapping()
    for r in mp:
        r["config_hash"] = h
    pl_gaps.write(mp, "admission_grid_mapping.csv", extra)
    json.dump(dict(config=CFG, extra=extra, config_hash=h, code_version=cv), open(os.path.join(OUT, "admission_check.meta.json"), "w"),
              indent=1, default=str)
    print("wrote admission_check.csv", len(rows), "runs; mapping", len(mp), "cells; config", h)


if __name__ == "__main__":
    main()
