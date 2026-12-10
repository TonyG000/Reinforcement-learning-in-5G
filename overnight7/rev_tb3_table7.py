#!/usr/bin/env python3
"""27 Nov 2026: table for the two-rate three-colour marker (trTCM) point sweep (rev_tb3_sweep7.py). Score = SLA penalty per
window (minus multi.score_sla, beta 0.2), lower is better, averaged over the five intensities x two seeds of each distribution.
Three comparisons per distribution: (a) best fixed configuration, two-colour / no bucket (528 ids, results/v7/sweep.jsonl or the
voice-video baseline rows of the tb3 file) vs best fixed trTCM configuration (352 ids, each PIR multiple); (b) paired: every bucketed
configuration vs its own trTCM twin (same scheduler, same reach, same tail rule), share of twins that improve; (c) per-intensity best
(oracle fixed configuration per load) with and without trTCM. Writes results/rev_nov5/tb3/table.md and table.json.
Usage: python3 overnight7/rev_tb3_table7.py"""
import collections
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight7.multi as M                                       # noqa: E402

OUT = os.path.join(ROOT, "results", "rev_nov5", "tb3")
RAW = os.path.join(OUT, "sweep_tb3.jsonl"); V7 = os.path.join(ROOT, "results", "v7", "sweep.jsonl")
DISTS = ["balanced", "gaming-heavy", "video-heavy", "voice-video"]
PIRS = (1.5, 2.0); YF = 0.5


def pen(r):
    return -M.score_sla(r["groups"])


def load():
    """rows[dist][(cid, pir)][(rho, rep)] = penalty; pir 0.0 = two-colour / no-bucket baseline"""
    rows = {d: collections.defaultdict(dict) for d in DISTS}
    for ln in open(V7):
        r = json.loads(ln)
        if r["dist"] in rows:
            rows[r["dist"]][(r["cid"], 0.0)][(r["rho"], r["rep"])] = pen(r)
    for ln in open(RAW):
        r = json.loads(ln)
        if "error" in r or (r["pir"] != 0.0 and (r["pir"] not in PIRS or r["yf"] != YF)):
            continue
        rows[r["dist"]][(r["cid"], r["pir"])][(r["rho"], r["rep"])] = pen(r)
    return rows


def complete(cells):
    return len(cells) == len(M.RHOS) * 2


def main():
    rows = load(); out = {}; md = ["# trTCM point sweep (27 Nov 2026)", "", "Score = SLA penalty per window (beta 0.2), mean over 5 intensities x 2 seeds; lower is better. PIR = peak rate / guaranteed rate, yellow admitted while the class backlog is below half its limit.", ""]
    md += ["## (a) best fixed configuration per distribution", "", "| distribution | bucket | best configuration | penalty |", "|---|---|---|---|"]
    for d in DISTS:
        R = rows[d]; mean = {k: float(np.mean(list(v.values()))) for k, v in R.items() if complete(v)}
        out[d] = dict(n_complete=len(mean))
        for pir in (0.0,) + PIRS:
            cand = {k: v for k, v in mean.items() if k[1] == pir}
            if not cand:
                continue
            k = min(cand, key=cand.get); out[d][f"best_pir{pir:g}"] = dict(cid=k[0], penalty=cand[k])
            md.append(f"| {d} | {'two-colour / none' if pir == 0 else f'trTCM PIR {pir:g}'} | `{k[0]}` | {cand[k]:.2f} |")
    md += ["", "## (b) paired: each bucketed configuration vs its trTCM twin (same scheduler / reach / tail rule)", "", "| distribution | PIR | pairs | twin better | twin worse | mean change | median change |", "|---|---|---|---|---|---|---|"]
    for d in DISTS:
        R = rows[d]; mean = {k: float(np.mean(list(v.values()))) for k, v in R.items() if complete(v)}
        for pir in PIRS:
            diffs = []
            for (cid, p), m in mean.items():
                if p == pir:
                    base = mean.get((cid[:-1], 0.0))
                    if base is not None:
                        diffs.append(m - base)
            if diffs:
                a = np.array(diffs); out[d][f"paired_pir{pir:g}"] = dict(n=len(a), better=int((a < -1e-9).sum()), worse=int((a > 1e-9).sum()), mean=float(a.mean()), median=float(np.median(a)))
                md.append(f"| {d} | {pir:g} | {len(a)} | {int((a < -1e-9).sum())} | {int((a > 1e-9).sum())} | {a.mean():+.2f} | {np.median(a):+.2f} |")
    md += ["", "## (c) per-intensity best fixed configuration (oracle per load), mean over the two seeds", "", "| distribution | rho | two-colour / none | trTCM PIR 1.5 | trTCM PIR 2.0 |", "|---|---|---|---|---|"]
    for d in DISTS:
        R = rows[d]
        for rho in M.RHOS:
            cells = []
            for pir in (0.0,) + PIRS:
                cand = {k: np.mean([v[(rho, rep)] for rep in (1, 2)]) for k, v in R.items() if k[1] == pir and all((rho, rep) in v for rep in (1, 2))}
                cells.append(f"{min(cand.values()):.2f}" if cand else "-")
            out[d][f"oracle_r{rho}"] = cells
            md.append(f"| {d} | {rho} | " + " | ".join(cells) + " |")
    md.append(""); md.append("Baselines for balanced / gaming-heavy / video-heavy are the October results/v7/sweep.jsonl rows (two-colour bucket code unchanged since); the voice-video baseline was rerun in the same pass as the trTCM rows.")
    open(os.path.join(OUT, "table.md"), "w").write("\n".join(md)); json.dump(out, open(os.path.join(OUT, "table.json"), "w"), indent=1)
    print("\n".join(md))


if __name__ == "__main__":
    main()
