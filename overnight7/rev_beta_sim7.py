#!/usr/bin/env python3
"""Revision task 1(a), simulator side (5 Nov 17:05): the checkpoint-selection ramps of the four testbed distributions
(continuous 0.6..1.4 ramp, flush on a switch, same call as fqi_eval7/pick_deeprl7) re-run once per policy with the
per-class late-or-lost percentages kept, then re-scored for beta in {0, 0.05, 0.1, 0.2, 0.5, 1.0}. Policies: the current
best checkpoints of all PPO and DQN seeds, the two frozen testbed checkpoints, the fixed configuration and the threshold
rule. Outputs: results/rev_nov5/sim_ramps_groups.json (raw), beta_sensitivity_sim.csv, beta_sensitivity_sim.md.
Usage: OMP_NUM_THREADS=1 python3 overnight7/rev_beta_sim7.py [workers]"""
import csv
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import overnight7.fqi_env as E                                     # noqa: E402
import overnight7.fqi_eval7 as FE                                  # noqa: E402
import overnight7.multi as M                                       # noqa: E402
import summary7 as S                                               # noqa: E402

OUT = os.path.join(ROOT, "results", "rev_nov5")
DISTS = ["balanced", "gaming-heavy", "video-heavy", "voice-video"]
BETAS = [0.0, 0.05, 0.1, 0.2, 0.5, 1.0]
_P = {}


CK = os.path.join(OUT, "ckpt")


def freeze():
    """copy the current best checkpoints once (the trainers overwrite the originals; DECISIONS7 34)"""
    import glob
    import shutil
    os.makedirs(CK, exist_ok=True)
    for z in sorted(glob.glob(os.path.join(M.OUT, "ppo", "*_seed?_best.zip"))) + [os.path.join(M.OUT, "ppo", f) for f in ("ppo_upf_seed1_best_testbed_1036.zip", "dqn_pcf_seed2_best_testbed.zip")]:
        if "warm" in z or not os.path.exists(z):
            continue
        dst = os.path.join(CK, os.path.basename(z))
        if not os.path.exists(dst):
            shutil.copy2(z, dst)
            js = z[:-4] + ".json"
            if os.path.exists(js):
                shutil.copy2(js, dst[:-4] + ".json")


def policies():
    import glob
    P = FE.policies()
    keep = {n: p for n, p in P.items() if n in ("best single safe (fixed)", "threshold rule")}
    pol7 = json.load(open(os.path.join(M.OUT, "policy7.json")))
    for z in sorted(glob.glob(os.path.join(CK, "*_seed?_best.zip"))):
        tag = os.path.basename(z)[:-9]; algo = tag.split("_")[0]
        keep[f"{algo.upper()} RL-{'PCF' if '_pcf_' in tag else 'UPF'} {tag.split('_')[-1]} best"] = FE.PPOPol(z, "_pcf_" in tag, algo)
        keep[list(keep)[-1]].start = pol7["bss"]
    for z, name, pcf, algo in (("ppo_upf_seed1_best_testbed_1036.zip", "PPO RL-UPF seed1 testbed", False, "ppo"), ("dqn_pcf_seed2_best_testbed.zip", "DQN RL-PCF seed2 testbed", True, "dqn")):
        fp = os.path.join(CK, z)
        if os.path.exists(fp):
            keep[name] = FE.PPOPol(fp, pcf, algo); keep[name].start = pol7["bss"]
    return keep


def job(task):
    name, dist = task
    if "P" not in _P:
        _P["P"] = policies(); FE.gen_dists()
    pol = _P["P"][name]; pol.pending = [None, 0]
    recs = E.ramp_episode(dist, pol, rep=1, cid0=pol.start)
    return name, dist, [dict(rho=r["rho"], t=r["t"], penalty=r["penalty"], flushed=r["flushed"], groups={c: dict(lol_pct=g["lol_pct"]) for c, g in r["groups"].items()}) for r in recs]


def pen(groups, beta):
    g = groups
    return sum(v for n, (thr, v) in M.SLA.items() if n in g and g[n]["lol_pct"] > thr) + beta * sum(g[n]["lol_pct"] for n in M.SCORED if n in g)


def main(workers=6):
    import multiprocessing as mp
    os.makedirs(OUT, exist_ok=True)
    freeze()
    jp = os.path.join(OUT, "sim_ramps_groups.json")
    if os.path.exists(jp):
        res = json.load(open(jp))
    else:
        names = list(policies())
        tasks = [(n, d) for n in names for d in DISTS]
        with mp.get_context("spawn").Pool(workers) as pool:
            res = pool.map(job, tasks, chunksize=1)
        res = [dict(name=n, dist=d, recs=r) for n, d, r in res]
        json.dump(res, open(jp, "w"))
    W = {(r["name"], r["dist"]): r["recs"] for r in res}
    for (n, d), recs in W.items():                                  # sanity: beta 0.2 reproduces the simulator's own penalty
        err = max(abs(pen(x["groups"], 0.2) - x["penalty"]) for x in recs if all(c in x["groups"] for c in M.SCORED))
        assert err < 1e-6, (n, d, err)
    names = sorted({n for n, _ in W})
    rows, L = [], ["# Sensitivity of the simulator result to beta (checkpoint-selection ramps of the four testbed distributions, re-scored; one ramp per policy and distribution)", "",
                   "Same penalty definition as the testbed table. Learner rows are the mean over the three seeds' current best checkpoints (the files as they stand at run time, see the checkpoint list); 'testbed' rows are the frozen checkpoints that ran on the testbed. CI = paired block bootstrap (3 windows, 2000 resamples) of the per-window seed-mean difference UPF minus PCF, pooled over the four distributions.", ""]
    for algo in ("DQN", "PPO"):
        up = [n for n in names if n.startswith(f"{algo} RL-UPF") and n.endswith("best")]
        pc = [n for n in names if n.startswith(f"{algo} RL-PCF") and n.endswith("best")]
        L += [f"## {algo} (seeds: UPF {', '.join(n.split()[2] for n in up)}; PCF {', '.join(n.split()[2] for n in pc)})", "", "| beta | fixed | rule | RL-PCF | RL-UPF | UPF minus PCF | pooled 95 % CI | reduction UPF vs PCF | ranking (best first) | per seed RL-PCF | per seed RL-UPF | testbed checkpoints (PCF / UPF) |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for beta in BETAS:
            mean_of = lambda n: np.mean([np.mean([pen(x["groups"], beta) for x in W[n, d]]) for d in DISTS])
            m = {"fixed": mean_of("best single safe (fixed)"), "rule": mean_of("threshold rule"), "RL-PCF": np.mean([mean_of(n) for n in pc]), "RL-UPF": np.mean([mean_of(n) for n in up])}
            diffs = []
            for d in DISTS:
                su = np.mean([[pen(x["groups"], beta) for x in W[n, d]] for n in up], axis=0)
                sp = np.mean([[pen(x["groups"], beta) for x in W[n, d]] for n in pc], axis=0)
                diffs.append(su - sp)
                rows.append(dict(algorithm=algo, beta=beta, distribution=d, fixed=np.mean([pen(x["groups"], beta) for x in W["best single safe (fixed)", d]]), rule=np.mean([pen(x["groups"], beta) for x in W["threshold rule", d]]), rl_pcf=sp.mean(), rl_upf=su.mean(), upf_minus_pcf=(su - sp).mean(), ci_lo=S.block_boot(su - sp)[0], ci_hi=S.block_boot(su - sp)[1], n_windows=len(su)))
            allp = np.concatenate(diffs); lo, hi = S.block_boot(allp)
            red = (m["RL-UPF"] - m["RL-PCF"]) / m["RL-PCF"] * 100
            rank = " > ".join(k for k in sorted(m, key=m.get))
            tb = [n for n in names if n.startswith(f"{algo} RL-PCF") and n.endswith("testbed")] + [n for n in names if n.startswith(f"{algo} RL-UPF") and n.endswith("testbed")]
            rows.append(dict(algorithm=algo, beta=beta, distribution="mean of four", fixed=m["fixed"], rule=m["rule"], rl_pcf=m["RL-PCF"], rl_upf=m["RL-UPF"], upf_minus_pcf=allp.mean(), ci_lo=lo, ci_hi=hi, n_windows=len(allp), reduction_pct=red))
            L.append(f"| {beta} | {m['fixed']:.1f} | {m['rule']:.1f} | {m['RL-PCF']:.1f} | {m['RL-UPF']:.1f} | {allp.mean():+.1f} | [{lo:+.1f}, {hi:+.1f}] | {red:+.0f} % | {rank} | " + ", ".join(f"{mean_of(n):.1f}" for n in pc) + " | " + ", ".join(f"{mean_of(n):.1f}" for n in up) + " | " + " / ".join(f"{mean_of(n):.1f}" for n in tb) + " |")
        L.append("")
    L += ["Checkpoints (frozen copies in results/rev_nov5/ckpt; decisions trained and held-out penalty from the matching json):", ""]
    import glob
    for z in sorted(glob.glob(os.path.join(CK, "*.zip"))):
        js = z[:-4] + ".json"
        b = json.load(open(js)) if os.path.exists(js) else {}
        L.append(f"- {os.path.basename(z)}: {b.get('steps', '?')} decisions, held-out {b.get('penalty', float('nan')):.1f}" if b else f"- {os.path.basename(z)}")
    with open(os.path.join(OUT, "beta_sensitivity_sim.csv"), "w", newline="") as f:
        keys = ["algorithm", "beta", "distribution", "fixed", "rule", "rl_pcf", "rl_upf", "upf_minus_pcf", "ci_lo", "ci_hi", "n_windows", "reduction_pct"]
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.3f}" if isinstance(v, float) else v) for k, v in r.items()})
    open(os.path.join(OUT, "beta_sensitivity_sim.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 6)
