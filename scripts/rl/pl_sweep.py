#!/usr/bin/env python3
"""
pl_sweep.py — scheduling-stage sweep of FIXED designs with the shared harness (spec Tasks S3, S4, S5).

  python3 pl_sweep.py                     # all designs below x 10 traffic models x CFG seeds -> results/csv/fixed_designs.csv
  python3 pl_sweep.py --seeds 3 --models "balanced, smooth"   # quick run

DESIGNS (every one run on exactly the same scenarios and seeds, so all comparisons are paired):
  S5 grid   {ADM-0 (token bucket off), ADM-2P@1.0 (two-colour token bucket on, CIR = 1.0 x residual per flow, CBS 0.05 s,
            police)} x {Q1, Q2 (split buffer)} x {O-SP, O-SPF, O-WRR, O-WFQ, O-FIFO}                      = 20
  S3        {ADM-0, ADM-2P@1.0} x {K3 split, K3 full, Q2 full} x O-SP                                   =  6
  S3 control {ADM-0, ADM-2P@1.0} x Q1 with buffer n_flows x class buffer (same total memory as Q2 full) x O-SP  =  2
  S3 memory ADM-0 x {Q1, Q2} x O-SP with the class buffer x2 (memory sweep 1x / 2x / n x)                =  2
  S4        {ADM-0, ADM-2P@1.0} x Q1 x O-SP-G  (gaming > voice priority, kept to test competitiveness)      =  2
            ADM-0 x Q1 x O-WFQ with the gaming weight x1.5 (labelled variant, spec S4 optional)          =  1
            ADM-0 x {Q1, Q2} x O-WFQ-D: weights from mean OFFERED voice/gaming rate (capped at MBR) instead of the
            guaranteed rate (labelled variant: the spec's CIR weights under-provision classes that send above GBR) =  2
  legacy    LEGACY-OVF@0.5 (the old "yellow tier": token bucket, CBS 0.01 s, excess to a lowest-priority
            overflow queue) x Q1 x O-SP -- the old recommended design, for continuity only               =  1

Outputs: results/csv/fixed_designs.csv (long format, one row per run: spec G5 columns + G2 metrics + scenario difficulty
stats + config hash + code version), results/series/fixed_designs_series.csv.gz (per-second, per-flow time series of
every run), results/csv/fixed_designs.meta.json (full config, assumptions, SLA thresholds).
"""
from __future__ import annotations
import argparse, csv, gzip, json, os, sys, time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pl_config import CFG, ROOT, config_hash, code_version, regime_of, seen_or_unseen      # noqa: E402
from pl_metrics import METRICS, compute, scenario_stats                                      # noqa: E402
from pl_sim import FixedController, pcfg, pipeline_label, run                                # noqa: E402
from traffic_model import MODELS                                                             # noqa: E402

OUT_CSV = os.path.join(ROOT, "results", "csv")
OUT_SER = os.path.join(ROOT, "results", "series")

ASSUMPTIONS = {
    "flows_per_device": "one flow per device",
    "dispatch_policy": "Q2: one queue per flow (by flow ID); K3: flow i -> queue i mod 3 (round robin by flow index); "
                       "all packets of a flow stay in one queue",
    "buffer_policy": "split = the class buffer (voice 128, gaming 128, best-effort 1500 packets of 576 B) divided equally "
                     "among the class's queues; full = every queue gets the full class buffer; Q1 has one queue so the "
                     "two policies coincide",
    "wrr_wfq_weights": "w_voice = sum of voice guaranteed rates / C, w_gaming = sum of gaming guaranteed rates / C, "
                       "w_BE = rest; if the guarantees exceed 95 % of C, BE keeps 5 % and voice/gaming share 95 % in "
                       "proportion to their guarantees",
    "wrr_wfq_demand_weights": "variant O-WFQ-D: w from mean offered voice/gaming rate capped at MBR (labelled, not the spec formula)",
    "wfq_vs_wrr": "the simulator is a fluid model: WFQ and WRR with the same weights allocate identically in it "
                  "(both are weighted max-min at 10 ms granularity); they differ only at packet level (tested on hardware "
                  "separately). O-WFQ rows are therefore expected to equal O-WRR rows.",
    "two_colour_cir": "CIR per best-effort flow = multiplier x residual / number of best-effort flows, residual = "
                      "app-layer capacity - mean voice - mean gaming demand (0 if negative, then CIR = 0.001 Mbps); "
                      "CBS = 0.05 s at CIR; excess dropped (police)",
    "mbr_policing": "voice and gaming flows are policed at their QER MBR (voice 0.128, gaming 20 Mbps) before the queue, "
                    "as the UPF does; this traffic is not counted as SLA loss",
    "loss_floor": "0 (no loss outside the modelled N3 queue)",
    "admission_scope": "admission-stage tasks A1-A3 are owned by Dev A and are NOT part of this results set",
}


def designs():
    D = []
    for adm in ("ADM-0", "ADM-2P"):
        for q in ("Q1", "Q2"):
            for o in ("O-SP", "O-SPF", "O-WRR", "O-WFQ", "O-FIFO"):
                D.append(("S5", pcfg(adm, q, o, "split")))
    for adm in ("ADM-0", "ADM-2P"):
        for q, b in (("K3", "split"), ("K3", "full"), ("Q2", "full")):
            D.append(("S3", pcfg(adm, q, "O-SP", b)))
        D.append(("S4", pcfg(adm, "Q1", "O-SP-G")))
        D.append(("S3-control", pcfg(adm, "Q1", "O-SP", "scaled")))
    for q in ("Q1", "Q2"):                       # round 3: memory as a swept dimension (1x = split, 2x, n x = scaled / full)
        D.append(("S3-memory", pcfg("ADM-0", q, "O-SP", "x2")))
    p = pcfg("ADM-0", "Q1", "O-WFQ"); p["gaming_weight_scale"] = 1.5
    D.append(("S4-variant", p))
    for q in ("Q1", "Q2"):                       # demand-based weights (labelled variant, "-D")
        p = pcfg("ADM-0", q, "O-WFQ", "split"); p["weights"] = "demand"
        D.append(("S4-variant", p))
    D.append(("legacy", pcfg("LEGACY-OVF", "Q1", "O-SP", cir_mult=0.5, cbs_s=0.01)))
    return D


def memory_budget(p):
    """Total buffer memory of a class relative to its standard class buffer: "1x" (Q1, or split among queues), "2x",
    "Kx" (K3 full), "n x" (Q2 full = Q1 scaled: one class buffer per flow)."""
    b = p["buffer"]
    if b.startswith("x"):
        return b[1:] + "x"
    if b == "scaled" or (p["queue"] == "Q2" and b == "full"):
        return "n x"
    if p["queue"] == "K3" and b == "full":
        return "3x"
    return "1x"


def describe(p):
    q = p["queue"]
    return dict(
        admission_config={"ADM-0": "token bucket off", "ADM-2P": "two-colour token bucket, police",
                          "ADM-2S": "two-colour token bucket, shape",
                          "LEGACY-OVF": "token bucket + low-priority overflow queue (legacy)"}[p["admission"]]
                         + ("" if p["admission"] == "ADM-0" else f", CIR {p['cir_mult']:g} x residual, CBS {p['cbs_s']:g} s"),
        queue_config={"Q1": "Q1 one queue per class", "Q2": "Q2 one queue per flow", "K3": "K3 three queues per class"}[q],
        buffer_policy=(("scaled: n_flows x class buffer (control)" if p["buffer"] == "scaled" else
                        ("x2: 2 x class buffer" if p["buffer"] == "x2" else "n/a (one queue)")) if q == "Q1" else p["buffer"]),
        memory_budget=memory_budget(p),
        dispatch_policy={"Q1": "n/a", "Q2": "by flow ID", "K3": "round robin by flow index (i mod 3)"}[q],
        inner_rule="none (single FIFO)" if q == "Q1" else "round robin",
        outer_rule=p["outer"] + (f" gaming weight x{p['gaming_weight_scale']:g}" if p.get("gaming_weight_scale") else "")
                   + (" demand-based weights" if p.get("weights") == "demand" else ""))


def job(args):
    tag, p, model, seed, split = args
    r = run(model, seed, FixedController(p), split=split)
    m = compute(r)
    st = scenario_stats(r["cell"], r["records"])
    ser = [(model, seed, rec["t"], k, round(d["tx"], 6), round(d["srv"], 6), round(d["drop_a"], 6), round(d["drop_q"], 6),
            round(d["delay"], 4)) for rec in r["records"] for k, d in rec["flows"].items()]
    return tag, p, model, seed, split, m, st, seen_or_unseen(r["cell"]), ser


def label(p):
    return pipeline_label(p) + (f"-g{p['gaming_weight_scale']:g}" if p.get("gaming_weight_scale") else "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=len(CFG["seeds"]))
    ap.add_argument("--models", nargs="*", default=list(MODELS))
    ap.add_argument("--out", default="fixed_designs")
    ap.add_argument("--split", default=None, choices=[None, "seen", "unseen"])
    ap.add_argument("--procs", type=int, default=24)
    a = ap.parse_args()
    os.makedirs(OUT_CSV, exist_ok=True); os.makedirs(OUT_SER, exist_ok=True)
    D = designs()
    seeds = CFG["seeds"][:a.seeds]
    extra = dict(script="pl_sweep.py", designs=[(t, label(p)) for t, p in D], models=a.models, seeds=seeds, split=a.split,
                 assumptions=ASSUMPTIONS)
    h, cv = config_hash(extra), code_version()
    jobs = [(t, p, m, s, a.split) for t, p in D for m in a.models for s in seeds]
    t0 = time.time()
    cols = ["traffic_model", "regime", "seen_or_unseen", "seed", "design_group", "pipeline", "controller", "admission_config",
            "queue_config", "buffer_policy", "memory_budget", "dispatch_policy", "inner_rule", "outer_rule"] + METRICS + \
           ["rho", "gbr_load", "feasibility", "n_flows", "n_voice", "n_gaming", "n_be", "capacity_mbps", "be_shape", "gaming_shape",
            "gaming_peak_to_mean", "gaming_cv", "be_peak_to_mean", "be_cv", "config_hash", "git_commit", "git_dirty", "source_hash"]
    with open(os.path.join(OUT_CSV, a.out + ".csv"), "w", newline="") as f, \
            gzip.open(os.path.join(OUT_SER, a.out + "_series.csv.gz"), "wt", newline="") as g:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
        gw = csv.writer(g); gw.writerow(["pipeline", "traffic_model", "seed", "t", "flow", "offered_mbit", "delivered_mbit",
                                         "dropped_admission_mbit", "dropped_queue_mbit", "mean_delay_ms"])
        with Pool(a.procs) as pool:
            for i, (tag, p, model, seed, split, m, st, sou, ser) in enumerate(pool.imap_unordered(job, jobs, chunksize=4)):
                row = dict(traffic_model=model, regime=regime_of(model), seen_or_unseen=sou, seed=seed, design_group=tag,
                           pipeline=label(p), controller="fixed", **describe(p), **m, **st, config_hash=h, **cv)
                w.writerow(row)
                for s_ in ser:
                    gw.writerow((label(p),) + s_)
                if (i + 1) % 500 == 0:
                    print(f"{i + 1}/{len(jobs)} {time.time() - t0:.0f}s", flush=True)
    json.dump(dict(config=CFG, extra=extra, config_hash=h, code_version=cv), open(os.path.join(OUT_CSV, a.out + ".meta.json"), "w"),
              indent=1, default=str)
    print(f"done {len(jobs)} runs in {time.time() - t0:.0f}s -> results/csv/{a.out}.csv (config {h})")


if __name__ == "__main__":
    main()
