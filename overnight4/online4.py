#!/usr/bin/env python3
"""Route 1: RL on top of the rule, in situ with an assumed sim-to-real gap (brief 4). Builds on overnight2/online.py.
Family F = setups in the oracle set (within 0.3 points of the best) for >= 5 % of training mixes, plus R*'s picks and
the best single safe setup (cap 12). Methods on F: H (hybrid: contextual Thompson sampling, per-arm Bayesian ridge on the
8 numbers with prior mean from the offline selector's predicted score; bootstrapping: a non-R* arm is installed only when
its posterior probability of beating R*'s arm by margin m is >= 0.9; safe fallback as brief 2), H-nofb (no fallback),
LinUCB over F, PPO warm start over F (M3 of brief 2 restricted to F), frozen R*, frozen selector, M5 (hybrid with the
route 4 log-trained prior, when available). Schedules: S1 = grid cells, S2 = 12 mixes drawn from the pooled test mixes.
Gap models G1(d), d in {0.5, 1.0, 1.8, 3.0}; G2(sigma), sigma in {0.5, 1.0, 2.0}; G0. 40 schedules x 3 seeds, H = 360.
Usage: python3 overnight4/online4.py family | tune | run <S1|S2> [procs] | analyse"""
import json
import os
import pickle
import sys
import time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import space as X                                                  # noqa: E402
import ps_study3 as S                                              # noqa: E402
import overnight.sla as sla                                        # noqa: E402
import overnight.analyse_grid as AG                                # noqa: E402
import overnight4.gen4 as G4                                       # noqa: E402
import overnight4.rules4 as R4                                     # noqa: E402

V4 = os.path.join(ROOT, "results", "v4")
ONL = os.path.join(V4, "online")
SESS = os.path.join(ONL, "sessions")
SETUPS = sla.all_setups()
IDX = {c: i for i, c in enumerate(SETUPS)}
GAPS = ["G0", "G1:0.5", "G1:1.0", "G1:1.8", "G1:3.0", "G2:0.5", "G2:1.0", "G2:2.0"]
BLOCK = 30
H = 360
_W = {}


# ------------------------------------------------------------------------------------------------ family F
def build_family():
    J = G4.register_all()
    parts = ["trainU"] + (["curr"] if J.get("curr") else [])
    M = {}
    descr = {}
    for p in parts:
        Mp, _ = R4.load_table(p)
        for k in J[p]:
            if k in Mp and len(Mp[k]) >= len(SETUPS):
                M[k] = Mp[k]; descr[k] = J[p][k]
    rs = pickle.load(open(os.path.join(V4, "rstar.pkl"), "rb"))
    f = R4.NONLEARNED.get(rs["rstar"]) or R4.r4(rs["a"], rs["b"])
    counts = {}
    for k in M:
        best = max(M[k][c]["s20"] for c in SETUPS)
        for c in SETUPS:
            if M[k][c]["s20"] >= best - 0.3:
                counts[c] = counts.get(c, 0) + 1
    n = len(M)
    fam = [c for c, v in sorted(counts.items(), key=lambda x: -x[1]) if v / n >= 0.05]
    picks = sorted({f(*R4.feats(descr[k])) for k in M})
    gates = json.load(open(os.path.join(ROOT, "results", "grid_sweep", "gates.json")))
    # structure-diverse fill (DECISIONS4 18): R* picks and the best single safe setup first, then the most frequent
    # oracle-set member of every (outer rule, drop rule, bucket) structure, then the remaining members by frequency
    F = []
    for c in picks + [gates["best_single_safe"]]:
        if c not in F:
            F.append(c)
    seen = {(S.parse_cid(c)["outer"], S.parse_cid(c)["wfq"], S.parse_cid(c)["drop"], S.parse_cid(c)["tb"]) for c in F}
    for c in fam:
        d = S.parse_cid(c)
        key = (d["outer"], d["wfq"], d["drop"], d["tb"])
        if key not in seen and c not in F:
            F.append(c); seen.add(key)
    for c in fam:
        if len(F) >= 12:
            break
        if c not in F:
            F.append(c)
    F = F[:12]
    json.dump(dict(F=F, rstar=rs["rstar"], rstar_picks=picks, oracle_set_share={c: counts.get(c, 0) / n for c in F}, n_training_mixes=n), open(os.path.join(ONL, "family.json"), "w"), indent=1)
    print("F", len(F), F)
    return F


# ------------------------------------------------------------------------------------------------ world
def world():
    if _W:
        return _W
    os.makedirs(SESS, exist_ok=True)
    J = G4.register_all()
    fam = json.load(open(os.path.join(ONL, "family.json")))
    F = fam["F"]
    rs = pickle.load(open(os.path.join(V4, "rstar.pkl"), "rb"))
    rstar_fn = R4.NONLEARNED.get(rs["rstar"]) or R4.r4(rs["a"], rs["b"])
    st = json.load(open(G4.STATES))
    # pooled mixes with B-seed tables: grid (run 1 table, seeds 6..10 as "B") and the test parts present
    pools = {}
    import overnight2.metrics as MT
    T = MT.Table()
    for i, k in enumerate(T.cells):
        R = T.R[k]
        pools[k] = dict(source="grid", reg=T.reg[k], descr=dict(vg_ach=T.vg[k], voice_ach=T.J["grid"][k]["voice_ach"], gaming_ach=T.J["grid"][k]["gaming_ach"], be_ach=T.J["grid"][k]["be_ach"], heavy=None),
                        runs={c: {r: x for r, x in R[c].items() if 6 <= r <= 10} for c in F if c in R},
                        states=np.array([o for sd in json.load(open(os.path.join(ROOT, "results", "offline", "obs_dense.json")))["samples"][k].values() for o in sd], np.float32))
    for part in ("ta", "tw", "tb"):
        d = os.path.join(V4, part)
        if not os.path.isdir(d):
            continue
        R, _ = AG.load_runs(d)
        for k in J[part]:
            if k not in R or k not in st:
                continue
            runs = {c: {r: x for r, x in R[k][c].items() if 6 <= r <= 10} for c in F if c in R[k]}
            if len(runs) < len(F) or any(len(v) < 5 for v in runs.values()):   # every arm needs all five B seeds
                continue
            pools[k] = dict(source=part, reg=J[part][k]["regime"], descr=J[part][k], runs=runs, states=np.array([o for sd in st[k].values() for o in sd], np.float32))
    keys = list(pools)
    nF = len(F)
    Ssim = np.full((len(keys), nF, 5), np.nan)
    VIOL = np.zeros((len(keys), nF, 5), bool)
    STARV = np.zeros((len(keys), nF, 5), bool)
    for i, k in enumerate(keys):
        for j, c in enumerate(F):
            for t, (r, x) in enumerate(sorted(pools[k]["runs"][c].items())):
                Ssim[i, j, t] = x["s20"]; VIOL[i, j, t] = x["viol"]; STARV[i, j, t] = x["starved"]
    late = np.array([S.parse_cid(c)["drop"] == "late" for c in F])
    hard = np.array([pools[k]["reg"] != "light" for k in keys])
    reg_idx = np.array([("light", "near capacity", "overload").index(pools[k]["reg"]) for k in keys])
    rstar_arm = np.array([F.index(rstar_fn(*R4.feats(pools[k]["descr"]))) if rstar_fn(*R4.feats(pools[k]["descr"])) in F else -1 for k in keys])
    # offline selector (frozen, uniform pool, boosted classifier) for the prior and the frozen-selector comparator
    sel = None
    sp = os.path.join(ROOT, "FROZEN", "models", "uniform", "hgb_reg_s0.pkl")
    if os.path.exists(sp):
        import overnight4.eval4 as E4
        sel = E4.load_pickle(sp)
    _W.update(J=J, F=F, keys=keys, pools=pools, Ssim=Ssim, VIOL=VIOL, STARV=STARV, late=late, hard=hard, reg_idx=reg_idx, rstar_arm=rstar_arm, sel=sel,
              grid_idx=[i for i, k in enumerate(keys) if pools[k]["source"] == "grid"], test_idx=[i for i, k in enumerate(keys) if pools[k]["source"] != "grid"])
    # prior score matrices per pool (state x arm), computed once and cached on disk (results/v4/online/prior_cache.npz);
    # the per-decision 528-regressor prediction made a session take 18 s
    cache = os.path.join(ONL, "prior_cache.npz")
    if os.path.exists(cache):
        z = np.load(cache, allow_pickle=True)
        _W["prior"] = {k: z[f"p__{k}"] for k in keys if f"p__{k}" in z}
        if any(f"m5__{k}" in z for k in keys):
            _W["prior_m5"] = {k: z[f"m5__{k}"] for k in keys if f"m5__{k}" in z}
        missing = [k for k in keys if k not in _W["prior"]]
    else:
        _W["prior"] = {}
        missing = keys
    if missing:
        def prior_matrix(policy, states):
            if hasattr(policy, "model") and hasattr(policy.model, "n_jobs"):
                policy.model.n_jobs = 1
            Sc = policy.predict_scores(states)
            return np.array([[row[IDX[c]] for c in F] for row in Sc], np.float32)
        for k in missing:
            _W["prior"][k] = prior_matrix(sel, pools[k]["states"]) if sel is not None else np.zeros((len(pools[k]["states"]), len(F)), np.float32)
        p5 = os.path.join(V4, "route4", "pipeline_prior.pkl")
        if os.path.exists(p5):
            import overnight4.eval4 as E4
            pol5 = E4.load_pickle(p5)
            _W.setdefault("prior_m5", {})
            for k in missing:
                _W["prior_m5"][k] = prior_matrix(pol5, pools[k]["states"])
        arrays = {f"p__{k}": v for k, v in _W["prior"].items()}
        arrays.update({f"m5__{k}": v for k, v in _W.get("prior_m5", {}).items()})
        np.savez(cache, **arrays)
    return _W


class Gap:
    def __init__(self, spec):
        self.kind = spec.split(":")[0]
        self.val = float(spec.split(":")[1]) if ":" in spec else 0.0

    def shift(self, rng, W):
        sh = np.zeros((len(W["keys"]), len(W["F"])))
        if self.kind == "G1":
            sh[np.ix_(W["hard"], W["late"])] = -self.val
        elif self.kind == "G2":
            bias = rng.normal(0.0, self.val, size=(3, len(W["F"])))
            sh = bias[W["reg_idx"]]
        return sh


class Session:
    def __init__(self, source, schedule_id, learner_seed, gap, fallback=True, lag=0, h=H):
        W = world()
        self.W, self.H, self.fallback, self.lag = W, h, fallback, lag
        self.rng = np.random.default_rng([schedule_id, 7, 44])
        self.lrng = np.random.default_rng([learner_seed, schedule_id, 11, 44])
        if source == "S1":
            cells = W["grid_idx"]
            order = self.rng.permutation(cells)
        else:
            cells = W["test_idx"]
            order = self.rng.choice(cells, size=12, replace=False)
        self.cell_at = np.repeat(order, BLOCK)[:h]
        self.shift = Gap(gap).shift(np.random.default_rng([schedule_id, 1000, 44]), W)
        self.S_true_mean = np.nanmean(W["Ssim"], axis=2) + self.shift
        self.oracle_true = np.argmax(self.S_true_mean, axis=1)
        self.t, self.prev, self.fb_left, self.flags = 0, None, 0, []
        self.log = dict(installed=[], regret=[], reward=[], viol=[], starved=[], switch=[], fallback=[], cell=[], obs=[])

    def obs(self):
        t = self.t
        cell = self.cell_at[t]
        if self.lag and t > 0 and self.cell_at[t - 1] != cell:
            cell = self.cell_at[t - 1]
        st = self.W["pools"][self.W["keys"][cell]]["states"]
        self._cell_obs, self._idx = cell, int(self.rng.integers(len(st)))
        return st[self._idx]

    def prior(self, which="prior"):
        return self.W[which][self.W["keys"][self._cell_obs]][self._idx]

    def rstar(self):
        return int(self.W["rstar_arm"][self.cell_at[self.t]])

    def step(self, a, obs):
        W = self.W
        cell = self.cell_at[self.t]
        arm = int(a)
        fb = False
        if self.fallback and self.fb_left > 0:
            arm = max(self.rstar(), 0); fb = True; self.fb_left -= 1
        rep = int(self.rng.integers(5))
        r = float(W["Ssim"][cell, arm, rep] + self.shift[cell, arm])
        sw = self.prev is not None and arm != self.prev
        viol, starv = bool(W["VIOL"][cell, arm, rep]), bool(W["STARV"][cell, arm, rep])
        self.flags.append(viol or starv)
        if self.fallback and self.fb_left == 0 and any(self.flags[-3:]):
            self.fb_left = 6; self.log["fallback"].append(self.t); self.flags = []
        reg = float(self.S_true_mean[cell, self.oracle_true[cell]] - self.S_true_mean[cell, arm])
        L = self.log
        L["installed"].append(arm); L["regret"].append(reg); L["reward"].append(r); L["viol"].append(viol); L["starved"].append(starv); L["switch"].append(bool(sw)); L["cell"].append(int(cell)); L["obs"].append([float(x) for x in obs])
        self.prev = arm
        self.t += 1
        return r, self.t >= self.H


# ------------------------------------------------------------------------------------------------ agents over F
def feat(obs):
    return np.concatenate([[1.0], np.asarray(obs, float)])


def prior_scores(obs_batch):
    """prior mean score per arm from the frozen offline selector (boosted regressor), else zeros"""
    W = world()
    if W["sel"] is None:
        return np.zeros((len(obs_batch), len(W["F"])))
    Sc = W["sel"].predict_scores(obs_batch)
    return np.array([[row[IDX[c]] for c in W["F"]] for row in Sc])


class Hybrid:
    """contextual Thompson sampling, per-arm Bayesian ridge; prior mean from the selector (as an offset); bootstrapping to R*"""

    def __init__(self, nF, rng, strength=5.0, margin=0.0, p_switch=0.9, noise=3.0, bootstrap=True, prior_fn=None):
        d = 9
        self.A = np.array([np.eye(d) * strength for _ in range(nF)])
        self.b = np.zeros((nF, d))
        self.rng, self.margin, self.p_switch, self.noise, self.bootstrap, self.prior_fn = rng, margin, p_switch, noise, bootstrap, prior_fn

    def pick(self, obs, rstar_arm, pri=None):
        x = feat(obs)
        if pri is None:
            pri = self.prior_fn([obs])[0] if self.prior_fn else np.zeros(len(self.A))
        mu, var = np.zeros(len(self.A)), np.zeros(len(self.A))
        for a in range(len(self.A)):
            Ainv = np.linalg.inv(self.A[a])
            th = Ainv @ self.b[a]
            mu[a] = pri[a] + th @ x                                   # the ridge models the residual over the prior
            var[a] = self.noise ** 2 * (x @ Ainv @ x)
        samp = mu + np.sqrt(var) * self.rng.standard_normal(len(mu))
        a = int(np.argmax(samp))
        if self.bootstrap and rstar_arm >= 0 and a != rstar_arm:
            diff_mean = mu[a] - mu[rstar_arm] - self.margin
            diff_sd = np.sqrt(var[a] + var[rstar_arm]) + 1e-9
            from math import erf, sqrt
            p_beat = 0.5 * (1 + erf(diff_mean / (diff_sd * sqrt(2))))
            if p_beat < self.p_switch:
                a = rstar_arm
        return a, pri

    def update(self, obs, a, r, pri):
        x = feat(obs)
        self.A[a] += np.outer(x, x) / self.noise ** 2 * self.noise ** 2
        self.b[a] += (r - pri[a]) * x


class LinUCBF:
    def __init__(self, nF, alpha=0.5, lam=5.0):
        self.A = np.array([np.eye(9) * lam for _ in range(nF)]); self.b = np.zeros((nF, 9)); self.alpha = alpha

    def pick(self, obs, rstar_arm, pri=None):
        x = feat(obs)
        if pri is None:
            pri = prior_scores([obs])[0]
        v = []
        for a in range(len(self.A)):
            Ainv = np.linalg.inv(self.A[a]); th = Ainv @ self.b[a]
            v.append(pri[a] + th @ x + self.alpha * np.sqrt(x @ Ainv @ x))
        return int(np.argmax(v)), pri

    def update(self, obs, a, r, pri):
        x = feat(obs); self.A[a] += np.outer(x, x); self.b[a] += (r - pri[a]) * x


def run_session(job):
    W = world()
    m = job["method"]
    tag = f"{m}__{job['source']}__{job['gap'].replace(':', '')}__sch{job['schedule']}__s{job['seed']}"
    path = os.path.join(SESS, tag + ".json")
    if os.path.exists(path):
        return tag, "skip"
    sess = Session(job["source"], job["schedule"], job["seed"], job["gap"], fallback=job.get("fallback", True), lag=job.get("lag", 0), h=job.get("H", H))
    nF = len(W["F"])
    t0 = time.time()
    if m in ("H", "Hnofb", "M5"):
        which = "prior_m5" if (m == "M5" and "prior_m5" in W) else "prior"
        hp = json.load(open(os.path.join(ONL, "hybrid_tuned.json"))) if os.path.exists(os.path.join(ONL, "hybrid_tuned.json")) else dict(strength=5.0, margin=0.0)
        ag = Hybrid(nF, sess.lrng, strength=hp["strength"], margin=hp["margin"])
        while sess.t < sess.H:
            o = sess.obs(); a, pri = ag.pick(o, sess.rstar(), sess.prior(which)); r, done = sess.step(a, o); ag.update(o, a, r, pri)
    elif m == "LinUCB":
        ag = LinUCBF(nF)
        while sess.t < sess.H:
            o = sess.obs(); a, pri = ag.pick(o, sess.rstar(), sess.prior()); r, done = sess.step(a, o); ag.update(o, a, r, pri)
    elif m == "Rstar":
        while sess.t < sess.H:
            o = sess.obs(); a = max(sess.rstar(), 0); sess.step(a, o)
    elif m == "Selector":
        while sess.t < sess.H:
            o = sess.obs(); pri = sess.prior(); sess.step(int(np.argmax(pri)), o)
    elif m == "PPO":
        run_ppo_f(sess, job["seed"])
    else:
        raise ValueError(m)
    L = sess.log
    reg = np.array(L["regret"])
    out = dict(method=m, job=job, cum_regret=float(reg.sum()), regret=[round(x, 4) for x in reg], cell=L["cell"], installed=L["installed"], viol=L["viol"], starved=L["starved"],
               switches=int(sum(L["switch"])), fallback_triggers=len(L["fallback"]), viol_per100=100 * float(np.mean(L["viol"])), starved_per100=100 * float(np.mean(L["starved"])), seconds=time.time() - t0)
    json.dump(out, open(path, "w"))
    return tag, f"{out['cum_regret']:.1f}"


def run_ppo_f(sess, seed):
    """PPO warm start over F: BC to the arm of the selector's argmax on training states, then online MaskablePPO (no mask needed over F)"""
    import torch, torch.nn.functional as Fn, gymnasium as gym
    from sb3_contrib import MaskablePPO
    from sb3_contrib.common.wrappers import ActionMasker
    torch.set_num_threads(1)
    W = world()
    nF = len(W["F"])

    class Env(gym.Env):
        def __init__(self, s):
            super().__init__(); self.s = s
            self.action_space = gym.spaces.Discrete(nF); self.observation_space = gym.spaces.Box(0.0, 4.0, shape=(8,), dtype=np.float32)

        def reset(self, *, seed=None, options=None):
            self._o = self.s.obs() if self.s.t < self.s.H else np.zeros(8, np.float32); return np.asarray(self._o, np.float32), {}

        def action_masks(self):
            return np.ones(nF, bool)

        def step(self, a):
            r, done = self.s.step(int(a), self._o); self._o = self.s.obs() if not done else np.zeros(8, np.float32)
            return np.asarray(self._o, np.float32), r, done, False, {}
    env = ActionMasker(Env(sess), lambda e: e.action_masks())
    model = MaskablePPO("MlpPolicy", env, n_steps=30, batch_size=30, n_epochs=4, gamma=0.0, gae_lambda=1.0, learning_rate=1e-4, ent_coef=0.001, clip_range=0.1, seed=seed, verbose=0, device="cpu", policy_kwargs=dict(net_arch=[64, 64]))
    wp = os.path.join(ONL, f"warm_F_s{seed}.pt")
    if os.path.exists(wp):
        model.policy.load_state_dict(torch.load(wp))
    model.learn(total_timesteps=sess.H)


def bc_warm_f(seed):
    """behaviour cloning over F to the selector's argmax (training states)"""
    import torch, torch.nn.functional as Fn
    torch.set_num_threads(8)
    W = world()
    st = json.load(open(G4.STATES))
    J = W["J"]
    Xs = [o for p in ("trainU", "curr") for k in J.get(p, {}) if k in st for sd in st[k].values() for o in sd]
    Xs = np.array(Xs, np.float32)[::2]
    pri = prior_scores(Xs)
    ys = torch.as_tensor(pri.argmax(1))
    sess = Session("S1", 0, seed, "G0")
    import gymnasium as gym
    from sb3_contrib import MaskablePPO
    from sb3_contrib.common.wrappers import ActionMasker

    class Env(gym.Env):
        def __init__(self):
            super().__init__(); self.action_space = gym.spaces.Discrete(len(W["F"])); self.observation_space = gym.spaces.Box(0.0, 4.0, shape=(8,), dtype=np.float32)

        def reset(self, *, seed=None, options=None):
            return np.zeros(8, np.float32), {}

        def action_masks(self):
            return np.ones(len(W["F"]), bool)

        def step(self, a):
            return np.zeros(8, np.float32), 0.0, True, False, {}
    model = MaskablePPO("MlpPolicy", ActionMasker(Env(), lambda e: e.action_masks()), n_steps=30, batch_size=30, seed=seed, verbose=0, device="cpu", policy_kwargs=dict(net_arch=[64, 64]))
    pol = model.policy
    opt = torch.optim.Adam(pol.parameters(), lr=1e-3)
    xt = torch.as_tensor(Xs)
    for ep in range(1500):
        opt.zero_grad(); loss = Fn.cross_entropy(pol.get_distribution(xt).distribution.logits, ys); loss.backward(); opt.step()
    torch.save(pol.state_dict(), os.path.join(ONL, f"warm_F_s{seed}.pt"))
    with torch.no_grad():
        acc = float((pol.get_distribution(xt).distribution.logits.argmax(1) == ys).float().mean())
    return acc


def tune_hybrid():
    """prior strength and margin on TRAINING schedules: S1-like schedules built from training mixes are not available with
    B seeds (training tables have seeds 11-15 only), so tuning uses the grid cells (S1) with schedule ids 900-903 and the
    gap G1:1.0; the test schedules use ids 0-39 (DECISIONS4 12)"""
    best = None
    res = {}
    for strength in (1.0, 5.0, 20.0):
        for margin in (0.0, 0.5):
            regs = []
            for sch in (900, 901, 902, 903):
                sess = Session("S1", sch, 0, "G1:1.0")
                ag = Hybrid(len(world()["F"]), sess.lrng, strength=strength, margin=margin)
                while sess.t < sess.H:
                    o = sess.obs(); a, pri = ag.pick(o, sess.rstar(), sess.prior()); r, _ = sess.step(a, o); ag.update(o, a, r, pri)
                regs.append(float(np.sum(sess.log["regret"])))
            res[f"{strength}|{margin}"] = float(np.mean(regs))
            if best is None or res[f"{strength}|{margin}"] < best[0]:
                best = (res[f"{strength}|{margin}"], strength, margin)
    json.dump(dict(strength=best[1], margin=best[2], grid=res), open(os.path.join(ONL, "hybrid_tuned.json"), "w"), indent=1)
    print("hybrid tuned", best, res)


def jobs_for(source, methods=("H", "Hnofb", "LinUCB", "PPO", "Rstar", "Selector", "M5"), n_sched=40, seeds=(0, 1, 2), gaps=GAPS):
    out = []
    for gap in gaps:
        for sch in range(n_sched):
            for sd in seeds:
                for m in methods:
                    if m == "M5" and not os.path.exists(os.path.join(V4, "route4", "pipeline_prior.pkl")):
                        continue
                    out.append(dict(method=m, source=source, gap=gap, schedule=sch, seed=sd, fallback=(m != "Hnofb")))
    return out


def main():
    os.makedirs(SESS, exist_ok=True)
    cmd = sys.argv[1]
    if cmd == "family":
        build_family()
    elif cmd == "tune":
        world()
        for sd in (0, 1, 2):
            print("BC over F seed", sd, "acc", bc_warm_f(sd))
        tune_hybrid()
    elif cmd == "run":
        source = sys.argv[2]
        procs = int(sys.argv[3]) if len(sys.argv) > 3 else 30
        jobs = jobs_for(source)
        todo = [j for j in jobs if not os.path.exists(os.path.join(SESS, f"{j['method']}__{j['source']}__{j['gap'].replace(':', '')}__sch{j['schedule']}__s{j['seed']}.json"))]
        print(f"{source}: {len(todo)} of {len(jobs)} sessions", flush=True)
        t0 = time.time()
        with Pool(procs, initializer=world) as pool:
            for k, (tag, msg) in enumerate(pool.imap_unordered(run_session, todo)):
                if k % 100 == 0 or k == len(todo) - 1:
                    print(f"{k + 1}/{len(todo)} {tag} {msg} elapsed {(time.time() - t0) / 60:.1f} min", flush=True)
        print("ROUTE1 RUN DONE", flush=True)
    elif cmd == "analyse":
        analyse()
    elif cmd == "prior":
        t0 = time.time(); W = world(); print(f"priors ready for {len(W['prior'])} pools in {time.time() - t0:.0f} s", flush=True)


def analyse():
    """break-even map: relative regret reduction of the hybrid vs the frozen rule and vs the frozen selector against gap
    size, per gap family and schedule source; g* = smallest gap with >= 30 % and CI excluding 0; H-R1"""
    import glob
    from collections import defaultdict
    import overnight4.eval4 as E4
    D = defaultdict(list)
    for f in glob.glob(os.path.join(SESS, "*.json")):
        d = json.load(open(f))
        D[(d["method"], d["job"]["source"], d["job"]["gap"])].append(d)
    L = ["# Route 1 break-even map (ASSUMED reality gaps; regret on the gapped scores; 40 schedules x 3 seeds, H = 360)", "",
         "Values: cumulative regret mean ± std / violations per 100 decisions (voice + starvation) / fallback triggers / switches per hour; reductions = 1 - hybrid / comparator with paired bootstrap 95 % CI over schedules.", ""]
    res = {}
    for source in ("S1", "S2"):
        L += [f"## schedule source {source}", "", "| gap | hybrid H | H no fallback | LinUCB | PPO warm | frozen R* | frozen selector | M5 (route 4 prior) | H vs R* reduction [CI] | H vs selector reduction [CI] |", "|---|---|---|---|---|---|---|---|---|---|"]
        for gap in GAPS:
            row = {}
            for m in ("H", "Hnofb", "LinUCB", "PPO", "Rstar", "Selector", "M5"):
                L_ = D.get((m, source, gap), [])
                if L_:
                    per_sch = defaultdict(list)
                    for d in L_:
                        per_sch[d["job"]["schedule"]].append(d["cum_regret"])
                    row[m] = dict(mean=float(np.mean([d["cum_regret"] for d in L_])), std=float(np.std([d["cum_regret"] for d in L_])), viol=float(np.mean([d["viol_per100"] + d["starved_per100"] for d in L_])),
                                  fb=float(np.mean([d["fallback_triggers"] for d in L_])), sw=float(np.mean([d["switches"] for d in L_])), per_sch={s: float(np.mean(v)) for s, v in per_sch.items()})
            if "H" in row:
                for comp in ("Rstar", "Selector"):
                    if comp in row:
                        common = sorted(set(row["H"]["per_sch"]) & set(row[comp]["per_sch"]))
                        h = np.array([row["H"]["per_sch"][s] for s in common]); c = np.array([row[comp]["per_sch"][s] for s in common])
                        red = 1 - h.sum() / max(c.sum(), 1e-9)
                        rng = np.random.default_rng(0)
                        bs = []
                        for _ in range(2000):
                            i = rng.integers(len(common), size=len(common))
                            bs.append(1 - h[i].sum() / max(c[i].sum(), 1e-9))
                        row[f"red_{comp}"] = dict(value=float(red), ci=(float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))))
            res[f"{source}|{gap}"] = row
            f = lambda m: (f"{row[m]['mean']:.1f} ± {row[m]['std']:.1f} / {row[m]['viol']:.2f} / {row[m]['fb']:.1f} / {row[m]['sw']:.0f}" if m in row else "")
            g = lambda c: (f"{100 * row[c]['value']:+.0f} % [{100 * row[c]['ci'][0]:+.0f}, {100 * row[c]['ci'][1]:+.0f}]" if c in row else "")
            L.append(f"| {gap} | {f('H')} | {f('Hnofb')} | {f('LinUCB')} | {f('PPO')} | {f('Rstar')} | {f('Selector')} | {f('M5')} | {g('red_Rstar')} | {g('red_Selector')} |")
        L.append("")
    # H-R1 on S1 and S2 separately
    verdict = {}
    for source in ("S1", "S2"):
        ok_gaps, harm = [], []
        for gap in GAPS:
            row = res.get(f"{source}|{gap}", {})
            if "red_Rstar" in row and "H" in row and "Rstar" in row:
                r = row["red_Rstar"]
                if r["value"] >= 0.30 and r["ci"][0] > 0 and row["H"]["viol"] <= row["Rstar"]["viol"] + 0.5:
                    ok_gaps.append(gap)
                if row["H"]["mean"] > 1.1 * row["Rstar"]["mean"]:
                    harm.append(gap)
        verdict[source] = dict(gaps_with_30pct=ok_gaps, harm_gaps=harm, g_star=(ok_gaps[0] if ok_gaps else None), passed=bool(ok_gaps and not harm))
        L.append(f"H-R1 on {source}: gaps with >= 30 % reduction vs R* (CI > 0, violations within 0.5): {ok_gaps if ok_gaps else 'none'}; gaps where the hybrid exceeds 1.1 x R*: {harm if harm else 'none'} -> **{'PASS' if verdict[source]['passed'] else 'FAIL'}**")
    open(os.path.join(ONL, "breakeven.md"), "w").write("\n".join(L) + "\n")
    json.dump(dict(rows=res, HR1=verdict), open(os.path.join(ONL, "breakeven.json"), "w"), indent=1, default=float)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, axes = plt.subplots(1, 2, figsize=(10, 4))
        for ax, source in zip(axes, ("S1", "S2")):
            for fam, color in (("G1", "C0"), ("G2", "C1")):
                xs = [float(g.split(":")[1]) for g in GAPS if g.startswith(fam) and f"red_Rstar" in res.get(f"{source}|{g}", {})]
                ys = [100 * res[f"{source}|{g}"]["red_Rstar"]["value"] for g in GAPS if g.startswith(fam) and "red_Rstar" in res.get(f"{source}|{g}", {})]
                lo = [100 * res[f"{source}|{g}"]["red_Rstar"]["ci"][0] for g in GAPS if g.startswith(fam) and "red_Rstar" in res.get(f"{source}|{g}", {})]
                hi = [100 * res[f"{source}|{g}"]["red_Rstar"]["ci"][1] for g in GAPS if g.startswith(fam) and "red_Rstar" in res.get(f"{source}|{g}", {})]
                if xs:
                    ax.errorbar(xs, ys, yerr=[np.array(ys) - np.array(lo), np.array(hi) - np.array(ys)], marker="o", capsize=3, color=color, label=f"{fam} vs frozen rule")
                ys2 = [100 * res[f"{source}|{g}"]["red_Selector"]["value"] for g in GAPS if g.startswith(fam) and "red_Selector" in res.get(f"{source}|{g}", {})]
                if ys2:
                    ax.plot(xs[:len(ys2)], ys2, marker="s", ls="--", color=color, alpha=0.6, label=f"{fam} vs frozen selector")
            ax.axhline(30, color="k", ls=":", lw=1); ax.axhline(0, color="grey", lw=0.8)
            ax.set_xlabel("gap size (score points; ASSUMED)"); ax.set_ylabel("hybrid regret reduction (%)"); ax.set_title(f"schedule source {source}", fontsize=9); ax.grid(alpha=0.3); ax.legend(fontsize=7)
        fig.suptitle("Route 1 break-even map (regret vs the oracle on the gapped scores; 40 schedules x 3 seeds, H = 360)", fontsize=9)
        fig.tight_layout(); fig.savefig(os.path.join(ONL, "breakeven.png"), dpi=140)
    except Exception as e:
        print("plot failed", repr(e))
    print("\n".join(L[-2:]))


if __name__ == "__main__":
    main()
