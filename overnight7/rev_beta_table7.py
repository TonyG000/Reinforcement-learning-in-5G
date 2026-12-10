#!/usr/bin/env python3
"""Revision task 1 (5 Nov 18:45): beta sensitivity with retraining. For every beta that has trained runs in the checkpoint
cache (rev_conv_eval7.py), each run's checkpoint is selected by the paper's rule (lowest mean penalty on the four
selection ramps, scored at that beta, among checkpoints up to 300k decisions) and the seed means of RL-PCF and RL-UPF are
compared with the fixed configuration and the threshold rule at the same beta on the same ramps (fixed and rule ramps from
results/rev_nov5/sim_ramps_groups.json). Paired block bootstrap (3 windows, 2000 resamples) of the per-window seed-mean
difference UPF minus PCF, pooled over the four distributions. A second table re-scores the beta-0.2 policies at the other
betas (task 1a style) for contrast. Outputs results/rev_nov5/beta_sensitivity.{csv,md}. Usage: python3 overnight7/rev_beta_table7.py [dqn|ppo]"""
import csv
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import overnight7.multi as M                                       # noqa: E402
import summary7 as S                                               # noqa: E402

OUT = os.path.join(ROOT, "results", "rev_nov5")
CACHE = os.path.join(OUT, "conv", "eval_cache.json")
DISTS = ["balanced", "gaming-heavy", "video-heavy", "voice-video"]
CLS = ["ptt", "voice", "gaming", "cvideo", "bvideo", "tcp", "igame", "be"]
BETAS_SCORE = [0.0, 0.05, 0.1, 0.2, 0.5, 1.0]
XMAX = 300_000
V = np.array([M.SLA[c][1] if c in M.SLA else 0.0 for c in CLS]); TH = np.array([M.SLA[c][0] if c in M.SLA else np.inf for c in CLS])
KP = np.array([c in M.SCORED for c in CLS], float)


def pen_arr(lol, beta):
    """lol: windows x classes (None -> class absent, treated as 0 lol); returns per-window penalty"""
    a = np.array([[x if x is not None else 0.0 for x in row] for row in lol], float)
    return (a > TH) @ V + beta * (a @ KP)


def baselines():
    raw = json.load(open(os.path.join(OUT, "sim_ramps_groups.json")))
    B = {}
    for r in raw:
        if r["name"] in ("best single safe (fixed)", "threshold rule"):
            key = "fixed" if "fixed" in r["name"] else "rule"
            B[key, r["dist"]] = [[x["groups"].get(c, {}).get("lol_pct") for c in CLS] for x in r["recs"]]
    return B


def select(cache, algo, beta_train, beta_score):
    """per (agent, seed): the checkpoint with the lowest mean ramp penalty at beta_score (steps <= XMAX)"""
    best = {}
    for v in cache.values():
        if v["algo"] != algo or abs(v["beta"] - beta_train) > 1e-9 or v["steps"] > XMAX or v.get("variant"):
            continue
        m = np.mean([pen_arr(v["dists"][d]["lol"], beta_score).mean() for d in DISTS])
        k = (v["agent"], v["seed"])
        if k not in best or m < best[k][0]:
            best[k] = (m, v)
    return best


def table(cache, B, algo, beta_train, beta_score, rows, L, kind):
    sel = select(cache, algo, beta_train, beta_score)
    if not sel:
        return
    up = [v for (ag, s), (_, v) in sorted(sel.items()) if ag == "upf"]; pc = [v for (ag, s), (_, v) in sorted(sel.items()) if ag == "pcf"]
    if not up or not pc:
        return
    def per_dist(vs, d):
        return np.mean([pen_arr(v["dists"][d]["lol"], beta_score) for v in vs], axis=0)
    m = {"fixed": np.mean([pen_arr(B["fixed", d], beta_score).mean() for d in DISTS]), "rule": np.mean([pen_arr(B["rule", d], beta_score).mean() for d in DISTS]),
         "RL-PCF": np.mean([per_dist(pc, d).mean() for d in DISTS]), "RL-UPF": np.mean([per_dist(up, d).mean() for d in DISTS])}
    diffs = [per_dist(up, d) - per_dist(pc, d) for d in DISTS]
    for d, dd in zip(DISTS, diffs):
        lo, hi = S.block_boot(dd)
        rows.append(dict(kind=kind, algorithm=algo.upper(), beta_train=beta_train, beta_score=beta_score, distribution=d, fixed=pen_arr(B["fixed", d], beta_score).mean(), rule=pen_arr(B["rule", d], beta_score).mean(),
                         rl_pcf=per_dist(pc, d).mean(), rl_upf=per_dist(up, d).mean(), upf_minus_pcf=dd.mean(), ci_lo=lo, ci_hi=hi, n_windows=len(dd)))
    allp = np.concatenate(diffs); lo, hi = S.block_boot(allp)
    red = (m["RL-UPF"] - m["RL-PCF"]) / m["RL-PCF"] * 100
    rank = " > ".join(k for k in sorted(m, key=m.get))
    rows.append(dict(kind=kind, algorithm=algo.upper(), beta_train=beta_train, beta_score=beta_score, distribution="mean of four", fixed=m["fixed"], rule=m["rule"], rl_pcf=m["RL-PCF"], rl_upf=m["RL-UPF"],
                     upf_minus_pcf=allp.mean(), ci_lo=lo, ci_hi=hi, n_windows=len(allp), reduction_pct=red,
                     pcf_checkpoints=";".join(f"s{v['seed']}@{v['steps']}" for v in pc), upf_checkpoints=";".join(f"s{v['seed']}@{v['steps']}" for v in up)))
    L.append(f"| {beta_train:g} | {beta_score:g} | {m['fixed']:.1f} | {m['rule']:.1f} | {m['RL-PCF']:.1f} | {m['RL-UPF']:.1f} | {allp.mean():+.1f} [{lo:+.1f}, {hi:+.1f}] | {red:+.0f} % | {rank} | "
             + ", ".join(f"{np.mean([pen_arr(v['dists'][d]['lol'], beta_score).mean() for d in DISTS]):.1f}" for v in pc) + " | " + ", ".join(f"{np.mean([pen_arr(v['dists'][d]['lol'], beta_score).mean() for d in DISTS]):.1f}" for v in up)
             + " | " + ", ".join(f"{v['steps'] // 1000}k" for v in pc) + " | " + ", ".join(f"{v['steps'] // 1000}k" for v in up) + " |")


def main(algo="dqn"):
    cache = json.load(open(CACHE)); B = baselines()
    betas_train = sorted({v["beta"] for v in cache.values() if v["algo"] == algo and not v.get("variant")})
    rows, L = [], [f"# Beta sensitivity with retraining ({algo.upper()}; selection ramps of the four testbed distributions; penalty per 10-s window, lower is better)", "",
                   "P(beta) = sum_k V_k 1[m_k > theta_k] + beta sum_{k in K'} m_k. Learner rows: three seeds trained at beta_train, each run's checkpoint selected by the lowest mean ramp penalty at beta_score (checkpoints up to 300k decisions), seed means. Fixed = best single configuration, rule = sweep-derived threshold rule, both scored at beta_score on the same ramps. UPF minus PCF: paired block bootstrap (3 windows, 2000 resamples), pooled over the four distributions. Checkpoint decisions are listed per seed.", "",
                   "## Policies trained at the beta they are scored at (task 1b)", "",
                   "| beta trained | beta scored | fixed | rule | RL-PCF | RL-UPF | UPF minus PCF [95 % CI] | reduction | ranking (best first) | per seed RL-PCF | per seed RL-UPF | PCF checkpoints | UPF checkpoints |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for b in betas_train:
        table(cache, B, algo, b, b, rows, L, "retrained")
    L += ["", "## Policies trained at beta 0.2, re-scored at other betas (task 1a style, for contrast; checkpoint selected at the scored beta)", "",
          "| beta trained | beta scored | fixed | rule | RL-PCF | RL-UPF | UPF minus PCF [95 % CI] | reduction | ranking (best first) | per seed RL-PCF | per seed RL-UPF | PCF checkpoints | UPF checkpoints |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for bs in BETAS_SCORE:
        table(cache, B, algo, 0.2, bs, rows, L, "rescored_from_0.2")
    fp = os.path.join(OUT, f"beta_sensitivity{'' if algo == 'dqn' else '_' + algo}.csv")
    keys = ["kind", "algorithm", "beta_train", "beta_score", "distribution", "fixed", "rule", "rl_pcf", "rl_upf", "upf_minus_pcf", "ci_lo", "ci_hi", "n_windows", "reduction_pct", "pcf_checkpoints", "upf_checkpoints"]
    with open(fp, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.3f}" if isinstance(v, float) else v) for k, v in r.items()})
    open(fp[:-4] + ".md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "dqn")
