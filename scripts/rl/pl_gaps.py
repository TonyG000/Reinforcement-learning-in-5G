#!/usr/bin/env python3
"""
pl_gaps.py — the design questions from the Waterloo meeting that the S3–S6 sweeps did not cover completely, on the SAME
200 scenarios (10 traffic models x seeds 0–19, natural draws), the SAME fluid simulator and the SAME metrics
(pl_metrics.compute) as `fixed_designs.csv`:

  A  queue budget  "more flows than queues": K shared FIFO queues per class, K = 1 (Q1), 2, 3, 4, one per flow (Q2);
                   flow i of a class goes to queue i mod K (all packets of a flow stay in one queue); split vs full buffer
  B  yellow queue  the two-colour token bucket whose excess (yellow) goes to its own lowest-priority queue, combined with
                   one queue per class, K3 and one queue per flow (split / full), under strict priority and the 10 % floor
  C  inner x outer every inner rule (FIFO = one shared queue, round robin across per-flow queues, strict priority across
                   per-flow queues by flow index) x every outer rule (SP, SP + 10 % floor, WRR, FIFO), token bucket
                   off and on; WFQ is omitted because in the fluid model it allocates exactly like WRR (checked in S4:
                   identical rows) — its packet-level difference is in SUMMARY §7.6
  D  weight sweep  WRR/WFQ weights: best-effort weight w_BE in {0.02, 0.05, 0.10, 0.15, 0.20, 0.30, 0.40}, voice weight
                   = 1.5 x its mean demand share (enough for voice), gaming = the rest; Q1 and Q2 split
  E  controllers   RL vs the handwritten rules with COUNTS: the pre-registered H7 controllers re-run on the confirmatory
                   seeds 60–99 (seen and unseen) with per-flow records, so the tables can say how many flows / flow-
                   seconds met their SLA and how many seconds / flows were starved, per flow

Outputs (results/csv/): gaps_designs.csv (A–D, one row per run, + .meta.json), gaps_perflow.csv (one row per flow per
run for A–E: offered, delivered, share of its seconds meeting the SLA, starved seconds), gaps_controllers.csv (E).

    python3 pl_gaps.py designs      # A-D
    python3 pl_gaps.py controllers  # E
"""
import csv, json, os, sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import pandas as pd

import pl_sim
from pl_config import CFG, ROOT, config_hash, code_version, regime_of
from pl_metrics import compute, flow_second_ok, scenario_stats
from pl_sim import FixedController, pcfg, pipeline_label, run
from scheduler import SchedConfig
from traffic_model import MODELS

OUT = os.path.join(ROOT, "results", "csv")
BE_WEIGHTS = (0.02, 0.05, 0.10, 0.15, 0.20, 0.30, 0.40)
_build0 = pl_sim.build


def build_ext(cell, p):
    """pl_sim.build plus: queue "K<n>" (n shared queues per class), p["inner"] override, p["be_weight"] (weight sweep).
    Anything else is delegated unchanged, so every design of fixed_designs.csv builds exactly as before."""
    q = p["queue"]
    base = dict(p, queue="K3") if q.startswith("K") else p
    adm, sc = _build0(cell, base)
    if q.startswith("K"):
        sc.queues = int(q[1:])
    if p.get("inner"):
        sc.inner = p["inner"]
        if p["inner"] == "fifo":
            sc.queues = None
    if p.get("be_weight") is not None:
        dw = pl_sim.demand_weights(cell)
        wv = min(0.5, 1.5 * dw["voice"])
        wb = p["be_weight"]
        sc.weight = {"voice": wv, "gaming": max(1e-3, 1.0 - wv - wb), "be": wb}
    return adm, sc


pl_sim.build = build_ext                      # run() and the RL controller look `build` up in pl_sim at call time


def label(p):
    s = pipeline_label(p)
    if p.get("inner"):
        s += f"/inner-{p['inner']}"
    if p.get("be_weight") is not None:
        s += f"/wBE={p['be_weight']:g}"
    return s


def designs():
    D = []
    for K in ("Q1", "K2", "K3", "K4", "Q2"):                                      # A
        for b in (("split",) if K == "Q1" else ("split", "full")):
            D.append(("A queue budget", pcfg("ADM-0", K, "O-SP", b)))
    for q, b in (("Q1", "split"), ("K3", "split"), ("Q2", "split"), ("Q2", "full")):   # B
        for o in ("O-SP", "O-SPF"):
            D.append(("B yellow queue", pcfg("LEGACY-OVF", q, o, b, cir_mult=0.5, cbs_s=0.01)))
            D.append(("B yellow queue (control: excess dropped)", pcfg("ADM-2P", q, o, b, cir_mult=0.5, cbs_s=0.01)))
    for adm in ("ADM-0", "ADM-2P"):                                                # C
        for o in ("O-SP", "O-SPF", "O-WRR", "O-FIFO"):
            D.append(("C inner x outer", pcfg(adm, "Q1", o)))
            for b in ("split", "full"):
                D.append(("C inner x outer", pcfg(adm, "Q2", o, b)))
                D.append(("C inner x outer", dict(pcfg(adm, "Q2", o, b), inner="pq")))
            D.append(("C inner x outer", pcfg(adm, "K3", o, "split")))
    for q in ("Q1", "Q2"):                                                         # D
        for wb in BE_WEIGHTS:
            D.append(("D weight sweep", dict(pcfg("ADM-0", q, "O-WRR", "split"), be_weight=wb)))
    return D


def per_flow(records, key):
    """One row per flow of a run: class, seconds with traffic, seconds meeting its SLA, delivered / (conforming) offered,
    mean delay; best-effort flows: delivered / offered and seconds starved (< starvation threshold of that second's offer)."""
    rows = {}
    for r in records:
        if r["t"] < CFG["warmup_seconds"]:
            continue
        for k, d in r["flows"].items():
            c = k.split(":")[0]
            x = rows.setdefault(k, dict(flow=k, cls={"nongbr": "be"}.get(c, c), seconds=0, sla_ok_seconds=0, starved_seconds=0,
                                        offered_mbit=0.0, conforming_mbit=0.0, delivered_mbit=0.0, delay_sum=0.0))
            if d["tx"] <= 1e-9:
                continue
            x["seconds"] += 1
            x["offered_mbit"] += d["tx"]; x["delivered_mbit"] += d["srv"]; x["delay_sum"] += d["delay"]
            if c in ("voice", "gaming"):
                x["conforming_mbit"] += min(d["tx"], CFG["mbr_mbps"][c])
                x["sla_ok_seconds"] += bool(flow_second_ok(c, d))
            else:
                x["conforming_mbit"] += d["tx"]
                x["starved_seconds"] += bool(d["srv"] / d["tx"] < CFG["starvation_threshold"])
    out = []
    for x in rows.values():
        n = max(1, x["seconds"])
        out.append(dict(key, flow=x["flow"], cls=x["cls"], seconds=x["seconds"],
                        sla_ok_seconds=x["sla_ok_seconds"] if x["cls"] != "be" else None,
                        sla_ok_pct=100.0 * x["sla_ok_seconds"] / n if x["cls"] != "be" else None,
                        starved_seconds=x["starved_seconds"] if x["cls"] == "be" else None,
                        starved_pct=100.0 * x["starved_seconds"] / n if x["cls"] == "be" else None,
                        offered_mbps=x["offered_mbit"] / n, delivered_mbps=x["delivered_mbit"] / n,
                        delivered_pct=100.0 * x["delivered_mbit"] / x["conforming_mbit"] if x["conforming_mbit"] > 1e-9 else None,
                        mean_delay_ms=x["delay_sum"] / n))
    return out


def counts(pf):
    """Run-level counts from the per-flow rows (definitions in the document): flows meeting their SLA in >= 95 % of their
    seconds, flow-seconds met / total, best-effort seconds starved / total, best-effort flows starved in >= 1 second."""
    g = [x for x in pf if x["cls"] in ("voice", "gaming") and x["seconds"] > 0]
    b = [x for x in pf if x["cls"] == "be" and x["seconds"] > 0]
    return dict(n_gbr_flows=len(g), n_gbr_flows_sla95=sum(x["sla_ok_pct"] >= 95.0 for x in g),
                n_gbr_flow_seconds=sum(x["seconds"] for x in g), n_gbr_flow_seconds_ok=sum(x["sla_ok_seconds"] for x in g),
                n_be_flows=len(b), n_be_flows_ever_starved=sum(x["starved_seconds"] > 0 for x in b),
                n_be_flow_seconds=sum(x["seconds"] for x in b), n_be_flow_seconds_starved=sum(x["starved_seconds"] for x in b))


def job_design(args):
    tag, p, model, seed = args
    r = run(model, seed, FixedController(p))
    m = compute(r)
    st = scenario_stats(r["cell"], r["records"])
    key = dict(experiment=tag, pipeline=label(p), traffic_model=model, seed=seed)
    pf = per_flow(r["records"], key)
    return tag, p, model, seed, m, st, pf, counts(pf)


def write(rows, name, extra):
    path = os.path.join(OUT, name)
    cols = sorted({k for r in rows for k in r})
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
    return path


def run_designs(procs=24):
    D = designs()
    extra = dict(script="pl_gaps.py designs", designs=[[t, label(p)] for t, p in D], be_weights=BE_WEIGHTS,
                 seeds=CFG["seeds"], models=list(MODELS),
                 assumptions={"queue_budget": "K shared FIFO queues per class; flow i -> queue i mod K; split = class buffer / K "
                                               "per queue, full = the class buffer per queue; round robin across the K queues",
                              "yellow_queue": "LEGACY-OVF: two-colour token bucket per best-effort flow (CIR 0.5 x residual / n_BE, "
                                              "CBS 0.01 s); excess goes to a yellow queue served only after every other class "
                                              "(weight 1e-3 under WRR); control ADM-2P with the same CIR/CBS drops the excess",
                              "inner_pq": "strict priority across the per-flow queues of a class, lowest flow index first (an "
                                          "unfair reference for the inner rule)",
                              "weight_sweep": "w_voice = min(0.5, 1.5 x voice mean demand share), w_BE swept, w_gaming = 1 - w_voice - w_BE",
                              "wfq": "omitted: identical to WRR in the fluid model"})
    h = config_hash(extra)
    cv = code_version()
    jobs = [(t, p, m, s) for t, p in D for m in MODELS for s in CFG["seeds"]]
    rows, pfr = [], []
    with Pool(procs) as pool:
        for tag, p, m, s, met, st, pf, cn in pool.imap_unordered(job_design, jobs, chunksize=4):
            rows.append(dict(experiment=tag, pipeline=label(p), admission=p["admission"], queue=p["queue"], buffer=p["buffer"],
                             outer=p["outer"], inner=p.get("inner") or ("fifo" if p["queue"] == "Q1" else "rr"),
                             be_weight=p.get("be_weight"), traffic_model=m, regime=regime_of(m), seed=s, **met, **st, **cn,
                             config_hash=h, **cv))
            pfr.extend(pf)
    write(rows, "gaps_designs.csv", extra)
    for r in pfr:
        r["config_hash"] = h
    write(pfr, "gaps_perflow_designs.csv", extra)
    json.dump(dict(config=CFG, extra=extra, config_hash=h, code_version=cv), open(os.path.join(OUT, "gaps_designs.meta.json"), "w"),
              indent=1, default=str)
    print("wrote gaps_designs.csv", len(rows), "runs; gaps_perflow_designs.csv", len(pfr), "flow rows; config", h)


def job_ctrl(args):
    name, spec, model, seed, split = args
    import pl_s6
    if spec[0] == "rl":
        import torch
        torch.set_num_threads(1)
    r = run(model, seed, pl_s6.make_ctrl(spec), split=split)
    m = compute(r)
    st = scenario_stats(r["cell"], r["records"])
    key = dict(experiment="E controllers", controller=name, traffic_model=model, seed=seed, seen_or_unseen=split)
    pf = per_flow(r["records"], key)
    return name, model, seed, split, m, st, pf, counts(pf), r["labels_used"]


def run_controllers(procs=24):
    import pl_s6
    from pl_rl import MENU, MENU_LABELS
    R = os.path.join(ROOT, "results", "csv")
    pr = json.load(open(os.path.join(R, "s6_prereg_h7.json")))
    p1 = json.load(open(os.path.join(R, "s6_prereg.json")))
    ch = json.load(open(os.path.join(R, "s6_choice.json")))
    lab = dict(zip(MENU_LABELS, MENU))
    sk, sr = pr["sla_keyed_rule"], pr["spec_simple_rule"]
    ctrls = {"RL, model-selected": ("rl", pr["rl_checkpoint"]),
             "SLA-keyed rule (th=0.5, fl=0.1)": ("slakeyed", lab[sk["base"]], sk["threshold"], sk["floor"]),
             "spec simple rule (th=0.2, fl=0.1)": ("rule", lab[sr["base"]], sr["threshold"], sr["floor"]),
             f"tuned simple rule (th={ch['rule_threshold']:g}, fl={ch['rule_floor']:g})": ("rule", lab[sr["base"]], ch["rule_threshold"], ch["rule_floor"]),
             "best fixed infeasible (" + p1["best_fixed_infeasible"] + ")": ("fixed", lab[p1["best_fixed_infeasible"]]),
             "no-starvation fixed (" + p1.get("no_starvation_fixed", "ADM-0|Q1/scaled|O-SPF") + ")":
                 ("fixed", lab.get(p1.get("no_starvation_fixed", "ADM-0|Q1/scaled|O-SPF"), lab["ADM-0|Q1/scaled|O-SPF"]))}
    extra = dict(script="pl_gaps.py controllers", controllers={k: str(v) for k, v in ctrls.items()}, seeds=pr["seeds"],
                 splits=["seen", "unseen"], prereg="s6_prereg_h7.json")
    h = config_hash(extra)
    cv = code_version()
    jobs = [(n, s, m, sd, sp) for n, s in ctrls.items() for m in MODELS for sd in pr["seeds"] for sp in ("seen", "unseen")]
    rows, pfr = [], []
    with Pool(procs) as pool:
        for n, m, sd, sp, met, st, pf, cn, used in pool.imap_unordered(job_ctrl, jobs, chunksize=2):
            rows.append(dict(controller=n, traffic_model=m, regime=regime_of(m), seed=sd, seen_or_unseen=sp, **met, **st, **cn,
                             pipelines_used=" > ".join(used), config_hash=h, **cv))
            pfr.extend(pf)
    write(rows, "gaps_controllers.csv", extra)
    for r in pfr:
        r["config_hash"] = h
    write(pfr, "gaps_perflow_controllers.csv", extra)
    json.dump(dict(config=CFG, extra=extra, config_hash=h, code_version=cv), open(os.path.join(OUT, "gaps_controllers.meta.json"), "w"),
              indent=1, default=str)
    print("wrote gaps_controllers.csv", len(rows), "runs; config", h)


if __name__ == "__main__":
    {"designs": run_designs, "controllers": run_controllers}[sys.argv[1]]()
