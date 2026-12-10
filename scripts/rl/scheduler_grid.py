#!/usr/bin/env python3
"""
scheduler_grid.py — the ORACLE for the scheduling stage: for every traffic DISTRIBUTION, which pipeline
(admission x outer scheduler x inner scheduler x parameters) meets the GBR SLAs while keeping best-effort alive.

CELLS: 8 traffic models (traffic_model.MODELS) x N_DRAWS draws each (UE count, Dirichlet class shares, load, source
  families and parameters are all random within the model). 2 seeds per draw.
PIPELINES (54): scheduler.catalogue() (27: outer x inner in {fifo, pq, wrr} + weights / order / starvation floor)
  x admission in {none, yellow = 0.5 x residual, 0.01 s bucket, lowest-priority yellow tier, shaped}.
  Queue depths: the testbed's (voice 128 / gaming 128 / best-effort 1500 packets), every UE queue a FIFO.
OBJECTIVE (as the admission grid, fixed before the runs): gbr_score first (within EPS of the cell best), then be_frac;
  J = gbr_score + 0.25 be_frac. Also recorded: be_starve = the worst second's best-effort delivered / offered.

    python3 scripts/rl/scheduler_grid.py --quick      # 1 seed, 25 s, 2 draws per model (smoke)
    python3 scripts/rl/scheduler_grid.py              # full grid (resumable per cell) + analysis
    python3 scripts/rl/scheduler_grid.py --analyse
Writes sla_compare_rr3/scheduler_grid/<cell>.json and grid_analysis.json.
"""
from __future__ import annotations
import argparse, json, os, sys, time
from collections import defaultdict, Counter
from concurrent.futures import ProcessPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import numpy as np

from admission import Cell, make_admission, AdmissionConfig
from scheduler import catalogue, queue_catalogue, SchedConfig
from traffic_model import MODELS

# SCHED_CATALOGUE=queues: the professor's structure (queues per class as a setting); set before the worker pool starts
QUEUES = os.environ.get("SCHED_CATALOGUE", "") == "queues"
OUT = os.path.join(ROOT, "sla_compare_rr3", "scheduler_grid_queues" if QUEUES else "scheduler_grid")
EPS_RULE = 0.02
LAMBDA = 0.25
N_DRAWS = 12
ADMISSIONS = ("none", "yellow")
SCHEDS = dict(queue_catalogue() if QUEUES else catalogue())
DEFAULT = "wrr1-1-1/wrr"                                  # rr3, today's testbed design


def draws(n_draws=N_DRAWS):
    """-> list of (model name, draw index, Cell); seeded per model so the set is reproducible and extendable."""
    out = []
    for mi, (name, m) in enumerate(MODELS.items()):
        rng = np.random.default_rng(1000 + mi)
        for d in range(n_draws):
            out.append((name, d, m.sample(rng)))
    return out


def cell_id(model, d):
    return f"{model.replace(', ', '_').replace(' ', '-')}__d{d:02d}"


def cell_kw(c: Cell) -> dict:
    return dict(mix=list(c.mix), rho=c.rho, be_source=c.be_source, gaming_source=c.gaming_source,
                be_onoff_duty=c.be_onoff_duty, be_onoff_period_s=c.be_onoff_period_s,
                gaming_onoff_duty=c.gaming_onoff_duty, gaming_onoff_period_s=c.gaming_onoff_period_s,
                pareto_alpha=c.pareto_alpha, heavy=c.heavy, police_gbr_mbr=c.police_gbr_mbr)


def pipelines():
    return [(f"{a}|{s}", a, s) for a in ADMISSIONS for s in SCHEDS]


def _admission(cell, a):
    return make_admission(cell, None) if a == "none" else make_admission(cell, 0.5, 0.01, gate="lowprio", excess="shape")


def _one(args):
    cid, model, kw, pname, a, sname, seed, seconds = args
    from admission import run_cell
    kw = dict(kw); kw["mix"] = tuple(kw["mix"])
    cell = Cell(**kw)
    r = run_cell(cell, _admission(cell, a), seed=seed, seconds=seconds, warmup_s=5.0, sched=SCHEDS[sname])
    s = r["summary"]
    keep = r["per_sec"][5:]
    starve = min((x["nongbr"]["thr_mbps"] / x["nongbr"]["tx_mbps"]) for x in keep if x["nongbr"]["tx_mbps"] > 1e-6) if keep else 1.0
    return dict(cell=cid, model=model, pipeline=pname, admission=a, sched=sname, seed=seed,
                gbr_score=s["gbr_score"], gbr_ok_rate=s["gbr_ok_rate"], gbr_worst_ue=s["gbr_worst_ue"], gaming_score=s["gaming_score"], voice_score=s["voice_score"],
                gaming_loss=s["gaming_loss"], gaming_rtt=s["gaming_delay_rtt_ms"], be_frac=s["be_frac"], be_starve=float(starve),
                be_rtt=s["be_queue_delay_rtt_ms"], J=s["gbr_score"] + LAMBDA * s["be_frac"])


def run(quick=False, workers=None):
    os.makedirs(OUT, exist_ok=True)
    seconds, seeds = (25, [0]) if quick else (65, [0, 1])
    ds = draws(2 if quick else N_DRAWS)
    have, todo = {}, []
    for model, d, c in ds:
        cid = cell_id(model, d)
        path = os.path.join(OUT, f"{cid}.json")
        if os.path.exists(path):
            have[cid] = json.load(open(path))
        present = {(r["pipeline"], r["seed"]) for r in have.get(cid, [])}
        for pname, a, s in pipelines():
            for sd in seeds:
                if (pname, sd) not in present:
                    todo.append((cid, model, cell_kw(c), pname, a, s, sd, seconds))
    print(f"{len(todo)} runs to do over {len(ds)} cells x {len(pipelines())} pipelines, {seconds} s each", flush=True)
    by = defaultdict(list, {k: list(v) for k, v in have.items()})
    workers = workers or max(1, min(24, (os.cpu_count() or 4) - 6))
    t0, done = time.time(), 0
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_one, x) for x in todo]
        for f in as_completed(futs):
            r = f.result(); by[r["cell"]].append(r); done += 1
            if done % 1000 == 0:
                print(f"  {done}/{len(todo)} runs, {time.time() - t0:.0f}s", flush=True)
    meta = {cell_id(m, d): dict(model=m, draw=d, **cell_kw(c)) for m, d, c in ds}
    for cid, rows in by.items():
        with open(os.path.join(OUT, f"{cid}.json"), "w") as fh:
            json.dump(rows, fh)
    with open(os.path.join(OUT, "cells.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    print(f"runs done in {time.time() - t0:.0f}s", flush=True)


# ── analysis ─────────────────────────────────────────────────────────────────

def load():
    meta = json.load(open(os.path.join(OUT, "cells.json")))
    rows = []
    for cid in meta:
        p = os.path.join(OUT, f"{cid}.json")
        if os.path.exists(p):
            rows += json.load(open(p))
    return meta, rows


def aggregate(rows):
    acc = defaultdict(lambda: defaultdict(list))
    for r in rows:
        acc[r["cell"]][r["pipeline"]].append(r)
    out = {}
    for cid, ps in acc.items():
        out[cid] = {}
        for p, rs in ps.items():
            m = {k: float(np.mean([x[k] for x in rs])) for k in ("gbr_score", "gbr_worst_ue", "gbr_ok_rate", "gaming_loss", "gaming_rtt", "be_frac",
                                                              "be_starve", "be_rtt", "J")}
            m["gbr_min"] = float(min(x["gbr_score"] for x in rs))
            m["be_starve_min"] = float(min(x["be_starve"] for x in rs))
            m["admission"], m["sched"] = rs[0]["admission"], rs[0]["sched"]
            out[cid][p] = m
    return out


def simplicity(pname):
    """Tie-break among near-optimal pipelines: no admission first, then FIFO < WRR-equal < WRR-weighted < PQ < PQ+floor,
    inner fifo < wrr < pq. Lower sorts first."""
    a, s = pname.split("|")
    outer, inner = s.split("/")
    o = 0 if outer.startswith("fifo") else 1 if outer == "wrr1-1-1" else 2 if outer.startswith("wrr") else 4 if "floor" in outer else 3
    base, _, k = inner.partition("x")
    i = {"fifo": 0, "wrr": 1, "pq": 2}[base]
    nq = 1 if base == "fifo" else (int(k) if k else 99)            # fewer queues is simpler
    return (0 if a == "none" else 1, nq, o, i, s)


SCORE = "gbr_worst_ue"                  # the SLA is per UE: the worst GBR UE's margin (class average kept as gbr_score)


def oracle(cfgs):
    best = max(v[SCORE] for v in cfgs.values())
    ok = {k: v for k, v in cfgs.items() if v[SCORE] >= best - EPS_RULE}
    bb = max(v["be_frac"] for v in ok.values())
    near = {k: v for k, v in ok.items() if v["be_frac"] >= bb - EPS_RULE}
    return min(near, key=simplicity), best, bb, near


def outer_family(sname):
    o = sname.split("/")[0]
    return "fifo" if o.startswith("fifo") else "wrr" if o.startswith("wrr") else "wfq" if o.startswith("wfq") else "pq"


def analyse():
    meta, rows = load()
    agg = aggregate(rows)
    cells = sorted(agg)
    pipes = sorted({p for c in agg.values() for p in c}, key=simplicity)
    res = dict(score=SCORE, n_runs=len(rows), n_cells=len(cells), n_pipelines=len(pipes), eps=EPS_RULE, cells={}, models={})
    for cid in cells:
        o, best, bb, near = oracle(agg[cid])
        res["cells"][cid] = dict(meta[cid], oracle=o, oracle_gbr=agg[cid][o][SCORE], oracle_be=agg[cid][o]["be_frac"],
                                 oracle_starve=agg[cid][o]["be_starve_min"], best_gbr=best, n_near=len(near),
                                 near_outer=sorted({outer_family(p.split("|")[1]) for p in near}),
                                 near_admission=sorted({p.split("|")[0] for p in near}),
                                 default_gbr=agg[cid].get(f"none|{DEFAULT}", {}).get(SCORE),
                                 default_be=agg[cid].get(f"none|{DEFAULT}", {}).get("be_frac"))
    G = {p: np.array([agg[c][p][SCORE] for c in cells]) for p in pipes}
    B = {p: np.array([agg[c][p]["be_frac"] for c in cells]) for p in pipes}
    S = {p: np.array([agg[c][p]["be_starve_min"] for c in cells]) for p in pipes}
    best_g = np.max(np.array([G[p] for p in pipes]), axis=0)
    # oracle best-effort = the best BE among pipelines within EPS of the cell's best GBR (regret reference)
    ob = np.array([max(B[p][i] for p in pipes if G[p][i] >= best_g[i] - EPS_RULE) for i in range(len(cells))])
    STARVE_MIN = 0.05

    def fixed_best(idx, no_starve=False):
        """Best single pipeline over the cells in idx by the rule: most cells within EPS of best GBR, then mean BE.
        no_starve: only pipelines whose worst second keeps >= STARVE_MIN of best-effort in every cell of idx."""
        pool = [p for p in pipes if not no_starve or S[p][idx].min() >= STARVE_MIN] or pipes
        sc = {p: (float(np.mean(G[p][idx] >= best_g[idx] - EPS_RULE)), float(np.mean(B[p][idx]))) for p in pool}
        p = max(sc, key=lambda k: sc[k])
        return p, dict(pipeline=p, within_eps=sc[p][0], gbr=float(G[p][idx].mean()), gbr_gap=float((best_g[idx] - G[p][idx]).mean()),
                       gbr_gap_max=float((best_g[idx] - G[p][idx]).max()), be=float(B[p][idx].mean()),
                       be_gap_pp=float(100 * (ob[idx] - B[p][idx]).mean()), be_starve=float(S[p][idx].min()))

    allidx = np.arange(len(cells))
    gp, gstats = fixed_best(allidx)
    res["global_best_fixed"] = gstats
    res["global_best_fixed_nostarve"] = fixed_best(allidx, no_starve=True)[1]
    for model in MODELS:
        idx = np.array([i for i, c in enumerate(cells) if res["cells"][c]["model"] == model])
        if len(idx) == 0:
            continue
        p, st = fixed_best(idx)
        orc = Counter(res["cells"][cells[i]]["oracle"] for i in idx)
        outer_near = Counter(f for i in idx for f in res["cells"][cells[i]]["near_outer"])
        adm_near = Counter(a for i in idx for a in res["cells"][cells[i]]["near_admission"])
        dflt = f"none|{DEFAULT}"
        res["models"][model] = dict(
            n=len(idx), best_fixed=st, best_fixed_nostarve=fixed_best(idx, no_starve=True)[1],
            oracle=dict(gbr=float(best_g[idx].mean()), be=float(ob[idx].mean())),
            global_fixed_here=dict(pipeline=gp, within_eps=float(np.mean(G[gp][idx] >= best_g[idx] - EPS_RULE)),
                                   gbr=float(G[gp][idx].mean()), be=float(B[gp][idx].mean())),
            rr3_default=dict(within_eps=float(np.mean(G[dflt][idx] >= best_g[idx] - EPS_RULE)), gbr=float(G[dflt][idx].mean()),
                             be=float(B[dflt][idx].mean())),
            oracle_picks=orc.most_common(5), near_outer_counts=dict(outer_near), near_admission_counts=dict(adm_near),
            outer_needed={f: int(sum(1 for i in idx if res["cells"][cells[i]]["near_outer"] == [f])) for f in ("fifo", "pq", "wrr")})
    # knob sensitivity: mean regret (GBR gap, BE pp) by outer, inner, admission, averaged over the other knobs
    sens = {}
    def nqueues(p):
        inner = p.split("/")[-1]; base, _, k = inner.partition("x")
        return "1" if base == "fifo" else (k if k else "per-UE")
    for key, fn in (("outer", lambda p: outer_family(p.split("|")[1])), ("inner", lambda p: p.split("/")[-1].partition("x")[0]),
                    ("queues", nqueues), ("admission", lambda p: p.split("|")[0])):
        grp = defaultdict(list)
        for p in pipes:
            grp[fn(p)].append(p)
        sens[key] = {v: dict(gbr_gap=float(np.mean([(best_g - G[p]).mean() for p in ps])),
                             best_in_group_within_eps=float(np.mean(np.max(np.array([G[p] for p in ps]), axis=0) >= best_g - EPS_RULE)))
                     for v, ps in grp.items()}
    res["sensitivity"] = sens
    res["agg"] = agg
    with open(os.path.join(OUT, f"grid_analysis{'' if SCORE == 'gbr_worst_ue' else '_classavg'}.json"), "w") as fh:
        json.dump(res, fh, indent=1, default=float)
    # print the conclusion table
    print(f"\n{len(rows)} runs, {len(cells)} cells, {len(pipes)} pipelines\n")
    print(f"{'traffic model':30s} {'best fixed pipeline':28s} {'in-eps':>6s} {'GBR':>5s} {'BE%':>4s} {'gap':>5s} | "
          f"{'oracle':>5s} {'BE%':>4s} | {'rr3':>5s} {'BE%':>4s} | needs outer: fifo/pq/wrr only")
    for model, v in res["models"].items():
        b, o, d = v["best_fixed"], v["oracle"], v["rr3_default"]
        on = v["outer_needed"]
        print(f"{model:30s} {b['pipeline']:28s} {100*b['within_eps']:5.0f}% {b['gbr']:5.3f} {100*b['be']:4.0f} {b['be_gap_pp']:5.1f} | "
              f"{o['gbr']:5.3f} {100*o['be']:4.0f} | {d['gbr']:5.3f} {100*d['be']:4.0f} | {on['fifo']}/{on['pq']}/{on['wrr']} of {v['n']}")
    print(f"\n{'no-starvation (worst second >= 5% BE)':30s}")
    for model, v in res["models"].items():
        b = v["best_fixed_nostarve"]
        print(f"{model:30s} {b['pipeline']:28s} {100*b['within_eps']:5.0f}% {b['gbr']:5.3f} {100*b['be']:4.0f} {b['be_gap_pp']:5.1f}")
    for tag in ("global_best_fixed", "global_best_fixed_nostarve"):
        g = res[tag]
        print(f"\n{tag}: {g['pipeline']}  in-eps {100*g['within_eps']:.0f}%  GBR gap {g['gbr_gap']:.3f} (max {g['gbr_gap_max']:.2f})  "
              f"BE {100*g['be']:.0f}% (gap {g['be_gap_pp']:.1f} pp)  worst-second BE {100*g['be_starve']:.0f}%")
    for k, v in sens.items():
        print(f"  {k:9s} " + "  ".join(f"{kk}: gap {vv['gbr_gap']:.3f}, best-in-group in-eps {100*vv['best_in_group_within_eps']:.0f}%" for kk, vv in v.items()))
    print("saved", os.path.relpath(os.path.join(OUT, "grid_analysis.json"), ROOT))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--analyse", action="store_true")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--score", choices=["gbr_worst_ue", "gbr_score"], default="gbr_worst_ue")
    ap.add_argument("--fresh", action="store_true", help="discard stored runs (after a metric change)")
    a = ap.parse_args()
    SCORE = a.score
    if a.quick:
        OUT = OUT + "_quick"
    if a.fresh and not a.analyse:
        import shutil
        shutil.rmtree(OUT, ignore_errors=True)
    if not a.analyse:
        run(quick=a.quick, workers=a.workers)
    analyse()
