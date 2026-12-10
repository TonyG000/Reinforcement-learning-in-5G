#!/usr/bin/env python3
"""T3: offline selectors on the training table (48 mixes x 528 setups, mean core20 score at lambda 20 over 5 seeds), with
measured-style noisy states (windows 5 to 30 s of every training seed: 130 states per mix; grid cells: 10 seeds x 26 windows,
100 sampled per cell for evaluation).
  kNN            run 1's lookup (K = 3 nearest training mixes in state space, best mean score over them)
  MLP regressor  8 -> 528 mean scores; pick = argmax inside the cell's SLA-feasible set (corrected mask v2)
  MLP classifier best setup of the mix as the label
  HGB classifier HistGradientBoostingClassifier on the same label
5 seeds each; learning curve with 12, 24, 48 training mixes. The best selector (lowest hard-cell score gap) is saved as the
warm start (results/offline/warm_start.pkl). Output results/offline/selectors.md, selectors.json, obs_dense.json. (File named offline_selectors.py: "selectors" is a stdlib module.)"""
import json
import os
import pickle
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import ps_study3 as S                                              # noqa: E402
import space as X                                                  # noqa: E402
import overnight.sla as sla                                        # noqa: E402
import overnight.grid as G                                         # noqa: E402
import overnight.analyse_grid as AG                                # noqa: E402
import overnight2.metrics as MT                                    # noqa: E402

OUT = os.path.join(ROOT, "results", "offline")
OBS_DENSE = os.path.join(OUT, "obs_dense.json")
WINDOWS = [float(w) for w in range(5, 31)]
N_EVAL = 100


def _obs_job(a):
    scn, rep = a
    return scn, rep, G.obs_samples(scn, rep, windows=WINDOWS)


def dense_obs(J, procs=24):
    if os.path.exists(OBS_DENSE):
        return json.load(open(OBS_DENSE))
    jobs = [(k, r) for k in J["grid"] for r in J["grid_seeds"]] + [(k, r) for k in J["train"] for r in J["train_seeds"]]
    with Pool(procs) as pool:
        rr = pool.map(_obs_job, jobs, chunksize=4)
    obs = {}
    for scn, rep, o in rr:
        obs.setdefault(scn, {})[str(rep)] = o
    json.dump(dict(windows_s=WINDOWS, samples=obs), open(OBS_DENSE, "w"))
    return dict(windows_s=WINDOWS, samples=obs)


class Selector:
    """a fitted selector: pick(state, allowed) -> setup"""

    def __init__(self, kind, setups, model=None, scores=None, keys=None, D=None, scaler=None):
        self.kind, self.setups, self.model, self.scores, self.keys, self.D, self.scaler = kind, setups, model, scores, keys, D, scaler
        self.idx = {c: i for i, c in enumerate(setups)} if setups else {}

    def predict_scores(self, states):
        """kind-specific: predicted mean score per setup (n x 528)"""
        Xs = np.asarray(states, dtype=float)
        if self.kind == "knn":
            out = []
            for x in Xs:
                d = sorted(self.keys, key=lambda k: float(np.linalg.norm(self.D[k] - x)))[:3]
                out.append(np.mean([self.scores[k] for k in d], axis=0))
            return np.array(out)
        if self.kind == "mlp_reg":
            return self.model.predict(self.scaler.transform(Xs))
        # classifiers: log-probability as the score proxy
        P = self.model.predict_proba(self.scaler.transform(Xs))
        full = np.full((len(Xs), len(self.setups)), -1e9)
        for j, cls in enumerate(self.model.classes_):
            full[:, int(cls)] = np.log(P[:, j] + 1e-12)
        return full

    def pick(self, states, allowed_sets=None):
        Sc = self.predict_scores(states)
        picks = []
        for i, row in enumerate(Sc):
            row = row.copy()
            if allowed_sets is not None and allowed_sets[i]:
                mask = np.full(len(row), -np.inf)
                for c in allowed_sets[i]:
                    mask[self.idx[c]] = 0.0
                row = row + mask
            picks.append(self.setups[int(np.argmax(row))])
        return picks


def fit(kind, keys, scores, states_by_key, seed):
    from sklearn.neural_network import MLPRegressor, MLPClassifier
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.preprocessing import StandardScaler
    setups = list(next(iter(scores.values())).keys()) if isinstance(next(iter(scores.values())), dict) else None
    Xs, ys, yc = [], [], []
    for k in keys:
        best = int(np.argmax(scores[k]))
        for s in states_by_key[k]:
            Xs.append(s)
            ys.append(scores[k])
            yc.append(best)
    Xs, ys, yc = np.array(Xs), np.array(ys), np.array(yc)
    sc = StandardScaler().fit(Xs)
    if kind == "knn":
        return Selector("knn", None, scores={k: scores[k] for k in keys}, keys=list(keys), D={k: np.array(X.descriptor(k)) for k in keys})
    if kind == "mlp_reg":
        m = MLPRegressor(hidden_layer_sizes=(128, 128), max_iter=400, random_state=seed, early_stopping=False, learning_rate_init=1e-3).fit(sc.transform(Xs), ys)
        return Selector("mlp_reg", None, model=m, scaler=sc)
    if kind == "mlp_cls":
        m = MLPClassifier(hidden_layer_sizes=(128, 128), max_iter=400, random_state=seed).fit(sc.transform(Xs), yc)
        return Selector("mlp_cls", None, model=m, scaler=sc)
    if kind == "hgb_cls":
        m = HistGradientBoostingClassifier(max_iter=200, random_state=seed).fit(sc.transform(Xs), yc)
        return Selector("hgb_cls", None, model=m, scaler=sc)
    raise ValueError(kind)


def main():
    os.makedirs(OUT, exist_ok=True)
    T = MT.Table()
    J = T.J
    setups = T.setups
    train = list(J["train"])
    Rt, _ = AG.load_runs(os.path.join(ROOT, "results", "grid_sweep", "train"))
    Mt = AG.summarise(Rt, train)
    scores = {k: np.array([Mt[k][c]["s20"] for c in setups]) for k in train}
    obs = dense_obs(J)["samples"]
    states_tr = {k: [o for sd in obs[k].values() for o in sd] for k in train}
    mask2 = json.load(open(os.path.join(ROOT, "results", "bounds", "mask_grid_v2.json")))["masks"]
    allowed = {k: set(mask2[k]["allowed"]) for k in J["grid"]}
    rng = np.random.default_rng(0)
    eval_states = {}
    for k in J["grid"]:
        all_s = [o for sd in obs[k].values() for o in sd]
        eval_states[k] = [all_s[i] for i in rng.choice(len(all_s), size=min(N_EVAL, len(all_s)), replace=False)]
    kinds = ["knn", "mlp_reg", "mlp_cls", "hgb_cls"]
    names = {"knn": "kNN (K = 3, run 1 lookup)", "mlp_reg": "MLP score regressor (argmax inside the feasible set)", "mlp_cls": "MLP classifier (best setup)", "hgb_cls": "HistGradientBoosting classifier (best setup)"}
    results = {}
    fitted = {}
    for n_mix in (12, 24, 48):
        for kind in kinds:
            per_seed = []
            for seed in range(5):
                keys = list(rng.choice(train, size=n_mix, replace=False)) if n_mix < 48 else train
                sel = fit(kind, keys, scores, states_tr, seed)
                sel.setups = setups
                sel.idx = {c: i for i, c in enumerate(setups)}
                picks = {}
                for k in J["grid"]:
                    al = [allowed[k]] * len(eval_states[k]) if kind == "mlp_reg" else None
                    picks[k] = sel.pick(eval_states[k], al)
                r = T.policy_metrics(picks)
                per_seed.append(dict(seed=seed, hard=r["agg"]["hard"], all=r["agg"]["all"], near=r["agg"]["near capacity"], light=r["agg"]["light"], overload=r["agg"]["overload"]))
                if n_mix == 48:
                    fitted[(kind, seed)] = sel
                print(f"{n_mix} mixes {kind} seed {seed}: hard score gap {r['agg']['hard']['score_gap_20']:.2f} gaming {r['agg']['hard']['gaming_gap']:+.2f}", flush=True)
            results[f"{kind}|{n_mix}"] = per_seed
    # tables
    L = ["# Offline selectors (T3): training table 48 mixes x 528 setups; noisy measured-style states; 12 grid cells x 100 states", "",
         "Values: SLA score gap to the oracle at lambda 20 / gaming pp gap / best-effort-starving runs / voice-violating runs; mean ± std over 5 seeds.", "",
         "| selector | training mixes | hard (6) | all (12) | near capacity (5) | overload (1) | light (6) |", "|---|---|---|---|---|---|---|"]
    def cell(ps, g):
        a = np.array([p[g]["score_gap_20"] for p in ps]); b = np.array([p[g]["gaming_gap"] for p in ps])
        st = np.array([p[g]["be_starved_runs_total"] for p in ps]); vi = np.array([p[g]["voice_viol_runs_total"] for p in ps])
        return f"{a.mean():.2f} ± {a.std():.2f} / {b.mean():+.2f} / {st.mean():.1f} / {vi.mean():.1f}"
    for key, ps in results.items():
        kind, n_mix = key.split("|")
        L.append(f"| {names[kind]} | {n_mix} | " + " | ".join(cell(ps, g) for g in ("hard", "all", "near", "overload", "light")) + " |")
    best = min([k for k in results if k.endswith("|48")], key=lambda k: np.mean([p["hard"]["score_gap_20"] for p in results[k]]))
    knn48 = float(np.mean([p["hard"]["score_gap_20"] for p in results["knn|48"]]))
    best48 = float(np.mean([p["hard"]["score_gap_20"] for p in results[best]]))
    d2 = "selector adds something" if best48 <= knn48 - 0.2 else "little"
    L += ["", f"Best selector at 48 mixes: **{names[best.split('|')[0]]}**, hard-cell score gap {best48:.2f} vs kNN {knn48:.2f}; D2: **{d2}** (criterion: at least 0.2 below kNN).",
          "", "Learning curve (hard-cell score gap, mean over seeds):", "", "| selector | 12 | 24 | 48 |", "|---|---|---|---|"]
    for kind in kinds:
        L.append(f"| {names[kind]} | " + " | ".join(f"{np.mean([p['hard']['score_gap_20'] for p in results[f'{kind}|{n}']]):.2f}" for n in (12, 24, 48)) + " |")
    open(os.path.join(OUT, "selectors.md"), "w").write("\n".join(L) + "\n")
    json.dump(dict(results=results, best=best, best48=best48, knn48=knn48, D2=d2, names=names), open(os.path.join(OUT, "selectors.json"), "w"), indent=1, default=float)
    bk = best.split("|")[0]
    bseed = min(range(5), key=lambda s: results[best][s]["hard"]["score_gap_20"])
    pickle.dump(dict(kind=bk, selector=fitted[(bk, bseed)], setups=setups, seed=bseed), open(os.path.join(OUT, "warm_start.pkl"), "wb"))
    print("\n".join(L))


if __name__ == "__main__":
    main()
