#!/usr/bin/env python3
"""The RL counterpart of Table 5 of the 7 Oct report (14 Oct 2026): per traffic type, what the agent chooses and what it
gets, next to the best configuration in hindsight, the best single safe configuration, and the 7 Oct recommendation.
Simulator, 12 test mixes x seeds 1-10 (phase2b/eval_exhaustive.csv.gz). Agents: phase2d (live-style observations) and
phase2c, shielded, seed 0; picks = the greedy pick on the exact descriptor (train_s0_shield.csv.done).
Traffic types: light (voice + gaming <= 0.6 of the link), gaming near capacity (0.8-0.95), overload (> 1), one flow above
its guarantee. Output results/pktsched/phase2d/rl_table.json + markdown on stdout."""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ps_theory"))
import space as X                                                  # noqa: E402
import ps_study3 as S                                              # noqa: E402
import phase2b as B                                                # noqa: E402
import phase2_eval as PE                                           # noqa: E402
import t5                                                          # noqa: E402

R = os.path.join(S.P.ROOT, "results", "pktsched")
V3REC = "4pc.JSQB-flow|OHOL|WFQ-gbr|FIFO|tail|none"
TYPES = [("light: voice and gaming at or below 0.6 of the link", ["p2-v4-g8-0.30", "p2-v4-g8-0.60", "p2-v8-g2-0.25", "p2-v12-g6-0.60", "p2-v14-g4-0.45"]),
         ("gaming near capacity: 0.8-0.95 of the link", ["p2-v4-g8-0.80", "p2-v4-g8-0.90", "p2-v4-g8-0.95", "p2-v12-g6-0.80"]),
         ("overload: gaming above the link rate (1.05)", ["p2-v4-g8-1.05"]),
         ("one gaming flow above its guarantee (2x, 4x)", ["p2-v4-g8-0.80-h2", "p2-v10-g8-0.85-h4"])]


def main():
    keys = B.test_keys()
    PE.REPS = list(range(1, 11))
    D = PE.load(os.path.join(R, "phase2b", "eval_exhaustive.csv.gz"))
    allc = [c for c in X.all_cids_v4() if all(c in D[k] and len(D[k][c]) == 10 for k in keys)]
    orc = {k: sorted(((c, PE.summ(D[k][c])) for c in allc), key=lambda x: PE.key(x[1]))[0][0] for k in keys}
    fixed_key = lambda c: (sum(PE.summ(D[k][c])["fail"] for k in keys), float(np.mean([PE.summ(D[k][c])["score"] for k in keys])))
    best_single_safe = min([c for c in allc if all(t5.check(c, k)[0] for k in keys)], key=fixed_key)
    pol = {"best configuration per mix (hindsight)": orc, "best single safe configuration": {k: best_single_safe for k in keys},
           "7 Oct recommendation": {k: V3REC for k in keys}, "baseline, strict priority": {k: S.BASELINE for k in keys}}
    for tag, d in (("agent (phase 2d, live-style observations) + shield s0", "phase2d"), ("agent (phase 2c) + shield s0", "phase2c")):
        j = json.load(open(os.path.join(R, d, "train_s0_shield.csv.done")))
        pol[tag] = {k: t5.shield_or_flag(c, k)[0] for k, c in j["test_picks"].items()}
    out = []
    for tname, ks in TYPES:
        for name, P_ in pol.items():
            rows = [dict(mix=k, cfg=P_[k], **PE.summ(D[k][P_[k]])) for k in ks]
            reg = [PE.summ(D[k][P_[k]])["score"] - PE.summ(D[k][orc[k]])["score"] for k in ks]
            out.append(dict(type=tname, policy=name, configs=sorted({r["cfg"] for r in rows}), per_mix={r["mix"]: r["cfg"] for r in rows},
                            voice=float(np.mean([r["voice"] for r in rows])), gaming=float(np.mean([r["gaming"] for r in rows])),
                            be=float(np.mean([r["be"] for r in rows])), be_off=float(np.mean([r["be_off"] for r in rows])),
                            fail_runs=int(sum(r["fail_reps"] for r in rows)), runs=10 * len(ks), regret=float(np.mean(reg))))
    json.dump(dict(method=__doc__, types=TYPES, rows=out), open(os.path.join(R, "phase2d", "rl_table.json"), "w"), indent=1)
    for tname, _ in TYPES:
        print("\n###", tname)
        print("| policy | configuration(s) | voice misses % | gaming misses % | best-effort got / offered Mbit/s | gate failures | above best per mix (pp) |\n|---|---|---|---|---|---|---|")
        for r in out:
            if r["type"] == tname:
                print(f"| {r['policy']} | {'; '.join(f'`{c}`' for c in r['configs'])} | {r['voice']:.2f} | {r['gaming']:.2f} | {r['be']:.2f} / {r['be_off']:.2f} | {r['fail_runs']} of {r['runs']} | {r['regret']:+.2f} |")
    for name in ("agent (phase 2d, live-style observations) + shield s0", "best configuration per mix (hindsight)"):
        print("\n", name)
        for r in out:
            if r["policy"] == name:
                for k, c in r["per_mix"].items():
                    print(f"  {k:20s} {c:45s} {S.full_name(c)}")


if __name__ == "__main__":
    main()
