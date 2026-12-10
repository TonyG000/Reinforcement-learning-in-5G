#!/usr/bin/env python3
"""Drop-late ablation (6 Nov 15:30): is RL-UPF's gain just 'switch tail-drop to deadline-aware dropping'?
Compares, on identical evaluations, the static configurations
  bss        = best single safe configuration, drop-late (the paper's 'fixed'):  1pf|OHOL|WFQ-pdb|FIFO|late|none
  twin       = the same configuration with tail-drop:                            1pf|OHOL|WFQ-pdb|FIFO|tail|none
  best-tail  = best static tail-drop configuration on the training mixes:        4pc.RR-flow|RR|SP|FIFO|tail|none
  best-PCF   = best static PCF-reachable configuration (tail-drop by construction): 1pc|-|SP|FIFO|tail|none
with the threshold rule and the deep RL agents (stored best checkpoints, seed means).
Evaluations: (A) simulator ramps of the four testbed distributions and (B) the 30 random distributions
(results/v7/fqi/eval7_raw_deeprl_all.json + eval7_raw_droplate.json, same ramp_episode); (C) the logged testbed runs
(110 windows per arm and distribution). Paired block bootstrap (3 windows, 2000 resamples) for RL-UPF minus each static.
Output: results/rev_nov5/droplate/ablation_droplate.{csv,md}"""
import csv
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import summary7 as S                                               # noqa: E402

FQI = os.path.join(ROOT, "results", "v7", "fqi")
FQI_EXTRA = os.path.join(ROOT, "results", "rev_nov5", "droplate_INVALID", "fqi_raw")
OUT = os.path.join(ROOT, "results", "rev_nov5", "droplate_INVALID")   # 6 Nov 16:00: experiment marked invalid by Tony
TB = ["balanced", "gaming-heavy", "video-heavy", "voice-video"]
STATIC = [("static drop-late (fixed, bss)", "best single safe (fixed)"),
          ("static tail-drop twin of bss", "fixed 1pf|OHOL|WFQ-pdb|FIFO|tail|none"),
          ("best static tail-drop", "fixed 4pc.RR-flow|RR|SP|FIFO|tail|none"),
          ("best static PCF-reach (tail-drop)", "fixed PCF-reach 1pc|-|SP|FIFO|tail|none"),
          ("static strict-priority drop-late 1pc|-|SP|FIFO|late|none (PCF-reachable if the UPF default is drop-late)", "fixed 1pc|-|SP|FIFO|late|none"),
          ("threshold rule", "threshold rule")]
RL = [("DQN RL-UPF", "DQN RL-UPF seed"), ("DQN RL-PCF", "DQN RL-PCF seed"), ("PPO RL-UPF", "PPO RL-UPF seed"), ("PPO RL-PCF", "PPO RL-PCF seed")]


def load_raw():
    W = {}
    for fn in ("eval7_raw_deeprl_all.json", "eval7_raw_droplate.json", "eval7_raw_pcflate_static_tb.json", "eval7_raw_splate_all.json"):   # 6 Nov 15:50: + the 8 static drop-late PCF configurations (testbed ramps) and SP-late on all 34
        fp = os.path.join(FQI, fn) if os.path.exists(os.path.join(FQI, fn)) else os.path.join(FQI_EXTRA, fn)
        if not os.path.exists(fp):
            continue
        for r in json.load(open(fp)):
            W[(r["name"], r["dist"])] = np.array([x[1] for x in r["recs"]], float)
    return W


def fresh_rows(W):
    """6 Nov 16:45: fresh 6 Nov DQN runs (results/rev_nov5, beta 0.2): per seed the checkpoint with the lowest mean ramp penalty
    (the selection rule), seed-mean penalty per window; variants: '' (paper's reaches) and 'pcflate' (RL-PCF with drop-late reach)"""
    cp = os.path.join(ROOT, "results", "rev_nov5", "conv", "eval_cache.json")
    if not os.path.exists(cp):
        return
    c = json.load(open(cp))
    for variant, agent, lab in (("", "upf", "DQN RL-UPF, fresh runs, best checkpoint per seed"), ("", "pcf", "DQN RL-PCF, fresh runs, best checkpoint per seed"), ("pcflate", "pcf", "DQN RL-PCF with drop-late reach, fresh runs, best checkpoint per seed")):
        best = {}
        for v in c.values():
            if v["algo"] == "dqn" or True:
                if v["algo"] != "dqn" or abs(v["beta"] - 0.2) > 1e-9 or v["agent"] != agent or v.get("variant", "") != variant or v["steps"] > 300_000:
                    continue
                if v["seed"] not in best or v["mean_penalty"] < best[v["seed"]]["mean_penalty"]:
                    best[v["seed"]] = v
        if len(best) < 3:
            continue
        for d in TB:
            W[(f"{lab} seed{0}", d)] = np.mean([np.array(v["dists"][d]["penalty"], float) for v in best.values()], axis=0)
        yield lab, f"{lab} seed", ";".join(f"s{k}@{v['steps']}" for k, v in sorted(best.items()))


def seed_mean(W, prefix, d):
    names = sorted({n for n, dd in W if n.startswith(prefix) and dd == d})
    return np.mean([W[(n, d)] for n in names], axis=0), names


def main():
    os.makedirs(OUT, exist_ok=True)
    W = load_raw()
    FRESH = list(fresh_rows(W))
    dists = sorted({d for _, d in W if not d.startswith("DQN")})
    rand = [d for d in dists if d not in TB]
    rows, L = [], ["# Drop-late ablation: RL-UPF against static deadline-aware dropping (penalty per 10-s window, lower is better)", "",
                   "The paper's 'fixed' baseline is already the best single drop-late configuration (bss = 1pf|OHOL|WFQ-pdb|FIFO|late|none). The RL-PCF reach is eight tail-drop configurations. Rows below add the tail-drop twin of bss, the best static tail-drop configuration (chosen on the 120 training mixes), and the best static PCF-reachable configuration. RL rows are seed means of the stored best checkpoints (the paper's). Paired differences: block bootstrap, 3 windows, 2000 resamples, pooled over the distributions of the table.", ""]
    for title, dd in (("A. Simulator, ramps of the four testbed distributions", TB), ("B. Simulator, ramps of the 30 random distributions", rand)):
        if not dd:
            continue
        L += [f"## {title}", "", "| policy | " + (" | ".join(dd) + " | " if dd is TB else "") + "mean | DQN RL-UPF minus this, pooled [95 % CI] | PPO RL-UPF minus this [95 % CI] | distributions where DQN RL-UPF is lower |", "|---|" + ("---|" * len(dd) if dd is TB else "") + "---|---|---|---|"]
        upf_d = {d: seed_mean(W, "DQN RL-UPF seed", d)[0] for d in dd}
        ppo_d = {d: seed_mean(W, "PPO RL-UPF seed", d)[0] for d in dd}
        for lab, key in STATIC + RL + ([(l, k) for l, k, _ in FRESH] if dd is TB else []):
            per = {}
            for d in dd:
                if key.endswith("seed"):
                    per[d] = seed_mean(W, key, d)[0]
                elif (key, d) in W:
                    per[d] = W[(key, d)]
            if len(per) < len(dd):
                L.append(f"| {lab} | not evaluated yet |"); continue
            m = {d: float(per[d].mean()) for d in dd}
            diff = np.concatenate([upf_d[d] - per[d] for d in dd]); lo, hi = S.block_boot(diff)
            diffp = np.concatenate([ppo_d[d] - per[d] for d in dd]); lo2, hi2 = S.block_boot(diffp)
            wins = sum(1 for d in dd if upf_d[d].mean() < m[d] - 1e-9)
            mean = float(np.mean(list(m.values())))
            L.append(f"| {lab} | " + (" | ".join(f"{m[d]:.1f}" for d in dd) + " | " if dd is TB else "") + f"{mean:.1f} | {diff.mean():+.1f} [{lo:+.1f}, {hi:+.1f}] | {diffp.mean():+.1f} [{lo2:+.1f}, {hi2:+.1f}] | {wins} of {len(dd)} |")
            rows.append(dict(evaluation=title[:1], policy=lab, **{f"d_{d}": round(m[d], 2) for d in (dd if dd is TB else [])}, mean=round(mean, 2), dqn_upf_minus=round(float(diff.mean()), 2), ci_lo=round(lo, 2), ci_hi=round(hi, 2), ppo_upf_minus=round(float(diffp.mean()), 2), ppo_ci_lo=round(lo2, 2), ppo_ci_hi=round(hi2, 2), dqn_upf_lower_on=wins, n_dists=len(dd)))
        L.append("")
    if FRESH:
        L += ["Fresh-run rows: checkpoints " + "; ".join(f"{l}: {ck}" for l, _, ck in FRESH), ""]
    # C. logged testbed
    R = S.load_runs()
    L += ["## C. Testbed (logged runs, 110 windows per arm and distribution; the static arm is the drop-late bss)", "", "| arm | " + " | ".join(TB) + " | mean | minus static drop-late, pooled [95 % CI] | reduction | lower on |", "|---|" + "---|" * len(TB) + "---|---|---|---|"]
    pen = lambda k, d: np.array([-w["score"] for w in S.ws_of(R[d][k][-1])])
    for lab, key in (("static drop-late (fixed)", "fixed"), ("threshold rule", "rule"), ("DQN RL-UPF", "dqn"), ("DQN RL-PCF", "dqnpcf"), ("PPO RL-UPF", "ppo"), ("PPO RL-PCF", "ppopcf")):
        m = {d: pen(key, d).mean() for d in TB}
        diff = np.concatenate([pen(key, d) - pen("fixed", d) for d in TB]); lo, hi = S.block_boot(diff)
        fm = np.mean([pen("fixed", d).mean() for d in TB]); wins = sum(1 for d in TB if m[d] < pen("fixed", d).mean() - 1e-9)
        L.append(f"| {lab} | " + " | ".join(f"{m[d]:.1f}" for d in TB) + f" | {np.mean(list(m.values())):.1f} | {diff.mean():+.1f} [{lo:+.1f}, {hi:+.1f}] | {100 * diff.mean() / fm:+.0f} % | {wins} of 4 |")
        rows.append(dict(evaluation="C", policy=lab, **{f"d_{d}": round(m[d], 2) for d in TB}, mean=round(float(np.mean(list(m.values()))), 2), dqn_upf_minus="", ci_lo=round(lo, 2), ci_hi=round(hi, 2), ppo_upf_minus="", ppo_ci_lo="", ppo_ci_hi="", dqn_upf_lower_on=wins, n_dists=4, note="diff column = this arm minus static drop-late"))
    keys = sorted({k for r in rows for k in r})
    with open(os.path.join(OUT, "ablation_droplate.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    open(os.path.join(OUT, "ablation_droplate.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
