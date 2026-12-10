#!/usr/bin/env python3
"""Final analyses on the 792-configuration space with the corrected simulator (truth_v3_<model>.csv.gz, seeds 1-10):
  A. per fixed traffic model (the 8 phase-1 models): exhaustive optimum, best shield-safe configuration, baseline, the v3
     recommendation, and the phase-2b agents' picks for that traffic (contextual agents, with and without the shield);
  B. T4 on this space: configurations best at every model, disjoint best sets (witnesses).
Output results/pktsched/theory/v3_analysis.json"""
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ps_agent"))
import ps_study3 as S                                              # noqa: E402
import space as X                                                  # noqa: E402
import evalc as E                                                  # noqa: E402
import t5                                                          # noqa: E402
import t5_v3                                                       # noqa: E402

V3REC = "4pc.JSQB-flow|OHOL|WFQ-gbr|FIFO|tail|none"
OUT = os.path.join(S.P.ROOT, "results", "pktsched", "theory")


def agent_picks(models):
    """greedy pick of each saved phase-2b policy for each fixed model's traffic descriptor (shielded agents: shielded)"""
    import torch
    from stable_baselines3 import PPO
    out = {}
    for f in sorted(glob.glob(os.path.join(S.P.ROOT, "results", "pktsched", "phase2c", "ppo_s*"))):
        tag = os.path.basename(f).replace("ppo_", "").replace(".zip", "")
        m = PPO.load(f, device="cpu")
        obs = torch.as_tensor(np.array([X.descriptor(k) for k in models], dtype=np.float32))
        with torch.no_grad():
            acts = m.policy.get_distribution(obs).mode().cpu().numpy()
        picks = {}
        for k, a in zip(models, acts):
            c = X.to_cid_v4(a)
            picks[k] = t5.shield_or_flag(c, k)[0] if "shield" in tag else c
        out["agent" + ("+shield " if "shield" in tag else " ") + tag.split("_")[0]] = picks
    return out


def main():
    global V4
    V4 = set(X.all_cids_v4())
    res, best_sets, Ds = {}, {}, {}
    models = X.MODELS
    ag = agent_picks(models)
    for m in models:
        D = t5_v3.load_v3(m)
        D = {c: v for c, v in D.items() if c in V4}                 # the 528-configuration space (no EDF)
        Ds[m] = D
        ranked = sorted(((c, E.summ(D, c)) for c in D), key=lambda x: E.key(x[1]))
        best, sb = ranked[0]
        eq = [c for c, s in ranked if not s["fail"] and E.equivalent(D, best, c)]
        best_sets[m] = set(eq)
        safe = [(c, s) for c, s in ranked if t5.check(c, m)[0]]
        rows = {}

        def add(role, c):
            s = E.summ(D, c)
            mm, hw, n = E.paired(D, best, c, "score")
            rows[role] = dict(cfg=c, score=s["score"], fail=s["fail"], be=s["be_mbps"], be_off=s["be_off"], regret=mm, hw=hw,
                              equivalent=E.equivalent(D, best, c), safe=t5.check(c, m)[0],
                              rank=next(i for i, (cc, _) in enumerate(ranked) if cc == c) + 1)
        add("exhaustive optimum", best)
        add("best shield-safe", safe[0][0])
        add("baseline", S.BASELINE)
        add("v3 recommendation", V3REC)
        for tag, pk in ag.items():
            add(tag, pk[m])
        res[m] = dict(n_equivalent=len(eq), rows=rows)
    models_ = list(best_sets)
    pairs = [(a, b) for i, a in enumerate(models_) for b in models_[i + 1:] if not (best_sets[a] & best_sets[b])]
    common = set.intersection(*best_sets.values())
    out = dict(per_model=res, t4=dict(best_everywhere=len(common), disjoint_pairs=pairs, best_set_sizes={m: len(v) for m, v in best_sets.items()}))
    json.dump(out, open(os.path.join(OUT, "v4_analysis.json"), "w"), indent=1, default=float)
    for m, r in res.items():
        print(f"\\n{m}: {r['n_equivalent']} configurations tie with the optimum")
        for role, x in r["rows"].items():
            print(f"  {role:22s} {x['cfg']:44s} misses {x['score']:6.2f} fail {x['fail']!s:5} BE {x['be']:.2f}/{x['be_off']:.2f} "
                  f"vs optimum {x['regret']:+.2f} ± {x['hw']:.2f} {'(same)' if x['equivalent'] else ''} safe {x['safe']}")
    print("\\nT4: configurations best everywhere:", len(common), "| disjoint pairs:", pairs)


if __name__ == "__main__":
    main()
