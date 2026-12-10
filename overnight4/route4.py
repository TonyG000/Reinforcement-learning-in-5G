#!/usr/bin/env python3
"""Route 4: learn from the heuristics' logs (Sage-style). Logs on the training mixes: a session picks one heuristic
uniformly (R0..R4, strict priority, best single safe, PCF-reach strict (drop-when-full default, best of 4 by the
heuristic's own training score), nearest neighbour); with probability epsilon it picks a random setup from F instead.
A logged decision = (noisy state, setup, score from one random training seed, propensity). Grid: epsilon {0, 0.05, 0.2}
x N {1k, 10k, 100k}. Learners that see only the logs: filtered behaviour cloning (actions whose score is in the top
quartile of the log per regime), direct method / doubly robust off-policy contextual bandit (boosted outcome model on
(state, setup features); policy = argmax of the estimated value inside F), and the same bootstrapped toward R* where the
predicted advantage is below its uncertainty. Reference: the full-table selector. Output results/v4/route4/.
Usage: python3 overnight4/route4.py logs | train | eval"""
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
import space as X                                                  # noqa: E402
import ps_study3 as S                                              # noqa: E402
import overnight.sla as sla                                        # noqa: E402
import overnight4.gen4 as G4                                       # noqa: E402
import overnight4.rules4 as R4                                     # noqa: E402

V4 = os.path.join(ROOT, "results", "v4")
OUT = os.path.join(V4, "route4")
SETUPS = sla.all_setups()
IDX = {c: i for i, c in enumerate(SETUPS)}
EPS = (0.0, 0.05, 0.2)
NS = (1000, 10000, 100000)


def setup_feats(c):
    d = S.parse_cid(c)
    return [("SP", "WFQ").index(d["outer"]) if d["outer"] in ("SP", "WFQ") else 2, {None: 0, "gbr": 1, "prio": 2, "pdb": 3}.get(d["wfq"], 0), d["drop"] == "late",
            ("none", "flow", "class").index(d["tb"]), ["1pc", "1pf"].index(d["setup"]) if d["setup"] in ("1pc", "1pf") else 2, d["inner"] == "OHOL", d["inner"] == "LQF"]


def load_training():
    J = G4.register_all()
    import overnight4.rules4 as R4
    M, descr = {}, {}
    for p in ("trainU", "curr"):
        if not J.get(p):
            continue
        Mp, _ = R4.load_table(p)
        for k in J[p]:
            if k in Mp and len(Mp[k]) >= len(SETUPS):
                M[k] = Mp[k]; descr[k] = J[p][k]
    st = json.load(open(G4.STATES))
    return J, M, descr, st


def heuristics(M, descr):
    rs = pickle.load(open(os.path.join(V4, "rstar.pkl"), "rb"))
    hs = dict(R4.NONLEARNED)
    hs.pop("best single safe setup")
    hs.pop("shared queue")
    hs["R4"] = R4.r4(rs["a"], rs["b"])
    mixes = list(M)
    bss = R4.best_single_safe(M, mixes, SETUPS)
    hs["best single safe"] = lambda vg, vs, h, c=bss: c
    pcf = max(sla.PCF_STRICT, key=lambda c: float(np.mean([M[k][c]["s20"] for k in mixes])))
    hs["PCF-reach strict"] = lambda vg, vs, h, c=pcf: c
    D = {k: np.array(X.descriptor(k)) for k in mixes}
    sc = {k: np.array([M[k][c]["s20"] for c in SETUPS]) for k in mixes}

    def nn(vg, vs, h, _state=None):
        return None
    return hs, D, sc


def make_logs(eps, N, seed=0):
    """-> list of (state, setup index, score, propensity, mix) on the training mixes using raw per-seed scores"""
    J, M, descr, st = load_training()
    import overnight.analyse_grid as AG
    raw = {}
    for p in ("trainU", "curr"):
        if J.get(p):
            R, _ = AG.load_runs(os.path.join(V4, p))
            raw.update({k: R[k] for k in J[p] if k in R})
    F = json.load(open(os.path.join(V4, "online", "family.json")))["F"]
    hs, D, sc = heuristics(M, descr)
    names = list(hs) + ["nearest neighbour"]
    rng = np.random.default_rng([seed, int(eps * 100), N])
    mixes = list(M)
    logs = []
    while len(logs) < N:
        k = mixes[int(rng.integers(len(mixes)))]
        states = [o for sd in st[k].values() for o in sd]
        o = np.array(states[int(rng.integers(len(states)))])
        hname = names[int(rng.integers(len(names)))]
        if hname == "nearest neighbour":
            nb = sorted(mixes, key=lambda kk: float(np.linalg.norm(D[kk] - o)))[:3]
            c = SETUPS[int(np.argmax(np.mean([sc[kk] for kk in nb], axis=0)))]
        else:
            c = hs[hname](*R4.feats(descr[k]))
        prop = (1 - eps) * (1.0 / len(names)) + eps / len(F) * (c in F)   # approximate propensity (heuristics are deterministic given the mix)
        if rng.random() < eps:
            c = F[int(rng.integers(len(F)))]
            prop = eps / len(F) + (1 - eps) * (1.0 / len(names)) * sum(1 for n in names[:-1] if hs[n](*R4.feats(descr[k])) == c) / 1.0
        runs = raw[k][c]
        rep = list(runs)[int(rng.integers(len(runs)))]
        logs.append(dict(state=[float(x) for x in o], setup=c, score=float(runs[rep]["s20"]), prop=float(max(prop, 1e-3)), mix=k, heuristic=hname, regime=descr[k]["regime"]))
    return logs


class LogPolicy:
    def __init__(self, kind, model, scaler, F, rstar_pick=None):
        self.kind, self.model, self.scaler, self.F, self.rstar_pick = kind, model, scaler, F, rstar_pick

    def predict_scores(self, Xs):
        Xs = np.asarray(Xs, float)
        full = np.full((len(Xs), len(SETUPS)), -1e9)
        if self.kind == "bc":
            P = self.model.predict_proba(self.scaler.transform(Xs))
            for j, cls in enumerate(self.model.classes_):
                full[:, int(cls)] = np.log(P[:, j] + 1e-12)
            return full
        feats = {c: setup_feats(c) for c in self.F}
        for c in self.F:
            Z = np.hstack([Xs, np.tile(feats[c], (len(Xs), 1))])
            full[:, IDX[c]] = self.model.predict(self.scaler.transform(Z))
        return full

    def pick(self, Xs, allowed=None):
        Sc = self.predict_scores(Xs)
        return [SETUPS[int(np.argmax(r))] for r in Sc]


def train_on_logs(logs, F, seed=0):
    from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
    from sklearn.preprocessing import StandardScaler
    Xs = np.array([l["state"] for l in logs]); y = np.array([IDX[l["setup"]] for l in logs]); sc = np.array([l["score"] for l in logs]); reg = np.array([l["regime"] for l in logs])
    out = {}
    # filtered behaviour cloning: top quartile per regime
    keep = np.zeros(len(logs), bool)
    for r in set(reg):
        m = reg == r
        q = np.percentile(sc[m], 75)
        keep |= m & (sc >= q)
    scaler = StandardScaler().fit(Xs)
    if len(set(y[keep])) >= 2:
        bc = HistGradientBoostingClassifier(max_iter=150, random_state=seed, early_stopping=False).fit(scaler.transform(Xs[keep]), y[keep])
        out["filtered BC"] = LogPolicy("bc", bc, scaler, F)
    # direct method: outcome model on (state, setup features) for setups in F (and logged setups)
    Z = np.array([list(l["state"]) + setup_feats(l["setup"]) for l in logs])
    sz = StandardScaler().fit(Z)
    dm = HistGradientBoostingRegressor(max_iter=200, random_state=seed).fit(sz.transform(Z), sc)
    out["direct method (DM)"] = LogPolicy("dm", dm, sz, F)
    # doubly robust: DM targets corrected on the logged arm by IPS residual, refit a model on DR targets (per logged row)
    pred = dm.predict(sz.transform(Z))
    w = np.clip(1.0 / np.array([l["prop"] for l in logs]), 0, 20)
    dr_t = pred + w * (sc - pred) / w.mean()
    dr = HistGradientBoostingRegressor(max_iter=200, random_state=seed).fit(sz.transform(Z), dr_t)
    out["doubly robust (DR)"] = LogPolicy("dr", dr, sz, F)
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    cmd = sys.argv[1]
    if cmd == "logs":
        for eps in EPS:
            for N in NS:
                p = os.path.join(OUT, f"logs_e{eps}_n{N}.json")
                if not os.path.exists(p):
                    logs = make_logs(eps, N)
                    json.dump(logs, open(p, "w"))
                    print("logs", eps, N, len(logs), flush=True)
    elif cmd == "train":
        F = json.load(open(os.path.join(V4, "online", "family.json")))["F"]
        for eps in EPS:
            for N in NS:
                logs = json.load(open(os.path.join(OUT, f"logs_e{eps}_n{N}.json")))
                pols = train_on_logs(logs, F)
                pickle.dump(pols, open(os.path.join(OUT, f"policies_e{eps}_n{N}.pkl"), "wb"))
                print("trained", eps, N, list(pols), flush=True)
        # pipeline prior for route 1 (M5): DR policy at eps 0.05, N 10k
        pols = pickle.load(open(os.path.join(OUT, "policies_e0.05_n10000.pkl"), "rb"))
        pickle.dump(pols["doubly robust (DR)"], open(os.path.join(OUT, "pipeline_prior.pkl"), "wb"))
        print("pipeline prior saved")
    elif cmd == "eval":
        evaluate()


def evaluate():
    """data-efficiency curves: gap of the log-trained policies on the T-A hard regime and on slice W, vs N and epsilon;
    reference = full-table selector (FROZEN uniform boosted classifier); best heuristic on W; H-R4"""
    import overnight4.eval4 as E4
    import overnight4.train4 as T4
    J = G4.register_all()
    crit = json.load(open(os.path.join(V4, "eval", "criteria.json")))["criteria"]
    W = [(p, k) for p, k in crit["W"]["members"]]
    tables = {p: E4.TestTable(p, J) for p in ("ta", "tb", "tw") if os.path.isdir(os.path.join(V4, p))}
    ref = E4.load_pickle(os.path.join(ROOT, "FROZEN", "models", "uniform", "hgb_cls_s0.pkl"))
    rs = pickle.load(open(os.path.join(V4, "rstar.pkl"), "rb"))
    rstar_fn = R4.NONLEARNED.get(rs["rstar"]) or R4.r4(rs["a"], rs["b"])
    T = tables["ta"]
    hard = [k for k in T.mixes if T.reg[k] != "light"]

    def gaps_of(pol_pick):
        g_ta = T.gaps({k: pol_pick(T, k) for k in T.mixes})
        wk = [(p, k) for p, k in W if p in tables and k in tables[p].mixes]
        gw = {}
        for p in tables:
            ks = [k for pp, k in wk if pp == p]
            if ks:
                g = tables[p].gaps({k: pol_pick(tables[p], k) for k in ks})
                gw.update({(p, k): g[k]["gap"] for k in ks})
        return float(np.mean([g_ta[k]["gap"] for k in hard])), (float(np.mean(list(gw.values()))) if gw else float("nan")), [g_ta[k]["gap"] for k in hard], [gw[x] for x in wk if x in gw]
    res = {}
    ref_h, ref_w, ref_hl, ref_wl = gaps_of(lambda Tb, k: ref.pick(Tb.states[k], None))
    res["full-table selector (reference)"] = dict(hard=ref_h, W=ref_w)
    heur_h, heur_w, _, heur_wl = gaps_of(lambda Tb, k: [rstar_fn(*R4.feats(Tb.descr[k]))] * len(Tb.states[k]))
    res["best heuristic R*"] = dict(hard=heur_h, W=heur_w)
    L = ["# Route 4: log-trained policies (data-efficiency curves): gap on the T-A hard regime / on slice W", "", f"Reference full-table selector: {ref_h:.2f} / {ref_w:.2f}; best heuristic R*: {heur_h:.2f} / {heur_w:.2f}; |W| = {len(W)}.", "",
         "| epsilon | N | filtered BC | direct method | doubly robust |", "|---|---|---|---|---|"]
    hr4 = None
    for eps in EPS:
        for N in NS:
            p = os.path.join(OUT, f"policies_e{eps}_n{N}.pkl")
            if not os.path.exists(p):
                continue
            pols = E4.load_pickle(p)
            cells = []
            for name in ("filtered BC", "direct method (DM)", "doubly robust (DR)"):
                if name in pols:
                    h, w, hl, wl = gaps_of(lambda Tb, k, pol=pols[name]: pol.pick(Tb.states[k], None))
                    res[f"{name}|{eps}|{N}"] = dict(hard=h, W=w)
                    cells.append(f"{h:.2f} / {w:.2f}")
                    if eps == 0.05 and N == 10000 and name == "doubly robust (DR)":
                        ci_w, dw = E4.paired_ci(heur_wl, wl) if wl and len(wl) == len(heur_wl) else ((float('nan'), float('nan')), float('nan'))
                        hr4 = dict(policy=name, hard=h, ref_hard=ref_h, within=h - ref_h, W=w, heur_W=heur_w, better_on_W=heur_w - w, ci_W=ci_w, passed=bool(h - ref_h <= 0.3 and heur_w - w >= 0.3 and ci_w[0] > 0))
                else:
                    cells.append("")
            L.append(f"| {eps} | {N} | " + " | ".join(cells) + " |")
    if hr4:
        L.append(f"\nH-R4 (eps 0.05, N 10k, DR): within {hr4['within']:+.2f} of the full-table selector on T-A hard (needs <= 0.3); {hr4['better_on_W']:+.2f} better than R* on W (needs >= 0.3, CI {hr4['ci_W']}) -> **{'PASS' if hr4['passed'] else 'FAIL'}**")
    open(os.path.join(OUT, "curves.md"), "w").write("\n".join(L) + "\n")
    json.dump(dict(results=res, HR4=hr4), open(os.path.join(OUT, "curves.json"), "w"), indent=1, default=float)
    print("\n".join(L[-4:]))


if __name__ == "__main__":
    main()
