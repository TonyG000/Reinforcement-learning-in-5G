#!/usr/bin/env python3
"""E5 - shape map: gaming rate (14..21 Mbit/s, wire) x burst scale k (E4's scaling, random phases), per rule.

SLA at a grid point (mean of the seeds): gaming misses <= 1 %, voice misses <= 1 %, best effort not starved
(best effort delivered >= 1 Mbit/s on the wire; it always offers >= 2 Mbit/s, so it is always waiting when it gets less).
Rules: strict priority and WFQ (guaranteed-rate weights), 1 queue per class, arrival order, drop when full, no token bucket.

Predicted regions (all saved before the runs):
  P1 (task, stationary A2 + A4): gaming OK iff the A4 bound <= 50 ms in every seed (the bound needs the rate condition);
     SP best effort starved iff lam_g > C - lam_v - 1; WFQ best effort never starved (share 1.89 > 1); voice always OK.
  P2 (stationary A2 only, rates): gaming OK iff lam_g <= C - lam_v (SP) / (C - lam_v) 0.88/0.9744 (WFQ).
  P3 (1 s window fluid, the E1 post-hoc model): gaming OK iff the windowed fluid's dropped share <= 1 % (seed mean);
     best effort starved iff its windowed fluid rate < 1 Mbit/s.

usage: nice -n 19 python3 e5_map.py [--reps 1 2 ...]
"""
import argparse
import csv
import json
import os
import sys

import numpy as np

import common as Q

S, P = Q.S, Q.P
RATES = [14.0 + i for i in range(8)]
KS = (0.5, 1.0, 1.5, 2.0, 2.5)
CFGS = {"SP": Q.SP_1PC, "WFQ": Q.WFQ_1PC}
D = 0.050
L = Q.L_max_bits()
R_V = 4 * P.VOICE_PPS * P.wire(P.VOICE_PAY) * 8
R_SP = Q.C - R_V
R_WFQ = 0.88 * Q.C


def sched_of(key, k, rep):
    return Q.transform_gaming(S.schedule(key, rep), key, k=k, align=False)


def job(a):
    key, k, rep, rule = a
    r = Q.run_sim(key, rep, CFGS[rule], sched=sched_of(key, k, rep))
    r.pop("gaming_flows")
    r.update(k=k, rule=rule)
    return r


def tq_job(a):
    key, k, rep = a
    sc = sched_of(key, k, rep)
    tg, bg = Q.class_arrivals(sc, key, "gaming")
    tv, bv = Q.class_arrivals(sc, key, "voice")
    off, _ = Q.offered(sc, key)
    b_v = Q.b_of_R(tv, bv, R_V)
    b_sp, b_wfq = Q.b_of_R(tg, bg, R_SP), Q.b_of_R(tg, bg, R_WFQ)
    # 1 s window fluid
    edges = np.arange(Q.T_LO, Q.T_HI + 1e-9, 1.0)
    r = {}
    for c in S.CLS:
        t, b = Q.class_arrivals(sc, key, c, Q.T_LO, Q.T_HI)
        h, _ = np.histogram(t, bins=edges, weights=b)
        r[c] = h / 1e6
    avail = 20 - r["voice"]
    sp_g = np.minimum(r["gaming"], avail)
    wf_g = np.minimum(r["gaming"], np.maximum(avail * 8800 / 9744, avail - r["be"]))
    return dict(key=key, k=k, rep=rep, lam_g=off["gaming"], lam_v=off["voice"], lam_b=off["be"], b_v=b_v,
                b_g_sp=b_sp, b_g_wfq=b_wfq, bound_sp_ms=1e3 * (b_v + b_sp + L) / R_SP,
                bound_wfq_ms=1e3 * (b_wfq / R_WFQ + L / Q.C),
                win_drop_sp=100 * (1 - sp_g.sum() / r["gaming"].sum()), win_drop_wfq=100 * (1 - wf_g.sum() / r["gaming"].sum()),
                win_be_sp=float(np.minimum(r["be"], avail - sp_g).mean()), win_be_wfq=float(np.minimum(r["be"], avail - wf_g).mean()))


def predict(tq):
    pts = []
    for rate in RATES:
        for k in KS:
            tt = [t for t in tq if t["key"] == Q.gkey(rate) and t["k"] == k]
            lam_g = float(np.mean([t["lam_g"] for t in tt]))
            lam_v = float(np.mean([t["lam_v"] for t in tt]))
            avail = 20 - lam_v
            for rule in CFGS:
                bkey = "bound_sp_ms" if rule == "SP" else "bound_wfq_ms"
                g_p1 = all(t[bkey] <= 50.0 for t in tt) and (lam_g <= avail if rule == "SP" else lam_g <= 17.6)
                be_p12 = (lam_g <= avail - 1.0) if rule == "SP" else True
                g_p2 = lam_g <= (avail if rule == "SP" else avail * 8800 / 9744)
                wd = float(np.mean([t["win_drop_sp" if rule == "SP" else "win_drop_wfq"] for t in tt]))
                wb = float(np.mean([t["win_be_sp" if rule == "SP" else "win_be_wfq"] for t in tt]))
                pts.append(dict(rate=rate, k=k, rule=rule, lam_g=lam_g, b_g_mean=float(np.mean([t["b_g_sp" if rule == "SP" else "b_g_wfq"] for t in tt])),
                                bound_ms_max=max(t[bkey] for t in tt), bound_ms_min=min(t[bkey] for t in tt),
                                P1_gaming=g_p1, P1_be=be_p12, P1=g_p1 and be_p12,
                                P2_gaming=g_p2, P2_be=be_p12, P2=g_p2 and be_p12,
                                P3_drop_pct=wd, P3_be_mbps=wb, P3_gaming=wd <= 1.0, P3_be=wb >= 1.0, P3=wd <= 1.0 and wb >= 1.0))
    return pts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, nargs="*", default=list(range(1, 11)))
    a = ap.parse_args()
    print("seeds:", a.reps)
    Q.log("E5 start")
    keys = [Q.register_total(r) for r in RATES]
    tq = Q.pool_run(tq_job, [(key, k, rep) for key in keys for k in KS for rep in a.reps])
    with open(os.path.join(Q.OUT, "e5_trace.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(tq[0]))
        w.writeheader()
        w.writerows(sorted(tq, key=lambda t: (t["key"], t["k"], t["rep"])))
    pts = predict(tq)
    sp_only = [(p["rate"], p["k"]) for p in pts if p["rule"] == "SP" and p["P1"]
               and not next(q for q in pts if q["rule"] == "WFQ" and q["rate"] == p["rate"] and q["k"] == p["k"])["P1"]]
    wfq_only = [(p["rate"], p["k"]) for p in pts if p["rule"] == "WFQ" and p["P1"]
                and not next(q for q in pts if q["rule"] == "SP" and q["rate"] == p["rate"] and q["k"] == p["k"])["P1"]]
    pred = dict(
        sla="gaming misses <= 1 %, voice misses <= 1 %, best effort delivered >= 1 Mbit/s (wire), means over seeds",
        predictors={"P1": "task theory: A4 bound <= 50 ms in every seed (with its rate condition) + A2 best-effort rule",
                    "P2": "A2 rates only (stationary fluid)",
                    "P3": "A2 per 1 s window (E1 post-hoc model, pre-registered here): windowed dropped share <= 1 % and "
                          "windowed best effort >= 1 Mbit/s"},
        assumptions=["voice always meets its SLA under both rules (top priority / share 0.512 > 0.457 Mbit/s)",
                     "P1 is a sufficient condition for gaming; a point it rejects may still meet the SLA",
                     "burst scaling as in E4, random phases"],
        points=pts,
        best_rule_prediction=dict(
            statement="under P1 the strict-priority region contains the WFQ region: SP gives gaming the larger rate "
                      "(C - lam_v > 0.88 C) so its bound is always lower, and SP only starves best effort above "
                      "18.54 Mbit/s where WFQ already fails gaming (above 17.65). Prediction: the best rule does NOT change "
                      "across this map; some points are met by SP only, none by WFQ only.",
            P1_sp_only_points=sp_only, P1_wfq_only_points=wfq_only),
        pass_criteria="agreement (% of the 80 rule x grid points) reported per predictor; P1 passes if it has no point "
                      "predicted to meet the SLA that fails in simulation (its sufficient-condition claim); the best-rule "
                      "prediction passes if no grid point is met by WFQ alone",
    )
    Q.save_prediction("E5", pred)
    res = Q.pool_run(job, [(key, k, rep, rule) for key in keys for k in KS for rep in a.reps for rule in CFGS])
    res.sort(key=lambda r: (r["rule"], r["scn"], r["k"], r["rep"]))
    with open(os.path.join(Q.OUT, "e5_runs.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(res[0]))
        w.writeheader()
        w.writerows(res)
    analyse()
    Q.log("E5 done")


def analyse():
    pe = Q.load_prediction("E5")["predictions"]
    pts = pe["points"]
    res = Q.read_csv(os.path.join(Q.OUT, "e5_runs.csv"))
    rows = []
    for p in pts:
        rr = [r for r in res if r["rule"] == p["rule"] and r["scn"] == Q.gkey(p["rate"]) and r["k"] == p["k"]]
        gm = float(np.mean([r["gaming_miss_pct"] for r in rr]))
        vm = float(np.mean([r["voice_miss_pct"] for r in rr]))
        be = float(np.mean([r["be_tx"] for r in rr]))
        sim = dict(gaming_miss=gm, voice_miss=vm, be_mbps=be, sim_gaming=gm <= 1.0, sim_voice=vm <= 1.0, sim_be=be >= 1.0)
        sim["sim"] = sim["sim_gaming"] and sim["sim_voice"] and sim["sim_be"]
        rows.append(dict(p, **sim, lam_g_meas=float(np.mean([r["gaming_off"] for r in rr]))))
    with open(os.path.join(Q.OUT, "e5_map.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    out = dict(agreement={}, disagreements={}, unsafe={})
    for P_ in ("P1", "P2", "P3"):
        ag = [r[P_] == r["sim"] for r in rows]
        out["agreement"][P_] = dict(all=float(np.mean(ag)),
                                    SP=float(np.mean([r[P_] == r["sim"] for r in rows if r["rule"] == "SP"])),
                                    WFQ=float(np.mean([r[P_] == r["sim"] for r in rows if r["rule"] == "WFQ"])),
                                    gaming_part=float(np.mean([r[P_ + "_gaming"] == r["sim_gaming"] for r in rows])))
        out["disagreements"][P_] = [dict(rule=r["rule"], rate=r["rate"], lam_g=r["lam_g_meas"], k=r["k"], predicted=r[P_],
                                         simulated=r["sim"], gaming_miss=r["gaming_miss"], be_mbps=r["be_mbps"],
                                         voice_miss=r["voice_miss"]) for r in rows if r[P_] != r["sim"]]
        out["unsafe"][P_] = [d for d in out["disagreements"][P_] if d["predicted"] and not d["simulated"]]
    best = []
    for rate in RATES:
        for k in KS:
            sp = next(r for r in rows if r["rule"] == "SP" and r["rate"] == rate and r["k"] == k)
            wf = next(r for r in rows if r["rule"] == "WFQ" and r["rate"] == rate and r["k"] == k)
            lab = "both" if sp["sim"] and wf["sim"] else "SP only" if sp["sim"] else "WFQ only" if wf["sim"] else "neither"
            if lab == "neither":                                     # which constraint fails, for the policy question
                why = f"SP fails {'gaming ' if not sp['sim_gaming'] else ''}{'BE' if not sp['sim_be'] else ''}; " \
                      f"WFQ fails {'gaming ' if not wf['sim_gaming'] else ''}{'BE' if not wf['sim_be'] else ''}"
            else:
                why = ""
            best.append(dict(rate=rate, lam_g=sp["lam_g_meas"], k=k, best=lab, why=why,
                             sp_gaming_miss=sp["gaming_miss"], wfq_gaming_miss=wf["gaming_miss"], sp_be=sp["be_mbps"], wfq_be=wf["be_mbps"]))
    out["best_rule"] = best
    out["best_counts"] = {lab: sum(b["best"] == lab for b in best) for lab in ("both", "SP only", "WFQ only", "neither")}
    out["verdicts"] = {"P1 sufficient condition (no unsafe point)": not out["unsafe"]["P1"],
                       "best rule does not change (no WFQ-only point)": out["best_counts"]["WFQ only"] == 0}
    json.dump(out, open(os.path.join(Q.OUT, "e5_verdict.json"), "w"), indent=1, default=float)
    print(json.dumps({k: out[k] for k in ("agreement", "best_counts", "verdicts")}, indent=1))
    for P_ in ("P1", "P2", "P3"):
        print(P_, "disagreements:", len(out["disagreements"][P_]), "unsafe:", len(out["unsafe"][P_]))
        for d in out["disagreements"][P_]:
            print("   ", d)
    for b in best:
        print(b)
    plot(rows, best)


def plot(rows, best):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    from plotstyle import RULE_COL, INK2, GRID
    fig, ax = plt.subplots(1, 3, figsize=(14, 4.4))
    for i, rule in enumerate(("SP", "WFQ")):
        a_ = ax[i]
        rr = [r for r in rows if r["rule"] == rule]
        for r in rr:
            x, y = r["lam_g_meas"], KS.index(r["k"])
            a_.scatter([x], [y], s=150, marker="s", color=RULE_COL[rule] if r["sim"] else "white",
                       edgecolors=RULE_COL[rule], linewidths=1.2, zorder=3)
            if r["P1"]:
                a_.scatter([x], [y], s=380, marker="s", facecolors="none", edgecolors=INK2, linewidths=1.0, linestyle="--", zorder=2)
            if r["P3"] != r["sim"]:
                a_.text(x, y + 0.28, "x", ha="center", fontsize=8, color=INK2)
            a_.text(x, y - 0.38, f"{r['gaming_miss']:.1f}", ha="center", fontsize=6, color=INK2)
        avail = 20 - 0.457
        for v in ((avail, avail - 1) if rule == "SP" else (avail * 8800 / 9744,)):
            a_.axvline(v, color=INK2, lw=0.8, ls=":")
        a_.set_yticks(range(len(KS)))
        a_.set_yticklabels([f"k = {k}" for k in KS])
        a_.set_ylim(-0.7, len(KS) + 0.9)
        a_.set_xlabel("gaming offered on the wire, measured (Mbit/s)")
        a_.set_ylabel("burst scale k (E4 scaling)")
        a_.set_title(("Strict priority" if rule == "SP" else "WFQ, guaranteed-rate weights") + ": SLA met in simulation")
    handles = [Patch(facecolor=RULE_COL["SP"], edgecolor=RULE_COL["SP"], label="SLA met (filled)"),
               Patch(facecolor="white", edgecolor=RULE_COL["SP"], label="SLA not met (open)"),
               Patch(facecolor="none", edgecolor=INK2, linestyle="--", label="P1 (bound) predicts met"),
               ]
    ax[0].legend(handles=handles, fontsize=7, loc="upper left", ncol=3)
    ax[1].text(14.0, -0.65, "numbers: gaming misses %; x: 1 s window fluid (P3) disagrees; dotted: rate knees", fontsize=6, color=INK2)
    col = {"both": "#c9c8c2", "SP only": RULE_COL["SP"], "WFQ only": RULE_COL["WFQ"], "neither": "white"}
    for b in best:
        ax[2].scatter([b["lam_g"]], [KS.index(b["k"])], s=150, marker="s", color=col[b["best"]], edgecolors=INK2, linewidths=0.8)
    ax[2].legend(handles=[Patch(facecolor=col[k], edgecolor=INK2, label=k) for k in col], fontsize=7, loc="upper left", ncol=4)
    ax[2].set_yticks(range(len(KS)))
    ax[2].set_yticklabels([f"k = {k}" for k in KS])
    ax[2].set_ylim(-0.7, len(KS) + 0.9)
    ax[2].set_xlabel("gaming offered on the wire, measured (Mbit/s)")
    ax[2].set_title("Which rule meets the SLA (simulation)")
    fig.tight_layout()
    fig.savefig(os.path.join(Q.OUT, "fig_map.png"), bbox_inches="tight")


if __name__ == "__main__":
    if "--analyse" in sys.argv:
        analyse()
    else:
        main()
