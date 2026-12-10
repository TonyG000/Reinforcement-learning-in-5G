#!/usr/bin/env python3
"""Surrogate and curriculum (route 2, DATA section). Surrogate = HistGradientBoostingRegressor from the nominal 8-number
state to the best non-learned rule's gap to the oracle (score points), fitted on training mixes (UNIFORM + curriculum so
far); rank correlation reported on held-out training mixes (5-fold). Curriculum round: draw 1000 T-A candidates, take
the 20 with the highest predicted gap plus 5 random ones (dedup against everything), register them as part "curr",
sweep them with the training protocol (sweep4 --full), refit. T-W: 5000 candidates from the T-A sampler (own seed),
the 70 with the highest predicted gap plus 30 uniform at random.
Usage: python3 overnight4/surrogate.py fit | round <k> | tw"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import space as X                                                  # noqa: E402
import overnight.sla as sla                                        # noqa: E402
import overnight4.gen4 as G4                                       # noqa: E402
import overnight4.rules4 as R4                                     # noqa: E402

V4 = os.path.join(ROOT, "results", "v4")
MODEL = os.path.join(V4, "surrogate.pkl")


def rule_gaps(J):
    """per training mix: oracle score (training seeds) minus the best non-learned rule's score; the rule R* is the best
    of R0..R3 and R4 (tuned here on the same training mixes) by mean training score"""
    import pickle
    parts = [p for p in ("trainU", "curr") if p in J and J[p]]
    Ms = {}
    for p in parts:
        M, _ = R4.load_table(p)
        Ms.update({k: v for k, v in M.items() if k in J[p]})
    setups = sla.all_setups()
    mixes = [k for p in parts for k in J[p] if k in Ms and len(Ms[k]) >= len(setups)]
    descr = {k: J[p][k] for p in parts for k in J[p]}
    a, b, _ = R4.tune_r4(Ms, mixes, descr)
    rules = dict(R4.NONLEARNED)
    rules.pop("best single safe setup")
    rules[f"R4 (a {a:.2f}, b {b:.1f})"] = R4.r4(a, b)
    score_of = {n: float(np.mean([Ms[k][f(*R4.feats(descr[k]))]["s20"] for k in mixes])) for n, f in rules.items()}
    rstar = max(score_of, key=score_of.get)
    f = rules[rstar]
    gaps = {k: max(Ms[k][c]["s20"] for c in setups) - Ms[k][f(*R4.feats(descr[k]))]["s20"] for k in mixes}
    pickle.dump(dict(rstar=rstar, a=a, b=b, score_of=score_of), open(os.path.join(V4, "rstar.pkl"), "wb"))
    json.dump(dict(rstar=rstar, r4_a=a, r4_b=b, training_score=score_of, n_mixes=len(mixes)), open(os.path.join(V4, "rstar.json"), "w"), indent=1)
    return gaps, rstar, mixes


def fit(J):
    import pickle
    from sklearn.ensemble import HistGradientBoostingRegressor
    from scipy.stats import spearmanr
    gaps, rstar, mixes = rule_gaps(J)
    Xs = np.array([X.descriptor(k) for k in mixes])
    y = np.array([gaps[k] for k in mixes])
    rng = np.random.default_rng(0)
    idx = rng.permutation(len(mixes))
    folds = np.array_split(idx, 5)
    pred = np.zeros(len(mixes))
    for f in folds:
        tr = np.setdiff1d(idx, f)
        m = HistGradientBoostingRegressor(max_iter=300, random_state=0).fit(Xs[tr], y[tr])
        pred[f] = m.predict(Xs[f])
    rho = float(spearmanr(pred, y).correlation)
    m = HistGradientBoostingRegressor(max_iter=300, random_state=0).fit(Xs, y)
    pickle.dump(dict(model=m, rstar=rstar, n=len(mixes), spearman_heldout=rho), open(MODEL, "wb"))
    json.dump(dict(rstar=rstar, n_mixes=len(mixes), spearman_heldout=rho, gap_mean=float(y.mean()), gap_p90=float(np.percentile(y, 90)), gap_max=float(y.max()),
                   mixes_with_gap_ge_1=int((y >= 1.0).sum())), open(os.path.join(V4, "surrogate.json"), "w"), indent=1)
    print(f"surrogate on {len(mixes)} mixes: rule {rstar}; held-out Spearman {rho:.3f}; mean gap {y.mean():.2f}, p90 {np.percentile(y, 90):.2f}, max {y.max():.2f}")
    return m


def predict(m, d):
    """predicted rule gap of a mix description (nominal state from a temporary registration)"""
    import ps_study3 as S
    key = "__tmp_pred"
    S.SCN[key] = G4.to_scn(d)
    x = np.array(X.descriptor(key))
    del S.SCN[key]
    return float(m.predict(x[None])[0])


def curriculum_round(J, k, n_top=20, n_rand=5, n_cand=1000):
    import pickle
    m = pickle.load(open(MODEL, "rb"))["model"]
    rng = np.random.default_rng(4410 + k)
    avoid = [d for p in ("trainU", "curr", "ta", "tw", "tb") for d in J.get(p, {}).values()]
    cands = []
    while len(cands) < n_cand:
        d = G4.sample_ta(rng)
        if not G4.too_close(d, avoid + cands):
            d["pred_gap"] = predict(m, d)
            cands.append(d)
    order = sorted(range(len(cands)), key=lambda i: -cands[i]["pred_gap"])
    chosen = [cands[i] for i in order[:n_top]]
    rest = [cands[i] for i in order[n_top:]]
    chosen += [rest[i] for i in rng.choice(len(rest), size=n_rand, replace=False)]
    start = len(J.get("curr", {}))
    J.setdefault("curr", {})
    for i, d in enumerate(chosen):
        d["round"] = k
        J["curr"][f"cu{start + i:03d}"] = d
    J.setdefault("curr_meta", {})[f"round{k}"] = dict(seed=4410 + k, n_cand=n_cand, chosen_pred_gap=[d["pred_gap"] for d in chosen])
    json.dump(J, open(G4.DATA, "w"), indent=1)
    print(f"round {k}: {len(chosen)} mixes added (predicted gaps {min(d['pred_gap'] for d in chosen[:n_top]):.2f} to {max(d['pred_gap'] for d in chosen):.2f})")


def build_tw(J, n_cand=5000, n_top=70, n_rand=30, seed=4420):
    import pickle
    m = pickle.load(open(MODEL, "rb"))["model"]
    rng = np.random.default_rng(seed)
    avoid = [d for p in ("trainU", "curr", "ta", "tb") for d in J.get(p, {}).values()]
    cands = []
    tries = 0
    while len(cands) < n_cand and tries < 2000000:
        tries += 1
        d = G4.sample_ta(rng)
        if not G4.too_close(d, avoid + cands):
            d["pred_gap"] = predict(m, d)
            cands.append(d)
    order = sorted(range(len(cands)), key=lambda i: -cands[i]["pred_gap"])
    chosen = [cands[i] for i in order[:n_top]]
    rest = [cands[i] for i in order[n_top:]]
    chosen += [rest[i] for i in rng.choice(len(rest), size=n_rand, replace=False)]
    J["tw"] = {f"tw{i:03d}": d for i, d in enumerate(chosen)}
    J["tw_meta"] = dict(seed=seed, n_cand=len(cands), tries=tries, top=n_top, random=n_rand, pred_gap_top=[d["pred_gap"] for d in chosen[:n_top]])
    json.dump(J, open(G4.DATA, "w"), indent=1)
    v = J["tw"].values()
    print("T-W", len(J["tw"]), {r: sum(1 for d in v if d["regime"] == r) for r in ("light", "near capacity", "overload")}, "candidates", len(cands))


if __name__ == "__main__":
    J = G4.register_all()
    cmd = sys.argv[1]
    if cmd == "fit":
        fit(J)
    elif cmd == "round":
        curriculum_round(J, int(sys.argv[2]))
    elif cmd == "tw":
        build_tw(J)
