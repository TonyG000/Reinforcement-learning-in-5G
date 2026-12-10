#!/usr/bin/env python3
"""T4 — adaptation is necessary: from the exhaustive truth, the set of configurations that are best (not distinguishable
from the optimum by the v3 rule) at each traffic model; two models whose best sets are disjoint are the witnesses. Also
the price of a fixed configuration: for each model's optimum, its regret at every other model. Output
results/pktsched/theory/t4_witnesses.json"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ps_agent"))
import ps_study3 as S                                              # noqa: E402
import space as X                                                  # noqa: E402
import evalc as E                                                  # noqa: E402

OUT = os.path.join(S.P.ROOT, "results", "pktsched", "theory")


def main():
    best_sets, optimum, D_all = {}, {}, {}
    for m in X.MODELS:
        if not os.path.exists(os.path.join(X.OUT, f"truth_{m}.csv.gz")):
            continue
        D = E.load_truth(m)
        ranked = E.rank_all(D)
        best, sb = ranked[0]
        eq = [c for c, s in ranked if s and not s["fail"] and E.equivalent(D, best, c)]
        best_sets[m] = set(eq)
        optimum[m] = (best, sb)
        D_all[m] = D
        print(f"{m}: optimum {best} score {sb['score']:.2f}; {len(eq)} configurations equivalent to it", flush=True)
    models = list(best_sets)
    pairs = []
    for i, a in enumerate(models):
        for b in models[i + 1:]:
            inter = best_sets[a] & best_sets[b]
            pairs.append(dict(a=a, b=b, common=len(inter), disjoint=not inter))
    # price of fixing: regret matrix (fixed = optimum of row model, evaluated at column model)
    price = {}
    for a in models:
        ca = optimum[a][0]
        price[a] = {}
        for b in models:
            D = D_all[b]
            if ca not in D:
                price[a][b] = None
                continue
            m, hw, n = E.paired(D, optimum[b][0], ca, "score")
            s = E.summ(D, ca)
            price[a][b] = dict(regret_pp=m, hw=hw, fails=s["fail"], score=s["score"], be_mbps=s["be_mbps"])
    # a configuration best everywhere?
    common_all = set.intersection(*best_sets.values()) if best_sets else set()
    out = dict(best_set_sizes={m: len(v) for m, v in best_sets.items()}, optimum={m: v[0] for m, v in optimum.items()},
               disjoint_pairs=[p for p in pairs if p["disjoint"]], all_pairs=pairs, price_of_fixing=price,
               configurations_best_everywhere=sorted(common_all)[:20], n_best_everywhere=len(common_all))
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, "t4_witnesses.json"), "w"), indent=1, default=float)
    print("best everywhere:", len(common_all), "| disjoint pairs:", [(p["a"], p["b"]) for p in pairs if p["disjoint"]])


if __name__ == "__main__":
    main()
