#!/usr/bin/env python3
"""E2 - the frontier s_g + s_b = C - lam_v (A1).

Gaming fixed at 18.5 and 20 Mbit/s (8 equal flows, wire); WFQ, 1 queue per class, arrival order, drop when full, no
token bucket; voice weight 0.0256 and gaming weight 0.88 kept, best-effort weight swept 0.01 ... 0.40 (simulator integer
weights 256 : 8800 : round(10000 w_b)). Same traffic for every weight (same scenario dict and seed).

usage: nice -n 19 python3 e2_frontier.py [--reps 1 2 ...]
"""
import argparse
import csv
import json
import os

import numpy as np

import common as Q

S, P = Q.S, Q.P
LAMS = (18.5, 20.0)
WB = (0.01, 0.02, 0.05, 0.0944, 0.15, 0.20, 0.30, 0.40)


def key(lam, wb):
    return f"e2_g{lam:.2f}_wb{wb:.4f}"


def setup():
    for lam in LAMS:
        base = Q.register_total(lam)
        for wb in WB:
            k = key(lam, wb)
            S.SCN[k] = dict(S.SCN[base])
            S.MAXFRAME[k] = S.MAXFRAME[base]
            Q.set_wfq_override(k, (256, 8800, round(10000 * wb)))


def job(a):
    k, rep = a
    r = Q.run_sim(k, rep, Q.WFQ_1PC)
    r.pop("gaming_flows")
    return r


def window_fluid(sc, scn, wb, w=1.0):
    edges = np.arange(Q.T_LO, Q.T_HI + 1e-9, w)
    r = {}
    for c in S.CLS:
        t, b = Q.class_arrivals(sc, scn, c, Q.T_LO, Q.T_HI)
        h, _ = np.histogram(t, bins=edges, weights=b)
        r[c] = h / w / 1e6
    avail = 20 - r["voice"]
    share = avail * 8800 / (8800 + 10000 * wb)
    g = np.minimum(r["gaming"], np.maximum(share, avail - r["be"]))
    b = np.minimum(r["be"], avail - g)
    return float(g.mean()), float(b.mean())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, nargs="*", default=list(range(1, 11)))
    a = ap.parse_args()
    print("seeds:", a.reps)
    Q.log("E2 start")
    setup()
    pts = []
    for lam in LAMS:
        for rep in a.reps:
            k0 = key(lam, WB[0])
            sc = S.schedule(k0, rep)
            off, _ = Q.offered(sc, k0)
            avail = 20 - off["voice"]
            for wb in WB:
                share = avail * 8800 / (8800 + 10000 * wb)
                sg = min(off["gaming"], max(share, avail - off["be"]))
                sb = min(off["be"], avail - sg)
                wg, wbb = window_fluid(sc, k0, wb)
                pts.append(dict(lam_target=lam, rep=rep, wb=wb, lam_g=off["gaming"], lam_v=off["voice"], lam_b=off["be"],
                                line=avail, s_g=sg, s_b=sb, win1s_s_g=wg, win1s_s_b=wbb, win1s_sum=wg + wbb))
    pred = dict(
        formulas={"A1": "s_g + s_b <= C - lam_v; equality when the link never idles (some class always waiting)",
                  "split": "s_g = min(lam_g, max((C - lam_v) 0.88/(0.88 + w_b), C - lam_v - lam_b)), s_b = rest",
                  "window": "the same split applied per 1 s window of offered rates (the E1 post-hoc model, now used as a "
                            "prediction before the E2 runs)"},
        assumptions=["stationary fluid, link work conserving, voice fully served",
                     "total offered (>= 22 Mbit/s here) exceeds C, so the stationary model has the link always busy"],
        prediction_stationary="every point on the line: max |s_g + s_b - (C - lam_v)| <= 0.01 Mbit/s",
        prediction_window="points below the line by the 1 s window shortfall (win1s_sum vs line), never above it",
        points=pts,
        pass_criteria=dict(A1_inequality="no point above the line by more than 0.01 Mbit/s",
                           line_equality="max deviation <= 0.01 Mbit/s (stationary prediction)",
                           split="|s_g measured - predicted| <= 0.2 Mbit/s"),
    )
    Q.save_prediction("E2", pred)
    jobs = [(key(lam, wb), rep) for lam in LAMS for wb in WB for rep in a.reps]
    res = Q.pool_run(job, jobs)
    res.sort(key=lambda r: (r["scn"], r["rep"]))
    with open(os.path.join(Q.OUT, "e2_runs.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(res[0]))
        w.writeheader()
        w.writerows(res)
    pm = {(p["lam_target"], p["wb"], p["rep"]): p for p in pts}
    rows = []
    for lam in LAMS:
        for wb in WB:
            rr = [x for x in res if x["scn"] == key(lam, wb)]
            pp = [pm[(lam, wb, x["rep"])] for x in rr]
            dev = [x["gaming_tx"] + x["be_tx"] - p["line"] for x, p in zip(rr, pp)]
            row = dict(lam_target=lam, wb=wb, lam_g=np.mean([x["gaming_off"] for x in rr]),
                       s_g=np.mean([x["gaming_tx"] for x in rr]), s_g_ci=Q.mean_ci([x["gaming_tx"] for x in rr])[1],
                       s_b=np.mean([x["be_tx"] for x in rr]), s_b_ci=Q.mean_ci([x["be_tx"] for x in rr])[1],
                       line=np.mean([p["line"] for p in pp]), dev_mean=np.mean(dev), dev_min=min(dev), dev_max=max(dev),
                       pred_s_g=np.mean([p["s_g"] for p in pp]), pred_s_b=np.mean([p["s_b"] for p in pp]),
                       win_s_g=np.mean([p["win1s_s_g"] for p in pp]), win_s_b=np.mean([p["win1s_s_b"] for p in pp]),
                       win_dev=np.mean([p["win1s_sum"] - p["line"] for p in pp]),
                       gaming_miss=np.mean([x["gaming_miss_pct"] for x in rr]), voice_miss=np.mean([x["voice_miss_pct"] for x in rr]))
            rows.append(row)
    with open(os.path.join(Q.OUT, "e2_summary.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    all_dev = [x["gaming_tx"] + x["be_tx"] - pm[(lt, wb, x["rep"])]["line"]
               for x in res for lt in LAMS for wb in WB if x["scn"] == key(lt, wb)]
    split_fail = [r for r in rows if abs(r["s_g"] - r["pred_s_g"]) > 0.2]
    out = dict(max_abs_dev_run=float(max(abs(d) for d in all_dev)), max_dev_above=float(max(all_dev)),
               max_abs_dev_mean=float(max(abs(r["dev_mean"]) for r in rows)),
               window_model_abs_err_sum=float(max(abs(r["dev_mean"] - r["win_dev"]) for r in rows)),
               window_model_abs_err_s_g=float(max(abs(r["s_g"] - r["win_s_g"]) for r in rows)),
               split_failures=[dict(lam=r["lam_target"], wb=r["wb"], s_g=r["s_g"], pred=r["pred_s_g"]) for r in split_fail],
               verdicts={"A1 inequality (never above the line)": max(all_dev) <= 0.01,
                         "on the line within 0.01 (stationary)": max(abs(d) for d in all_dev) <= 0.01,
                         "split within 0.2": not split_fail})
    json.dump(out, open(os.path.join(Q.OUT, "e2_verdict.json"), "w"), indent=1)
    for r in rows:
        print(f"lam {r['lam_target']:5.1f} wb {r['wb']:.4f}: s_g {r['s_g']:6.2f} (pred {r['pred_s_g']:6.2f}, 1 s window {r['win_s_g']:6.2f})"
              f"  s_b {r['s_b']:5.2f} (pred {r['pred_s_b']:5.2f})  dev {r['dev_mean']:+.3f} [{r['dev_min']:+.3f},{r['dev_max']:+.3f}]"
              f" win dev {r['win_dev']:+.3f}  gaming miss {r['gaming_miss']:.2f}%")
    print(json.dumps(out, indent=1))
    plot(rows)
    Q.log("E2 done")


def plot(rows):
    import matplotlib.pyplot as plt
    from plotstyle import BLUE, ORANGE, INK2
    fig, ax = plt.subplots(1, 2, figsize=(10, 4))
    for i, lam in enumerate(LAMS):
        a_ = ax[i]
        rr = [r for r in rows if r["lam_target"] == lam]
        line = np.mean([r["line"] for r in rr])
        xs = np.linspace(15, 20, 10)
        a_.plot(xs, line - xs, color=INK2, lw=1.2, ls="--", label=f"s_g + s_b = C - lam_v = {line:.2f}")
        a_.errorbar([r["s_g"] for r in rr], [r["s_b"] for r in rr], xerr=[r["s_g_ci"] for r in rr], yerr=[r["s_b_ci"] for r in rr],
                    fmt="o", color=BLUE, ms=5, capsize=2, label="simulator (mean of 10 seeds)")
        a_.plot([r["pred_s_g"] for r in rr], [r["pred_s_b"] for r in rr], "x", color=ORANGE, ms=6, label="A2 split, stationary")
        for r in rr:
            a_.annotate(f"{r['wb']:.2f}", (r["s_g"], r["s_b"]), textcoords="offset points", xytext=(5, 3), fontsize=7, color=INK2)
        a_.set_xlabel("gaming delivered s_g (Mbit/s)")
        a_.set_ylabel("best effort delivered s_b (Mbit/s)")
        a_.set_title(f"Gaming offered {np.mean([r['lam_g'] for r in rr]):.2f} Mbit/s (labels: best-effort weight)")
        a_.legend(loc="upper right")
        a_.set_xlim(min(r["s_g"] for r in rr) - 0.6, max(max(r["s_g"] for r in rr), max(r["pred_s_g"] for r in rr)) + 0.4)
        a_.set_ylim(0, max(max(r["s_b"] for r in rr), max(r["pred_s_b"] for r in rr)) + 1.2)
    fig.tight_layout()
    fig.savefig(os.path.join(Q.OUT, "fig_frontier.png"), bbox_inches="tight")


if __name__ == "__main__":
    main()
