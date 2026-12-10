#!/usr/bin/env python3
"""Summaries of the 13 Oct testbed campaigns for the handoff: confirm_summary.json and cost_summary.json in
results/pktsched/testbed2/. Gate and score exactly as in v3 (ps_study3_an)."""
import csv
import json
import math
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import ps_study3 as S                                              # noqa: E402
import ps_study3_an as A                                           # noqa: E402
import evalc as E                                                  # noqa: E402
import testbed2 as T                                               # noqa: E402

OUT = T.OUT
ROLE = {}
for scn, cs in T.CONFIRM.items():
    roles = (["baseline", "v3 sweep winner", "agent seed 0", "agent seed 1", "exhaustive optimum"] if scn == "g0.90" else
             ["baseline", "v3 sweep winner", "agent seed 0", "agent seed 2", "exhaustive optimum", "agent seed 4 (failed the gate in the simulator)"])
    for c, r in zip(cs, roles):
        ROLE[(scn, c)] = r


def confirm():
    """the final ranking on real traffic (confirm_plan.json, tb_confirm2.csv): per point and role, testbed and simulator
    (same configuration, seeds 1-3), and the paired testbed difference against the baseline"""
    pp, p = os.path.join(OUT, "confirm_plan.json"), os.path.join(OUT, "tb_confirm2.csv")
    if not (os.path.exists(pp) and os.path.exists(p)):
        return None
    plan = json.load(open(pp))
    D = A.load(p)
    import gzip
    rows, text = [], []
    for scn, roles in plan.items():
        truth = {}
        with gzip.open(os.path.join(S.P.ROOT, "results", "pktsched", "agent1", f"truth_v3_{scn}.csv.gz"), "rt") as fh:
            for r in csv.DictReader(fh):
                truth.setdefault((r["cfg"], int(r["rep"])), {})[r["group"]] = r
        base = roles["baseline"]
        for role, c in roles.items():
            Rr = D.get((scn, c), {})
            if not Rr:
                continue
            s_ = A.summary(D, scn, c)
            sim = []
            for rep in Rr:
                g = truth.get((c, rep), {})
                gk = "gaming_normal" if "gaming_normal" in g else "gaming"
                sim.append(float(g.get("voice", {}).get("miss_pct", 0)) + float(g.get(gk, {}).get("miss_pct", 0)))
            m, hw, n = A.paired(D, scn, base, c, None, "score") if c != base else (float("nan"), float("nan"), 0)
            rows.append(dict(point=scn, role=role, cfg=c, n=len(Rr), fails=sum(not A.gate_of(g)[0] for g in Rr.values()),
                             score=s_["score"], sim=float(np.mean(sim)) if sim else None,
                             voice=s_.get("voice", {}).get("miss_pct", 0.0), gaming=s_.get("gaming", {}).get("miss_pct", 0.0),
                             be=s_.get("be", {}).get("thr_mbps", 0.0), vs_base=(m, hw, n)))
    j = dict(rows=rows, plan=plan)
    json.dump(j, open(os.path.join(OUT, "confirm_summary.json"), "w"), indent=1, default=float)
    return j


def cost(stage="cost"):
    """qdisc CPU per packet from the kernel's BPF run-time counters. Per run: enqueue ns per call, dequeue ns per call, and
    (enqueue time + dequeue time) / enqueued packets. Per configuration: mean over runs and the 95 % interval (t)."""
    p, q = os.path.join(OUT, f"tb_{stage}.csv"), os.path.join(OUT, "cost_progstats.csv")
    if not (os.path.exists(p) and os.path.exists(q)):
        return None
    valid, drops = {}, defaultdict(int)
    for r in csv.DictReader(open(p)):
        if r["valid"] == "1":
            valid[r["run"]] = (r["cfg"], int(r["rep"]))
            drops[r["run"]] += sum(int(float(r.get(k) or 0)) for k in ("drop_tb", "drop_buf", "drop_red", "drop_codel", "drop_dl"))
    per = defaultdict(dict)
    for r in csv.DictReader(open(q)):
        if r["run_id"] in valid and int(r["d_run_cnt"]) > 0:
            per[r["run_id"]][r["prog"]] = (int(r["d_run_cnt"]), int(r["d_run_time_ns"]))
    by = defaultdict(list)
    for run, x in per.items():
        if "ps_enqueue" not in x or "ps_dequeue" not in x:
            continue
        ce, te = x["ps_enqueue"]
        cd, td = x["ps_dequeue"]
        by[valid[run][0]].append(dict(enq=te / ce, deq=td / cd, per_pkt=(te + td) / ce, n_enq=ce, n_deq=cd, drops=drops[run]))

    def ci(v):
        v = np.array(v, float)
        if len(v) < 2:
            return float(v.mean()), float("nan")
        return float(v.mean()), float(A.tcrit(len(v) - 1) * v.std(ddof=1) / math.sqrt(len(v)))
    cfgs = T.COST2_CFGS if stage == "cost2" else T.cost_cfgs()
    base = cfgs[0]
    if base not in by:
        return None
    bm, _ = ci([x["per_pkt"] for x in by[base]])
    rows = []
    for c in cfgs + [c for c in by if c not in cfgs]:
        if c not in by:
            continue
        xs = by[c]
        m, hw = ci([x["per_pkt"] for x in xs])
        em, ehw = ci([x["enq"] for x in xs])
        dm, dhw = ci([x["deq"] for x in xs])
        rows.append(dict(cfg=c, n=len(xs), per_pkt=m, per_pkt_hw=hw, enq=em, enq_hw=ehw, deq=dm, deq_hw=dhw, ratio=m / bm,
                         drops_per_run=float(np.mean([x["drops"] for x in xs])), runs=[x["per_pkt"] for x in xs],
                         spread_pct=float(100 * np.std([x["per_pkt"] for x in xs], ddof=1) / m) if len(xs) > 1 else float("nan")))
    j = dict(stage=stage, rows=rows, baseline_ns=bm, median_spread_pct=float(np.nanmedian([r["spread_pct"] for r in rows])))
    json.dump(j, open(os.path.join(OUT, f"{stage}_summary.json"), "w"), indent=1, default=float)
    return j


def coverage(stage="coverage"):
    """testbed vs simulator, same configuration, same traffic seed, per class: miss %, p95 delay, delivered rate"""
    import gzip
    p = os.path.join(OUT, f"tb_{stage}.csv")
    if not os.path.exists(p):
        return None
    tb = [r for r in csv.DictReader(open(p)) if r["valid"] == "1"]
    # simulator side recomputed with the CURRENT simulator (after the 13 Oct drop-late fix), same configuration and seed
    sim = {}
    cfgs = sorted({r["cfg"] for r in tb})
    for scn in sorted({r["scn"] for r in tb}):
        for c in cfgs:
            for rep in sorted({int(r["rep"]) for r in tb if r["scn"] == scn and r["cfg"] == c}):
                g, lf = S.sim_one(scn, rep, c)
                for gn, x in g.items():
                    sim[(scn, c, rep, gn)] = {k: str(v) for k, v in x.items()}
    rows = []
    for r in tb:
        k = (r["scn"], r["cfg"], int(r["rep"]), r["group"])
        if k not in sim:
            continue
        s = sim[k]
        rows.append(dict(point=r["scn"], cfg=r["cfg"], rep=int(r["rep"]), group=r["group"],
                         miss_tb=float(r["miss_pct"]), miss_sim=float(s["miss_pct"]),
                         p95_tb=float(r["d_p95"]), p95_sim=float(s["d_p95"]),
                         thr_tb=float(r["thr_mbps"]), thr_sim=float(s["thr_mbps"])))
    d_miss = np.array([x["miss_tb"] - x["miss_sim"] for x in rows])
    d_p95 = np.array([x["p95_tb"] - x["p95_sim"] for x in rows if x["group"] != "be"])
    d_thr = np.array([x["thr_tb"] - x["thr_sim"] for x in rows])
    # ranking agreement: within each point and seed, does the testbed order the 8 configurations like the simulator?
    def spearmanr(a, b):                                          # rank correlation (average ranks for ties)
        def rk(x):
            x = np.asarray(x, float)
            o = np.argsort(x, kind="stable")
            r = np.empty(len(x))
            r[o] = np.arange(len(x))
            for v in np.unique(x):
                m = x == v
                r[m] = r[m].mean()
            return r
        ra, rb = rk(a), rk(b)
        class R:
            correlation = float(np.corrcoef(ra, rb)[0, 1]) if ra.std() > 0 and rb.std() > 0 else float("nan")
        return R
    rank = []
    for scn in sorted({x["point"] for x in rows}):
        for rep in sorted({x["rep"] for x in rows}):
            sc = defaultdict(dict)
            for x in rows:
                if x["point"] == scn and x["rep"] == rep and x["group"] in ("voice", "gaming", "gaming_normal"):
                    sc[x["cfg"]]["tb"] = sc[x["cfg"]].get("tb", 0) + x["miss_tb"]
                    sc[x["cfg"]]["sim"] = sc[x["cfg"]].get("sim", 0) + x["miss_sim"]
            cs = [c for c in sc if "tb" in sc[c] and "sim" in sc[c]]
            if len(cs) >= 4:
                rho = spearmanr([sc[c]["tb"] for c in cs], [sc[c]["sim"] for c in cs]).correlation
                rank.append(dict(point=scn, rep=rep, n=len(cs), spearman=float(rho)))
    j = dict(rows=rows, n_class_runs=len(rows), n_runs=len({(x["point"], x["cfg"], x["rep"]) for x in rows}),
             miss_gap_mean_abs=float(np.mean(np.abs(d_miss))) if len(d_miss) else None,
             miss_gap_mean=float(np.mean(d_miss)) if len(d_miss) else None,
             p95_gap_mean_abs_ms=float(np.mean(np.abs(d_p95))) if len(d_p95) else None,
             thr_gap_mean_abs_mbps=float(np.mean(np.abs(d_thr))) if len(d_thr) else None,
             rank_agreement=rank)
    json.dump(j, open(os.path.join(OUT, f"{stage}_summary.json"), "w"), indent=1, default=float)
    return j


if __name__ == "__main__":
    print(confirm())
    print(coverage())
    print(cost("cost2"))
    print(live())
