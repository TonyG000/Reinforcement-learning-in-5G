#!/usr/bin/env python3
"""29 Nov 2026 (Tony): STRATIFIED 95 % CIs for the NOMS testbed numbers (Fig 4a, Fig 4b, Fig 5), stored logs only.
rev_paper_ci7.py resampled blocks of windows across the whole 0.6 -> 1.4 ramp of a run, so the deterministic load steps
(penalty rises from ~10 to ~100 along the ramp) entered the bootstrap as if they were noise, and every per-distribution
RL-UPF vs RL-PCF interval crossed zero. The load schedule is a fixed design factor, not sampling noise: here each resample
draws blocks of 3 consecutive windows INSIDE each (distribution, intensity) stratum of 22 scored windows, with the same
indices for every arm (paired by window), and pools the strata with equal weight. Everything else (blocks of 3, 2000
resamples, percentile CI, % change computed inside each resample) is unchanged. Fig 5 (per intensity) was already a
single-stratum statistic and is reproduced unchanged for completeness.
Outputs: results/rev_nov5/paper_ci_strat/*.csv + paper_check_strat.md (and a side-by-side with the pooled CIs).
Usage: python3 overnight7/rev_paper_ci_strat7.py"""
import csv
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import rev_paper_ci7 as C                                          # noqa: E402  (block_idx, boot, pooled_mean, pct, DISTS, RHOS, ARMS, CLS)

OUT = os.path.join(ROOT, "results", "rev_nov5", "paper_ci_strat"); os.makedirs(OUT, exist_ok=True)
POOLED = os.path.join(ROOT, "results", "rev_nov5", "paper_ci")
DISTS, RHOS, ARMS, CLS = C.DISTS, C.RHOS, C.ARMS, C.CLS
LAB = dict(ARMS)
PAIRS = (("dqn", "dqnpcf"), ("dqn", "fixed"), ("dqn", "rule"), ("dqnpcf", "fixed"), ("dqnpcf", "rule"))


def wcsv(name, header, rows):
    with open(os.path.join(OUT, name), "w", newline="") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)


def strata(W, value, dists):
    """{(dist, rho): {arm: array of the 22 windows}} -- the bootstrap groups; blocks never straddle a load step"""
    out = {}
    for d in dists:
        for rho in RHOS:
            out[(d, rho)] = {k: np.array([value(w) for w in W[(d, k)] if abs(w["rho"] - rho) < 1e-6], float) for k, _ in ARMS}
            assert all(len(a) == 22 for a in out[(d, rho)].values()), (d, rho)
    return out


def read_pooled(name, keycols, valcols):
    p = os.path.join(POOLED, name)
    if not os.path.exists(p):
        return {}
    rows = list(csv.DictReader(open(p)))
    return {tuple(r[c] for c in keycols): [r[c] for c in valcols] for r in rows}


def main():
    R = C.S.load_runs(); W = {}
    for d in DISTS:
        for k, _ in ARMS:
            m = R[d][k][-1]; W[(d, k)] = C.S.ws_of(m); assert len(W[(d, k)]) == 110
        ts = [tuple(w["t"] for w in W[(d, k)]) for k, _ in ARMS]; assert all(t == ts[0] for t in ts), d
    pen = lambda w: -w["score"]
    side = []                                                      # side-by-side rows for the markdown
    # ---- Fig 4a: mean penalty per distribution and average, stratified by intensity
    rows, chg = [], []
    pooled_m = read_pooled("fig4a_mean_ci.csv", ("distribution", "method"), ("mean", "ci_lo", "ci_hi"))
    pooled_c = read_pooled("fig4a_changes_ci.csv", ("distribution", "new", "old"), ("pct_change", "pct_ci_lo", "pct_ci_hi"))
    for d in DISTS + ["average"]:
        ser = strata(W, pen, DISTS if d == "average" else [d])
        for k, lab in ARMS:
            m, lo, hi = C.boot(ser, lambda r, k=k: C.pooled_mean(r, k)); rows.append([d, lab, sum(len(x[k]) for x in ser.values()), f"{m:.2f}", f"{lo:.2f}", f"{hi:.2f}"])
            pm = pooled_m.get((d, lab)); side.append(["Fig 4a", f"mean penalty, {lab}, {d}", f"{m:.2f}", f"[{pm[1]}, {pm[2]}]" if pm else "", f"[{lo:.2f}, {hi:.2f}]"])
        for new, old in PAIRS:
            dm, dlo, dhi = C.boot(ser, lambda r: C.pooled_mean(r, new) - C.pooled_mean(r, old)); pm_, plo, phi = C.boot(ser, lambda r: C.pct(r, new, old))
            chg.append([d, LAB[new], LAB[old], f"{dm:.2f}", f"{dlo:.2f}", f"{dhi:.2f}", f"{pm_:.1f}", f"{plo:.1f}", f"{phi:.1f}"])
            pc = pooled_c.get((d, LAB[new], LAB[old]))
            side.append(["Fig 4a", f"% change {LAB[new]} vs {LAB[old]}, {d}", f"{pm_:.1f}", f"[{pc[1]}, {pc[2]}]" if pc else "", f"[{plo:.1f}, {phi:.1f}]" + ("" if plo <= 0 <= phi or phi < 0 else " (worse)") + (" (crosses 0)" if plo <= 0 <= phi else "")])
    wcsv("fig4a_mean_ci_strat.csv", ["distribution", "method", "n_windows", "mean", "ci_lo", "ci_hi"], rows)
    wcsv("fig4a_changes_ci_strat.csv", ["distribution", "new", "old", "diff_mean", "diff_ci_lo", "diff_ci_hi", "pct_change", "pct_ci_lo", "pct_ci_hi"], chg)
    # ---- Fig 5: per intensity (single stratum per distribution already; reproduced)
    rows, chg = [], []
    for rho in RHOS:
        ser = {(d, rho): {k: np.array([pen(w) for w in W[(d, k)] if abs(w["rho"] - rho) < 1e-6], float) for k, _ in ARMS} for d in DISTS}
        for k, lab in ARMS:
            m, lo, hi = C.boot(ser, lambda r, k=k: C.pooled_mean(r, k)); rows.append([rho, lab, 88, f"{m:.2f}", f"{lo:.2f}", f"{hi:.2f}"])
        for new, old in PAIRS:
            dm, dlo, dhi = C.boot(ser, lambda r: C.pooled_mean(r, new) - C.pooled_mean(r, old)); pm_, plo, phi = C.boot(ser, lambda r: C.pct(r, new, old))
            chg.append([rho, LAB[new], LAB[old], f"{dm:.2f}", f"{dlo:.2f}", f"{dhi:.2f}", f"{pm_:.1f}", f"{plo:.1f}", f"{phi:.1f}"])
            if (new, old) == ("dqn", "dqnpcf"):
                side.append(["Fig 5", f"% change RL-UPF vs RL-PCF at intensity {rho}", f"{pm_:.1f}", "(same: one stratum)", f"[{plo:.1f}, {phi:.1f}]" + (" (crosses 0)" if plo <= 0 <= phi else "")])
    wcsv("fig5_mean_ci.csv", ["intensity", "method", "n_windows", "mean", "ci_lo", "ci_hi"], rows)
    wcsv("fig5_changes_ci.csv", ["intensity", "new", "old", "diff_mean", "diff_ci_lo", "diff_ci_hi", "pct_change", "pct_ci_lo", "pct_ci_hi"], chg)
    # ---- Fig 4b: late-or-lost % per class, stratified by (distribution, intensity)
    rows, chg = [], []
    pooled_b = read_pooled("fig4b_changes_ci.csv", ("class",), ("pct_change", "pct_ci_lo", "pct_ci_hi"))
    for c in CLS:
        ser = strata(W, lambda w, c=c: w[c]["lol_pct"], DISTS)
        for k, lab in ARMS:
            m, lo, hi = C.boot(ser, lambda r, k=k: C.pooled_mean(r, k)); rows.append([c, lab, 440, f"{m:.3f}", f"{lo:.3f}", f"{hi:.3f}"])
        dm, dlo, dhi = C.boot(ser, lambda r: C.pooled_mean(r, "dqn") - C.pooled_mean(r, "dqnpcf")); pm_, plo, phi = C.boot(ser, lambda r: C.pct(r, "dqn", "dqnpcf"))
        chg.append([c, f"{dm:.3f}", f"{dlo:.3f}", f"{dhi:.3f}", f"{pm_:.1f}", f"{plo:.1f}", f"{phi:.1f}"])
        pb = pooled_b.get((c,))
        side.append(["Fig 4b", f"% change late-or-lost {c}, RL-UPF vs RL-PCF", f"{pm_:.1f}", f"[{pb[1]}, {pb[2]}]" if pb else "", f"[{plo:.1f}, {phi:.1f}]" + (" (crosses 0)" if plo <= 0 <= phi else "")])
    wcsv("fig4b_mean_ci_strat.csv", ["class", "method", "n_windows", "mean_lol_pct", "ci_lo", "ci_hi"], rows)
    wcsv("fig4b_changes_ci_strat.csv", ["class", "diff_pp", "diff_ci_lo", "diff_ci_hi", "pct_change", "pct_ci_lo", "pct_ci_hi"], chg)
    # ---- markdown
    L = ["# NOMS testbed numbers: stratified 95 % block-bootstrap CIs (29 Nov 2026, stored logs only)", "",
         "Method: block bootstrap over 10-s windows, blocks of 3 consecutive windows drawn inside each (distribution, intensity) stratum "
         "of 22 scored windows, the same indices for every arm (paired by window), strata pooled with equal weight, 2000 resamples, "
         "percentile CI; % changes computed inside each resample. The earlier `noms_ci` run drew blocks across the whole 0.6 -> 1.4 "
         "ramp, so the deterministic load steps counted as noise; the load schedule is a fixed design factor, so it is held fixed here.", "",
         "| section | quantity | estimate | pooled-ramp 95 % CI (noms_ci) | stratified 95 % CI |", "|---|---|---|---|---|"]
    L += ["| " + " | ".join(str(x) for x in r) + " |" for r in side]
    L += ["", "CSV files: fig4a_mean_ci_strat.csv, fig4a_changes_ci_strat.csv, fig5_mean_ci.csv, fig5_changes_ci.csv, fig4b_mean_ci_strat.csv, fig4b_changes_ci_strat.csv."]
    open(os.path.join(OUT, "paper_check_strat.md"), "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
