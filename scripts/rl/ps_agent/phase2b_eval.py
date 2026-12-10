#!/usr/bin/env python3
"""Evaluation of the phase-2b agents (792-configuration space, testbed-sized mixes) on the 12 test epochs, seeds 1-10, in
the simulator. The per-epoch best is EXHAUSTIVE over all 792 configurations (no candidate set). Policies: baseline; v3
one-setting-for-all; best single configuration in hindsight; best single safe one; per-epoch best (oracle) and best safe;
the agents without and with the shield (3 training seeds each). Usage: phase2b_eval.py run [procs] | report"""
import csv
import glob
import gzip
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
import ps_study3 as S                                              # noqa: E402
import ps_study3_an as A                                           # noqa: E402
import phase2b as B                                                # noqa: E402
import phase2_eval as PE                                           # noqa: E402
import t5                                                          # noqa: E402

OUT = B.OUT
PATH = os.environ.get("EVAL_PATH", os.path.join(OUT, "eval_exhaustive.csv.gz"))
V3REC = "4pc.JSQB-flow|OHOL|WFQ-gbr|FIFO|tail|none"


AGENT_DIR = os.environ.get("AGENT_DIR", OUT)                      # phase 2c agents: AGENT_DIR=results/pktsched/phase2c


def picks():
    out, raw = {}, {}
    for f in sorted(glob.glob(os.path.join(AGENT_DIR, "train_s*.csv.done"))):
        j = json.load(open(f))
        tag = f"agent{'+shield' if j['shield'] else ''} s{j['seed']}"
        raw[tag] = j["test_picks"]
        out[tag] = {k: (t5.shield_or_flag(c, k)[0] if j["shield"] else c) for k, c in j["test_picks"].items()}
    return out, raw


def run(procs):
    keys = B.test_keys()
    cfgs = sorted(set(X.all_cids_v4() if "EVAL_PATH" in os.environ else X.all_cids_v3()) | {S.BASELINE, V3REC})
    PE.REPS = list(range(1, 11))
    PE.run(PATH, keys, cfgs, procs=procs, chunk=60)


def report():
    keys = B.test_keys()
    D = PE.load(PATH)
    REPS = PE.REPS
    allc = [c for c in X.all_cids_v4() if all(c in D[k] and len(D[k][c]) == len(REPS) for k in keys)]   # 528, no EDF (user, 14 Oct)
    pk, raw = picks()
    orc, sorc = {}, {}
    for k in keys:
        ranked = sorted(((c, PE.summ(D[k][c])) for c in allc), key=lambda x: PE.key(x[1]))
        orc[k] = ranked[0][0]
        sorc[k] = next(c for c, _ in ranked if t5.check(c, k)[0])

    def fixed_key(c):
        ss = [PE.summ(D[k][c]) for k in keys]
        return (sum(x["fail"] for x in ss), float(np.mean([x["score"] for x in ss])), -float(np.mean([x["be"] for x in ss])))
    best_fixed = min(allc, key=fixed_key)
    safe_all = [c for c in allc if all(t5.check(c, k)[0] for k in keys)]
    best_fixed_safe = min(safe_all, key=fixed_key)
    pol = {"baseline": {k: S.BASELINE for k in keys}, "v3 one-setting-for-all": {k: V3REC for k in keys},
           "best single configuration in hindsight": {k: best_fixed for k in keys},
           "best single safe configuration in hindsight": {k: best_fixed_safe for k in keys},
           "best configuration per epoch (oracle, exhaustive)": orc, "best safe configuration per epoch (oracle + shield)": sorc}
    pol.update(pk)
    res, agg = {}, {}
    for name, P_ in pol.items():
        rows = []
        for k in keys:
            c = P_[k]
            if c not in D[k] or len(D[k][c]) < len(REPS):
                rows.append(None)
                continue
            s_ = PE.summ(D[k][c])
            m, hw = PE.paired(D[k], orc[k], c)
            rows.append(dict(epoch=k, cfg=c, **s_, regret=m, regret_hw=hw, safe=t5.check(c, k)[0]))
        res[name] = rows
        if any(r is None for r in rows):
            continue
        d = np.array([D[r["epoch"]][r["cfg"]][s]["score"] - D[r["epoch"]][orc[r["epoch"]]][s]["score"] for r in rows for s in REPS])
        agg[name] = dict(mean_misses=float(np.mean([r["score"] for r in rows])),
                         gate_failures=int(sum(D[r["epoch"]][r["cfg"]][s]["fail"] for r in rows for s in REPS)), runs=len(rows) * len(REPS),
                         epochs_failing=sum(r["fail"] for r in rows), regret=float(d.mean()),
                         regret_hw=float(A.tcrit(len(d) - 1) * d.std(ddof=1) / math.sqrt(len(d))),
                         be=float(np.mean([r["be"] for r in rows])), unsafe_epochs=sum(not r["safe"] for r in rows),
                         distinct_configs=len({r["cfg"] for r in rows}))
    tf = {}
    for f in ([] if AGENT_DIR != OUT else sorted(glob.glob(os.path.join(OUT, "train_s*.csv")))):
        rr = list(csv.DictReader(open(f)))
        prev, nf, nr = 0, 0, 0
        for r in rr:
            n = int(r["runs"]) - prev
            prev = int(r["runs"])
            nf += round(float(r["fail_frac"]) * n)
            nr += n
        tf[os.path.basename(f)[6:-4]] = dict(failing=nf, runs=nr, last100_failing=sum(round(float(r["fail_frac"]) * 32) for r in rr[-100:]),
                                             final_reward_last50=float(np.mean([float(r["reward_mean"]) for r in rr[-50:]])),
                                             reward_first50=float(np.mean([float(r["reward_mean"]) for r in rr[:50]])))
    out = dict(epochs=keys, policies=res, aggregate=agg, train=tf, n_configs=len(allc),
               shield_interventions={t: sum(raw[t][k] != pk[t][k] for k in keys) for t in pk if "shield" in t})
    res_name = "phase2c_results.json" if AGENT_DIR != OUT else "phase2b_results.json"
    json.dump(out, open(os.path.join(AGENT_DIR, res_name), "w"), indent=1, default=float)
    for n, a in agg.items():
        print(f"{n:52s} misses {a['mean_misses']:6.2f}  vs oracle {a['regret']:+.2f} ± {a['regret_hw']:.2f}  gate failures {a['gate_failures']:3d}/120  "
              f"epochs failing {a['epochs_failing']}  distinct configs {a['distinct_configs']}  BE {a['be']:.2f}")
    print("training:", json.dumps(tf))


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(int(sys.argv[2]) if len(sys.argv) > 2 else 24)
    else:
        report()
