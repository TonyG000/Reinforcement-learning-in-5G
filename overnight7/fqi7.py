#!/usr/bin/env python3
"""Fitted Q iteration on the sequential environment (overnight7/fqi_env.py). Same tree model class and hyper-parameters as
learn7 (HistGradientBoostingRegressor, 100 iterations, 31 leaves), epsilon-greedy 0.1 (learn7's schedule: constant), random
policy for the first batch, batches of 10 rollouts, refit after each batch with 10 FQI iterations; each refit starts from
the previous refit's Q (our choice), targets y = r + gamma * max_a' Q(s', a') * (1 - done). Rollouts: 4-min segments of
random training mixes, 24 decisions. After each refit: greedy evaluation on the three pre-registered ramp distributions as
continuous episodes with the flush on (excess penalty per window against the static oracle of the point, switches,
packets flushed). Cap 300 rollouts; converged = within 1 point of the final value (learn7's rule); early stop when the
last five evaluations are within 1 point of each other after 100 rollouts.
Usage: python3 overnight7/fqi7.py <upf|pcf> <seed> [gamma=0.9] [workers=4] [cap=300]
Outputs: results/v7/fqi/q_<agent>_g<gamma>_seed<seed>.pkl, curve_<...>.json"""
import json
import os
import pickle
import sys
import time
import multiprocessing as mp

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight7.fqi_env as E                                     # noqa: E402
import overnight7.multi as M                                       # noqa: E402
import overnight7.train7 as T7                                     # noqa: E402

OUT = os.path.join(M.OUT, "fqi")
EPS = 0.10
BATCH = 10
ITERS = 10
EVAL_DISTS = ("gaming-heavy", "video-heavy", "balanced")


class Q:
    def __init__(self, actions, seed):
        self.actions = list(actions)
        self.SF = np.array([T7.setup_feats(c) for c in self.actions], float)
        self.model = None
        self.seed = seed

    def mk(self):
        from sklearn.ensemble import HistGradientBoostingRegressor
        return HistGradientBoostingRegressor(max_iter=100, learning_rate=0.12, max_leaf_nodes=31, min_samples_leaf=5, early_stopping=False, random_state=self.seed)

    def qvals(self, S):
        """S: (n, ds) -> (n, n_actions) with one predict call on the stacked matrix"""
        S = np.asarray(S, float)
        n, na = len(S), len(self.actions)
        X = np.hstack([np.repeat(S, na, axis=0), np.tile(self.SF, (n, 1))])
        return self.model.predict(X).reshape(n, na)

    def greedy(self, s):
        return int(np.argmax(self.qvals([s])[0]))


def _oracle_pen():
    """static oracle penalty per (dist, rho) from the ramp sweep (two seeds), for the excess-penalty metric"""
    R, _ = M.load()
    T = {}
    for r in R:
        T.setdefault((r["dist"], round(r["rho"], 1)), {}).setdefault(r["cid"], []).append(-M.obj_of(r))
    return {k: min(float(np.mean(v)) for v in d.values()) for k, d in T.items()}


_G = {}


def _init(actions, mixes, eps, seed):
    """worker state (spawned processes: OpenMP in the parent makes fork unsafe after the first fit)"""
    _G["q"], _G["qv"] = None, -1
    _G["actions"] = actions
    _G["mixes"] = mixes
    _G["eps"] = eps
    _G["seed"] = seed
    _G["sched"] = {}


def _set_q(version, qbytes):
    if version != _G["qv"]:
        _G["q"] = pickle.loads(qbytes) if qbytes else None
        _G["qv"] = version


def _rollout(task):
    """one rollout on a random training mix: epsilon-greedy over Q (random if no Q); returns transitions"""
    j, version, qbytes = task
    _set_q(version, qbytes)
    q, actions, mixes = _G["q"], _G["actions"], _G["mixes"]
    rng = np.random.default_rng([_G["seed"], j])
    mx = mixes[int(rng.integers(len(mixes)))]
    key = mx["label"]
    if key not in _G["sched"]:
        _G["sched"] = {key: E.seg_schedule(mx, 1)}                # cache one schedule only (4 Nov: 31 workers x all mixes ate 60 GB)
    env = E.Env(mx, _G["sched"][key], 1)
    a0 = int(rng.integers(len(actions)))
    s = env.reset(actions[a0])
    trans = []
    for k in range(E.NDEC):
        if q is None or rng.random() < _G["eps"]:
            a = int(rng.integers(len(actions)))
        else:
            a = q.greedy(s)
        r, s2, done, info = env.step(actions[a])
        trans.append((s, a, r, s2, done))
        s = s2
    return trans, env.switches, env.flushed_pkts


def _eval(task):
    dist, version, qbytes = task
    _set_q(version, qbytes)
    q, actions = _G["q"], _G["actions"]
    cid0 = actions[0] if q is None else None

    def pol(s, cid, mx):
        if s is None:
            return actions[0]
        return actions[q.greedy(s)]
    recs = E.ramp_episode(dist, pol, rep=1, cid0=cid0)
    return dist, recs


def evaluate(pool, q, version, orc):
    qb = pickle.dumps(q)
    res = pool.map(_eval, [(d, version, qb) for d in EVAL_DISTS])
    rows = []
    for dist, recs in res:
        ex = [r["penalty"] - orc[(dist, round(r["rho"], 1))] for r in recs]
        rows.append(dict(dist=dist, excess=float(np.mean(ex)), penalty=float(np.mean([r["penalty"] for r in recs])), switches=int(sum(1 for r in recs if r["flushed"])), flushed=int(sum(r["flushed"] for r in recs))))
    return dict(excess=float(np.mean([r["excess"] for r in rows])), per_dist=rows)


def fit(q, D, gamma, iters):
    S = np.array([d[0] for d in D], float); A = np.array([d[1] for d in D]); R = np.array([d[2] for d in D], float)
    S2 = np.array([d[3] for d in D], float); done = np.array([d[4] for d in D], float)
    X = np.hstack([S, q.SF[A]])
    for it in range(iters):
        if q.model is None or gamma == 0.0:
            y = R.copy()
            if q.model is None and gamma != 0.0 and it == 0:
                pass
        else:
            y = R + gamma * q.qvals(S2).max(axis=1) * (1.0 - done)
        q.model = q.mk().fit(X, y)
        if gamma == 0.0:
            break
    return q


def main(agent, seed, gamma=0.9, workers=4, cap=300):
    os.makedirs(OUT, exist_ok=True)
    actions = E.PCF8 if agent == "pcf" else E.ALL
    mixes = T7.load_mixes()
    orc = _oracle_pen()
    q = Q(actions, seed)
    D, curve, stats = [], [], []
    tag = f"{agent}_g{gamma:g}_seed{seed}"
    t0 = time.time()
    n_roll = 0
    version = 0
    ctx = mp.get_context("spawn")
    pool = ctx.Pool(workers, initializer=_init, initargs=(actions, mixes, EPS, seed))
    while n_roll < cap:
        qb = pickle.dumps(q) if q.model is not None else None
        outs = pool.map(_rollout, [(j, version, qb) for j in range(n_roll, n_roll + BATCH)])
        for trans, sw, fl in outs:
            D.extend(trans); stats.append((sw, fl))
        n_roll += BATCH
        t1 = time.time()
        q = fit(q, D, gamma, ITERS)
        version += 1
        t2 = time.time()
        every = int(os.environ.get("EVAL_EVERY", "1"))             # evaluate every k-th refit after 100 rollouts (long runs)
        if n_roll > 100 and (n_roll // BATCH) % every and n_roll < cap:
            print(f"{tag} rollouts {n_roll} steps {len(D)} (no eval) fit {t2 - t1:.0f}s", flush=True)
            continue
        ev = evaluate(pool, q, version, orc)
        curve.append(dict(rollout=n_roll, steps=len(D), excess=ev["excess"], per_dist=ev["per_dist"], fit_s=t2 - t1, eval_s=time.time() - t2,
                          train_switches=float(np.mean([s for s, _ in stats[-BATCH:]])), train_flushed=float(np.mean([f for _, f in stats[-BATCH:]]))))
        print(f"{tag} rollouts {n_roll} steps {len(D)} excess {ev['excess']:.2f} (" + ", ".join(f"{r['dist'][:3]} {r['excess']:.1f}/{r['switches']}sw" for r in ev["per_dist"]) + f") fit {t2 - t1:.0f}s eval {time.time() - t2:.0f}s total {time.time() - t0:.0f}s", flush=True)
        pickle.dump(dict(model=q.model, actions=actions, seed=seed, gamma=gamma, agent=agent, rollouts=n_roll), open(os.path.join(OUT, f"q_{tag}.pkl"), "wb"))
        json.dump(dict(agent=agent, seed=seed, gamma=gamma, curve=curve, cap=cap, batch=BATCH, iters=ITERS, eps=EPS), open(os.path.join(OUT, f"curve_{tag}.json"), "w"), indent=1)
        if n_roll >= 100 and len(curve) >= 5:
            last = [c["excess"] for c in curve[-5:]]
            if max(last) - min(last) <= 1.0:
                print(f"{tag}: early stop at {n_roll} rollouts (last five evaluations within 1 point)", flush=True)
                break
    pool.close()
    g = np.array([c["excess"] for c in curve])
    final = float(np.mean(g[-max(1, len(g) // 5):]))
    conv = next((c["rollout"] for i, c in enumerate(curve) if (g[i:] <= final + 1.0).all()), None)
    json.dump(dict(agent=agent, seed=seed, gamma=gamma, curve=curve, cap=cap, batch=BATCH, iters=ITERS, eps=EPS, final_excess=final, rollouts_to_converge=conv,
                   hours_to_converge=(conv * E.SEG_S / 3600 if conv else None), converged=conv is not None, total_s=time.time() - t0), open(os.path.join(OUT, f"curve_{tag}.json"), "w"), indent=1)
    print(f"{tag}: done, final excess {final:.2f}, converged at {conv} rollouts, {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), float(sys.argv[3]) if len(sys.argv) > 3 else 0.9, int(sys.argv[4]) if len(sys.argv) > 4 else 4, int(sys.argv[5]) if len(sys.argv) > 5 else 300)
