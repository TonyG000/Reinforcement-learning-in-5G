#!/usr/bin/env python3
"""E1 - rate predictions (A1 conservation, A2 fluid shares) against the simulator.

Gaming offered rate (8 equal flows, wire) swept 16..21 Mbit/s in 0.5 steps plus 17.7, 18.6, 19.6; strict priority and
WFQ with guaranteed-rate weights, both with 1 queue per class, arrival order, drop when full, no token bucket. Best
effort follows the study rule (fills the total to 1.1 C, never below 0.1 C = 2 Mbit/s, so it always offers more than
WFQ gives it). Predictions are written to predictions.json before any simulation.

usage: nice -n 19 python3 e1_rates.py [--reps 1 2 ...]
"""
import argparse
import csv
import json
import os

import numpy as np

import common as Q

S, P = Q.S, Q.P
RATES = sorted(set([16 + 0.5 * i for i in range(11)] + [17.7, 18.6, 19.6]))
CFGS = {"SP": Q.SP_1PC, "WFQ": Q.WFQ_1PC}
BUF_G = S.buffers(20e6)["gaming"]


def job(a):
    scn, rep, rule = a
    r = Q.run_sim(scn, rep, CFGS[rule])
    r.pop("gaming_flows")
    r["rule"] = rule
    return r


def fluid(lam_g, lam_v, lam_b, rule):
    avail = Q.C / 1e6 - lam_v
    if rule == "SP":
        sg = min(lam_g, avail)
    else:
        share = avail * Q.W_GBR[1] / (Q.W_GBR[1] + Q.W_GBR[2])
        sg = min(lam_g, max(share, avail - lam_b))
    sb = min(lam_b, avail - sg)
    return sg, sb


def fit_knee(x, y):
    """least-squares K in y = min(x, K) over a fine grid"""
    x, y = np.asarray(x), np.asarray(y)
    Ks = np.arange(14, 22.0001, 0.001)
    err = [np.sum((np.minimum(x, K) - y) ** 2) for K in Ks]
    return float(Ks[int(np.argmin(err))])


def cross(x, y, level, rising=True):
    """first x where y crosses level (linear interpolation over the sorted means)"""
    for i in range(1, len(x)):
        a, b = y[i - 1], y[i]
        if (rising and a <= level < b) or (not rising and a >= level > b):
            return float(x[i - 1] + (level - a) * (x[i] - x[i - 1]) / (b - a))
    return float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, nargs="*", default=list(range(1, 11)))
    ap.add_argument("--analyse", action="store_true", help="re-analyse saved runs against the saved prediction (no new prediction, no simulation)")
    a = ap.parse_args()
    print("seeds:", a.reps)
    Q.log("E1 start")
    keys = [Q.gkey(r) for r in RATES]
    if a.analyse:
        pe = Q.load_prediction("E1")
        Q.log(f"E1 analyse-only: prediction saved {pe['saved_at']} sha256={pe['sha256'][:16]}")
        return analyse(a, keys, pe["predictions"]["points"], pe["predictions"]["thresholds_mbps"], Q.read_csv(os.path.join(Q.OUT, "e1_runs.csv")))
    keys = [Q.register_total(r) for r in RATES]
    # ---------------- predictions (from the traffic schedules only; no simulation)
    pts = []
    for r, k in zip(RATES, keys):
        for rep in a.reps:
            sc = S.schedule(k, rep)
            off, _ = Q.offered(sc, k)
            t, b = Q.class_arrivals(sc, k, "gaming", Q.T_LO, Q.T_HI)
            mean_pkt = float(b.mean() / 8)
            for rule in CFGS:
                sg, sb = fluid(off["gaming"], off["voice"], off["be"], rule)
                drop = max(0.0, 1 - sg / off["gaming"])
                d_full = BUF_G * mean_pkt * 8 / (sg * 1e6) * 1e3            # ms, delay of a full gaming buffer
                late = 0.0 if (drop == 0 or d_full <= 50) else 100.0 * (1 - drop)
                pts.append(dict(target=r, rep=rep, rule=rule, lam_g=off["gaming"], lam_v=off["voice"], lam_b=off["be"],
                                s_g=sg, s_b=sb, drop_pct=100 * drop, late_pct=late, full_buffer_delay_ms=d_full))
    lam_v = float(np.mean([p["lam_v"] for p in pts]))
    avail = 20 - lam_v
    thr = dict(lam_v_measured=lam_v,
               WFQ_gaming_loss=avail * Q.W_GBR[1] / (Q.W_GBR[1] + Q.W_GBR[2]),
               SP_BE_starved=avail - 1.0, SP_gaming_loss=avail,
               task_nominal=dict(WFQ_gaming_loss=17.70, SP_BE_starved=18.6, SP_gaming_loss=19.6))
    pred = dict(
        formulas={"A1": "s_g + s_b <= C - lam_v for any work-conserving rule",
                  "A2_SP": "s_g = min(lam_g, C - lam_v), s_b = min(lam_b, C - lam_v - s_g)",
                  "A2_WFQ": "s_g = min(lam_g, max((C - lam_v) w_g/(w_g + w_b), C - lam_v - lam_b)), w = 8800 : 944",
                  "drop": "dropped fraction (bytes) = 1 - s_g / lam_g",
                  "late": "fluid with a full buffer: late = 0 below the knee; above it, a full 88-packet gaming buffer "
                          "drains in 88 x mean packet x 8 / s_g; late = all delivered packets if that exceeds 50 ms, else 0"},
        assumptions=["fluid model: rates constant over the run (stationary), infinite-time averages",
                     "voice is served in full (its rate 0.457 Mbit/s is below its WFQ share 0.512 and it has top priority under SP)",
                     "best effort always has packets waiting (it offers >= 2 Mbit/s > its WFQ share 1.89)",
                     "the link is work conserving (true in the simulator)"],
        thresholds_mbps=thr,
        points=pts,
        pass_criteria=dict(knee_tolerance_mbps=0.25, rate_tolerance_mbps=0.2,
                           knees="measured saturation level K from a least-squares fit of s_g = min(lam_g, K) within "
                                 "0.25 Mbit/s of the predicted threshold; SP best-effort 1 Mbit/s crossing within 0.25",
                           points="|measured mean - predicted| <= 0.2 Mbit/s for s_g and s_b at every point"),
    )
    Q.save_prediction("E1", pred)
    print(json.dumps(thr, indent=1))
    # ---------------- simulation
    jobs = [(k, rep, rule) for k in keys for rep in a.reps for rule in CFGS]
    res = Q.pool_run(job, jobs)
    res.sort(key=lambda r: (r["rule"], r["scn"], r["rep"]))
    path = os.path.join(Q.OUT, "e1_runs.csv")
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(res[0]))
        w.writeheader()
        w.writerows(res)
    analyse(a, keys, pts, thr, res)


def analyse(a, keys, pts, thr, res):
    # ---------------- comparison
    pmap = {(p["target"], p["rep"], p["rule"]): p for p in pts}
    rows = []
    for rule in CFGS:
        for r, k in zip(RATES, keys):
            rr = [x for x in res if x["rule"] == rule and x["scn"] == k]
            pp = [pmap[(r, x["rep"], rule)] for x in rr]
            row = dict(rule=rule, target=r)
            for nm, f in (("lam_g", lambda x: x["gaming_off"]), ("s_g", lambda x: x["gaming_tx"]), ("s_b", lambda x: x["be_tx"]),
                          ("s_v", lambda x: x["voice_tx"]), ("sum", lambda x: x["gaming_tx"] + x["be_tx"]),
                          ("drop_bytes_pct", lambda x: 100 * (1 - x["gaming_dlv"] / x["gaming_off"])),
                          ("lost_pkt_pct", lambda x: x["gaming_lost_pct"]), ("late_pct", lambda x: x["gaming_late_pct"]),
                          ("miss_pct", lambda x: x["gaming_miss_pct"]), ("voice_miss_pct", lambda x: x["voice_miss_pct"])):
                m, h = Q.mean_ci([f(x) for x in rr])
                row[nm], row[nm + "_ci"] = m, h
            for nm in ("s_g", "s_b", "drop_pct", "late_pct"):
                row["pred_" + nm] = float(np.mean([p[nm] for p in pp]))
            row["pred_sum"] = float(np.mean([20 - p["lam_v"] for p in pp]))
            row["err_s_g"] = row["s_g"] - row["pred_s_g"]
            row["err_s_b"] = row["s_b"] - row["pred_s_b"]
            rows.append(row)
    path = os.path.join(Q.OUT, "e1_summary.csv")
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    out = dict(thresholds=thr, knees={}, point_failures=[])
    for rule in CFGS:
        rr = [x for x in res if x["rule"] == rule]
        K = fit_knee([x["gaming_off"] for x in rr], [x["gaming_tx"] for x in rr])
        sm = [x for x in rows if x["rule"] == rule]
        xs = [x["lam_g"] for x in sm]
        loss1 = cross(xs, [x["drop_bytes_pct"] for x in sm], 1.0)
        miss1 = cross(xs, [x["miss_pct"] for x in sm], 1.0)
        out["knees"][rule] = dict(fit_K=K, drop_gt_1pct_at=loss1, miss_gt_1pct_at=miss1,
                                  predicted=thr["WFQ_gaming_loss"] if rule == "WFQ" else thr["SP_gaming_loss"])
        if rule == "SP":
            out["knees"][rule]["be_below_1_at"] = cross(xs, [x["s_b"] for x in sm], 1.0, rising=False)
            out["knees"][rule]["be_below_1_predicted"] = thr["SP_BE_starved"]
        for x in sm:
            for nm in ("s_g", "s_b"):
                if abs(x["err_" + nm]) > 0.2:
                    out["point_failures"].append(dict(rule=rule, target=x["target"], lam_g=x["lam_g"], quantity=nm,
                                                      measured=x[nm], predicted=x["pred_" + nm], err=x["err_" + nm]))
    out["A1_max_excess"] = max(x["sum"] - x["pred_sum"] for x in rows)
    out["A1_max_deficit"] = min(x["sum"] - x["pred_sum"] for x in rows)
    kn = out["knees"]
    out["verdicts"] = {
        "WFQ knee": abs(kn["WFQ"]["fit_K"] - kn["WFQ"]["predicted"]) <= 0.25,
        "SP gaming knee": abs(kn["SP"]["fit_K"] - kn["SP"]["predicted"]) <= 0.25,
        "SP best effort 1 Mbit/s crossing": abs(kn["SP"]["be_below_1_at"] - kn["SP"]["be_below_1_predicted"]) <= 0.25,
        "A1 (never above C - lam_v)": out["A1_max_excess"] <= 0.01,
        "points within 0.2 Mbit/s": not out["point_failures"],
    }
    json.dump(out, open(os.path.join(Q.OUT, "e1_verdict.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))
    plot(rows, thr)
    Q.log("E1 done")


def plot(rows, thr):
    import matplotlib.pyplot as plt
    from plotstyle import RULE_COL, INK2
    fig, ax = plt.subplots(1, 3, figsize=(12, 3.8))
    x = np.linspace(15.8, 21.2, 300)
    lam_v = thr["lam_v_measured"]
    avail = 20 - lam_v
    for rule in ("SP", "WFQ"):
        col = RULE_COL[rule]
        sm = sorted([r for r in rows if r["rule"] == rule], key=lambda r: r["lam_g"])
        lg = np.array([r["lam_g"] for r in sm])
        sg_th = np.minimum(x, avail) if rule == "SP" else np.minimum(x, thr["WFQ_gaming_loss"])
        sb_th = avail - sg_th
        ax[0].plot(x, sg_th, color=col, lw=1.2, ls="--", alpha=0.9)
        ax[0].errorbar(lg, [r["s_g"] for r in sm], yerr=[r["s_g_ci"] for r in sm], fmt="o", color=col, ms=4, capsize=2,
                       label=f"{'strict priority' if rule == 'SP' else 'WFQ, guaranteed-rate weights'}")
        ax[1].plot(x, sb_th, color=col, lw=1.2, ls="--")
        ax[1].errorbar(lg, [r["s_b"] for r in sm], yerr=[r["s_b_ci"] for r in sm], fmt="o", color=col, ms=4, capsize=2)
        ax[2].plot(x, 100 * np.maximum(0, 1 - sg_th / x), color=col, lw=1.2, ls="--")
        ax[2].errorbar(lg, [r["drop_bytes_pct"] for r in sm], yerr=[r["drop_bytes_pct_ci"] for r in sm], fmt="o", color=col,
                       ms=4, capsize=2, label="dropped (bytes)")
        ax[2].errorbar(lg, [r["late_pct"] for r in sm], yerr=[r["late_pct_ci"] for r in sm], fmt="^", mfc="white", color=col,
                       ms=4, capsize=2, label="late (packets)")
    for a_ in ax:
        for v, lab in ((thr["WFQ_gaming_loss"], "17.65"), (thr["SP_BE_starved"], "18.54"), (thr["SP_gaming_loss"], "19.54")):
            a_.axvline(v, color=INK2, lw=0.6, ls=":")
        a_.set_xlabel("gaming offered on the wire, measured (Mbit/s)")
    ax[0].set_ylabel("gaming delivered (Mbit/s)")
    ax[1].set_ylabel("best effort delivered (Mbit/s)")
    ax[1].axhline(1.0, color=INK2, lw=0.8)
    ax[1].text(16, 1.15, "starvation line, 1 Mbit/s", color=INK2, fontsize=7)
    ax[2].set_ylabel("gaming packets (%)")
    ax[0].legend(loc="upper left")
    h, l = ax[2].get_legend_handles_labels()
    ax[2].legend(h[:2], ["dropped, bytes (filled)", "late, packets (open)"], loc="upper left")
    ax[0].set_title("Gaming rate: dashed = fluid theory (A2)")
    ax[1].set_title("Best-effort rate")
    ax[2].set_title("Gaming dropped and late")
    fig.text(0.5, -0.02, "Dotted verticals: predicted knees 17.65 (WFQ loses gaming), 18.54 (strict priority starves best "
             "effort), 19.54 (strict priority loses gaming). Points: mean of 10 seeds, bars 95 % interval.", ha="center",
             fontsize=7, color=INK2)
    fig.tight_layout()
    fig.savefig(os.path.join(Q.OUT, "fig_rates.png"), bbox_inches="tight")


if __name__ == "__main__":
    main()
