#!/usr/bin/env python3
"""Live-style evaluation in the simulator (14 Oct 2026). Every agent is run as the live controller runs it: on each test
mix and test seed (1-10) it observes the live-style observation every 10 s (obs_samples.json, traffic since the session
change), picks a configuration (through the shield for shielded agents), and a change is applied only after CONFIRM equal
picks in a row (the first pick of a period is applied at once). Each 10-s interval is scored with the exhaustive table
of the running configuration on that mix and seed (eval_exhaustive.csv.gz); switching losses are not simulated.
Also: the same agents on the exact nominal descriptor (what phase 2c evaluated), and the fixed references.
Usage: phase2d_eval.py <eval table> <agent dir> [<agent dir> ...]  -> printed table + <first agent dir>/phase2d_eval.json"""
import glob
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

CONFIRM = 2
OBS = json.load(open(os.path.join(S.P.ROOT, "results", "pktsched", "phase2d", "obs_samples.json")))
REPS = list(range(1, 11))


def load_model(path):
    from stable_baselines3 import PPO
    return PPO.load(path, device="cpu")


def act(model, obs):
    import torch
    with torch.no_grad():
        a = model.policy.get_distribution(torch.as_tensor(np.array(obs, dtype=np.float32))).mode().cpu().numpy()
    return [X.to_cid_v4(x) for x in a]


def run_policy(pick_series, D, k, orc):
    """pick_series[seed] = list of picks per 10-s decision -> per-seed score, regret, fails, switches"""
    out = []
    for i, s in enumerate(REPS):
        picks = pick_series[i]
        cur, pend, sw, run = picks[0], [None, 0], 0, []
        for c in picks:
            if c != cur:
                pend = [c, pend[1] + 1] if pend[0] == c else [c, 1]
                if pend[1] >= CONFIRM:
                    cur, pend, sw = c, [None, 0], sw + 1
            else:
                pend = [None, 0]
            run.append(cur)
        sc = float(np.mean([D[k][c][s]["score"] for c in run]))
        fail = float(np.mean([D[k][c][s]["fail"] for c in run]))
        out.append(dict(score=sc, regret=sc - D[k][orc][s]["score"], fail_time=fail, switches=sw, configs=sorted(set(run))))
    return out


def main(table, *dirs):
    keys = B.test_keys()
    D = PE.load(table)
    allc = [c for c in X.all_cids_v4() if all(c in D[k] and len(D[k][c]) == len(REPS) for k in keys)]
    orc = {k: sorted(((c, PE.summ(D[k][c])) for c in allc), key=lambda x: PE.key(x[1]))[0][0] for k in keys}
    res = {}
    for d in dirs:
        for zp in sorted(glob.glob(os.path.join(d, "ppo_s*.zip"))):
            tag = os.path.basename(d) + ":" + os.path.basename(zp)[4:-4]
            shield = "shield" in zp
            m = load_model(zp)
            live, exact = [], []
            for k in keys:
                ser = OBS["samples"][k]
                flat = act(m, [o for se in ser for o in se])
                n = len(ser[0])
                raw = [flat[i * n:(i + 1) * n] for i in range(len(ser))]
                ps = [[t5.shield_or_flag(c, k)[0] if shield else c for c in se] for se in raw]
                live.append(run_policy(ps, D, k, orc[k]))
                ce = act(m, [X.descriptor(k)])[0]
                ce = t5.shield_or_flag(ce, k)[0] if shield else ce
                exact.append(run_policy([[ce] * n] * len(REPS), D, k, orc[k]))
            res[tag] = {}
            for name, L in (("live-style", live), ("exact descriptor", exact)):
                xs = [x for per in L for x in per]
                res[tag][name] = dict(score=float(np.mean([x["score"] for x in xs])), regret=float(np.mean([x["regret"] for x in xs])),
                                      fail_time_pct=100 * float(np.mean([x["fail_time"] for x in xs])),
                                      switches_per_period=float(np.mean([x["switches"] for x in xs])),
                                      per_mix_regret=[float(np.mean([x["regret"] for x in per])) for per in L])
            r1, r2 = res[tag]["live-style"], res[tag]["exact descriptor"]
            print(f"{tag:32s} live-style regret {r1['regret']:+6.2f} gate-fail time {r1['fail_time_pct']:5.2f} % switches/period {r1['switches_per_period']:.2f}"
                  f" | exact regret {r2['regret']:+6.2f} fail {r2['fail_time_pct']:5.2f} %", flush=True)
    json.dump(dict(method=__doc__, table=table, results=res, oracle=orc), open(os.path.join(dirs[0], "phase2d_eval.json"), "w"), indent=1)


if __name__ == "__main__":
    main(*sys.argv[1:])
