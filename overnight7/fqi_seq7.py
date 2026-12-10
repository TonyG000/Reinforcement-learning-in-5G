#!/usr/bin/env python3
"""Sequential learner seeded from the bandit Q (4 Nov, Tony's item 3): the goal is to replace the hand-written two-in-a-row
rule with a learned switching policy. At every decision the candidate actions are {stay on the installed configuration}
plus the top-5 configurations by the bandit's Q at the current 19-feature state; the sequential Q (gamma 0.9) is a
gradient-boosted regressor on the 32-number state (19 features + installed configuration + queued bytes per class) plus
the candidate's setup features, learned by fitted Q iteration from rollouts of the flush-on environment (reward
1 - P/315). Initial estimate = the bandit's Q (so the learner starts at the bandit's quality); exploration epsilon-greedy
0.1 over the candidates; batches of 10 rollouts, 10 FQI iterations per refit; held-out evaluation after each refit on the
three pre-registered ramps as continuous episodes. Usage: python3 overnight7/fqi_seq7.py <upf|pcf> <seed> [workers] [cap]
Outputs: results/v7/fqi/qseq_<agent>_seed<seed>.pkl, curve_seq_<agent>_seed<seed>.json"""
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
import overnight7.fqi7 as F                                        # noqa: E402
import overnight7.multi as M                                       # noqa: E402
import overnight7.train7 as T7                                     # noqa: E402

OUT = F.OUT
TOPK = 5
STEP_P = 0.5                                                      # share of training rollouts with an intensity step at decision 12 (our choice, 4 Nov)
RHO_STEPS = (0.6, 0.8, 1.0, 1.2, 1.4)
GAMMA = float(os.environ.get("GAMMA7", "0.9"))                   # gamma sweep (4 Nov): 0, 0.5, 0.9, 0.99
EPS = 0.10
BATCH = 10
ITERS = 10
BANDIT = {"upf": ("bandit_rl_upf_seed0.pkl", None), "pcf": ("bandit_rl_pcf_seed1.pkl", T7.PCF8)}


class SeqQ:
    """candidates(s) = {installed} U top-5 bandit actions; Q_seq(s, a) = model(32-state + setup feats), initialised to Q_bandit"""

    def __init__(self, bandit, actions, seed):
        self.b_model, self.actions = bandit["model"], list(actions)
        self.SF = np.array([T7.setup_feats(c) for c in self.actions], float)
        self.idx = {c: i for i, c in enumerate(self.actions)}
        self.model = None
        self.seed = seed

    def mk(self):
        from sklearn.ensemble import HistGradientBoostingRegressor
        return HistGradientBoostingRegressor(max_iter=100, learning_rate=0.12, max_leaf_nodes=31, min_samples_leaf=5, early_stopping=False, random_state=self.seed)

    def bandit_q(self, s19):
        X = np.hstack([np.repeat([np.asarray(s19, float)], len(self.actions), 0), self.SF])
        return self.b_model.predict(X)

    def cands(self, s, installed):
        q = self.bandit_q(np.asarray(s)[:19])
        top = [int(i) for i in np.argsort(-q)[:TOPK]]
        ii = self.idx[installed]
        return ([ii] if ii not in top else []) + top, q

    def qvals(self, s, cand):
        X = np.hstack([np.repeat([np.asarray(s, float)], len(cand), 0), self.SF[cand]])
        if self.model is None:
            return self.bandit_q(np.asarray(s)[:19])[cand] / 315.0 * 10.0 / (1 - GAMMA) * 0 + self.b_init(s, cand)
        return self.model.predict(X)

    def b_init(self, s, cand):
        """initial sequential value from the bandit: bandit Q is a score (0 best, -315 worst); map to the discounted reward scale"""
        q = self.bandit_q(np.asarray(s)[:19])[cand]
        return (1.0 + q / 315.0) / (1.0 - GAMMA)

    def greedy(self, s, installed):
        cand, _ = self.cands(s, installed)
        return self.actions[cand[int(np.argmax(self.qvals(s, cand)))]]


_G = {}


def _init(agent, seed):
    b = pickle.load(open(os.path.join(M.OUT, BANDIT[agent][0]), "rb"))
    actions = BANDIT[agent][1] or b["setups"]
    _G["q"] = SeqQ(b, actions, seed)
    _G["qv"] = -1
    _G["mixes"] = T7.load_mixes()
    _G["seed"] = seed
    _G["sched"] = {}


def _set(version, mbytes):
    if version != _G["qv"]:
        _G["q"].model = pickle.loads(mbytes) if mbytes else None
        _G["qv"] = version


def _rollout(task):
    j, version, mbytes = task
    _set(version, mbytes)
    q = _G["q"]
    rng = np.random.default_rng([_G["seed"], j, 7])
    mx = _G["mixes"][int(rng.integers(len(_G["mixes"])))]
    key = mx["label"]
    if key not in _G["sched"]:
        _G["sched"] = {key: E.seg_schedule(mx, 1)}
    rows = None
    if rng.random() < STEP_P:                                      # same flows and guarantees, intensity steps at 120 s
        import overnight7.live7 as V
        rho2 = float(RHO_STEPS[int(rng.integers(len(RHO_STEPS)))])
        mx2 = M.mix(mx["shares"], rho2, mx["counts"], mx["heavy_k"], label=f"{key}-step{rho2:.1f}")
        sched2 = [V.seg_schedule(f, 120.0, 240.0, 1, 1) for f in mx2["flows"]]
        rows = E.rows_of(mx, _G["sched"][key], 0.0, 120.0) + E.rows_of(mx2, sched2, 120.0, 240.0)
    env = E.Env(mx, _G["sched"][key], 1, rows=rows)
    s = env.reset(q.actions[int(rng.integers(len(q.actions)))])
    trans = []
    for k in range(E.NDEC):
        cand, _ = q.cands(s, env.cid)
        a = cand[int(rng.integers(len(cand)))] if rng.random() < EPS else cand[int(np.argmax(q.qvals(s, cand)))]
        r, s2, done, info = env.step(q.actions[a])
        trans.append((s, a, r, s2, done, env.cid))
        s = s2
    return trans, env.switches, env.flushed_pkts


def _eval(task):
    dist, version, mbytes = task
    _set(version, mbytes)
    q = _G["q"]

    def pol(s, cid, mx):
        if s is None:
            return q.actions[0]
        return q.greedy(s, cid)
    recs = E.ramp_episode(dist, pol, rep=1, cid0=q.actions[0])
    return dist, recs


def fit(q, D):
    S = np.array([d[0] for d in D], float); A = np.array([d[1] for d in D]); R = np.array([d[2] for d in D], float)
    S2 = [d[3] for d in D]; done = np.array([d[4] for d in D], float); inst = [d[5] for d in D]
    X = np.hstack([S, q.SF[A]])
    cands = [q.cands(s2, c)[0] for s2, c in zip(S2, inst)]
    for it in range(ITERS):
        nxt = np.array([q.qvals(s2, c).max() for s2, c in zip(S2, cands)])
        y = R + GAMMA * nxt * (1.0 - done)
        q.model = q.mk().fit(X, y)
    return q


def main(agent, seed, workers=3, cap=300):
    os.makedirs(OUT, exist_ok=True)
    orc = F._oracle_pen()
    b = pickle.load(open(os.path.join(M.OUT, BANDIT[agent][0]), "rb"))
    q = SeqQ(b, BANDIT[agent][1] or b["setups"], seed)
    ctx = mp.get_context("spawn")
    pool = ctx.Pool(workers, initializer=_init, initargs=(agent, seed))
    D, curve, stats, version, n_roll = [], [], [], 0, 0
    tag = f"seq_{agent}_seed{seed}" + ("" if GAMMA == 0.9 else f"_g{GAMMA:g}")
    t0 = time.time()
    while n_roll < cap:
        mb = pickle.dumps(q.model) if q.model is not None else None
        for trans, sw, fl in pool.map(_rollout, [(j, version, mb) for j in range(n_roll, n_roll + BATCH)]):
            D.extend(trans); stats.append((sw, fl))
        n_roll += BATCH
        t1 = time.time(); q = fit(q, D); version += 1; t2 = time.time()
        mb = pickle.dumps(q.model)
        every = int(os.environ.get("EVAL_EVERY", "1"))
        if n_roll > 100 and (n_roll // BATCH) % every and n_roll < cap:
            print(f"{tag} rollouts {n_roll} (no eval) fit {t2 - t1:.0f}s", flush=True)
            continue
        res = pool.map(_eval, [(d, version, mb) for d in F.EVAL_DISTS])
        rows = []
        for dist, recs in res:
            ex = [r["penalty"] - orc[(dist, round(r["rho"], 1))] for r in recs]
            rows.append(dict(dist=dist, excess=float(np.mean(ex)), switches=int(sum(1 for r in recs if r["flushed"])), flushed=int(sum(r["flushed"] for r in recs))))
        ev = float(np.mean([r["excess"] for r in rows]))
        curve.append(dict(rollout=n_roll, steps=len(D), excess=ev, per_dist=rows, fit_s=t2 - t1, eval_s=time.time() - t2))
        print(f"{tag} rollouts {n_roll} excess {ev:.2f} (" + ", ".join(f"{r['dist'][:3]} {r['excess']:.1f}/{r['switches']}sw" for r in rows) + f") fit {t2 - t1:.0f}s eval {time.time() - t2:.0f}s total {time.time() - t0:.0f}s", flush=True)
        pickle.dump(dict(model=q.model, bandit=BANDIT[agent][0], actions=q.actions, topk=TOPK, gamma=GAMMA, seed=seed, agent=agent, rollouts=n_roll), open(os.path.join(OUT, f"q{tag}.pkl"), "wb"))
        json.dump(dict(agent=agent, seed=seed, curve=curve, cap=cap), open(os.path.join(OUT, f"curve_{tag}.json"), "w"), indent=1)
        if n_roll >= 100 and len(curve) >= 5 and max(c["excess"] for c in curve[-5:]) - min(c["excess"] for c in curve[-5:]) <= 1.0:
            print(f"{tag}: early stop at {n_roll}", flush=True)
            break
    pool.close()
    g = np.array([c["excess"] for c in curve]); final = float(np.mean(g[-max(1, len(g) // 5):]))
    conv = next((c["rollout"] for i, c in enumerate(curve) if (g[i:] <= final + 1.0).all()), None)
    json.dump(dict(agent=agent, seed=seed, curve=curve, cap=cap, final_excess=final, rollouts_to_converge=conv, hours_to_converge=(conv * E.SEG_S / 3600 if conv else None), total_s=time.time() - t0),
              open(os.path.join(OUT, f"curve_{tag}.json"), "w"), indent=1)
    print(f"{tag}: done, final excess {final:.2f}, converged at {conv}, {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 3, int(sys.argv[4]) if len(sys.argv) > 4 else 300)
