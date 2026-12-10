#!/usr/bin/env python3
"""Phase 2c check (14 Oct 2026): how much per-mix adaptation the TRAINING data supports, without any learning algorithm.
Nearest-neighbour lookup: for a test mix, take the K training mixes with the closest traffic descriptor (the agent's
8-number observation) and pick the configuration with the best mean training score over them (same score as the agent's
reward: -(voice + gaming miss %) - 20 per gate failure + 0.4 x best-effort delivered fraction; training seeds 11-15), then
the T5 shield. Scored on the 12 test mixes, test seeds 1-10, exactly like phase2b_eval (oracle = exhaustive over 528).
This is a reference for the PPO agent, not a replacement: if PPO adapts less than this lookup, PPO is the problem; if
the lookup does not adapt either, the training data does not support adaptation.
Output results/pktsched/phase2c/knn_results.json"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ps_theory"))
import space as X                                                  # noqa: E402
import ps_study3_an as A                                           # noqa: E402
import phase2 as P2                                                # noqa: E402
import phase2b as B                                                # noqa: E402
import phase2_eval as PE                                           # noqa: E402
import phase2b_eval as E                                           # noqa: E402
import phase2c_train as T                                          # noqa: E402
import t5                                                          # noqa: E402


def main():
    score, fails = T.load_table()
    pool = [P2.register(*m) for m in B.train_pool()]
    pool = [k for k in pool if k in score]
    keys = B.test_keys()
    PE.REPS = list(range(1, 11))
    D = PE.load(E.PATH)
    allc = [c for c in X.all_cids_v4() if all(c in D[k] and len(D[k][c]) == 10 for k in keys)]
    orc = {k: min(allc, key=lambda c: PE.key(PE.summ(D[k][c]))) for k in keys}
    desc = {k: np.array(X.descriptor(k)) for k in pool + keys}
    out = {}
    for K in (1, 3, 5, 48):
        picks = {}
        for k in keys:
            nn = sorted(pool, key=lambda p: float(np.linalg.norm(desc[p] - desc[k])))[:K]
            c = max(X.all_cids_v4(), key=lambda c: np.mean([score[p][c] for p in nn]))
            picks[k] = t5.shield_or_flag(c, k)[0]
        rows = [dict(epoch=k, cfg=picks[k], **PE.summ(D[k][picks[k]])) for k in keys]
        d = np.array([D[k][picks[k]][s]["score"] - D[k][orc[k]][s]["score"] for k in keys for s in PE.REPS])
        out[f"nearest {K}" if K < 48 else "all 48 training mixes (one configuration)"] = dict(
            mean_misses=float(np.mean([r["score"] for r in rows])), regret=float(d.mean()),
            regret_hw=float(A.tcrit(len(d) - 1) * d.std(ddof=1) / math.sqrt(len(d))),
            gate_failures=int(sum(D[k][picks[k]][s]["fail"] for k in keys for s in PE.REPS)),
            distinct_configs=len(set(picks.values())), picks=picks)
    out["oracle mean misses"] = float(np.mean([PE.summ(D[k][orc[k]])["score"] for k in keys]))
    json.dump(out, open(os.path.join(T.OUT, "knn_results.json"), "w"), indent=1)
    for n, x in out.items():
        if isinstance(x, dict):
            print(f"{n:45s} misses {x['mean_misses']:.2f} %, regret {x['regret']:.2f} ± {x['regret_hw']:.2f} pp, gate failures {x['gate_failures']}/120, "
                  f"{x['distinct_configs']} distinct")
    print("oracle", out["oracle mean misses"])


if __name__ == "__main__":
    main()
