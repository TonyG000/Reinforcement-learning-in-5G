#!/usr/bin/env python3
"""
pl_colour2.py — Section A in the simulator, with the RFC 2698 trTCM (DECISIONS.md D1) and every bucket stated as CIR /
CBS / PIR / PBS per best-effort flow (Mbps, bytes).

  ablation    spec A7 arms on the 200 paired scenarios (10 traffic models x seeds 0-19), seen and unseen, O-SP:
              T0 no bucket | T1 two-colour CIR=c | T2 two-colour CIR=p (same admitted volume as three-colour) |
              T2-Q2 = T2 with one queue per flow | T3 three-colour (c, p), excess in the green queue |
              T4 three-colour (c, p), excess queue, one queue per flow (spec Q3) | T4-Q1 = T4 with one queue per class.
              (c, p) = (0.5, 1.0) and (1.0, 2.0) x the scenario's residual per best-effort flow; the resulting Mbps are
              written per run (cir_mbps, pir_mbps, cbs_bytes, pbs_bytes) and every table reports those.
  contention  the colour-contention scenario of D3: 2 voice, 4 gaming, 5 best-effort (1 greedy 40 Mbps constant +
              4 modest 3 Mbps on/off), voice+gaming at 80 % / 92 % of the link, gaming constant or real trace,
              30 seeds; queues Q1/Q2 x outer O-SP / O-SPF (10 % floor, green only) x {none, two-colour CIR=PIR,
              three-colour shared (T3), three-colour + excess queue (T4)}.

Extra metrics per run: worst best-effort flow's delivered share, Jain fairness of best-effort delivered shares, colour
shares (green / excess / red), excess-queue drop rate and p95 delay, and the REORDERING UPPER-BOUND PROXY of D2 (share
of a best-effort flow's delivered traffic that was excess and waited longer than that flow's green traffic in the
same second; max over the flows of the run).

    python3 pl_colour2.py ablation      -> results/csv/colour_rfc2698.csv (+ _perflow.csv, .meta.json)
    python3 pl_colour2.py contention    -> results/csv/colour_contention.csv (+ _perflow.csv, .meta.json)
"""
import json, os, sys
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np

import pl_gaps
from admission import AdmissionConfig, Cell, ENCAP
from admission_env import Pipeline
from pl_config import CFG, ROOT, config_hash, code_version, regime_of
from pl_metrics import compute, scenario_stats, weighted_percentile
from pl_sim import pcfg, scenario, second_record
from traffic_model import MODELS

OUT = os.path.join(ROOT, "results", "csv")
BURST_S = 0.05                      # CBS = 0.05 s at CIR, PBS = 0.05 s at PIR (reported in bytes)


def bucket(kind, cir, pir):
    """kind: none | two | rfc-shared | rfc-queue -> AdmissionConfig (rates in app-layer Mbps per flow)."""
    if kind == "none":
        return AdmissionConfig(rate_mbps=None)
    if kind == "two":
        return AdmissionConfig(rate_mbps=cir, depth_s=BURST_S, gate="none", excess="police")
    return AdmissionConfig(rate_mbps=cir, depth_s=BURST_S, gate="shared" if kind == "rfc-shared" else "lowprio", excess="police",
                           shaper_s=1.0, pir_mbps=pir, pir_depth_s=BURST_S, trtcm="rfc2698")


def simulate(cell, adm, sched_p, seed, label, seconds=None):
    """one run; returns (metrics, scenario stats, counts, per-flow rows, extra colour metrics)."""
    seconds = seconds or CFG["run_seconds"]
    _, sc = pl_gaps.build_ext(cell, sched_p)
    pipe = Pipeline(cell, adm, seed=seed, sched=sc)
    recs, col, ysamp, reo = [], [], [], {}
    for t in range(seconds):
        row = pipe.advance(1.0)
        recs.append(second_record(t, row, label))
        if t < CFG["warmup_seconds"]:
            continue
        col.append(row.get("colour", {}))
        ysamp.extend(row.get("excess_delay_samples", []))
        for i, c in row.get("colour", {}).items():            # reordering proxy (D2): excess served later than green
            f = row["flows"].get(("nongbr", i))
            if not f:
                continue
            ew, ed = c.get("excess_wsum", 0.0), c.get("excess_dsum", 0.0)
            gw, gd = f["wsum"] - ew, f["dsum"] - ed
            r = reo.setdefault(i, [0.0, 0.0])
            r[1] += f["srv"]
            if ew > 1e-12 and gw > 1e-12 and ed / ew > gd / gw:
                r[0] += c.get("excess_srv", 0.0)
    r = dict(records=recs, switches=0, cell=cell)
    met = compute(r)
    st = scenario_stats(cell, recs)
    pf = pl_gaps.per_flow(recs, {})
    be = [x for x in pf if x["cls"] == "be" and x["delivered_pct"] is not None]
    shares = np.array([x["delivered_pct"] for x in be]) / 100.0 if be else np.array([])
    tot = {f: sum(c.get(i, {}).get(f, 0.0) for c in col for i in c) for f in
           ("offered", "admitted_green", "admitted_yellow", "dropped", "excess_srv", "excess_drop_q")}
    off = tot["offered"]
    # max-min fairness (D8): water-fill the best-effort bytes actually delivered over the flows' offered rates; each
    # flow's attainment = delivered / its max-min fair share; report the minimum (1 = perfectly max-min fair)
    off_ = np.array([x["offered_mbps"] for x in be]); dlv = np.array([x["delivered_mbps"] for x in be])
    mm = water_fill(off_, dlv.sum()) if len(be) else np.array([])
    att = [d / f for d, f in zip(dlv, mm) if f > 1e-9]
    heavy = int(np.argmax(off_)) if len(be) else -1
    modest = [x["delivered_pct"] / 100.0 for j, x in enumerate(be) if j != heavy]
    ex = dict(be_worst_flow_delivered=100.0 * float(shares.min()) if len(shares) else float("nan"),
              be_worst_modest_flow_delivered=100.0 * float(min(modest)) if modest else float("nan"),
              be_maxmin_attainment_min=100.0 * float(min(att)) if att else float("nan"),
              be_jain=float(shares.sum() ** 2 / (len(shares) * (shares ** 2).sum())) if len(shares) and (shares ** 2).sum() > 0 else float("nan"),
              green_share=100.0 * tot["admitted_green"] / off if off > 1e-9 else float("nan"),
              excess_share=100.0 * tot["admitted_yellow"] / off if off > 1e-9 else float("nan"),
              red_share=100.0 * tot["dropped"] / off if off > 1e-9 else float("nan"),
              excess_drop_rate=100.0 * tot["excess_drop_q"] / tot["admitted_yellow"] if tot["admitted_yellow"] > 1e-9 else float("nan"),
              excess_delay_p95=weighted_percentile(ysamp, 95) if ysamp else float("nan"),
              reorder_proxy_max=100.0 * max((a / b for a, b in reo.values() if b > 1e-9), default=0.0))
    return met, st, pl_gaps.counts(pf), pf, ex


def water_fill(demand, total):
    """max-min fair split of `total` over flows with the given demands."""
    d = np.asarray(demand, float); out = np.zeros_like(d); left = float(total); idx = list(np.argsort(d))
    while idx and left > 1e-12:
        share = left / len(idx)
        j = idx[0]
        if d[j] <= share:
            out[j] = d[j]; left -= d[j]; idx.pop(0)
        else:
            for k in idx:
                out[k] = share
            left = 0.0; idx = []
    return out


# ------------------------------------------------------------------------------------------------ ablation (200 scenarios)
ARMS = {"T0": ("none", "Q1"), "T1": ("two-c", "Q1"), "T2": ("two-p", "Q1"), "T2-Q2": ("two-p", "Q2"),
        "T3": ("rfc-shared", "Q1"), "T4": ("rfc-queue", "Q2"), "T4-Q1": ("rfc-queue", "Q1")}
FRACS = ((0.5, 1.0), (1.0, 2.0))


def job_ablation(args):
    arm, (cf, pf_), model, seed, split = args
    cell = scenario(model, seed, split)
    R = max(1e-3, max(0.0, cell.residual_mbps()) / max(1, cell.mix[2]))
    cir, pir = cf * R, pf_ * R
    kind, q = ARMS[arm]
    k = {"two-c": "two", "two-p": "two"}.get(kind, kind)
    adm = bucket(k, pir if kind == "two-p" else cir, pir)
    lab = arm if arm == "T0" else f"{arm}@{cf:g}/{pf_:g}"
    met, st, cn, pf, ex = simulate(cell, adm, pcfg("ADM-0", q, "O-SP"), seed, lab)
    rates = {} if arm == "T0" else dict(cir_mbps=adm.rate_mbps, cbs_bytes=adm.rate_mbps * BURST_S * 1e6 / 8,
                                        pir_mbps=(adm.pir_mbps if adm.pir_mbps else adm.rate_mbps),
                                        pbs_bytes=(adm.pir_mbps if adm.pir_mbps else adm.rate_mbps) * BURST_S * 1e6 / 8)
    key = dict(pipeline=lab, arm=arm, cir_frac=cf, pir_frac=pf_, traffic_model=model, seed=seed, seen_or_unseen=split)
    for x in pf:
        x.update(key)
    return dict(key, regime=regime_of(model), **rates, **met, **st, **cn, **ex), pf


def ablation():
    jobs = [("T0", (1.0, 1.0), m, s, sp) for m in MODELS for s in CFG["seeds"] for sp in ("seen", "unseen")]
    jobs += [(a, fr, m, s, sp) for fr in FRACS for a in ARMS if a != "T0" for m in MODELS for s in CFG["seeds"] for sp in ("seen", "unseen")]
    extra = dict(script="pl_colour2.py ablation", trtcm="rfc2698", burst_s=BURST_S, fracs=FRACS, arms=ARMS, outer="O-SP",
                 note="c, p generated as fractions of the residual per BE flow; every run records CIR/PIR in Mbps and CBS/PBS in bytes")
    write_all(jobs, job_ablation, "colour_rfc2698", extra)


# ------------------------------------------------------------------------------------------------ contention scenario (D3)
def contention_cell(load, gshape, seed):
    """D3: voice+gaming mean demand = `load` x the app-layer link; BE = 1 greedy constant 40 + 4 modest on/off 3 Mbps."""
    rng = np.random.default_rng(10_000 + seed)
    dt, T = 0.1, CFG["run_seconds"] + 10
    n = int(T / dt)
    sched = {("nongbr", 0): (tuple([40.0] * n), dt)}
    for j in range(1, 5):
        ph = rng.uniform(0, 2.0)
        sched[("nongbr", j)] = (tuple(3.0 if ((k * dt + ph) % 2.0) < 1.0 else 0.0 for k in range(n)), dt)
    base = Cell(mix=(2, 4, 5), rho=1.0, be_source="onoff", gaming_source=gshape, tx={"voice": 0.12, "gaming": 12.0, "nongbr": 3.0},
                schedules=sched)
    off = base.average_offered()
    gbr = off["voice"] + off["gaming"]
    cap_app = gbr / load
    rho = sum(off.values()) / (cap_app / ENCAP)            # capacity_mbps() = sum(offered) / rho (wire) -> app = cap_app
    return Cell(**{**base.__dict__, "rho": rho}), cap_app, gbr


CONT_ARMS = ("none", "two", "rfc-shared", "rfc-queue")


def job_contention(args):
    load, gshape, q, o, kind, seed = args
    cell, cap_app, gbr = contention_cell(load, gshape, seed)
    resid = max(1e-3, cap_app - gbr)
    cir = resid / 5.0
    pir = 2.0 * cir
    adm = bucket(kind, pir if kind == "two" else cir, pir)
    lab = f"{kind}|{q}|{o}"
    met, st, cn, pf, ex = simulate(cell, adm, pcfg("ADM-0", q, o), seed, lab)
    rates = {} if kind == "none" else dict(cir_mbps=adm.rate_mbps, cbs_bytes=adm.rate_mbps * BURST_S * 1e6 / 8,
                                           pir_mbps=adm.pir_mbps or adm.rate_mbps, pbs_bytes=(adm.pir_mbps or adm.rate_mbps) * BURST_S * 1e6 / 8)
    key = dict(pipeline=lab, bucket=kind, queue=q, outer=o, load=load, gaming_shape=gshape, seed=seed, link_app_mbps=cap_app,
               gbr_demand_mbps=gbr)
    for x in pf:
        x.update(key)
    return dict(key, **rates, **met, **st, **cn, **ex), pf


def contention():
    jobs = [(ld, gs, q, o, k, s) for ld in (0.80, 0.92) for gs in ("constant", "trace") for q in ("Q1", "Q2") for o in ("O-SP", "O-SPF")
            for k in CONT_ARMS for s in range(30)]
    extra = dict(script="pl_colour2.py contention", decision="DECISIONS.md D3", trtcm="rfc2698", burst_s=BURST_S, loads=(0.80, 0.92),
                 flows="2 voice 0.12, 4 gaming 12 (constant | trace), 5 BE: greedy 40 constant + 4 x 3 Mbps on/off 1 s/1 s random phase",
                 buckets="CIR = residual/5, PIR = 2 CIR per BE flow; two-colour at CIR = PIR", seeds=30)
    write_all(jobs, job_contention, "colour_contention", extra)


def write_all(jobs, fn, name, extra):
    h = config_hash(extra)
    cv = code_version()
    rows, pfr = [], []
    with Pool(12) as pool:                       # leaves cores for the background RL training
        for row, pf in pool.imap_unordered(fn, jobs, chunksize=4):
            row.update(config_hash=h, **cv); rows.append(row)
            for x in pf:
                x["config_hash"] = h
            pfr.extend(pf)
    pl_gaps.write(rows, f"{name}.csv", extra)
    pl_gaps.write(pfr, f"{name}_perflow.csv", extra)
    json.dump(dict(config=CFG, extra=extra, config_hash=h, code_version=cv), open(os.path.join(OUT, f"{name}.meta.json"), "w"),
              indent=1, default=str)
    print(f"wrote {name}.csv {len(rows)} runs, config {h}", flush=True)


if __name__ == "__main__":
    {"ablation": ablation, "contention": contention}[sys.argv[1]]()
