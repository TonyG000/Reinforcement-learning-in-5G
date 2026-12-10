#!/usr/bin/env python3
"""
admission_grid.py — the ORACLE for the admission stage: for every traffic distribution, which
best-effort token-bucket configuration best meets the GBR SLAs while keeping best-effort alive.

TRAFFIC CELLS (54): mix (voice:gaming:best-effort UEs) in {1:4:1, 1:2:2, 1:1:4} x rho in {1.0, 1.2, 1.4}
  x best-effort source in {constant, on/off duty 0.5 period 2 s, Pareto-ON alpha 1.5} x gaming source in
  {constant, on/off duty 0.5 period 1 s at the nominal ON rate}. Capacity follows the testbed convention
  (tc rate = average offered / rho). Eight seeds per bursty cell (one for constant/constant).

ADMISSION CONFIGS (163) applied to every best-effort flow:
  rate  in {0.5, 0.75, 1.0, 1.25} x residual per UE   (residual = app capacity - GBR classes' average demand)
  depth in {0.01, 0.05, 0.2, 1.2} seconds at the rate  (the UPF hard-codes 1.2 s)
  gate  in {none (2-color), self, protected, protected10, lowprio}  (3-color: yellow admitted while the watched
                                queue is < 50% full, or < 10% for protected10; lowprio = yellow in a fourth queue
                                served at strict lowest priority, the stock-tc mechanism run on the testbed)
  excess in {police, shape}                            (drop, or hold up to 1 s at the rate)
  + "none" (no admission; today's provisioning, MBR above the peak)
  + "calculus" (Parekh-Gallager / Silo point: rate = residual, depth = the flow's queue buffer)
  + "calculus_safe" (same, rate also capped at the scheduler's guaranteed best-effort share)

OBJECTIVE, fixed before the runs (plan Section 3 scoring in sla.py):
  gbr_score = mean over seconds of min(voice, gaming) of min(delay, loss, throughput margins), delay on the
              RTT basis, throughput judged against min(tx, GBR)
  be_frac   = best-effort goodput / best-effort offered
  Rule:  among configs with gbr_score >= cell max - 0.02, pick the highest be_frac  ("oracle").
  Also:  J = gbr_score + 0.25 * be_frac (scalarised check).

    python3 scripts/rl/admission_grid.py                # run (resumable per cell) + analyse
    python3 scripts/rl/admission_grid.py --analyse      # analyse existing results only
    python3 scripts/rl/admission_grid.py --quick        # 1 seed, 25 s, for a smoke run
"""
from __future__ import annotations
import argparse, itertools, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import numpy as np
from admission import Cell, make_admission, calculus_admission, run_cell

OUT = os.path.join(ROOT, "sla_compare_rr3", "admission_grid")
MIXES = [(1, 4, 1), (1, 2, 2), (1, 1, 4)]
RHOS = [1.0, 1.2, 1.4]
BE_SRC = ["constant", "onoff", "pareto"]
G_SRC = ["constant", "onoff"]
RATE_FRACS = [0.5, 0.75, 1.0, 1.25]
DEPTHS = [0.01, 0.05, 0.2, 1.2]
GATES = ["none", "self", "protected"]
EXCESS = ["police", "shape"]
EPS_RULE = 0.02
LAMBDA = 0.25


def cells():
    return [Cell(mix=m, rho=r, be_source=b, gaming_source=g)
            for m, r, b, g in itertools.product(MIXES, RHOS, BE_SRC, G_SRC)]


def _bursty(c):
    return not (c.be_source == "constant" and c.gaming_source == "constant")


GATE_THETA = {"none": 0.5, "self": 0.5, "protected": 0.5, "protected10": 0.1, "lowprio": 0.5}
GATE_VALUES = GATES + ["protected10", "lowprio"]


def configs(cell):
    out = [("none", make_admission(cell, None), dict(rate_frac=None, depth_s=None, gate=None, excess=None))]
    for rf, d, g, e in itertools.product(RATE_FRACS, DEPTHS, GATE_VALUES, EXCESS):
        adm = make_admission(cell, rf, d, g.replace("10", ""), e)
        adm.theta = GATE_THETA[g]
        out.append((f"r{rf:g}_b{d:g}_{g}_{e}", adm, dict(rate_frac=rf, depth_s=d, gate=g, excess=e)))
    calc = calculus_admission(cell)
    out.append(("calculus", calc, dict(rate_frac=1.0, depth_s=round(calc.depth_s, 4), gate="none", excess="police",
                                        calculus=True)))
    calc2 = calculus_admission(cell, safe=True)
    rf2 = calc2.rate_mbps / (cell.residual_mbps() / max(1, cell.mix[2])) if cell.residual_mbps() > 1e-9 else 0.0
    out.append(("calculus_safe", calc2, dict(rate_frac=round(rf2, 3), depth_s=round(calc2.depth_s, 4), gate="none",
                                              excess="police", calculus=True)))
    return out


def strict_profiles():
    """Robustness variant of the objective: 1% loss tolerance for gaming and voice (3GPP-tight), same PDBs."""
    import sla
    p = dict(sla.DEFAULT_PROFILES)
    for f in ("voice", "gaming"):
        b = p[f]
        p[f] = sla.FlowProfile(b.name, b.qfi, b.pdb_ms, 0.01, b.gbr_mbps, *([getattr(b, x) for x in b.__dataclass_fields__
                                                                                if x not in ("name", "qfi", "pdb_ms", "loss_tol", "gbr_mbps")]))
    return p


def _one(args):
    cell_kw, name, adm_cfg, knobs, seed, seconds, strict = args
    from admission import Cell, AdmissionConfig, run_cell
    cell = Cell(**cell_kw)
    adm = AdmissionConfig(**adm_cfg)
    r = run_cell(cell, adm, seed=seed, seconds=seconds, warmup_s=5.0, profiles=strict_profiles() if strict else None)
    return dict(cell=cell.label, config=name, knobs=knobs, seed=seed, **r["summary"])


def run(quick=False, workers=None, strict=False):
    global OUT
    os.makedirs(OUT, exist_ok=True)
    seconds = 25 if quick else 65
    n_seeds = 1 if quick else 8
    t0 = time.time()
    todo = []
    have = {}
    for c in cells():
        path = os.path.join(OUT, f"{c.label}.json")
        if os.path.exists(path):                      # resumable per (config, seed): only the missing runs
            with open(path) as fh:
                have[c.label] = json.load(fh)
        present = {(r["config"], r["seed"]) for r in have.get(c.label, [])}
        kw = dict(mix=c.mix, rho=c.rho, be_source=c.be_source, gaming_source=c.gaming_source)
        seeds = list(range(n_seeds)) if _bursty(c) else [0]
        for name, adm, knobs in configs(c):
            for s in seeds:
                if (name, s) in present:
                    continue
                todo.append((kw, name, dict(rate_mbps=adm.rate_mbps, depth_s=adm.depth_s, gate=adm.gate,
                                            excess=adm.excess, theta=adm.theta, shaper_s=adm.shaper_s), knobs, s, seconds,
                             strict))
    print(f"{len(todo)} runs to do ({len(cells())} cells), {seconds}s each")
    by_cell = defaultdict(list, {k: list(v) for k, v in have.items()})
    workers = workers or max(1, min(24, (os.cpu_count() or 4) - 4))
    done = 0
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_one, a) for a in todo]
        for f in as_completed(futs):
            r = f.result()
            by_cell[r["cell"]].append(r)
            done += 1
            if done % 500 == 0:
                print(f"  {done}/{len(todo)} runs, {time.time() - t0:.0f}s")
    for lbl, rows in by_cell.items():
        if lbl in have and len(rows) == len(have[lbl]):
            continue
        with open(os.path.join(OUT, f"{lbl}.json"), "w") as fh:
            json.dump(rows, fh)
    print(f"runs done in {time.time() - t0:.0f}s")


# ── analysis ─────────────────────────────────────────────────────────────────

def load_all():
    rows = []
    for c in cells():
        p = os.path.join(OUT, f"{c.label}.json")
        if os.path.exists(p):
            rows.extend(json.load(open(p)))
    return rows


def aggregate(rows):
    """-> {cell: {config: {metric: mean over seeds, metric_min / _std for the SLA score, 'knobs': ...}}}"""
    acc = defaultdict(lambda: defaultdict(list))
    knobs = {}
    for r in rows:
        acc[r["cell"]][r["config"]].append(r)
        knobs[(r["cell"], r["config"])] = r["knobs"]
    out = {}
    for cell, cfgs in acc.items():
        out[cell] = {}
        for cfg, rs in cfgs.items():
            m = {k: float(np.mean([x[k] for x in rs])) for k in rs[0]
                 if isinstance(rs[0][k], (int, float)) and k not in ("seed",)}
            g = [x["gbr_score"] for x in rs]
            m["gbr_min"] = float(min(g))
            m["gbr_std"] = float(np.std(g, ddof=1)) if len(g) > 1 else 0.0
            m["be_std"] = float(np.std([x["be_frac"] for x in rs], ddof=1)) if len(g) > 1 else 0.0
            m["n_seeds"] = len(rs)
            m["knobs"] = knobs[(cell, cfg)]
            out[cell][cfg] = m
    return out


GATE_ORDER = {"none": 0, "lowprio": 1, "protected": 2, "protected10": 3, "self": 4}
EXCESS_ORDER = {"police": 0, "shape": 1}


def simplicity(knobs):
    """Preference among near-optimal configs: no admission, then 2-color over gated, police over shape,
    the least restrictive rate, the deepest bucket. Lower sorts first."""
    if knobs.get("rate_frac") is None:
        return (0, 0, 0, 0, 0)
    return (1, GATE_ORDER.get(knobs["gate"], 9), EXCESS_ORDER.get(knobs["excess"], 9),
            -float(knobs["rate_frac"]), -float(knobs["depth_s"]))


def near_optimal(cfgs, score="gbr_score"):
    """The near-optimal SET under the pre-registered rule: GBR within EPS of the cell's best, then best-effort
    within EPS of the best among those. -> (set dict, best gbr, best be within the set)"""
    best = max(v[score] for v in cfgs.values())
    ok = {k: v for k, v in cfgs.items() if v[score] >= best - EPS_RULE}
    bb = max(v["be_frac"] for v in ok.values())
    near = {k: v for k, v in ok.items() if v["be_frac"] >= bb - EPS_RULE}
    return near, best, bb


def oracle(cfgs, score="gbr_score"):
    near, best, bb = near_optimal(cfgs, score)
    k = min(near, key=lambda k: simplicity(near[k]["knobs"]))
    return k, cfgs[k], best, near


def free_knobs(cfgs, chosen, near):
    """For the chosen config, which single-knob changes stay near-optimal ("free" values per knob)."""
    kn = cfgs[chosen]["knobs"]
    if kn.get("rate_frac") is None:
        return {}
    out = {}
    for knob, values in (("rate_frac", RATE_FRACS), ("depth_s", DEPTHS), ("gate", GATE_VALUES), ("excess", EXCESS)):
        free = []
        for val in values:
            kk = dict(kn); kk[knob] = val
            name = f"r{kk['rate_frac']:g}_b{kk['depth_s']:g}_{kk['gate']}_{kk['excess']}"
            if name in near:
                free.append(val)
        out[knob] = free
    return out


def analyse():
    rows = load_all()
    agg = aggregate(rows)
    cell_objs = {c.label: c for c in cells()}
    res = dict(cells={}, rule=dict(eps=EPS_RULE, lam=LAMBDA), n_runs=len(rows), out_dir=OUT)
    per_cell = {}
    for lbl, cfgs in agg.items():
        k, v, best, near = oracle(cfgs)
        kmin, vmin, bestmin, nearmin = oracle(cfgs, score="gbr_min")          # robust: worst seed
        kj = max(cfgs, key=lambda k: cfgs[k]["J"])
        c = cell_objs[lbl]
        per_cell[lbl] = dict(
            mix=c.mix, rho=c.rho, be_source=c.be_source, gaming_source=c.gaming_source,
            residual_per_ue=c.residual_mbps() / c.mix[2], capacity=c.capacity_mbps(), n_seeds=v["n_seeds"],
            oracle=k, oracle_knobs=v["knobs"], oracle_gbr=v["gbr_score"], oracle_gbr_min=v["gbr_min"],
            oracle_gbr_std=v["gbr_std"], oracle_be=v["be_frac"], oracle_be_std=v["be_std"], oracle_J=v["J"],
            oracle_gaming_loss=v["gaming_loss"], oracle_gaming_rtt=v["gaming_delay_rtt_ms"],
            oracle_be_shaper_delay=v["be_shaper_delay_ms"], oracle_be_queue_rtt=v["be_queue_delay_rtt_ms"],
            oracle_be_drop_adm=v["be_drop_admission_frac"], oracle_be_drop_q=v["be_drop_queue_frac"],
            n_near=len(near), free=free_knobs(cfgs, k, near),
            robust_oracle=kmin, robust_knobs=vmin["knobs"], robust_gbr_min=vmin["gbr_min"], robust_be=vmin["be_frac"],
            robust_n_near=len(nearmin),
            oracleJ=kj, oracleJ_gbr=cfgs[kj]["gbr_score"], oracleJ_be=cfgs[kj]["be_frac"], oracleJ_J=cfgs[kj]["J"],
            best_gbr=best, best_gbr_min=bestmin,
            none_gbr=cfgs["none"]["gbr_score"], none_gbr_min=cfgs["none"]["gbr_min"], none_be=cfgs["none"]["be_frac"],
            none_J=cfgs["none"]["J"], none_gaming_loss=cfgs["none"]["gaming_loss"], none_gaming_rtt=cfgs["none"]["gaming_delay_rtt_ms"],
            calc_gbr=cfgs["calculus"]["gbr_score"], calc_be=cfgs["calculus"]["be_frac"], calc_J=cfgs["calculus"]["J"],
            calc_depth_s=cfgs["calculus"]["knobs"]["depth_s"],
            calcsafe_gbr=cfgs["calculus_safe"]["gbr_score"], calcsafe_be=cfgs["calculus_safe"]["be_frac"],
            calcsafe_J=cfgs["calculus_safe"]["J"], calcsafe_rate_frac=cfgs["calculus_safe"]["knobs"]["rate_frac"],
        )
    res["cells"] = per_cell

    names = sorted({k for cfgs in agg.values() for k in cfgs})
    meanJ = {n: float(np.mean([agg[c][n]["J"] for c in agg])) for n in names}
    meanG = {n: float(np.mean([agg[c][n]["gbr_score"] for c in agg])) for n in names}
    meanGmin = {n: float(np.mean([agg[c][n]["gbr_min"] for c in agg])) for n in names}
    meanB = {n: float(np.mean([agg[c][n]["be_frac"] for c in agg])) for n in names}
    bestJ = max(names, key=lambda n: meanJ[n])
    gmax = max(meanG.values())
    cands = [n for n in names if meanG[n] >= gmax - EPS_RULE]
    bestLex = max(cands, key=lambda n: meanB[n])
    any_cfgs = agg[next(iter(agg))]
    res["best_fixed"] = dict(byJ=dict(config=bestJ, knobs=any_cfgs[bestJ]["knobs"], meanJ=meanJ[bestJ], meanG=meanG[bestJ],
                                      meanGmin=meanGmin[bestJ], meanB=meanB[bestJ]),
                             byRule=dict(config=bestLex, knobs=any_cfgs[bestLex]["knobs"], meanJ=meanJ[bestLex],
                                         meanG=meanG[bestLex], meanGmin=meanGmin[bestLex], meanB=meanB[bestLex]))
    fixed = bestLex
    res["value_of_adaptation"] = dict(
        oracle_meanJ=float(np.mean([v["oracle_J"] for v in per_cell.values()])),
        oracle_meanG=float(np.mean([v["oracle_gbr"] for v in per_cell.values()])),
        oracle_meanGmin=float(np.mean([v["oracle_gbr_min"] for v in per_cell.values()])),
        oracle_meanB=float(np.mean([v["oracle_be"] for v in per_cell.values()])),
        bestfixed_config=fixed, bestfixed_meanJ=meanJ[fixed], bestfixed_meanG=meanG[fixed],
        bestfixed_meanGmin=meanGmin[fixed], bestfixed_meanB=meanB[fixed],
        none_meanJ=meanJ["none"], none_meanG=meanG["none"], none_meanGmin=meanGmin["none"], none_meanB=meanB["none"],
        calc_meanJ=meanJ["calculus"], calc_meanG=meanG["calculus"], calc_meanGmin=meanGmin["calculus"], calc_meanB=meanB["calculus"],
        calcsafe_meanJ=meanJ["calculus_safe"], calcsafe_meanG=meanG["calculus_safe"],
        calcsafe_meanGmin=meanGmin["calculus_safe"], calcsafe_meanB=meanB["calculus_safe"],
        bestfixed_regret_G=[per_cell[c]["oracle_gbr"] - agg[c][fixed]["gbr_score"] for c in per_cell],
        bestfixed_regret_B=[per_cell[c]["oracle_be"] - agg[c][fixed]["be_frac"] for c in per_cell],
        calc_regret_G=[per_cell[c]["oracle_gbr"] - agg[c]["calculus"]["gbr_score"] for c in per_cell],
        calc_regret_B=[per_cell[c]["oracle_be"] - agg[c]["calculus"]["be_frac"] for c in per_cell],
        calcsafe_regret_G=[per_cell[c]["oracle_gbr"] - agg[c]["calculus_safe"]["gbr_score"] for c in per_cell],
        calcsafe_regret_B=[per_cell[c]["oracle_be"] - agg[c]["calculus_safe"]["be_frac"] for c in per_cell],
        none_regret_G=[per_cell[c]["oracle_gbr"] - agg[c]["none"]["gbr_score"] for c in per_cell],
        none_regret_B=[per_cell[c]["oracle_be"] - agg[c]["none"]["be_frac"] for c in per_cell],
        cells=list(per_cell),
    )

    # knob sensitivity: from the oracle, vary ONE knob; record the GBR and BE ranges
    sens = defaultdict(list)
    for lbl, cfgs in agg.items():
        ok = per_cell[lbl]["oracle_knobs"]
        if ok.get("rate_frac") is None:
            continue
        for knob, values in (("rate_frac", RATE_FRACS), ("depth_s", DEPTHS), ("gate", GATE_VALUES), ("excess", EXCESS)):
            js, gs, bs = [], [], []
            for val in values:
                kk = dict(ok); kk[knob] = val
                name = f"r{kk['rate_frac']:g}_b{kk['depth_s']:g}_{kk['gate']}_{kk['excess']}"
                if name in cfgs:
                    js.append(cfgs[name]["J"]); gs.append(cfgs[name]["gbr_score"]); bs.append(cfgs[name]["be_frac"])
            if len(js) > 1:
                sens[knob].append(dict(cell=lbl, J_range=max(js) - min(js), G_range=max(gs) - min(gs), B_range=max(bs) - min(bs)))
    res["knob_sensitivity"] = {k: dict(meanJ=float(np.mean([x["J_range"] for x in v])), meanG=float(np.mean([x["G_range"] for x in v])),
                                       meanB=float(np.mean([x["B_range"] for x in v])), maxJ=float(max(x["J_range"] for x in v)),
                                       maxG=float(max(x["G_range"] for x in v)), maxB=float(max(x["B_range"] for x in v)))
                               for k, v in sens.items()}

    def modes(keyfn):
        groups = defaultdict(list)
        for lbl, v in per_cell.items():
            groups[keyfn(v)].append(v)
        out = {}
        for g, vs in sorted(groups.items(), key=lambda kv: str(kv[0])):
            kn = [x["oracle_knobs"] for x in vs]
            out[str(g)] = dict(n=len(vs),
                               rate_frac=Counter(str(k.get("rate_frac")) for k in kn).most_common(4),
                               depth_s=Counter(str(k.get("depth_s")) for k in kn).most_common(4),
                               gate=Counter(str(k.get("gate")) for k in kn).most_common(4),
                               excess=Counter(str(k.get("excess")) for k in kn).most_common(3),
                               shape_required=sum(1 for x in vs if x["free"] and x["free"].get("excess") == ["shape"]),
                               rate_free_all=sum(1 for x in vs if x["free"] and len(x["free"].get("rate_frac", [])) == len(RATE_FRACS)),
                               depth_free_all=sum(1 for x in vs if x["free"] and len(x["free"].get("depth_s", [])) == len(DEPTHS)),
                               mean_oracle_gbr=float(np.mean([x["oracle_gbr"] for x in vs])),
                               mean_oracle_be=float(np.mean([x["oracle_be"] for x in vs])),
                               mean_none_gbr=float(np.mean([x["none_gbr"] for x in vs])),
                               mean_none_be=float(np.mean([x["none_be"] for x in vs])),
                               mean_calc_gbr=float(np.mean([x["calc_gbr"] for x in vs])),
                               mean_calc_be=float(np.mean([x["calc_be"] for x in vs])),
                               mean_calcsafe_gbr=float(np.mean([x["calcsafe_gbr"] for x in vs])),
                               mean_calcsafe_be=float(np.mean([x["calcsafe_be"] for x in vs])))
        return out
    res["rules"] = dict(by_be_source=modes(lambda v: v["be_source"]),
                        by_mix=modes(lambda v: "-".join(map(str, v["mix"]))),
                        by_rho=modes(lambda v: v["rho"]),
                        by_gaming_source=modes(lambda v: v["gaming_source"]),
                        by_be_source_and_mix=modes(lambda v: (v["be_source"], "-".join(map(str, v["mix"])))),
                        by_mix_and_rho=modes(lambda v: ("-".join(map(str, v["mix"])), v["rho"])))
    res["agg"] = agg
    with open(os.path.join(OUT, "grid_analysis.json"), "w") as fh:
        json.dump(res, fh, indent=1, default=float)
    print_summary(res)
    return res


def print_summary(res):
    pc = res["cells"]
    va = res["value_of_adaptation"]
    print(f"\n{res['n_runs']} runs, {len(pc)} cells  ({res['out_dir']})")
    print(f"{'cell':42s} {'simplest near-optimal':28s} {'GBR':>5s} {'min':>5s} {'BE%':>4s} near | free: rate depth gate excess | none GBR/BE% | calc GBR/BE% | safe GBR/BE%")
    for lbl, v in sorted(pc.items(), key=lambda kv: (kv[1]['be_source'], kv[1]['gaming_source'], kv[1]['mix'], kv[1]['rho'])):
        fr = v["free"]
        fs = (f"r{len(fr.get('rate_frac', []))}/4 d{len(fr.get('depth_s', []))}/4 g{len(fr.get('gate', []))}/4 e{len(fr.get('excess', []))}/2"
              if fr else "all free (no admission needed)")
        print(f"{lbl:42s} {v['oracle']:28s} {v['oracle_gbr']:5.3f} {v['oracle_gbr_min']:5.3f} {v['oracle_be']*100:4.0f} {v['n_near']:4d} | {fs:26s} | "
              f"{v['none_gbr']:5.3f} {v['none_be']*100:4.0f} | {v['calc_gbr']:5.3f} {v['calc_be']*100:4.0f} | {v['calcsafe_gbr']:5.3f} {v['calcsafe_be']*100:4.0f}")
    print("\nMEANS over cells        J      GBR    GBRmin  BE%")
    for k in ("oracle", "bestfixed", "calc", "calcsafe", "none"):
        print(f"  {k:12s} {va[k + '_meanJ']:.3f}  {va[k + '_meanG']:.3f}  {va[k + '_meanGmin']:.3f}  {va[k + '_meanB']*100:4.0f}")
    print(f"best fixed (rule): {va['bestfixed_config']}")
    for name in ("bestfixed", "calc", "calcsafe", "none"):
        print("regret vs oracle %-9s GBR mean %.3f max %.3f | BE mean %.3f max %.3f" % (
            name, np.mean(va[name + "_regret_G"]), np.max(va[name + "_regret_G"]),
            np.mean(va[name + "_regret_B"]), np.max(va[name + "_regret_B"])))
    print("\nknob sensitivity (range when varying one knob from the oracle; mean / max over cells):")
    for k, v in res["knob_sensitivity"].items():
        print(f"  {k:10s} GBR {v['meanG']:.3f}/{v['maxG']:.3f}  BE {v['meanB']:.3f}/{v['maxB']:.3f}")
    print("\noracle knob modes by best-effort source (n cells; shape required; rate free in all; depth free in all):")
    for g, v in res["rules"]["by_be_source"].items():
        print(f"  {g:9s} n={v['n']} shape_req={v['shape_required']} rate_free={v['rate_free_all']} depth_free={v['depth_free_all']} | "
              f"rate {v['rate_frac']} gate {v['gate']} excess {v['excess']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--analyse", action="store_true")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--strict", action="store_true", help="1%% loss tolerance objective, separate output dir")
    ap.add_argument("--be-sources", nargs="+", default=None,
                    help="override the best-effort sources, e.g. trace_netflix trace_amazon trace_download (output dir suffix _traces)")
    ap.add_argument("--gaming-sources", nargs="+", default=None, help="override the gaming sources, e.g. trace (suffix _gtrace)")
    a = ap.parse_args()
    if a.be_sources:
        BE_SRC = a.be_sources
        OUT = OUT + "_traces"
    if a.gaming_sources:
        G_SRC = a.gaming_sources
        OUT = OUT + "_gtrace"
    if a.strict:
        OUT = OUT + "_strict"
    if not a.analyse:
        run(quick=a.quick, workers=a.workers, strict=a.strict)
    analyse()
