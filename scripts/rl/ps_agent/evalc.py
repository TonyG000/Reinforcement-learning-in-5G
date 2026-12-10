#!/usr/bin/env python3
"""compare, per traffic model and on the same seeds 1-10: the agent's final configuration (per training seed), the exhaustive
optimum, and the v3 sweep's winner. Writes results/pktsched/agent1/compare.json and compare.csv."""
import csv
import glob
import gzip
import json
import math
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import space as X                                                  # noqa: E402
import ps_study3 as S                                              # noqa: E402
import ps_study3_an as A                                           # noqa: E402

V3 = S.OUT


def load_truth(model):
    """-> D[cfg][rep] = dict(score, fail, be_mbps, be_off, voice, gaming, be_share, error)"""
    D = defaultdict(dict)
    with gzip.open(os.path.join(X.OUT, f"truth_{model}.csv.gz"), "rt") as fh:
        rows = defaultdict(dict)
        for r in csv.DictReader(fh):
            rows[(r["cfg"], int(r["rep"]))][r["group"]] = r
    for (cfg, rep), g in rows.items():
        if "error" in g:
            D[cfg][rep] = dict(score=float("nan"), fail=True, error=g["error"]["fill_median"])
            continue
        v = float(g["voice"]["miss_pct"]) if "voice" in g else 0.0
        gk = "gaming_normal" if "gaming_normal" in g else "gaming"
        gg = float(g[gk]["miss_pct"]) if gk in g else 0.0
        be = g.get("be")
        sh = float(be["be_share_median"]) if be else float("nan")
        fail = v > 1.0 or (be is not None and not math.isnan(sh) and sh < 0.05)
        D[cfg][rep] = dict(score=v + gg, fail=fail, voice=v, gaming=gg, be_mbps=float(be["thr_mbps"]) if be else 0.0,
                           be_off=float(be["offered_mbps"]) if be else 0.0, be_share=sh,
                           gaming_p95=float(g[gk]["d_p95"]) if gk in g else float("nan"))
    return D


def summ(D, cfg, reps=X.TRUTH_REPS):
    R = [D[cfg][r] for r in reps if r in D[cfg]]
    if not R:
        return None
    return dict(n=len(R), score=float(np.mean([x["score"] for x in R])), fail=any(x["fail"] for x in R),
                fail_reps=sum(x["fail"] for x in R), be_mbps=float(np.mean([x["be_mbps"] for x in R])),
                be_off=float(np.mean([x["be_off"] for x in R])), voice=float(np.mean([x.get("voice", 0) for x in R])),
                gaming=float(np.mean([x.get("gaming", 0) for x in R])))


def key(s):
    return (s is None, s["fail"] if s else True, s["score"] if s else 1e9, -(s["be_mbps"] if s else 0))


def rank_all(D):
    out = [(c, summ(D, c)) for c in D]
    return sorted(out, key=lambda x: key(x[1]))


def paired(D, a, b, field="score", reps=X.TRUTH_REPS):
    """mean(b - a), 95 % half-width, n over common reps"""
    d = [D[b][r][field] - D[a][r][field] for r in reps if r in D[a] and r in D[b]]
    d = np.array(d, float)
    d = d[~np.isnan(d)]
    n = len(d)
    if n == 0:
        return float("nan"), float("nan"), 0
    m = float(d.mean())
    hw = float(A.tcrit(n - 1) * d.std(ddof=1) / math.sqrt(n)) if n > 1 else float("inf")
    return m, hw, n


def equivalent(D, a, b):
    """a and b do not differ by the v3 rule: same gate outcome, score gap < 0.5 pp or interval covers 0, best-effort rate
    gap < 0.1 Mbit/s or interval covers 0"""
    sa, sb = summ(D, a), summ(D, b)
    if sa["fail"] != sb["fail"]:
        return False
    m, hw, n = paired(D, a, b, "score")
    if A.differs(m, hw):
        return False
    m, hw, n = paired(D, a, b, "be_mbps")
    if A.differs(m, hw, thr=0.1):
        return False
    return True


def policy_probs(model, seed, tag=""):
    """per-stage probabilities of the saved final policy at the model's descriptor (end state); None if no model"""
    path = os.path.join(X.OUT, f"ppo_{model}_s{seed}{tag}")
    if not os.path.exists(path) and not os.path.exists(path + ".zip"):
        return None
    import numpy as np
    import torch
    from stable_baselines3 import PPO
    m = PPO.load(path, device="cpu")
    obs = torch.as_tensor(np.array(X.descriptor(model), dtype=np.float32)[None])
    with torch.no_grad():
        dist = m.policy.get_distribution(obs)
    names = [X.SETUPS, X.INNERS, [o + ("-" + w if w else "") for o, w in X.OUTERS], X.ORDERS, X.DROPS, X.TBS]
    return {stage: {n: float(v) for n, v in zip(nm, d.probs[0].numpy())} for stage, d, nm in zip(X.STAGES, dist.distribution, names)}


def sweep_winner(model):
    """the v3 sweep's winner at this point = top of the v3 ranking rule over the configurations v3 simulated there"""
    Dv = defaultdict(lambda: defaultdict(dict))
    for f in ("sim_grid1.csv", "sim_grid2.csv", "sim_tbucket.csv", "sim_mix.csv"):
        p = os.path.join(V3, f)
        if not os.path.exists(p):
            continue
        for (scn, cfg), R in A.load(p).items():
            if scn == model:
                for rep, g in R.items():
                    Dv[(scn, cfg)][rep] = g
    cfgs = sorted({c for (s, c) in Dv})
    if not cfgs:
        return None, []
    ranked = A.rank(Dv, model, cfgs)
    return ranked[0][0], cfgs


def main():
    out = {}
    rows = []
    for model in X.MODELS:
        p = os.path.join(X.OUT, f"truth_{model}.csv.gz")
        if not os.path.exists(p):
            continue
        D = load_truth(model)
        ranked = rank_all(D)
        best, sb = ranked[0]
        n_pass = sum(1 for c, s in ranked if s and not s["fail"])
        n_err = sum(1 for c in D if any("error" in x for x in D[c].values()))
        top_eq = [c for c, s in ranked[:400] if s and not s["fail"] and equivalent(D, best, c)]
        sw, sw_cfgs = sweep_winner(model)
        agents = []
        import re
        for f in sorted(glob.glob(os.path.join(X.OUT, f"train_{model}_s*.csv.done"))):
            mm = re.search(r"_s(\d+)(.*)\.csv\.done$", os.path.basename(f))
            variant = mm.group(2) if mm else ""
            j = json.load(open(f))
            j["variant"] = variant
            c = j["final_cid"]
            s = summ(D, c)
            # post-hoc convergence: the greedy pick after each update, judged by its true quality (equivalent to the optimum?)
            picks = [r["greedy_cid"] for r in csv.DictReader(open(f[:-5]))]
            eqs = [bool(pc in D and not summ(D, pc)["fail"] and equivalent(D, best, pc)) for pc in picks]
            last25 = eqs[-25:]
            first_ok = next((i + 1 for i in range(len(eqs)) if all(eqs[i:])), None)
            j["optimal"] = all(last25) and len(last25) == 25
            j["settle_update"] = first_ok
            j["last25_equivalent"] = sum(last25)
            # stability of pick quality: the last 25 picks all within 0.5 pp of the final pick's score and same gate outcome
            fs = summ(D, c)
            qs = [summ(D, pc) for pc in picks[-25:]]
            j["converged"] = len(qs) == 25 and all(q and q["fail"] == fs["fail"] and abs(q["score"] - fs["score"]) < 0.5 for q in qs)
            j["plateau_update"] = next((i + 1 for i in range(len(picks)) if all(
                (summ(D, pc) or {}).get("fail") == fs["fail"] and abs((summ(D, pc) or {"score": 1e9})["score"] - fs["score"]) < 0.5
                for pc in picks[i:])), None)
            m, hw, n = paired(D, best, c, "score")
            mb, hwb, _ = paired(D, best, c, "be_mbps")
            rank_pos = next(i for i, (cc, _) in enumerate(ranked) if cc == c) + 1
            agents.append(dict(seed=j["seed"], variant=variant, cid=c, converged=j["converged"], plateau_update=j["plateau_update"], optimal=j["optimal"],
                               settle_update=j["settle_update"], policy=policy_probs(model, j["seed"], variant),
                               last25_equivalent=j["last25_equivalent"], updates=j["updates"], runs=j["timesteps"],
                               seconds=j["seconds"], summary=s, rank=rank_pos, regret_pp=m, regret_hw=hw,
                               be_gap_mbps=mb, be_gap_hw=hwb, equivalent_to_optimum=equivalent(D, best, c),
                               equivalent_to_sweep=(equivalent(D, sw, c) if sw else None)))
            rows.append([model, j["seed"], c, j["converged"], j["updates"], j["timesteps"], s["fail"], f"{s['score']:.3f}",
                         f"{s['be_mbps']:.3f}", rank_pos, f"{m:+.3f} ± {hw:.3f}", agents[-1]["equivalent_to_optimum"],
                         agents[-1]["equivalent_to_sweep"]])
        variants = [a for a in agents if a["variant"]]
        agents = [a for a in agents if not a["variant"]]
        rows = [r for r in rows if not (r[0] == model and r[1] in [a["seed"] for a in variants] and r[2] in [a["cid"] for a in variants] and r[2] not in [a["cid"] for a in agents])]
        swi = None
        if sw:
            m, hw, n = paired(D, best, sw, "score")
            swi = dict(cid=sw, summary=summ(D, sw), regret_pp=m, regret_hw=hw, equivalent_to_optimum=equivalent(D, best, sw),
                       n_sweep_cfgs=len(sw_cfgs),
                       rank=next(i for i, (cc, _) in enumerate(ranked) if cc == sw) + 1)
        out[model] = dict(n_cfgs=len(D), n_pass=n_pass, n_error=n_err, optimum=dict(cid=best, summary=sb),
                          n_equivalent_to_optimum=len(top_eq), equivalent_set=top_eq[:50], sweep=swi, agents=agents, variants=variants,
                          baseline=dict(cid=S.BASELINE, summary=summ(D, S.BASELINE),
                                        rank=next(i for i, (cc, _) in enumerate(ranked) if cc == S.BASELINE) + 1),
                          top10=[(c, s["score"], s["fail"], s["be_mbps"]) for c, s in ranked[:10]])
    json.dump(out, open(os.path.join(X.OUT, "compare.json"), "w"), indent=1, default=float)
    with open(os.path.join(X.OUT, "compare.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["model", "train_seed", "agent_cid", "converged", "updates", "runs", "fail", "score", "be_mbps", "rank_of_5280",
                    "regret_pp_vs_optimum", "equivalent_to_optimum", "equivalent_to_sweep"])
        w.writerows(rows)
    for m, o in out.items():
        print(m, "| optimum", o["optimum"]["cid"], f"score {o['optimum']['summary']['score']:.2f}", "| pass", o["n_pass"],
              "| equiv", o["n_equivalent_to_optimum"], "| sweep", (o["sweep"] or {}).get("cid"),
              "| agents", [(a["cid"], round(a["regret_pp"], 2), a["equivalent_to_optimum"]) for a in o["agents"]])


if __name__ == "__main__":
    main()
