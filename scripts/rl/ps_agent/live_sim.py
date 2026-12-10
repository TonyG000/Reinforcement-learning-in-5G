#!/usr/bin/env python3
"""The simulator on the IDENTICAL packets of the continuous live run (14 Oct 2026): a same-traffic check of the live
testbed results. Each 5-minute period of the live schedule is cut into ten 30-second pieces; each piece is one standard
simulator run (sim_one): its 30 s fall in the simulator's measured window, the 5 s before it (same period only) are the
warm-up. Flows and rates of the piece's scenario are the period's. Piece results are summed (packet-weighted) per period.
For a fixed configuration this is the simulator's prediction of the live run; for the agent, each piece uses the
configuration the agent was running at the piece's midpoint (switching losses are not simulated; labelled as such).
Usage: live_sim.py <run dir> [procs]  -> <run dir>/sim_same_traffic.json"""
import json
import os
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import live_cont as L                                              # noqa: E402

S, P = L.S, L.P
PIECE = 30.0
WARM = P.PRE_S + P.WARM_S                                          # the measured window starts 5 s into a simulator run


def period_key(p):
    nv, ng, g, heavy = p["mix"]
    k = f"livesim-p{p['period']}"
    if k not in S.SCN:
        S.SCN[k] = S._scn(C=L.C, nv=nv, gaming=list(p["gaming_rates"]), nb=L.N_BE, be=p["be_rate"] / L.C, heavy=(0 if heavy else None))
        S.MAXFRAME[k] = L.maxframe()
    return k


G = {}                                                             # schedule as arrays, loaded once before the workers fork


def piece_sched(sched, p, k, c0):
    """the period's flows in flows_of order (voice by slot, gaming by slot (heavy = slot 0 first), best effort), packets of
    [c0 - 5 s, c0 + 30 s) of the period, shifted so that c0 lands at 5 s"""
    cls = {int(f): c for f, c in p["classes"].items()}
    order = {c: sorted(f for f, x in cls.items() if x == c) for c in L.CLS}
    out = []
    for f_ in S.flows_of(k):
        fid = order[f_["cls"]][f_["j"]]
        a = sched[fid]
        m = (a[:, 0] >= max(p["t0"], c0 - WARM)) & (a[:, 0] < c0 + PIECE)
        pk = [(float(t) - c0 + WARM, int(pay)) for t, pay in a[m]]
        out.append(dict(cls=f_["cls"], j=f_["j"], pkts=pk))
    return out


def job(a):
    d, pi, c0, cfg = a
    sched, plan = G["sched"], G["plan"]
    p = plan[pi]
    k = period_key(p)
    sp = piece_sched(sched, p, k, c0)
    g, lf = S.sim_one(k, 0, cfg, sp)
    gk = "gaming_normal" if "gaming_normal" in g else "gaming"
    res = dict(period=pi, c0=c0, cfg=cfg, be_share=lf["be_share_median"])
    for name, key in (("voice", "voice"), ("gaming", gk), ("gaming_heavy", "gaming_heavy"), ("be", "be")):
        x = g.get(key)
        if x:
            res[name] = dict(sent=x["sent"], miss=x["miss_pct"], thr=x.get("thr_mbps", 0.0))
    return res


def main(d, procs=6, policy=None, rep=1):
    if policy:                                                     # prediction before the testbed run: no run dir yet
        sched0, plan0 = L.schedule(rep)
        meta = dict(run="prediction", policy=policy, periods=plan0, rep=rep, epoch_s=L.EPOCH_S, initial_cfg=policy[6:])
        off = S.SCORE_OFFSET_MS
        out_path = os.path.join(L.OUT, "sim_same_traffic_" + policy[6:].replace("|", "_") + ("" if rep == 1 else f"_r{rep}")
                                + ("" if off == 0 else f"_off{off:g}") + ".json")
        dec = []
    else:
        meta = json.load(open(os.path.join(d, "meta.json")))
        out_path = os.path.join(d, "sim_same_traffic.json" if S.SCORE_OFFSET_MS == 0 else f"sim_same_traffic_off{S.SCORE_OFFSET_MS:g}.json")
    plan = meta["periods"]
    sched, _ = L.schedule(meta["rep"])
    G["sched"] = {f: np.array(v, dtype=float).reshape(-1, 2) for f, v in sched.items()}
    G["plan"] = plan
    S.bucket_depths()
    if not policy:
        dec = [json.loads(x) for x in open(os.path.join(d, "decisions.jsonl"))]
    fixed = meta["policy"][6:] if meta["policy"].startswith("fixed:") else None

    def running_at(t):
        cur = meta["initial_cfg"]
        for e in dec:
            if e["kind"] == "decide" and e["tau"] <= t:
                cur = e["running"]
        return cur
    jobs = []
    for p in plan:
        for i in range(int(meta["epoch_s"] // PIECE)):
            c0 = p["t0"] + i * PIECE
            jobs.append((d, p["period"], c0, fixed or running_at(c0 + PIECE / 2)))
    with Pool(procs) as pool:
        rr = pool.map(job, jobs, chunksize=1)
    per = []
    for p in plan:
        xs = [r for r in rr if r["period"] == p["period"]]
        row = dict(period=p["period"], mix=p["mix"], configs=sorted({r["cfg"] for r in xs}))
        for c in ("voice", "gaming", "gaming_heavy"):
            ys = [r[c] for r in xs if c in r]
            n = sum(y["sent"] for y in ys)
            row[c] = sum(y["miss"] * y["sent"] for y in ys) / n if n else float("nan")
        row["be_mbps"] = float(np.mean([r["be"]["thr"] for r in xs if "be" in r]))
        row["be_share_median"] = float(np.nanmedian([r["be_share"] for r in xs]))
        per.append(row)
    out = dict(run=meta["run"], policy=meta["policy"], rep=meta["rep"], score_offset_ms=S.SCORE_OFFSET_MS, method=__doc__.split("\n")[1:6], periods=per,
               note=None if fixed else "agent: configuration at each piece's midpoint; switching losses not simulated")
    out["saved_at"] = __import__("time").strftime("%Y-%m-%d %H:%M:%S")
    json.dump(out, open(out_path, "w"), indent=1, default=float)
    for r in per:
        print(r["mix"], "voice %.2f gaming %.2f heavy %s be %.2f" % (r["voice"], r["gaming"], "%.2f" % r["gaming_heavy"] if r["gaming_heavy"] == r["gaming_heavy"] else "-", r["be_mbps"]))
    return out


if __name__ == "__main__":
    if sys.argv[1].startswith("fixed:"):
        main(None, int(sys.argv[2]) if len(sys.argv) > 2 else 6, policy=sys.argv[1], rep=int(sys.argv[3]) if len(sys.argv) > 3 else 1)
    else:
        main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 6)
