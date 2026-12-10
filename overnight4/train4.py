#!/usr/bin/env python3
"""T1c: train every learned policy on TRAINING data only (UNIFORM, and UNIFORM+CURRICULUM with sample weights
proportional to the best non-learned rule's gap, clipped at 5). Policies: kNN (K = 3), random forest classifier, boosted
classifier, boosted regressor (argmax inside the SLA-feasible set of the mix), MLP regressor, PPO (behaviour-cloned warm
start sharpened, then MaskablePPO on the table bandit with the logit mask). Models saved under FROZEN/models/<pool>/.
Usage: python3 overnight4/train4.py <pool: uniform|curr> [seed]"""
import json
import os
import pickle
import sys
import time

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
MODELS = os.path.join(ROOT, "FROZEN", "models")
SETUPS = sla.all_setups()
IDX = {c: i for i, c in enumerate(SETUPS)}


def training_data(pool):
    J = G4.register_all()
    parts = ["trainU"] + (["curr"] if pool == "curr" and J.get("curr") else [])
    M = {}
    descr = {}
    for p in parts:
        Mp, _ = R4.load_table(p)
        for k in J[p]:
            if k in Mp and len(Mp[k]) >= len(SETUPS):
                M[k] = Mp[k]
                descr[k] = J[p][k]
    mixes = sorted(M)
    st = json.load(open(G4.STATES))
    scores = {k: np.array([M[k][c]["s20"] for c in SETUPS]) for k in mixes}
    states = {k: [o for sd in st[k].values() for o in sd] for k in mixes if k in st}
    mixes = [k for k in mixes if k in states]
    w = {k: 1.0 for k in mixes}
    if pool == "curr":
        rs = pickle.load(open(os.path.join(V4, "rstar.pkl"), "rb"))
        f = R4.NONLEARNED.get(rs["rstar"]) or R4.r4(rs["a"], rs["b"])
        for k in mixes:
            gap = scores[k].max() - M[k][f(*R4.feats(descr[k]))]["s20"]
            w[k] = float(min(5.0, max(gap, 0.0))) + 0.05          # small floor so every mix keeps some weight
    return mixes, scores, states, w, descr


class Policy:
    def __init__(self, kind, model=None, scaler=None, scores=None, keys=None, D=None):
        self.kind, self.model, self.scaler, self.scores, self.keys, self.D = kind, model, scaler, scores, keys, D

    def predict_scores(self, Xs):
        Xs = np.asarray(Xs, dtype=float)
        if self.kind == "knn":
            return np.array([np.mean([self.scores[k] for k in sorted(self.keys, key=lambda k: float(np.linalg.norm(self.D[k] - x)))[:3]], axis=0) for x in Xs])
        if self.kind in ("hgb_reg", "mlp_reg"):
            return self.model.predict(self.scaler.transform(Xs))
        P = self.model.predict_proba(self.scaler.transform(Xs))
        full = np.full((len(Xs), len(SETUPS)), -1e9)
        for j, cls in enumerate(self.model.classes_):
            full[:, int(cls)] = np.log(P[:, j] + 1e-12)
        return full

    def pick(self, Xs, allowed=None):
        Sc = self.predict_scores(Xs)
        out = []
        for row in Sc:
            if allowed:
                m = np.full(len(row), -np.inf)
                for c in allowed:
                    m[IDX[c]] = 0.0
                row = row + m
            out.append(SETUPS[int(np.argmax(row))])
        return out


SMOKE = os.environ.get("TRAIN4_SMOKE") == "1"


def fit_all(pool, seed=0):
    from sklearn.neighbors import KNeighborsClassifier  # noqa: F401 (import check)
    from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier, HistGradientBoostingRegressor
    from sklearn.neural_network import MLPRegressor
    from sklearn.preprocessing import StandardScaler
    mixes, scores, states, w, descr = training_data(pool)
    if SMOKE:
        mixes = mixes[:20]
    Xs, Y, yc, sw = [], [], [], []
    for k in mixes:
        best = int(np.argmax(scores[k]))
        for s in states[k]:
            Xs.append(s); Y.append(scores[k]); yc.append(best); sw.append(w[k])
    Xs, Y, yc, sw = np.array(Xs), np.array(Y), np.array(yc), np.array(sw)
    sc = StandardScaler().fit(Xs)
    out_dir = os.path.join(MODELS, pool + ("_smoke" if SMOKE else ""))
    os.makedirs(out_dir, exist_ok=True)
    log = {}
    t0 = time.time()
    pols = {}
    pols["knn"] = Policy("knn", scores={k: scores[k] for k in mixes}, keys=list(mixes), D={k: np.array(X.descriptor(k)) for k in mixes})
    m = RandomForestClassifier(n_estimators=(20 if SMOKE else 300), random_state=seed, n_jobs=(2 if SMOKE else 8)).fit(sc.transform(Xs), yc, sample_weight=sw)
    pols["rf_cls"] = Policy("rf_cls", m, sc)
    m = HistGradientBoostingClassifier(max_iter=200, random_state=seed).fit(sc.transform(Xs), yc, sample_weight=sw)
    pols["hgb_cls"] = Policy("hgb_cls", m, sc)
    # boosted regressor: one model per setup is too slow for 528 outputs; fit on (state, setup one-hot features) is also
    # too large; use a multi-output approximation: 528 HGB regressors on a 1/4 subsample of states (DECISIONS4 11)
    sub = np.random.default_rng(seed).choice(len(Xs), size=min(len(Xs), 6000), replace=False)
    from sklearn.multioutput import MultiOutputRegressor
    m = MultiOutputRegressor(HistGradientBoostingRegressor(max_iter=(5 if SMOKE else 60), random_state=seed), n_jobs=(2 if SMOKE else 16)).fit(sc.transform(Xs[sub]), Y[sub], sample_weight=sw[sub])
    pols["hgb_reg"] = Policy("hgb_reg", m, sc)
    m = MLPRegressor(hidden_layer_sizes=(128, 128), max_iter=(5 if SMOKE else 300), random_state=seed).fit(sc.transform(Xs), Y)
    pols["mlp_reg"] = Policy("mlp_reg", m, sc)
    for n, pol in pols.items():
        pickle.dump(pol, open(os.path.join(out_dir, f"{n}_s{seed}.pkl"), "wb"))
    log.update(n_mixes=len(mixes), n_states=len(Xs), seconds_sklearn=time.time() - t0, weights=dict(min=float(sw.min()), max=float(sw.max()), mean=float(sw.mean())))
    # PPO: sharpened BC + MaskablePPO on the table bandit with the logit mask
    try:
        log["ppo"] = train_ppo(pool, seed, mixes, scores, states, w, out_dir, bc_epochs=(20 if SMOKE else 2000), updates=(3 if SMOKE else 150))
    except Exception as e:
        log["ppo_error"] = repr(e)[:300]
    json.dump(log, open(os.path.join(out_dir, f"train_log_s{seed}.json"), "w"), indent=1)
    print(pool, json.dumps({k: v for k, v in log.items() if k != "weights"})[:400])


def train_ppo(pool, seed, mixes, scores, states, w, out_dir, bc_epochs=2000, updates=150):
    import torch
    import torch.nn.functional as F
    import gymnasium as gym
    from sb3_contrib import MaskablePPO
    from sb3_contrib.common.wrappers import ActionMasker
    torch.set_num_threads(8)
    masks = {}
    for part in ("trainU", "curr"):
        p = os.path.join(V4, f"mask_{part}.json")
        if os.path.exists(p):
            masks.update({k: set(v["allowed"]) for k, v in json.load(open(p))["masks"].items()})
    allowed = {k: np.array([c in masks.get(k, set(SETUPS)) for c in SETUPS]) for k in mixes}
    best = {k: float(scores[k].max()) for k in mixes}
    wk = np.array([w[k] for k in mixes]); wk = wk / wk.sum()

    class TableEnv(gym.Env):
        def __init__(self, sd):
            super().__init__()
            self.rng = np.random.default_rng(sd)
            self.action_space = gym.spaces.Discrete(len(SETUPS))
            self.observation_space = gym.spaces.Box(0.0, 4.0, shape=(8,), dtype=np.float32)
            self.k = None

        def reset(self, *, seed=None, options=None):
            self.k = mixes[int(self.rng.choice(len(mixes), p=wk))]
            st = states[self.k]
            self.o = np.array(st[int(self.rng.integers(len(st)))], np.float32)
            return self.o, {}

        def action_masks(self):
            return allowed[self.k]

        def step(self, a):
            r = float(scores[self.k][int(a)] - best[self.k])
            return self.o, r, True, False, {}

    env = ActionMasker(TableEnv(1000 * seed), lambda e: e.action_masks())
    model = MaskablePPO("MlpPolicy", env, n_steps=256, batch_size=256, n_epochs=4, gamma=0.0, gae_lambda=1.0, learning_rate=1e-4, ent_coef=0.001, clip_range=0.1,
                        seed=seed, verbose=0, device="cpu", policy_kwargs=dict(net_arch=[128, 128]))
    # behaviour cloning to the oracle picks
    Xs, ys, sw = [], [], []
    for k in mixes:
        for s in states[k]:
            Xs.append(s); ys.append(int(np.argmax(scores[k]))); sw.append(w[k])
    xt, yt, swt = torch.as_tensor(np.array(Xs, np.float32)), torch.as_tensor(np.array(ys)), torch.as_tensor(np.array(sw, np.float32))
    pol = model.policy
    opt = torch.optim.Adam(pol.parameters(), lr=1e-3)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, bc_epochs)
    for ep in range(bc_epochs):
        opt.zero_grad()
        logits = pol.get_distribution(xt).distribution.logits
        loss = (F.cross_entropy(logits, yt, reduction="none") * swt).sum() / swt.sum()
        loss.backward(); opt.step(); sched.step()
    with torch.no_grad():
        acc = float((pol.get_distribution(xt).distribution.logits.argmax(1) == yt).float().mean())
    t0 = time.time()
    model.learn(total_timesteps=256 * updates)
    model.save(os.path.join(out_dir, f"ppo_s{seed}"))
    return dict(bc_accuracy=acc, bc_loss=float(loss), ppo_updates=updates, ppo_seconds=time.time() - t0)


class PPOPolicy:
    def __init__(self, path, masks):
        from sb3_contrib import MaskablePPO
        self.model = MaskablePPO.load(path, device="cpu")
        self.masks = masks

    def pick(self, Xs, allowed=None):
        import torch
        with torch.no_grad():
            logits = self.model.policy.get_distribution(torch.as_tensor(np.array(Xs, np.float32))).distribution.logits.numpy()
        out = []
        for row in logits:
            if allowed:
                m = np.full(len(row), -np.inf)
                for c in allowed:
                    m[IDX[c]] = 0.0
                row = row + m
            out.append(SETUPS[int(np.argmax(row))])
        return out


if __name__ == "__main__":
    fit_all(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 0)
