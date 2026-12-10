#!/usr/bin/env python3
"""E1 post-hoc (formulated AFTER seeing the E1 results; labelled as such in predictions.json).

The stationary fluid model of A2 assumes the gaming rate is constant. The gaming traces are not: their offered rate
over 1 s windows swings far around the 30 s mean, while best effort is Poisson at a fixed mean. This script applies the
same A2 formulas window by window (window length w = 1 s, 0.25 s, 0.05 s; no buffering between windows) using only the
traffic schedules, and compares the result with the E1 simulator runs. It changes nothing in the E1 verdicts.

usage: nice -n 19 python3 e1_posthoc.py [--reps 1 2 ...]
"""
import argparse
import csv
import json
import os

import numpy as np

import common as Q

S, P = Q.S, Q.P
RATES = sorted(set([16 + 0.5 * i for i in range(11)] + [17.7, 18.6, 19.6]))
WINDOWS = (1.0, 0.25, 0.05)


def windowed(sc, scn, w):
    edges = np.arange(Q.T_LO, Q.T_HI + 1e-9, w)
    r = {}
    for c in S.CLS:
        t, b = Q.class_arrivals(sc, scn, c, Q.T_LO, Q.T_HI)
        h, _ = np.histogram(t, bins=edges, weights=b)
        r[c] = h / w / 1e6
    avail = 20 - r["voice"]
    sp_g = np.minimum(r["gaming"], avail)
    sp_b = np.minimum(r["be"], avail - sp_g)
    share = avail * Q.W_GBR[1] / (Q.W_GBR[1] + Q.W_GBR[2])
    wf_g = np.minimum(r["gaming"], np.maximum(share, avail - r["be"]))
    wf_b = np.minimum(r["be"], avail - wf_g)
    return dict(SP=(sp_g.mean(), sp_b.mean()), WFQ=(wf_g.mean(), wf_b.mean()),
                g_p10=float(np.percentile(r["gaming"], 10)), g_p90=float(np.percentile(r["gaming"], 90)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, nargs="*", default=list(range(1, 11)))
    a = ap.parse_args()
    print("seeds:", a.reps)
    pts = []
    for r in RATES:
        k = Q.register_total(r)
        for rep in a.reps:
            sc = S.schedule(k, rep)
            for w in WINDOWS:
                x = windowed(sc, k, w)
                for rule in ("SP", "WFQ"):
                    pts.append(dict(target=r, rep=rep, window_s=w, rule=rule, s_g=x[rule][0], s_b=x[rule][1],
                                    gaming_rate_p10=x["g_p10"], gaming_rate_p90=x["g_p90"]))
    Q.save_prediction("E1-posthoc", dict(
        label="POST-HOC: formulated after the E1 results were seen; not a pre-registered prediction",
        formula="A2 applied per window of length w to the offered rates in that window, no buffering across windows",
        points=pts))
    runs = Q.read_csv(os.path.join(Q.OUT, "e1_runs.csv"))
    rows = []
    for rule in ("SP", "WFQ"):
        for r in RATES:
            rr = [x for x in runs if x["rule"] == rule and x["scn"] == Q.gkey(r)]
            row = dict(rule=rule, target=r, lam_g=np.mean([x["gaming_off"] for x in rr]),
                       sim_s_g=np.mean([x["gaming_tx"] for x in rr]), sim_s_b=np.mean([x["be_tx"] for x in rr]))
            for w in WINDOWS:
                pp = [p for p in pts if p["rule"] == rule and p["target"] == r and p["window_s"] == w]
                row[f"w{w}_s_g"] = np.mean([p["s_g"] for p in pp])
                row[f"w{w}_s_b"] = np.mean([p["s_b"] for p in pp])
            if rule == "SP":
                pp = [p for p in pts if p["rule"] == rule and p["target"] == r and p["window_s"] == 1.0]
                row["gaming_1s_p10"] = np.mean([p["gaming_rate_p10"] for p in pp])
                row["gaming_1s_p90"] = np.mean([p["gaming_rate_p90"] for p in pp])
            rows.append(row)
    with open(os.path.join(Q.OUT, "e1_posthoc.csv"), "w", newline="") as fh:
        wtr = csv.DictWriter(fh, fieldnames=list(rows[-1]))
        wtr.writeheader()
        for row in rows:
            wtr.writerow({k: row.get(k, "") for k in rows[-1]})
    err = {}
    for w in WINDOWS:
        e = [abs(r["sim_s_g"] - r[f"w{w}_s_g"]) for r in rows] + [abs(r["sim_s_b"] - r[f"w{w}_s_b"]) for r in rows]
        err[w] = dict(max=float(max(e)), mean=float(np.mean(e)))
    e0 = []
    for r in rows:
        pass
    json.dump(dict(abs_error_by_window=err), open(os.path.join(Q.OUT, "e1_posthoc.json"), "w"), indent=1)
    for r in rows:
        print(f"{r['rule']:3s} {r['lam_g']:6.2f} sim s_g {r['sim_s_g']:6.2f} s_b {r['sim_s_b']:5.2f} | " +
              " | ".join(f"w={w}: {r[f'w{w}_s_g']:6.2f} {r[f'w{w}_s_b']:5.2f}" for w in WINDOWS) +
              (f" | 1 s gaming rate p10-p90 {r['gaming_1s_p10']:.1f}-{r['gaming_1s_p90']:.1f}" if r["rule"] == "SP" else ""))
    print(json.dumps(err, indent=1))


if __name__ == "__main__":
    main()
