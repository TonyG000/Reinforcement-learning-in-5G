#!/usr/bin/env python3
"""
pl_colour.py — spec Task A7 (two-colour vs three-colour ablation, joint admission x scheduling) in the fluid simulator,
on the 200 paired scenarios (10 traffic models x seeds 0-19) in their SEEN and UNSEEN versions, outer rule O-SP.

THE THREE-COLOUR MARKER (spec A4). Per best-effort flow two token buckets in series:
  CIR bucket (rate CIR, depth CBS)            conforming          -> GREEN  -> the flow's green queue
  PIR bucket (rate PIR, depth PBS)            CIR-excess that fits -> EXCESS -> the excess queue (T4) or green queue (T3)
                                              CIR-excess that does not fit -> RED -> dropped (police)
Variant (documented as the spec asks): the PIR bucket is charged ONLY by CIR-excess packets (not by every packet as in RFC
2698), so PIR here is the excess-rate cap and at most CIR + PIR is admitted. The hardware twin (testbed_eval, adm mode
"trtcm") chains two tc policers the same way: the second policer only sees what the first exceeded.

Parameters (same in every arm): R = residual capacity per best-effort flow (app capacity - mean voice - mean gaming
demand, / number of BE flows, >= 0.001); CIR = m x R, PIR = m x R (so CIR + PIR = 2 m R), CBS = PBS = 0.05 s at their
rates; excess queue = 1 s at PIR per flow (as the yellow tier); m in {0.5, 0.75, 1.0} (spec A6 multiplier sweep).

ARMS (spec A7 table, plus two controls that make the key comparisons clean):
  T0      no bucket, Q1                                            reference
  T1      two-colour at CIR (police), Q1                           admit less
  T2      two-colour at CIR + PIR (police), depth 0.05 s, Q1        same admitted volume as three-colour
  T2-Q2   T2 with one green queue per flow                         control: T2 vs T4 then differs ONLY in the excess queue
  T3      three-colour, excess into the SAME queue as green, Q1    marking without a separate queue
  T4      three-colour, excess queue, Q3 = per-flow green queues (round robin) + one shared excess queue served only when
          the class's green queues are empty (under O-SP the best-effort class is last, so = after every other queue)
  T4-Q1   three-colour, excess queue, one green FIFO per class     control: the excess queue without per-flow queues

Outputs: results/csv/colour_ablation.csv (one row per run: G2 metrics + excess_share, red_share, excess_drop_rate,
excess_delay_p95, counts), colour_perflow.csv (one row per best-effort flow per run with its colour breakdown).
    python3 pl_colour.py
"""
import csv, json, os, sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np

import pl_sim
from admission import AdmissionConfig
from admission_env import Pipeline
from pl_config import CFG, ROOT, config_hash, code_version, regime_of
from pl_metrics import compute, scenario_stats, weighted_percentile
from pl_sim import pcfg, pipeline_label, scenario, second_record
from traffic_model import MODELS
import pl_gaps

OUT = os.path.join(ROOT, "results", "csv")
MULTS = (0.5, 0.75, 1.0)
CBS_S = 0.05


def arm_cfg(arm, m):
    """-> pipeline dict with an 'adm3' entry the builder below turns into the admission config."""
    q = {"T0": "Q1", "T1": "Q1", "T2": "Q1", "T2-Q2": "Q2", "T3": "Q1", "T4": "Q2", "T4-Q1": "Q1"}[arm]
    p = pcfg("ADM-0" if arm == "T0" else "ADM-2P", q, "O-SP", "split", cir_mult=m, cbs_s=CBS_S)
    p["adm3"] = dict(arm=arm, m=m)
    return p


def build_colour(cell, p):
    a3 = p.get("adm3")
    adm, sc = pl_gaps.build_ext(cell, p)
    if not a3 or a3["arm"] == "T0":
        return adm, sc
    R = max(1e-3, max(0.0, cell.residual_mbps()) / max(1, cell.mix[2]))
    m = a3["m"]
    if a3["arm"] == "T1":
        adm = AdmissionConfig(rate_mbps=m * R, depth_s=CBS_S, gate="none", excess="police")
    elif a3["arm"] in ("T2", "T2-Q2"):
        adm = AdmissionConfig(rate_mbps=2 * m * R, depth_s=CBS_S, gate="none", excess="police")
    else:
        adm = AdmissionConfig(rate_mbps=m * R, depth_s=CBS_S, gate="shared" if a3["arm"] == "T3" else "lowprio",
                              excess="police", shaper_s=1.0, pir_mbps=m * R, pir_depth_s=CBS_S)
    return adm, sc


def label(p):
    a3 = p["adm3"]
    return f"{a3['arm']}@{a3['m']:g}" if a3["arm"] != "T0" else "T0"


def run_one(args):
    p, model, seed, split = args
    cell = scenario(model, seed, split)
    adm, sc = build_colour(cell, p)
    pipe = Pipeline(cell, adm, seed=seed, sched=sc)
    recs, col, ysamp = [], [], []
    for t in range(CFG["run_seconds"]):
        row = pipe.advance(1.0)
        recs.append(second_record(t, row, label(p)))
        if t >= CFG["warmup_seconds"]:
            col.append(row.get("colour", {}))
            ysamp.extend(row.get("excess_delay_samples", []))
    r = dict(records=recs, switches=0, labels_used=[label(p)], cell=cell)
    met = compute(r)
    st = scenario_stats(cell, recs)
    tot = {f: sum(c.get(i, {}).get(f, 0.0) for c in col for i in c) for f in
           ("offered", "admitted_green", "admitted_yellow", "dropped_red", "dropped", "excess_srv", "excess_drop_q")}
    off = tot["offered"]
    met.update(excess_share=100.0 * tot["admitted_yellow"] / off if off > 1e-9 else float("nan"),
               red_share=100.0 * tot["dropped"] / off if off > 1e-9 else float("nan"),   # every bucket drop is red (two- and three-colour)
               green_share=100.0 * tot["admitted_green"] / off if off > 1e-9 else float("nan"),
               excess_drop_rate=100.0 * tot["excess_drop_q"] / tot["admitted_yellow"] if tot["admitted_yellow"] > 1e-9 else float("nan"),
               excess_delay_p95=weighted_percentile(ysamp, 95) if ysamp else float("nan"))
    key = dict(experiment="A7 colour", pipeline=label(p), arm=p["adm3"]["arm"], mult=p["adm3"]["m"], traffic_model=model,
               seed=seed, seen_or_unseen=split)
    pf = pl_gaps.per_flow(recs, key)
    for x in pf:                                             # colour breakdown of each best-effort flow
        if x["cls"] == "be":
            i = int(x["flow"].split(":")[1])
            for f in ("offered", "admitted_green", "admitted_yellow", "dropped", "excess_srv", "excess_drop_q"):
                x[f"colour_{f}_mbit"] = sum(c.get(i, {}).get(f, 0.0) for c in col)
    return p, model, seed, split, met, st, pl_gaps.counts(pf), pf


def main(procs=24):
    arms = [arm_cfg("T0", 1.0)] + [arm_cfg(a, m) for m in MULTS for a in ("T1", "T2", "T2-Q2", "T3", "T4", "T4-Q1")]
    extra = dict(script="pl_colour.py", arms=[label(p) for p in arms], cbs_s=CBS_S, mults=MULTS, outer="O-SP",
                 variant="PIR bucket charged only by CIR-excess (chained policers); excess queue 1 s at PIR per flow",
                 splits=["seen", "unseen"], seeds=CFG["seeds"])
    h = config_hash(extra)
    cv = code_version()
    jobs = [(p, m, s, sp) for p in arms for m in MODELS for s in CFG["seeds"] for sp in ("seen", "unseen")]
    rows, pfr = [], []
    with Pool(procs) as pool:
        for p, m, s, sp, met, st, cn, pf in pool.imap_unordered(run_one, jobs, chunksize=4):
            rows.append(dict(pipeline=label(p), arm=p["adm3"]["arm"], mult=p["adm3"]["m"], traffic_model=m, regime=regime_of(m),
                             seed=s, seen_or_unseen=sp, **met, **st, **cn, config_hash=h, **cv))
            for x in pf:
                x["config_hash"] = h
            pfr.extend(pf)
    pl_gaps.write(rows, "colour_ablation.csv", extra)
    pl_gaps.write(pfr, "colour_perflow.csv", extra)
    json.dump(dict(config=CFG, extra=extra, config_hash=h, code_version=cv), open(os.path.join(OUT, "colour_ablation.meta.json"), "w"),
              indent=1, default=str)
    print("wrote colour_ablation.csv", len(rows), "runs; config", h)


if __name__ == "__main__":
    main()
