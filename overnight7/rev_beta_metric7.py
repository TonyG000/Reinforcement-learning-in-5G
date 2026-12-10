#!/usr/bin/env python3
"""11 Nov 2026 (Tony): beta justification from the metric alone, no training. Re-scores every one of the 528 configurations
on the 120 training mixes (results/v7/train_sweep.jsonl, the sweep the fixed/rule baselines come from) at several betas with
P = sum_k V_k 1[m_k > theta_k] + beta sum_{k in K'} m_k (m in %, K' = gaming, cvideo, bvideo, tcp, igame), takes the
configuration with the lowest mean penalty over the mixes and reports its per-class miss % (mean over mixes of late-or-lost %)
and its total miss over K'. Output results/rev_nov5/beta_metric_only.csv. Usage: python3 overnight7/rev_beta_metric7.py"""
import csv
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import overnight7.multi as M                                       # noqa: E402

CLS = ["ptt", "voice", "gaming", "cvideo", "bvideo", "tcp", "igame"]
KP = ["gaming", "cvideo", "bvideo", "tcp", "igame"]
BETAS = [0.0, 0.05, 0.1, 0.2, 0.3, 0.5, 1.0]
SW = os.path.join(ROOT, "results", "v7", "train_sweep.jsonl")
OUT = os.path.join(ROOT, "results", "rev_nov5", "beta_metric_only.csv")


def main():
    R = [json.loads(ln) for ln in open(SW)]
    R = [r for r in R if "error" not in r]
    cids = sorted({r["cid"] for r in R}); mixes = sorted({r["mix"] for r in R})
    ci = {c: i for i, c in enumerate(cids)}; mi = {m: i for i, m in enumerate(mixes)}
    L = np.full((len(cids), len(mixes), len(CLS)), np.nan)          # late-or-lost % per config, mix, class (nan = class absent)
    viol = np.zeros((len(cids), len(mixes)), bool)
    for r in R:
        g = r["groups"]
        L[ci[r["cid"]], mi[r["mix"]]] = [g[c]["lol_pct"] if c in g else np.nan for c in CLS]
        viol[ci[r["cid"]], mi[r["mix"]]] = bool(r["viol"])
    print(len(cids), "configurations x", len(mixes), "mixes; missing cells", int(np.isnan(L[:, :, 2]).sum()))
    TH = np.array([M.SLA[c][0] for c in CLS]); V = np.array([M.SLA[c][1] for c in CLS])
    Lz = np.nan_to_num(L, nan=0.0)                                  # absent class: no miss, no threshold hit
    thr = ((Lz > TH) * V).sum(2)                                    # config x mix threshold part
    kp = np.array([c in KP for c in CLS]); lin = (Lz * kp).sum(2)   # config x mix linear part (total miss over K')
    tot_kp_mean = lin.mean(1)                                       # mean total K' miss per config
    rows = []
    for b in BETAS:
        P = thr + b * lin; mean = P.mean(1); k = int(np.argmin(mean))
        order = np.argsort(mean)
        cls_mean = np.nanmean(L[k], 0)
        row = dict(beta=b, best_config=cids[k], mean_penalty=round(float(mean[k]), 3), threshold_part=round(float(thr[k].mean()), 3), linear_part=round(float(b * lin[k].mean()), 3),
                   **{f"miss_{c}": round(float(cls_mean[i]), 2) for i, c in enumerate(CLS)},
                   total_miss_Kprime=round(float(tot_kp_mean[k]), 2), min_total_miss_any_config=round(float(tot_kp_mean.min()), 2), config_with_min_total_miss=cids[int(np.argmin(tot_kp_mean))],
                   penalty_of_min_total_miss_config=round(float(mean[int(np.argmin(tot_kp_mean))]), 3),
                   hard_violation_mixes=int(viol[k].sum()), runner_up=cids[order[1]], runner_up_penalty=round(float(mean[order[1]]), 3),
                   is_bss=cids[k] == "1pf|OHOL|WFQ-pdb|FIFO|late|none")
        rows.append(row); print(row)
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
