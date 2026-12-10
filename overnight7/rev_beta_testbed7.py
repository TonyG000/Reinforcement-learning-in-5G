#!/usr/bin/env python3
"""Revision task 1(a), 5 Nov 17:00: sensitivity of the testbed result to beta, the weight of the linear late-or-lost term
in the SLA penalty, by re-scoring the logged per-window, per-class late-or-lost percentages (no new runs):
P_t(beta) = sum_k V_k 1[m_kt > theta_k] + beta sum_{k in K'} m_kt, K' = gaming, cvideo, bvideo, tcp, igame.
Arms: fixed, rule (21 Oct), DQN RL-PCF, DQN RL-UPF (main) and PPO RL-PCF, PPO RL-UPF (secondary), latest stored run per
(distribution, arm). Paired UPF-minus-PCF differences on the same windows, block bootstrap (3 windows, 2000 resamples).
Output: results/rev_nov5/beta_sensitivity_testbed.csv, beta_sensitivity_testbed.md"""
import csv
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import overnight7.multi as M                                       # noqa: E402
import summary7 as S                                               # noqa: E402

OUT = os.path.join(ROOT, "results", "rev_nov5")
DISTS = ["balanced", "gaming-heavy", "video-heavy", "voice-video"]
BETAS = [0.0, 0.05, 0.1, 0.2, 0.5, 1.0]
ARMS = {"fixed": "fixed", "rule": "rule", "dqnpcf": "DQN RL-PCF", "dqn": "DQN RL-UPF", "ppopcf": "PPO RL-PCF", "ppo": "PPO RL-UPF"}


def pen(w, beta):
    g = {c: w[c] for c in M.NAMES if c in w}
    return sum(v for n, (thr, v) in M.SLA.items() if n in g and g[n]["lol_pct"] > thr) + beta * sum(g[n]["lol_pct"] for n in M.SCORED if n in g)


def main():
    os.makedirs(OUT, exist_ok=True)
    R = S.load_runs()
    W = {}                                                          # (dist, arm) -> {t: window}
    for d in DISTS:
        for key in ARMS:
            if key in R.get(d, {}):
                W[d, key] = {w["t"]: w for w in S.ws_of(R[d][key][-1])}
    # sanity: beta = 0.2 reproduces the stored score
    err = max(abs(pen(w, 0.2) + w["score"]) for ws in W.values() for w in ws.values())
    assert err < 1e-6, err
    rows, L = [], ["# Sensitivity of the testbed result to beta (re-scored from the logged per-window, per-class late-or-lost percentages; no new runs)", "",
                   "P_t(beta) = sum_k V_k 1[m_kt > theta_k] + beta sum_{k in K'} m_kt, K' = gaming, conversational video, buffered video, TCP, interactive gaming; thresholds and V_k as in the paper. Penalty per 10-s window, lower is better, 110 windows per run; fixed and rule runs of 21 Oct, deep RL runs of 5 Nov (the latest stored run per distribution and arm). CI = paired 95 % block bootstrap (blocks of 3 windows, 2000 resamples) of the UPF-minus-PCF difference on the same windows; 'pooled' concatenates the four distributions (440 windows).", ""]
    for algo in ("DQN", "PPO"):
        ku, kp = ("dqn", "dqnpcf") if algo == "DQN" else ("ppo", "ppopcf")
        L += [f"## {algo}", "", "| beta | fixed | rule | RL-PCF | RL-UPF | UPF minus PCF, mean of four | pooled 95 % CI | reduction UPF vs PCF | ranking (best first) | per-distribution UPF minus PCF [CI] |", "|---|---|---|---|---|---|---|---|---|---|"]
        for beta in BETAS:
            means = {}
            for key in ("fixed", "rule", kp, ku):
                means[key] = np.mean([np.mean([pen(w, beta) for w in W[d, key].values()]) for d in DISTS])
            diffs, per = [], []
            for d in DISTS:
                ts = sorted(set(W[d, ku]) & set(W[d, kp]))
                dd = np.array([pen(W[d, ku][t], beta) - pen(W[d, kp][t], beta) for t in ts])
                lo, hi = S.block_boot(dd)
                diffs.append(dd); per.append(f"{d} {dd.mean():+.1f} [{lo:+.1f}, {hi:+.1f}]")
                rows.append(dict(algorithm=algo, beta=beta, distribution=d, fixed=np.mean([pen(w, beta) for w in W[d, 'fixed'].values()]), rule=np.mean([pen(w, beta) for w in W[d, 'rule'].values()]),
                                 rl_pcf=np.mean([pen(w, beta) for w in W[d, kp].values()]), rl_upf=np.mean([pen(w, beta) for w in W[d, ku].values()]), upf_minus_pcf=dd.mean(), ci_lo=lo, ci_hi=hi, n_windows=len(ts)))
            allp = np.concatenate(diffs); lo, hi = S.block_boot(allp)
            red = (means[ku] - means[kp]) / means[kp] * 100 if means[kp] else float("nan")
            rank = " > ".join(ARMS[k] for k in sorted(means, key=means.get))
            rows.append(dict(algorithm=algo, beta=beta, distribution="mean of four", fixed=means["fixed"], rule=means["rule"], rl_pcf=means[kp], rl_upf=means[ku], upf_minus_pcf=allp.mean(), ci_lo=lo, ci_hi=hi, n_windows=len(allp), reduction_pct=red))
            L.append(f"| {beta} | {means['fixed']:.1f} | {means['rule']:.1f} | {means[kp]:.1f} | {means[ku]:.1f} | {allp.mean():+.1f} | [{lo:+.1f}, {hi:+.1f}] | {red:+.0f} % | {rank} | " + "; ".join(per) + " |")
        L.append("")
    with open(os.path.join(OUT, "beta_sensitivity_testbed.csv"), "w", newline="") as f:
        keys = ["algorithm", "beta", "distribution", "fixed", "rule", "rl_pcf", "rl_upf", "upf_minus_pcf", "ci_lo", "ci_hi", "n_windows", "reduction_pct"]
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.3f}" if isinstance(v, float) else v) for k, v in r.items()})
    open(os.path.join(OUT, "beta_sensitivity_testbed.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
