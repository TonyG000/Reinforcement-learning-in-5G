#!/usr/bin/env python3
"""Training side of the multi-SLA study: sampled multi-class mixes, a full-information simulator sweep (every setup on
every training mix, one seed), the policy (a gradient-boosted regressor of score7 from state and setup features, used as
an argmax over the safe setups: direct method, contextual-bandit formulation with simulator feedback), the threshold
rule (best fixed setup per regime of the achieved QoS load, from the training mixes) and the evaluation of all of them on
the ramp points of overnight7/multi.py (results/v7/sweep.jsonl).

Usage: python3 overnight7/train7.py mixes            -> results/v7/train_mixes.json (120 mixes, seed 7701)
       python3 overnight7/train7.py sweep            -> results/v7/train_sweep.jsonl
       python3 overnight7/train7.py fit              -> results/v7/dm7.pkl, results/v7/policy7.json, results/v7/train_eval.md
"""
import json
import os
import pickle
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight7.multi as M                                       # noqa: E402

OUT = M.OUT
TRAIN_MIXES = os.path.join(OUT, "train_mixes.json")
TRAIN_SWEEP = os.path.join(OUT, "train_sweep.jsonl")
ELASTIC = ("gaming", "cvideo", "bvideo", "tcp", "igame")
LAYOUTS = ["1pc", "1pf"] + [f"4pc.{d}-{g}" for d in ("RR", "JSQP", "JSQB") for g in ("pkt", "flow")]
INNERS = ["-", "RR", "LQF", "OHOL"]
OUTERS = ["SP", "WFQ-gbr", "WFQ-prio", "WFQ-pdb"]
DROPS = ["tail", "late"]
TBS = ["none", "flow", "class"]
PCF8 = [f"1pc|-|{o}|FIFO|tail|{tb}" for o in OUTERS for tb in ("none", "flow")]


# ------------------------------------------------------------------------------------------------ training mixes
def sample_mix(rng, i):
    while True:
        sh = rng.dirichlet([2.0, 2.0, 2.0, 1.0, 1.0])
        shares = {n: float(s) for n, s in zip(ELASTIC, sh)}
        counts = dict(ptt=int(rng.integers(0, 2)), voice=int(rng.integers(2, 7)), gaming=int(rng.integers(2, 6)), cvideo=int(rng.integers(1, 4)),
                      bvideo=int(rng.integers(1, 4)), tcp=int(rng.integers(1, 3)), igame=int(rng.integers(1, 4)), be=3)
        if sum(counts.values()) > 24 or any(counts[n] > 8 for n in counts):
            continue
        rho = float(rng.uniform(0.5, 1.5))
        heavy_k = float(rng.uniform(1.8, 3.0)) if rng.random() < 0.35 else None
        mx = M.mix(shares, rho, counts, heavy_k, label=f"train{i:03d}")
        if mx["rho_ach"] > 1.6:
            continue
        return mx


def build_mixes(n=120, seed=7701):
    rng = np.random.default_rng(seed)
    mixes = [sample_mix(rng, i) for i in range(n)]
    json.dump(mixes, open(TRAIN_MIXES, "w"), indent=0)
    regs = [M.regime(m["rho_ach"]) for m in mixes]
    print(n, "training mixes;", {r: regs.count(r) for r in set(regs)}, "heavy", sum(1 for m in mixes if m["heavy_k"]))
    return mixes


def load_mixes():
    return json.load(open(TRAIN_MIXES))


# ------------------------------------------------------------------------------------------------ features
def state_feats(mx, rates=None):
    """observation of a mix: achieved QoS load, per-class offered load / C (8), per-class flow counts / 8 (8), heavy flag,
    largest gaming flow / C. rates: {fid: offered wire bit/s} measured (live) or None (the mix's own rates)"""
    r = {f["fid"]: (rates.get(f["fid"], 0.0) if rates else f["rate"]) for f in mx["flows"]}
    load = {n: sum(r[f["fid"]] for f in mx["flows"] if f["cls"] == n) / M.C for n in M.NAMES}
    cnt = {n: sum(1 for f in mx["flows"] if f["cls"] == n) for n in M.NAMES}
    g = sorted((r[f["fid"]] for f in mx["flows"] if f["cls"] == "gaming"), reverse=True)
    heavy = 1.0 if (len(g) >= 2 and g[0] > 1.8 * float(np.median(g[1:]))) else 0.0
    qos = sum(load[n] for n in M.NAMES if n != "be")
    return [qos] + [load[n] for n in M.NAMES] + [cnt[n] / 8.0 for n in M.NAMES] + [heavy, (g[0] / M.C) if g else 0.0]


def setup_feats(cid):
    d = M.S.parse_cid(cid)
    o = d["outer"] + (f"-{d['wfq']}" if d["wfq"] else "")
    return ([1.0 if d["setup"] == x else 0.0 for x in LAYOUTS] + [1.0 if d["inner"] == x else 0.0 for x in INNERS]
            + [1.0 if o == x else 0.0 for x in OUTERS] + [1.0 if d["drop"] == x else 0.0 for x in DROPS] + [1.0 if d["tb"] == x else 0.0 for x in TBS])


# ------------------------------------------------------------------------------------------------ policy
class DM7:
    """score7 regressor; pick = argmax over the allowed setups"""

    def __init__(self, model, setups, safe):
        self.model, self.setups, self.safe = model, list(setups), list(safe)
        self.SF = {c: setup_feats(c) for c in self.setups}

    def predict(self, x, cands):
        X = np.array([list(x) + self.SF[c] for c in cands], float)
        return self.model.predict(X)

    def pick(self, x, cands=None):
        cands = list(cands or self.safe)
        p = self.predict(x, cands)
        return cands[int(np.argmax(p))], float(p.max())


def fit():
    from sklearn.ensemble import HistGradientBoostingRegressor
    mixes = {m["label"]: m for m in load_mixes()}
    R = [json.loads(ln) for ln in open(TRAIN_SWEEP)]
    R = [r for r in R if "error" not in r]
    X, y = [], []
    SF = {}
    T = {}
    for r in R:
        mx = mixes[r["mix"]]
        if r["cid"] not in SF:
            SF[r["cid"]] = setup_feats(r["cid"])
        r["s7"] = M.obj_of(r)                                       # the study objective (M.OBJ), recomputed from the per-class results
        X.append(state_feats(mx) + SF[r["cid"]])
        y.append(r["s7"])
        T.setdefault(r["mix"], {})[r["cid"]] = r
    X, y = np.array(X, float), np.array(y, float)
    cids = sorted(SF)
    mixes_done = sorted(T)
    safe = [c for c in cids if not any(T[m][c]["viol"] for m in mixes_done if c in T[m])]
    mean_tr = {c: float(np.mean([T[m][c]["s7"] for m in mixes_done if c in T[m]])) for c in cids}
    bss = max(safe, key=lambda c: mean_tr[c])
    reg_of = {m: M.regime(mixes[m]["rho_ach"]) for m in mixes_done}
    rule = {}
    for rg in ("light", "near capacity", "overload"):
        ms = [m for m in mixes_done if reg_of[m] == rg]
        rule[rg] = max(cids, key=lambda c: np.mean([T[m][c]["s7"] for m in ms if c in T[m]])) if ms else bss
    t = time.time()
    model = HistGradientBoostingRegressor(max_iter=600, learning_rate=0.06, max_leaf_nodes=63, min_samples_leaf=10, early_stopping=False, random_state=0)
    model.fit(X, y)
    pol = DM7(model, cids, safe)
    # training fit: gap inside the safe set on the training mixes (in-sample, optimistic)
    gaps_tr = []
    for m in mixes_done:
        x = state_feats(mixes[m])
        c, _ = pol.pick(x)
        orc = max(T[m], key=lambda k: T[m][k]["s7"])
        gaps_tr.append(T[m][orc]["s7"] - T[m][c]["s7"])
    # evaluation on the ramp points
    Rt, _ = M.load()
    Tt = {}
    for r in Rt:
        Tt.setdefault(r["mix"], {}).setdefault(r["cid"], []).append(M.obj_of(r))
    pts = {}
    for mx in M.points():
        if mx["label"] not in Tt:
            continue
        d = {c: float(np.mean(v)) for c, v in Tt[mx["label"]].items()}
        x = state_feats(mx)
        orc = max(d, key=d.get)
        c_dm, _ = pol.pick(x)
        c_pcf, _ = pol.pick(x, PCF8)
        c_rule = rule[M.regime(mx["rho_ach"])]
        pts[mx["label"]] = dict(oracle=orc, oracle_s7=d[orc], dm=c_dm, gap_dm=d[orc] - d[c_dm], pcf=c_pcf, gap_pcf=d[orc] - d[c_pcf],
                                gap_rule=d[orc] - d[c_rule], rule=c_rule, gap_bss=d[orc] - d[bss], gap_sp=d[orc] - d["1pc|-|SP|FIFO|tail|none"],
                                regime=M.regime(mx["rho_ach"]), dist=mx["dist"], rho=mx["rho"])
    pickle.dump(dict(model=model, setups=cids, safe=safe), open(os.path.join(OUT, "dm7.pkl"), "wb"))
    J = dict(objective=M.OBJ, bss=bss, rule=rule, safe=safe, n_safe=len(safe), n_train_mixes=len(mixes_done), n_rows=len(y), fit_secs=time.time() - t,
             gap_train_mean=float(np.mean(gaps_tr)), points=pts, mean_gaps={k: float(np.mean([p[k] for p in pts.values()])) for k in ("gap_dm", "gap_pcf", "gap_rule", "gap_bss", "gap_sp")})
    json.dump(J, open(os.path.join(OUT, "policy7.json"), "w"), indent=1)
    L = [f"# Training and evaluation of the multi-SLA policy (objective `{M.OBJ}`)", "",
         f"- Training: {len(mixes_done)} sampled mixes x {len(cids)} setups = {len(y)} rows, one seed; regressor HGB (600 iterations). Safe setups (no voice violation on any training mix): {len(safe)}.",
         f"- Best single safe setup on the training mixes: `{bss}`. Threshold rule (best fixed setup per regime): " + "; ".join(f"{k}: `{v}`" for k, v in rule.items()) + ".",
         f"- In-sample gap of the argmax policy on the training mixes: {np.mean(gaps_tr):.2f} points.", "",
         "## Ramp points (test; simulator table, two seeds): gap to the oracle in score7 points", "",
         "| point | regime | oracle | policy (UPF, all safe setups) | policy (PCF-reach 8) | threshold rule | best single safe | strict priority |", "|---|---|---|---|---|---|---|---|"]
    for k, p in pts.items():
        L.append(f"| {k} | {p['regime']} | `{p['oracle']}` | {p['gap_dm']:.2f} (`{p['dm']}`) | {p['gap_pcf']:.2f} | {p['gap_rule']:.2f} | {p['gap_bss']:.2f} | {p['gap_sp']:.2f} |")
    L += ["", "Mean gaps: " + "; ".join(f"{k[4:]} {v:.2f}" for k, v in J["mean_gaps"].items()) + "."]
    open(os.path.join(OUT, "train_eval.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "fit"
    if cmd == "mixes":
        build_mixes()
    elif cmd == "sweep":
        M.sweep(reps=(1,), pts=load_mixes(), path=TRAIN_SWEEP)
    elif cmd == "fit":
        fit()
