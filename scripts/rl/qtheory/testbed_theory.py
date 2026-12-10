#!/usr/bin/env python3
"""Queueing theory on the TESTBED (14 Oct 2026, user: "run the theory stuff on the testbed ... when the simulator
finishes"). The testbed-feasible experiments of E1-E7 rerun on the real UPF scheduler with the SAME scenarios,
configurations and seeds (1-2) as the simulator part, so each check has three numbers: theory, simulator, testbed.

Not on the testbed (stated, not approximated): E2 (needs an arbitrary best-effort WFQ weight, which the runner's
configuration names cannot express), E4 / E5 (need rescaled frame sizes; the testbed runner replays the study's own
schedules only).

Workflow rule kept: `predict` freezes, BEFORE any testbed run, (a) the sha256 of the theory predictions file and of every
simulator result table used, (b) the pass criteria for the testbed. `run` refuses to start without it. `analyse` compares.
Testbed delay = one-way delay minus the flow's minimum (the constant path and clock offset cancel); it is measured at
the UE, after the gNB, so it includes the radio simulator's jitter, which the simulator does not model.
Usage: testbed_theory.py predict | run | analyse"""
import csv
import glob
import hashlib
import json
import os
import shutil
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ps_agent"))
import common as Q                                                 # noqa: E402

S, P = Q.S, Q.P
QT = Q.OUT
OUT = os.path.join(QT, "testbed")
PRED_TB = os.path.join(OUT, "predictions_testbed.json")
REPS = (1, 2)
E1_RATES = (16.0, 17.0, 17.7, 18.5, 19.6, 21.0)
E3_LOADS = (0.70, 0.80, 0.88, 0.90)
E7_LOSS_LOADS = (0.95, 1.00, 1.05, 1.10)
E6_SETUPS = {"1 queue per class": "1pc|-|{o}|FIFO|tail|none",
             "4 queues per class, per-flow round robin, oldest head of line": "4pc.RR-flow|OHOL|{o}|FIFO|tail|none",
             "1 queue per flow, oldest head of line": "1pf|OHOL|{o}|FIFO|tail|none"}
OUTER = {"SP": "SP", "WFQ": "WFQ-gbr"}
SIM_TABLES = ["e1_runs.csv", "e1_summary.csv", "e1_posthoc.csv", "e3_compare.csv", "e3_summary.csv", "e6_lemma3.csv",
              "e7_meanwait.csv", "e7_loss.csv", "e7_runs.csv"]


def gk(g):
    k = f"g{g:.2f}"
    if k not in S.SCN:
        Q.register(k, [g * 20e6 / 8] * 8)
    elif k not in S.MAXFRAME:
        S.MAXFRAME[k] = S.max_frame_pkts(k, range(1, 11))
    return k


def jobs():
    J = []
    for r in E1_RATES:
        k = Q.register_total(r)
        J += [("E1", k, c, rep) for c in (Q.SP_1PC, Q.WFQ_1PC) for rep in REPS]
    for g in E3_LOADS:
        J += [("E3", gk(g), c, rep) for c in (Q.SP_1PC, Q.WFQ_1PC, Q.REC_SP, Q.REC_WFQ) for rep in REPS]
    for g in E7_LOSS_LOADS:
        J += [("E7", gk(g), Q.SP_1PC, rep) for rep in REPS]
    for scn in ("m2x", "m4x"):
        if scn not in S.MAXFRAME:
            S.MAXFRAME[scn] = S.max_frame_pkts(scn, range(1, 11))
        J += [("E6", scn, st.format(o=o), rep) for st in E6_SETUPS.values() for o in OUTER.values() for rep in REPS]
    return J


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def predict():
    os.makedirs(OUT, exist_ok=True)
    if os.path.exists(PRED_TB):
        raise SystemExit("testbed predictions already frozen; never edited after the fact")
    J = jobs()
    entry = dict(saved_at=time.strftime("%Y-%m-%d %H:%M:%S"), unix=time.time(),
                 theory_predictions_sha256=sha(Q.PRED), simulator_tables_sha256={t: sha(os.path.join(QT, t)) for t in SIM_TABLES},
                 jobs=[list(j) for j in J], n_runs=len(set((j[1], j[2], j[3]) for j in J)),
                 criteria={
                     "E1": "A1 (conservation): testbed delivered gaming + best effort <= C - voice + 0.05 Mbit/s at every point. "
                           "A2 (stationary split) and the 1-second-window model: report the testbed error per point; a point "
                           "agrees if |testbed - model| <= 0.2 Mbit/s (same tolerance as the simulator part). Testbed vs "
                           "simulator: agree if |difference| <= 0.2 Mbit/s.",
                     "E3": "where the bound is valid: testbed maximum gaming delay <= bound (A4). Any excess is a violation, "
                           "reported with its size; no allowance for radio-simulator jitter is added.",
                     "E6": "lemma iii: number of compliant flows hurt (loss > 1 %) per setup; compare with the task's 7 / 1 / 0 "
                           "and with the simulator's median for the same seeds.",
                     "E7": "Cobham voice: testbed mean voice delay / Cobham within 0.5-2. Gaming: batch correction within "
                           "0.5-2. M/M/1/K loss: within a factor 2 of the testbed loss (same tolerances as the simulator part).",
                 })
    json.dump(entry, open(PRED_TB, "w"), indent=1)
    print(f"frozen: {entry['n_runs']} testbed runs; theory sha {entry['theory_predictions_sha256'][:16]}")


def run():
    if not os.path.exists(PRED_TB):
        raise SystemExit("run `predict` first")
    import testbed2 as T2
    os.makedirs(OUT, exist_ok=True)
    T2.check_tunnels()                                             # prunes dead tunnels in testbed2/roles.json
    shutil.copy(os.path.join(T2.OUT, "roles.json"), os.path.join(OUT, "roles.json"))
    S.OUT = OUT
    J = jobs()
    seen, uniq = set(), []
    for _, k, c, rep in J:
        if (k, c, rep) not in seen:
            seen.add((k, c, rep))
            uniq.append((k, c, rep))
    S.tb_run(uniq, "theory")


def _class_wire(run_id, scn, rep):
    """exact wire rates (Mbit/s) in the measured window from the per-packet records: offered and delivered per class"""
    d = os.path.join(P.RAW, run_id)
    meta = json.load(open(os.path.join(d, "meta.json")))
    pf = S.per_flow_tb(meta, P.load_meter(d), S.schedule(scn, rep), meta["flows"])
    hdr = P.wire(0)
    out = {c: dict(off=0.0, dlv=0.0) for c in S.CLS}
    for f in meta["flows"]:
        r = pf[f["fid"]]
        out[f["cls"]]["off"] += (r["sent_b"] + hdr * r["sent"]) * 8 / P.MEAS_S / 1e6
        out[f["cls"]]["dlv"] += (r["recv_b"] + hdr * r["recv"]) * 8 / P.MEAS_S / 1e6
    return out


def _class_dmax(run_id, scn, rep, cls="gaming"):
    """largest delay (ms) of a delivered packet of the class in the measured window: per flow, one-way delay minus the
    flow's minimum (the module docstring's testbed delay), maximum over the class's flows. The tb runner's CSV keeps only
    mean / p95 / p99, so the maximum is taken from the per-packet records."""
    d = os.path.join(P.RAW, run_id)
    meta = json.load(open(os.path.join(d, "meta.json")))
    pf = S.per_flow_tb(meta, P.load_meter(d), S.schedule(scn, rep), meta["flows"])
    m = [float(pf[f["fid"]]["d"].max()) for f in meta["flows"] if f["cls"] == cls and len(pf[f["fid"]]["d"])]
    return max(m) if m else float("nan")


def _per_flow_loss(run_id, scn, rep):
    d = os.path.join(P.RAW, run_id)
    meta = json.load(open(os.path.join(d, "meta.json")))
    recs = P.load_meter(d)
    sched = S.schedule(scn, rep)
    flows = meta["flows"]
    pf = S.per_flow_tb(meta, recs, sched, flows)
    out = []
    for f in flows:
        if f["cls"] != "gaming":
            continue
        r = pf[f["fid"]]
        out.append(dict(fid=f["fid"], heavy=bool(f.get("heavy")), loss=100.0 * (r["sent"] - r["recv"]) / max(1, r["sent"])))
    return out


def analyse():
    jobs()                                                         # registers the scenarios (needed to rebuild the schedules)
    rows = list(csv.DictReader(open(os.path.join(OUT, "tb_theory.csv"))))
    rows = [r for r in rows if r["valid"] == "1"]
    T = {}
    for r in rows:
        T.setdefault((r["scn"], r["cfg"], int(r["rep"])), {})[r["group"]] = r
    rd = lambda f: list(csv.DictReader(open(os.path.join(QT, f))))
    fl = lambda x: float(x) if x not in ("", None) else float("nan")
    res = {}
    # ---------------- E1
    e1s = {(r["scn"], r["cfg"], int(r["rep"])): r for r in rd("e1_runs.csv")}
    post = {(r["rule"], float(r["target"])): r for r in rd("e1_posthoc.csv")}
    summ = {(r["rule"], float(r["target"])): r for r in rd("e1_summary.csv")}
    lam_v = 4 * P.VOICE_PPS * P.wire(P.VOICE_PAY) * 8 / 1e6
    e1 = []
    for rate in E1_RATES:
        k = Q.gkey(rate)
        for rule, c in (("SP", Q.SP_1PC), ("WFQ", Q.WFQ_1PC)):
            tb = [T[(k, c, rep)] for rep in REPS if (k, c, rep) in T]
            if not tb:
                continue
            cw = [_class_wire(x["gaming"]["run"], k, rep) for x, rep in zip(tb, [rep for rep in REPS if (k, c, rep) in T])]
            sg = np.mean([x["gaming"]["dlv"] for x in cw])
            sb = np.mean([x["be"]["dlv"] for x in cw])
            lg = np.mean([x["gaming"]["off"] for x in cw])
            sim = [e1s[(k, c, rep)] for rep in REPS if (k, c, rep) in e1s]
            sim_sg = np.mean([fl(x["gaming_dlv"]) for x in sim])
            sim_sb = np.mean([fl(x["be_dlv"]) for x in sim])
            pr = summ.get((rule, rate)) or summ.get((rule, round(rate, 1)))
            ph = post.get((rule, rate)) or post.get((rule, round(rate, 1)))
            e1.append(dict(rule=rule, target=rate, lam_g_tb=lg, s_g_tb=sg, s_b_tb=sb, s_g_sim=sim_sg, s_b_sim=sim_sb,
                           s_g_A2=fl(pr["pred_s_g"]) if pr else float("nan"), s_g_1s=fl(ph["w1.0_s_g"]) if ph else float("nan"),
                           gaming_miss_tb=np.mean([fl(x["gaming"]["miss_pct"]) for x in tb]),
                           sum_ok=bool(sg + sb <= 20 - lam_v + 0.05)))
    res["E1"] = e1
    # ---------------- E3
    e3c = rd("e3_compare.csv")
    e3 = []
    for g in E3_LOADS:
        k = f"g{g:.2f}"
        for c in (Q.SP_1PC, Q.WFQ_1PC, Q.REC_SP, Q.REC_WFQ):
            for rep in REPS:
                if (k, c, rep) not in T:
                    continue
                s = next((r for r in e3c if r["scn"] == k and r["cfg"] == c and int(r["rep"]) == rep), None)
                if not s:
                    continue
                tbmax = _class_dmax(T[(k, c, rep)]["gaming"]["run"], k, rep)
                b = fl(s["bound_ms"])
                e3.append(dict(scn=k, cfg=c, rep=rep, valid=s["valid"] == "True", bound_ms=b, sim_max_ms=fl(s["max_all_ms"]),
                               tb_max_ms=tbmax, tb_tight=tbmax / b if b > 0 else float("nan"),
                               violation=bool(s["valid"] == "True" and tbmax > b),
                               tb_gaming_miss=fl(T[(k, c, rep)]["gaming"]["miss_pct"]), sim_gaming_miss=fl(s["gaming_miss"])))
    res["E3"] = e3
    # ---------------- E7
    mw = {r["scn"]: r for r in rd("e7_meanwait.csv")}
    ls = {r["scn"]: r for r in rd("e7_loss.csv")}
    e7 = []
    for g in E3_LOADS + E7_LOSS_LOADS:
        k = f"g{g:.2f}"
        tb = [T[(k, Q.SP_1PC, rep)] for rep in REPS if (k, Q.SP_1PC, rep) in T]
        if not tb:
            continue
        v = np.mean([fl(x["voice"]["d_mean"]) for x in tb])
        gm = np.mean([fl(x["gaming"]["d_mean"]) for x in tb])
        lost = np.mean([fl(x["gaming"]["lost_pct"]) for x in tb])
        row = dict(scn=k, tb_voice_mean_ms=v, tb_gaming_mean_ms=gm, tb_gaming_lost=lost)
        if k in mw:
            m = mw[k]
            row.update(cobham_voice_ms=fl(m["cobham_voice_ms"]), cobham_gaming_ms=fl(m["cobham_gaming_ms"]), batch_gaming_ms=fl(m["batch_gaming_ms"]),
                       sim_voice_ms=fl(m["sim_voice_ms"]), sim_gaming_ms=fl(m["sim_gaming_ms"]),
                       ratio_voice_cobham_tb=v / fl(m["cobham_voice_ms"]), ratio_gaming_batch_tb=gm / fl(m["batch_gaming_ms"]),
                       ratio_gaming_cobham_tb=gm / fl(m["cobham_gaming_ms"]))
        if k in ls:
            m = ls[k]
            pk = fl(m["P_loss_K_budget"])
            row.update(mm1k_loss_pct=pk, sim_lost=fl(m["sim_lost"]), ratio_tb_over_mm1k=lost / pk if pk > 0 else float("nan"))
        e7.append(row)
    res["E7"] = e7
    # ---------------- E6
    e6s = rd("e6_lemma3.csv")
    e6 = []
    for scn in ("m2x", "m4x"):
        for sname, st in E6_SETUPS.items():
            for rule, o in OUTER.items():
                c = st.format(o=o)
                for rep in REPS:
                    if (scn, c, rep) not in T:
                        continue
                    run_id = T[(scn, c, rep)]["gaming"]["run"] if "gaming" in T[(scn, c, rep)] else next(iter(T[(scn, c, rep)].values()))["run"]
                    pf = _per_flow_loss(run_id, scn, rep)
                    hurt = sum(1 for x in pf if not x["heavy"] and x["loss"] > 1.0)
                    s = next((r for r in e6s if r["scn"] == scn and r["cfg"] == c and int(r["rep"]) == rep), None)
                    e6.append(dict(scn=scn, setup=sname, rule=rule, rep=rep, tb_hurt=hurt, sim_hurt=int(s["hurt_loss"]) if s else None,
                                   task_prediction={"1 queue per class": 7}.get(sname, 1 if sname.startswith("4") else 0),
                                   tb_per_flow_loss=[round(x["loss"], 3) for x in pf if not x["heavy"]]))
    res["E6"] = e6
    json.dump(res, open(os.path.join(OUT, "testbed_theory_results.json"), "w"), indent=1, default=float)
    return res


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "analyse"
    {"predict": predict, "run": run, "analyse": analyse}[cmd]()
