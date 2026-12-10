#!/usr/bin/env python3
"""Step 0.3: retrain the route 4 direct-method policy on heuristic logs rescored with score6 (copied from
overnight4.route4; results/v4 is not touched). epsilon 0.05, N 10 000, seed 0, loggers = R0..R4, strict priority, best
single safe, PCF-reach strict (no nearest neighbour), F = results/v6/family_v6.json. Output results/v6/route4/dm_v6.pkl,
logs_v6.json. Usage: python3 overnight6/route4_v6.py"""
import json
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import overnight.sla as sla                                        # noqa: E402
import overnight4.gen4 as G4                                       # noqa: E402
import overnight4.rules4 as R4                                     # noqa: E402
import overnight4.route4 as RT4                                    # noqa: E402
import overnight6.score6 as S6                                     # noqa: E402

V6 = S6.V6
OUT = os.path.join(V6, "route4")
SETUPS = sla.all_setups()
IDX = {c: i for i, c in enumerate(SETUPS)}


def main(eps=0.05, N=10000, seed=0):
    os.makedirs(OUT, exist_ok=True)
    J = G4.register_all()
    Mt, descr = S6.training_tables(J)
    mixes = sorted(Mt)
    raw = {}
    for p in ("trainU", "curr"):
        if J.get(p):
            R, _ = S6.load_runs6(os.path.join(S6.V4, p))
            raw.update({k: R[k] for k in J[p] if k in R})
    F = json.load(open(os.path.join(V6, "family_v6.json")))["F"]
    rs = json.load(open(os.path.join(S6.V4, "rstar.json")))
    hs = {n: f for n, f in R4.NONLEARNED.items() if f is not None and n != "shared queue"}
    hs["R4"] = R4.r4(rs["r4_a"], rs["r4_b"])
    bss = S6.best_single_safe(Mt, mixes)
    hs["best single safe"] = lambda vg, vs, h, c=bss: c
    pcf = max(sla.PCF_STRICT, key=lambda c: float(np.mean([Mt[k][c]["s6"] for k in mixes])))
    hs["PCF-reach strict"] = lambda vg, vs, h, c=pcf: c
    names = list(hs)
    st = json.load(open(G4.STATES))
    rng = np.random.default_rng([seed, int(eps * 100), N, 6])
    logs = []
    while len(logs) < N:
        k = mixes[int(rng.integers(len(mixes)))]
        states = [o for sd in st[k].values() for o in sd]
        o = np.array(states[int(rng.integers(len(states)))])
        hname = names[int(rng.integers(len(names)))]
        c = hs[hname](*R4.feats(descr[k]))
        prop = (1 - eps) * sum(1 for n in names if hs[n](*R4.feats(descr[k])) == c) / len(names) + (eps / len(F) if c in F else 0.0)
        if rng.random() < eps:
            c = F[int(rng.integers(len(F)))]
            prop = eps / len(F) + (1 - eps) * sum(1 for n in names if hs[n](*R4.feats(descr[k])) == c) / len(names)
        runs = raw[k][c]
        rep = list(runs)[int(rng.integers(len(runs)))]
        logs.append(dict(state=[float(x) for x in o], setup=c, score=float(runs[rep]["s6"]), prop=float(max(prop, 1e-3)), mix=k, heuristic=hname, regime=S6.regime6(descr[k]["vg_ach"]), seed=int(rep)))
    json.dump(logs, open(os.path.join(OUT, "logs_v6.json"), "w"))
    from sklearn.ensemble import HistGradientBoostingRegressor
    from sklearn.preprocessing import StandardScaler
    Z = np.array([list(l["state"]) + RT4.setup_feats(l["setup"]) for l in logs])
    sc = np.array([l["score"] for l in logs])
    sz = StandardScaler().fit(Z)
    dm = HistGradientBoostingRegressor(max_iter=200, random_state=seed).fit(sz.transform(Z), sc)
    pol = RT4.LogPolicy("dm", dm, sz, F)
    pickle.dump(pol, open(os.path.join(OUT, "dm_v6.pkl"), "wb"))
    # sanity on training mixes: argmax inside F vs the table best inside F (score6)
    gaps = []
    for k in mixes[:60]:
        states = [o for sd in st[k].values() for o in sd][:20]
        picks = pol.pick(states)
        best_f = max(Mt[k][c]["s6"] for c in F)
        gaps.append(float(np.mean([best_f - Mt[k][c]["s6"] for c in picks])))
    json.dump(dict(eps=eps, N=N, seed=seed, loggers=names, F=F, best_single_safe=bss, pcf_strict_pick=pcf, train_gap_within_F_first60=float(np.mean(gaps))), open(os.path.join(OUT, "dm_v6.json"), "w"), indent=1)
    print("dm_v6 saved; mean gap within F on 60 training mixes:", round(float(np.mean(gaps)), 3))


if __name__ == "__main__":
    main()
