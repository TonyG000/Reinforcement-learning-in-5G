#!/usr/bin/env python3
"""T4: online learning under one-score feedback with an assumed sim-to-real gap (brief 2, section 3).
Data: run 1 grid table (528 setups x 12 cells x 10 seeds, core20 score at lambda 20). S_true = S_sim + gap:
  G0 none; G1(d) every drop-late setup loses d in near-capacity and overload cells (ASSUMED from the 14 Oct testbed note,
  DECISIONS2 7); G2(sigma) Gaussian bias per (setup, regime), fixed per session.
Session: H decisions (10 s each); the 12 cells in a fresh random order per session, 30 decisions each (H = 360), repeated
with new orders for H = 1080. Observation: a measured-style state of the current cell (dense samples, random seed and
window); option lag = 1. Action: one setup of the action set, masked on the logits (mask looked up from the observation:
the allowed set of the mix whose nominal state is nearest to the estimate, corrected bounds v2). Reward: S_true of the
installed setup on a random seed of the cell, minus kappa per switch. Regret on S_true means. Safe fallback (M4): if any of
the last 3 decisions had a voice violation or best-effort starvation (sampled run flags), install B for 6 decisions.
Methods: M1 frozen offline selector; M2 MaskablePPO cold; M3 MaskablePPO warm (behaviour cloning to the S_sim-oracle
picks of the training mixes); M4 = M3 + fallback; M5 PCF-reach warm (8 setups, drop-late default); M6 LinUCB (disjoint,
ridge prior from the offline table); M7 epsilon-greedy over the selector's predicted scores.
Usage: python3 overnight2/online.py bc | alpha | run <jobs file> [procs] | smoke"""
import json
import os
import pickle
import sys
import time
from multiprocessing import Pool

import numpy as np
import gymnasium as gym

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import space as X                                                  # noqa: E402
import ps_study3 as S                                              # noqa: E402
import overnight.sla as sla                                        # noqa: E402
import overnight.grid as G                                         # noqa: E402
import overnight.analyse_grid as AG                                # noqa: E402
import overnight2.metrics as MT                                    # noqa: E402

OUT = os.path.join(ROOT, "results", "online")
SESS = os.path.join(OUT, "sessions")
PCF_LATE = [f"1pc|-|{o}|FIFO|late|{tb}" for o in ("SP", "WFQ-gbr", "WFQ-prio", "WFQ-pdb") for tb in ("none", "flow")]
EPS_REGRET = 0.3
BLOCK = 30
PPO_COLD = dict(learning_rate=3e-4, ent_coef=0.01, clip_range=0.2)
PPO_WARM = dict(learning_rate=1e-4, ent_coef=0.001, clip_range=0.1)

_W = {}


def world():
    """loaded once per process: tables, states, masks"""
    if _W:
        return _W
    T = MT.Table()
    J = T.J
    cells = T.cells
    setups = T.setups
    idx = {c: i for i, c in enumerate(setups)}
    S_sim = np.full((len(cells), len(setups), 10), np.nan)
    VIOL = np.zeros((len(cells), len(setups), 10), bool)
    STARV = np.zeros((len(cells), len(setups), 10), bool)
    for i, k in enumerate(cells):
        for c in setups:
            for rep, x in T.R[k][c].items():
                S_sim[i, idx[c], rep - 1] = x["s20"]
                VIOL[i, idx[c], rep - 1] = x["viol"]
                STARV[i, idx[c], rep - 1] = x["starved"]
    late = np.array([S.parse_cid(c)["drop"] == "late" for c in setups])
    hard = np.array([T.reg[k] in ("near capacity", "overload") for k in cells])
    reg_idx = np.array([("light", "near capacity", "overload").index(T.reg[k]) for k in cells])
    dense = json.load(open(os.path.join(ROOT, "results", "offline", "obs_dense.json")))["samples"]
    states = {k: np.array([o for sd in dense[k].values() for o in sd], dtype=np.float32) for k in cells}
    # mask lookup from the observation: nearest mix (grid + training) in nominal-state space -> allowed set (v2 bounds)
    mg = json.load(open(os.path.join(ROOT, "results", "bounds", "mask_grid_v2.json")))["masks"]
    mt = json.load(open(os.path.join(ROOT, "results", "bounds", "mask_train_v2.json")))["masks"]
    mix_keys = list(J["grid"]) + list(J["train"])
    D = np.array([X.descriptor(k) for k in mix_keys], dtype=np.float32)
    allowed = {}
    for k in mix_keys:
        al = set((mg if k in mg else mt)[k]["allowed"])
        allowed[k] = np.array([c in al for c in setups])
    gates = json.load(open(os.path.join(ROOT, "results", "grid_sweep", "gates.json")))
    _W.update(T=T, J=J, cells=cells, setups=setups, idx=idx, S_sim=S_sim, VIOL=VIOL, STARV=STARV, late=late, hard=hard, reg_idx=reg_idx,
              states=states, mix_keys=mix_keys, D=D, allowed=allowed, bss=gates["best_single_safe"],
              train_states=None)
    return _W


def mask_from_obs(obs, action_set_idx):
    W = world()
    j = int(np.argmin(np.linalg.norm(W["D"] - np.asarray(obs, np.float32), axis=1)))
    al = W["allowed"][W["mix_keys"][j]][action_set_idx]
    if not al.any():
        al = np.ones(len(action_set_idx), bool)
    return al


class Gap:
    def __init__(self, spec):
        self.spec = spec                                          # "G0" | "G1:0.5" | "G2:1.0"
        self.kind = spec.split(":")[0]
        self.val = float(spec.split(":")[1]) if ":" in spec else 0.0

    def shift(self, rng):
        """additive shift[cell, setup] for one session"""
        W = world()
        sh = np.zeros((len(W["cells"]), len(W["setups"])))
        if self.kind == "G1":
            sh[np.ix_(W["hard"], W["late"])] = -self.val
        elif self.kind == "G2":
            bias = rng.normal(0.0, self.val, size=(3, len(W["setups"])))     # per (regime, setup)
            sh = bias[W["reg_idx"]]
        return sh


class Session:
    """the environment of one session (plain python; wrapped as gym for PPO)"""

    def __init__(self, schedule_id, learner_seed, H, gap, action_set, mask_on=True, kappa=0.0, fallback=False, lag=0):
        W = world()
        self.W = W
        self.H, self.kappa, self.fallback, self.lag, self.mask_on = H, kappa, fallback, lag, mask_on
        self.aset = np.array([W["idx"][c] for c in action_set])      # indices into setups
        self.rng = np.random.default_rng([schedule_id, 7])            # schedule: cell order, reward seeds, observation samples
        self.lrng = np.random.default_rng([learner_seed, schedule_id, 11])
        n_pass = int(np.ceil(H / (BLOCK * len(W["cells"]))))
        order = np.concatenate([self.rng.permutation(len(W["cells"])) for _ in range(n_pass)])
        self.cell_at = np.repeat(order, BLOCK)[:H]
        self.shift = Gap(gap).shift(np.random.default_rng([schedule_id, 1000]))
        self.S_true_mean = np.nanmean(W["S_sim"], axis=2) + self.shift
        self.oracle_true = np.argmax(self.S_true_mean, axis=1)
        self.B = W["idx"][W["bss"]]
        self.t = 0
        self.prev = None
        self.fb_left = 0
        self.flags = []
        self.log = dict(installed=[], regret=[], reward=[], viol=[], starved=[], switch=[], fallback=[], cell=[], obs=[], raw_action=[])

    def obs(self):
        t = self.t
        cell = self.cell_at[t]
        if self.lag and t > 0 and self.cell_at[t - 1] != cell:
            cell = self.cell_at[t - 1]
        st = self.W["states"][self.W["cells"][cell]]
        return st[self.rng.integers(len(st))]

    def mask(self, obs):
        if not self.mask_on:
            return np.ones(len(self.aset), bool)
        return mask_from_obs(obs, self.aset)

    def step(self, a, obs):
        """a = index into the action set; -> reward, done"""
        W = self.W
        cell = self.cell_at[self.t]
        setup = int(self.aset[a])
        fb = False
        if self.fallback and self.fb_left > 0:
            setup, fb = self.B, True
            self.fb_left -= 1
        rep = int(self.rng.integers(10))
        r = float(W["S_sim"][cell, setup, rep] + self.shift[cell, setup])
        sw = self.prev is not None and setup != self.prev
        if sw:
            r -= self.kappa
        viol, starv = bool(W["VIOL"][cell, setup, rep]), bool(W["STARV"][cell, setup, rep])
        self.flags.append(viol or starv)
        if self.fallback and self.fb_left == 0 and any(self.flags[-3:]):
            self.fb_left = 6
            self.log["fallback"].append(self.t)
            self.flags = []
        reg = float(self.S_true_mean[cell, self.oracle_true[cell]] - self.S_true_mean[cell, setup])
        L = self.log
        L["installed"].append(setup); L["regret"].append(reg); L["reward"].append(r); L["viol"].append(viol); L["starved"].append(starv)
        L["switch"].append(bool(sw)); L["cell"].append(int(cell)); L["obs"].append([float(x) for x in obs]); L["raw_action"].append(int(self.aset[a]))
        self.prev = setup
        self.t += 1
        return r, self.t >= self.H


class GymSession(gym.Env):
    """gym wrapper for MaskablePPO"""

    def __init__(self, sess):
        super().__init__()
        self.s = sess
        self.action_space = gym.spaces.Discrete(len(sess.aset))
        self.observation_space = gym.spaces.Box(0.0, 4.0, shape=(8,), dtype=np.float32)
        self.metadata = {}
        self.spec = None
        self.render_mode = None
        self._obs = None

    def reset(self, *, seed=None, options=None):
        self._obs = self.s.obs() if self.s.t < self.s.H else np.zeros(8, np.float32)
        return np.asarray(self._obs, np.float32), {}

    def action_masks(self):
        return self.s.mask(self._obs)

    def step(self, a):
        r, done = self.s.step(int(a), self._obs)
        self._obs = self.s.obs() if not done else np.zeros(8, np.float32)
        return np.asarray(self._obs, np.float32), r, done, False, {}

    def close(self):
        pass


def make_ppo(env, seed, warm, action_n):
    from sb3_contrib import MaskablePPO
    from sb3_contrib.common.wrappers import ActionMasker
    e = ActionMasker(env, lambda en: en.action_masks())
    kw = PPO_WARM if warm else PPO_COLD
    m = MaskablePPO("MlpPolicy", e, n_steps=BLOCK, batch_size=BLOCK, n_epochs=4, gamma=0.0, gae_lambda=1.0, seed=seed, verbose=0, device="cpu",
                    policy_kwargs=dict(net_arch=[128, 128]), **kw)
    return m


def train_table():
    """training table (cached): Mt[mix][setup] means, dense states"""
    W = world()
    if W.get("train_states") is None:
        J = W["J"]
        train = list(J["train"])
        Rt, _ = AG.load_runs(os.path.join(ROOT, "results", "grid_sweep", "train"))
        Mt = AG.summarise(Rt, train)
        dense = json.load(open(os.path.join(ROOT, "results", "offline", "obs_dense.json")))["samples"]
        W["train_states"] = (train, Mt, dense)
    return W["train_states"]


def train_states_and_labels(action_set):
    """behaviour-cloning data: dense measured-style states of the training mixes -> index (in the action set) of the
    S_sim-oracle pick of the mix within the action set"""
    W = world()
    train, Mt, dense = train_table()
    Xs, ys = [], []
    for k in train:
        if len(Mt[k]) < len(W["setups"]):
            continue
        best = int(np.argmax([Mt[k][c]["s20"] for c in action_set]))
        for sd in dense[k].values():
            for o in sd:
                Xs.append(o)
                ys.append(best)
    return np.array(Xs, np.float32), np.array(ys)


def bc_pretrain(action_set, seed, path, epochs=2000):
    import torch
    import torch.nn.functional as F
    torch.set_num_threads(4)
    torch.manual_seed(seed)
    Xs, ys = train_states_and_labels(action_set)
    sess = Session(0, seed, 30, "G0", action_set)
    model = make_ppo(GymSession(sess), seed, True, len(action_set))
    pol = model.policy
    opt = torch.optim.Adam(pol.parameters(), lr=1e-3)
    xt, yt = torch.as_tensor(Xs), torch.as_tensor(ys)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs)
    for ep in range(epochs):
        opt.zero_grad()
        dist = pol.get_distribution(xt)
        logits = dist.distribution.logits
        loss = F.cross_entropy(logits, yt)
        loss.backward()
        opt.step()
        sched.step()
    with torch.no_grad():
        acc = float((pol.get_distribution(xt).distribution.logits.argmax(1) == yt).float().mean())
    torch.save(pol.state_dict(), path)
    return acc, float(loss)


def warm_path(aset_name, seed):
    return os.path.join(OUT, f"warm_{aset_name}_s{seed}.pt")


# ------------------------------------------------------------------------------------------------ methods
def run_ppo(sess, seed, warm, aset_name, record_override=True):
    import torch
    env = GymSession(sess)
    model = make_ppo(env, seed, warm, len(sess.aset))
    if warm:
        model.policy.load_state_dict(torch.load(warm_path(aset_name, seed)))
    model.learn(total_timesteps=sess.H)
    over = None
    if record_override and sess.mask_on:
        obs = torch.as_tensor(np.array(sess.log["obs"], np.float32))
        with torch.no_grad():
            logits = model.policy.get_distribution(obs).distribution.logits.numpy()
        n = 0
        for o, lg in zip(sess.log["obs"], logits):
            m = sess.mask(np.array(o, np.float32))
            raw = int(np.argmax(lg))
            masked = int(np.argmax(np.where(m, lg, -1e9)))
            n += raw != masked
        over = n / len(logits)
    return over


def load_selector():
    """the pickled best selector was written by offline_selectors.py run as a script (class under __main__)"""
    import __main__
    import overnight2.offline_selectors as OSel
    __main__.Selector = OSel.Selector
    return pickle.load(open(os.path.join(ROOT, "results", "offline", "warm_start.pkl"), "rb"))["selector"]


def run_selector(sess, selector, eps=0.0, learn=False):
    """M1 (eps = 0) and M7 (eps > 0 with online means per (nearest cell, setup))"""
    W = world()
    setups = W["setups"]
    aset_cids = [setups[i] for i in sess.aset]
    means, counts = {}, {}
    while sess.t < sess.H:
        obs = sess.obs()
        m = sess.mask(obs)
        allowed = [aset_cids[i] for i in range(len(aset_cids)) if m[i]]
        sc = selector.predict_scores([obs])[0]                      # over all 528 setups
        pri = np.array([sc[W["idx"][c]] for c in aset_cids])
        if learn:
            j = int(np.argmin(np.linalg.norm(W["D"][:12] - obs, axis=1)))
            est = np.array([means.get((j, i), pri[i]) for i in range(len(aset_cids))])
        else:
            est = pri
        est = np.where(m, est, -np.inf)
        if eps > 0 and sess.lrng.random() < eps:
            a = int(sess.lrng.choice(np.flatnonzero(m)))
        else:
            a = int(np.argmax(est))
        r, done = sess.step(a, obs)
        if learn:
            key = (j, a)
            counts[key] = counts.get(key, 0) + 1
            means[key] = means.get(key, pri[a]) + (r - means.get(key, pri[a])) / counts[key]
    return None


class LinUCB:
    def __init__(self, n_arms, alpha, lam=1.0, prior=None):
        self.alpha = alpha
        d = 9
        self.A = np.array([np.eye(d) * lam for _ in range(n_arms)])
        self.b = np.zeros((n_arms, d))
        if prior is not None:
            self.A += prior[0]
            self.b += prior[1]

    @staticmethod
    def feat(obs):
        return np.concatenate([[1.0], np.asarray(obs, float)])

    def pick(self, obs, mask):
        x = self.feat(obs)
        best, bv = None, -np.inf
        for a in np.flatnonzero(mask):
            Ainv = np.linalg.inv(self.A[a])
            th = Ainv @ self.b[a]
            v = th @ x + self.alpha * np.sqrt(x @ Ainv @ x)
            if v > bv:
                best, bv = int(a), v
        return best

    def update(self, obs, a, r):
        x = self.feat(obs)
        self.A[a] += np.outer(x, x)
        self.b[a] += r * x


def linucb_prior(action_set):
    """ridge prior from the offline table: states of the training mixes -> mean score of each arm on that mix"""
    W = world()
    train, Mt, dense = train_table()
    Xs, Y = [], []
    for k in train:
        if len(Mt[k]) < len(W["setups"]):
            continue
        y = np.array([Mt[k][c]["s20"] for c in action_set])
        for sd in dense[k].values():
            for o in sd:
                Xs.append(LinUCB.feat(o))
                Y.append(y)
    Xs, Y = np.array(Xs), np.array(Y)
    w = 10.0 / len(Xs)                                             # prior weight: the whole offline table counts as 10 real observations per arm (DECISIONS2 12)
    A = np.array([w * Xs.T @ Xs for _ in range(len(action_set))])
    b = w * (Xs.T @ Y).T
    return A, b


def run_linucb(sess, alpha, prior):
    agent = LinUCB(len(sess.aset), alpha, prior=prior)
    while sess.t < sess.H:
        obs = sess.obs()
        m = sess.mask(obs)
        a = agent.pick(obs, m)
        r, done = sess.step(a, obs)
        agent.update(obs, a, r)
    return None


# ------------------------------------------------------------------------------------------------ jobs
def session_summary(sess, method, override):
    L = sess.log
    reg = np.array(L["regret"])
    H = sess.H
    return dict(method=method, H=H, cum_regret=float(reg.sum()), mean_regret=float(reg.mean()),
                regret=[round(x, 4) for x in reg], cell=L["cell"], installed=L["installed"], viol=L["viol"], starved=L["starved"],
                switches=int(sum(L["switch"])), fallback_triggers=len(L["fallback"]), override_rate=override,
                viol_per100=100.0 * float(np.mean(L["viol"])), starved_per100=100.0 * float(np.mean(L["starved"])))


def run_job(job):
    """job: dict(method, gap, schedule, seed, H, mask, kappa, fallback, lag, alpha, eps)"""
    tag = f"{job['method']}__{job['gap'].replace(':', '')}__H{job['H']}__sch{job['schedule']}__s{job['seed']}"
    path = os.path.join(SESS, tag + ".json")
    if os.path.exists(path):
        return tag, "skip"
    W = world()
    import torch
    torch.set_num_threads(1)
    m = job["method"]
    aset = PCF_LATE if m.startswith("M5") else W["setups"]
    aset_name = "pcf" if m.startswith("M5") else "upf"
    sess = Session(job["schedule"], job["seed"], job["H"], job["gap"], aset, mask_on=job.get("mask", True), kappa=job.get("kappa", 0.0),
                   fallback=job.get("fallback", False), lag=job.get("lag", 0))
    t0 = time.time()
    override = None
    if m.startswith("M1") or m.startswith("M7"):
        sel = load_selector()
        run_selector(sess, sel, eps=job.get("eps", 0.0), learn=m.startswith("M7"))
    elif m.startswith("M2"):
        override = run_ppo(sess, job["seed"], False, aset_name)
    elif m.startswith("M3") or m.startswith("M4") or m.startswith("M5"):
        override = run_ppo(sess, job["seed"], True, aset_name)
    elif m.startswith("M6"):
        prior = _prior_cache(aset_name, aset)
        run_linucb(sess, job["alpha"], prior)
    else:
        raise ValueError(m)
    out = session_summary(sess, m, override)
    out.update(job=job, seconds=time.time() - t0)
    json.dump(out, open(path, "w"))
    return tag, f"{out['cum_regret']:.1f} in {out['seconds']:.0f} s"


_PRIOR = {}


def _prior_cache(name, aset):
    if name not in _PRIOR:
        p = os.path.join(OUT, f"linucb_prior_{name}.npz")
        if os.path.exists(p):
            z = np.load(p)
            _PRIOR[name] = (z["A"], z["b"])
        else:
            A, b = linucb_prior(aset)
            np.savez(p, A=A, b=b)
            _PRIOR[name] = (A, b)
    return _PRIOR[name]


def main():
    os.makedirs(SESS, exist_ok=True)
    cmd = sys.argv[1]
    if cmd == "bc":
        W = world()
        for name, aset in (("upf", W["setups"]), ("pcf", PCF_LATE)):
            for seed in range(3):
                if os.path.exists(warm_path(name, seed)):
                    continue
                acc, loss = bc_pretrain(aset, seed, warm_path(name, seed))
                print(f"BC {name} seed {seed}: train accuracy {acc:.3f}, loss {loss:.3f}", flush=True)
        for name, aset in (("upf", W["setups"]), ("pcf", PCF_LATE)):
            _prior_cache(name, aset)
        print("priors saved")
    elif cmd == "alpha":
        res = {}
        for gap in ("G0", "G1:0.5", "G1:1.8", "G2:0.5", "G2:1.0"):
            best = None
            for alpha in (0.1, 0.5, 1.0):
                regs = []
                for sch in (999, 998):
                    sess = Session(sch, 0, 360, gap, world()["setups"])
                    run_linucb(sess, alpha, _prior_cache("upf", world()["setups"]))
                    regs.append(float(np.sum(sess.log["regret"])))
                res[f"{gap}|{alpha}"] = float(np.mean(regs))
                if best is None or res[f"{gap}|{alpha}"] < res[f"{gap}|{best}"]:
                    best = alpha
            res[f"{gap}|best"] = best
            print(gap, {a: round(res[f'{gap}|{a}'], 1) for a in (0.1, 0.5, 1.0)}, "best", best, flush=True)
        json.dump(res, open(os.path.join(OUT, "linucb_alpha.json"), "w"), indent=1)
    elif cmd == "run":
        jobs = json.load(open(sys.argv[2]))
        procs = int(sys.argv[3]) if len(sys.argv) > 3 else 31
        todo = [j for j in jobs if not os.path.exists(os.path.join(SESS, f"{j['method']}__{j['gap'].replace(':', '')}__H{j['H']}__sch{j['schedule']}__s{j['seed']}.json"))]
        print(f"{len(todo)} of {len(jobs)} sessions to run on {procs} procs", flush=True)
        t0 = time.time()
        with Pool(procs, initializer=world) as pool:
            for k, (tag, msg) in enumerate(pool.imap_unordered(run_job, todo)):
                if k % 25 == 0 or k == len(todo) - 1:
                    print(f"{k + 1}/{len(todo)} {tag}: {msg}; elapsed {(time.time() - t0) / 60:.1f} min", flush=True)
        print("RUN DONE", flush=True)
    elif cmd == "smoke":
        W = world()
        for gap in ("G0", "G1:1.8", "G2:1.0"):
            for sch in (0, 1):
                sel = load_selector()
                s1 = Session(sch, 0, 60, gap, W["setups"])
                run_selector(s1, sel)
                s3 = Session(sch, 0, 60, gap, W["setups"])
                o3 = run_ppo(s3, 0, True, "upf")
                s6 = Session(sch, 0, 60, gap, W["setups"])
                run_linucb(s6, 0.5, _prior_cache("upf", W["setups"]))
                print(f"{gap} schedule {sch}: M1 cum regret {np.sum(s1.log['regret']):.2f} (mean {np.mean(s1.log['regret']):.3f}); M3 {np.sum(s3.log['regret']):.2f} override {o3}; M6 {np.sum(s6.log['regret']):.2f}", flush=True)


if __name__ == "__main__":
    main()
