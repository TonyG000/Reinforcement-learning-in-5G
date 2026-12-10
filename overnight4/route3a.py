#!/usr/bin/env python3
"""Route 3a: sequential problem with switching cost. The simulator cannot swap a configuration mid-run without a code
change (pktsched.sim.simulate takes `controls` for per-class limits only; checked in T5, DECISIONS4 13), so kappa stays a
parameter. MDP: state = installed setup (one-hot over the family F) + the 8-number estimate; traffic = Markov-modulated
sequence of mixes (stay with probability p, else jump to a random mix) from the pooled TEST mixes (test schedules) or the
training mixes (training schedules); reward = true score of the installed setup on the current mix (random seed) minus
kappa x [switched]; 360 decisions; kappa in {0, 0.5, 1, 2, 5}; p in {0.5, 0.9, 0.98}; 50 test schedules.
Policies over F: greedy argmax of the frozen selector; greedy with switching penalty (one-step lookahead: switch only if
the expected gain over the expected dwell 1/(1-p) exceeds kappa); hysteresis (dwell d, margin m) tuned on training
schedules; PPO (installed setup in the state, gamma 0.95) trained on training schedules; DQN only if time (not run).
Output results/v4/route3a/map.md, map.json. Usage: python3 overnight4/route3a.py tune | train-ppo | run | analyse"""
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
import overnight.sla as sla                                        # noqa: E402
import overnight4.online4 as O4                                    # noqa: E402

V4 = os.path.join(ROOT, "results", "v4")
OUT = os.path.join(V4, "route3a")
KAPPAS = (0.0, 0.5, 1.0, 2.0, 5.0)
PS = (0.5, 0.9, 0.98)
H = 360
N_TEST = 50
_TR = {}


def train_world():
    """training mixes with their 5 training seeds over F (for training schedules)"""
    if _TR:
        return _TR
    import overnight4.gen4 as G4
    import overnight.analyse_grid as AG
    W = O4.world()
    J = W["J"]
    st = json.load(open(G4.STATES))
    keys, S_, states = [], [], {}
    for p in ("trainU", "curr"):
        if not J.get(p):
            continue
        R, _ = AG.load_runs(os.path.join(V4, p))
        for k in J[p]:
            if k in R and k in st and all(c in R[k] for c in W["F"]):
                keys.append(k)
                S_.append([[x["s20"] for r, x in sorted(R[k][c].items())][:5] for c in W["F"]])
                states[k] = np.array([o for sd in st[k].values() for o in sd], np.float32)
    cache = os.path.join(OUT, "prior_train.npz")
    if os.path.exists(cache):
        z = np.load(cache)
        prior = {k: z[k] for k in keys if k in z}
    else:
        prior = {}
    if any(k not in prior for k in keys):
        if W["sel"] is not None and hasattr(W["sel"].model, "n_jobs"):
            W["sel"].model.n_jobs = 1
        for k in keys:
            if k not in prior:
                prior[k] = np.array([[row[O4.IDX[c]] for c in W["F"]] for row in W["sel"].predict_scores(states[k])], np.float32) if W["sel"] is not None else np.zeros((len(states[k]), len(W["F"])), np.float32)
        os.makedirs(OUT, exist_ok=True)
        np.savez(cache, **prior)
    _TR.update(keys=keys, S=np.array(S_), states=states, prior=prior)
    return _TR


class MDP:
    def __init__(self, kappa, p, schedule_id, test=True, h=H, seed=0):
        W = O4.world()
        self.W = W
        if test:
            self.keys, self.S, self.states = W["keys"], np.nanmean(W["Ssim"], axis=2), {k: W["pools"][k]["states"] for k in W["keys"]}
            self.Sraw = W["Ssim"]
            self.priors = W["prior"]
            idx = W["test_idx"] if W["test_idx"] else list(range(len(W["keys"])))
        else:
            T = train_world()
            self.keys, self.Sraw, self.states = T["keys"], T["S"], T["states"]
            self.S = self.Sraw.mean(axis=2)
            self.priors = T["prior"]
            idx = list(range(len(self.keys)))
        self.kappa, self.p, self.h = kappa, p, h
        self.rng = np.random.default_rng([schedule_id, 33, int(p * 100), seed])
        self.idx = idx
        self.nF = len(W["F"])
        seq = [int(self.rng.choice(idx))]
        for t in range(1, h):
            seq.append(seq[-1] if self.rng.random() < p else int(self.rng.choice(idx)))
        self.seq = seq
        self.t, self.cur = 0, None
        self.log = dict(reward=[], switch=[], mix=[], installed=[], oracle_reward=[])

    def obs(self):
        k = self.keys[self.seq[self.t]]
        st = self.states[k]
        self._k, self._idx = k, int(self.rng.integers(len(st)))
        o = st[self._idx]
        onehot = np.zeros(self.nF, np.float32)
        if self.cur is not None:
            onehot[self.cur] = 1.0
        return np.concatenate([o, onehot]).astype(np.float32)

    def prior(self):
        return self.priors[self._k][self._idx]

    def step(self, a):
        i = self.seq[self.t]
        sw = self.cur is not None and a != self.cur
        rep = int(self.rng.integers(self.Sraw.shape[2]))
        r = float(self.Sraw[i, a, rep]) - (self.kappa if sw else 0.0)
        self.log["reward"].append(r); self.log["switch"].append(bool(sw)); self.log["mix"].append(int(i)); self.log["installed"].append(int(a))
        self.log["oracle_reward"].append(float(self.S[i].max()))
        self.cur = a
        self.t += 1
        return r, self.t >= self.h


def greedy(mdp, pri_fn=None):
    while mdp.t < mdp.h:
        o = mdp.obs(); mdp.step(int(np.argmax(mdp.prior())))


def lookahead(mdp, pri_fn=None):
    """switch only if the predicted gain times the expected dwell 1/(1-p) exceeds kappa"""
    dwell = 1.0 / max(1e-6, 1.0 - mdp.p)
    while mdp.t < mdp.h:
        o = mdp.obs(); pri = mdp.prior(); a = int(np.argmax(pri))
        if mdp.cur is not None and a != mdp.cur and (pri[a] - pri[mdp.cur]) * dwell < mdp.kappa:
            a = mdp.cur
        mdp.step(a)


def hysteresis(mdp, pri_fn, d, m):
    """switch only after d consecutive decisions in which the best arm beats the installed one by margin m"""
    count = 0
    while mdp.t < mdp.h:
        o = mdp.obs(); pri = mdp.prior(); a = int(np.argmax(pri))
        if mdp.cur is None:
            mdp.step(a); continue
        if a != mdp.cur and pri[a] - pri[mdp.cur] >= m:
            count += 1
        else:
            count = 0
        mdp.step(a if count >= d else mdp.cur)
        if count >= d:
            count = 0


def pri_fn_factory():
    O4.world()
    return None


def run_ppo(mdp, model):
    import torch
    while mdp.t < mdp.h:
        o = mdp.obs()
        with torch.no_grad():
            a = int(model.policy.get_distribution(torch.as_tensor(o[None])).distribution.probs.argmax())
        mdp.step(a)


def train_ppo(kappa, p, seed=0, episodes=400):
    """PPO on training schedules for one (kappa, p) cell; installed setup in the state; gamma 0.95"""
    import gymnasium as gym
    from stable_baselines3 import PPO
    import torch
    torch.set_num_threads(2)
    W = O4.world()
    nF = len(W["F"])

    class Env(gym.Env):
        def __init__(self):
            super().__init__(); self.action_space = gym.spaces.Discrete(nF); self.observation_space = gym.spaces.Box(0.0, 4.0, shape=(8 + nF,), dtype=np.float32); self.n = 0

        def reset(self, *, seed=None, options=None):
            self.m = MDP(kappa, p, 5000 + self.n, test=False, seed=seed_); self.n += 1; return self.m.obs(), {}

        def step(self, a):
            r, done = self.m.step(int(a)); return (self.m.obs() if not done else np.zeros(8 + nF, np.float32)), r / 10.0, done, False, {}
    seed_ = seed
    env = Env()
    model = PPO("MlpPolicy", env, n_steps=360, batch_size=180, n_epochs=4, gamma=0.95, learning_rate=3e-4, ent_coef=0.01, seed=seed, verbose=0, device="cpu", policy_kwargs=dict(net_arch=[64, 64]))
    model.learn(total_timesteps=360 * episodes)
    return model


def _train_job(a):
    kappa, p = a
    t0 = time.time()
    m = train_ppo(kappa, p, episodes=200)
    m.save(os.path.join(OUT, f"ppo_k{kappa}_p{p}.zip"))
    return kappa, p, time.time() - t0


def tune_hysteresis():
    pri = pri_fn_factory()
    res = {}
    for kappa in KAPPAS:
        for p in PS:
            best = None
            for d in (1, 2, 3, 5):
                for m in (0.0, 0.5, 1.0, 2.0):
                    tot = []
                    for sch in range(8):
                        mdp = MDP(kappa, p, 800 + sch, test=False); hysteresis(mdp, pri, d, m); tot.append(np.mean(mdp.log["reward"]))
                    v = float(np.mean(tot))
                    if best is None or v > best[0]:
                        best = (v, d, m)
            res[f"{kappa}|{p}"] = dict(d=best[1], m=best[2], train_reward=best[0])
    json.dump(res, open(os.path.join(OUT, "hysteresis_tuned.json"), "w"), indent=1)
    print("hysteresis tuned", res)


def job(a):
    kappa, p, sch, hy = a
    pri = pri_fn_factory()
    out = {}
    for name in ("greedy", "lookahead", "hysteresis", "ppo"):
        mdp = MDP(kappa, p, sch, test=True)
        if name == "greedy":
            greedy(mdp, pri)
        elif name == "lookahead":
            lookahead(mdp, pri)
        elif name == "hysteresis":
            hysteresis(mdp, pri, hy["d"], hy["m"])
        else:
            mp = os.path.join(OUT, f"ppo_k{kappa}_p{p}.zip")
            if not os.path.exists(mp):
                continue
            from stable_baselines3 import PPO
            run_ppo(mdp, PPO.load(mp, device="cpu"))
        out[name] = dict(reward=float(np.mean(mdp.log["reward"])), switches=int(sum(mdp.log["switch"])), regret=float(np.mean(np.array(mdp.log["oracle_reward"]) - np.array(mdp.log["reward"]))))
    return kappa, p, sch, out


def main():
    os.makedirs(OUT, exist_ok=True)
    cmd = sys.argv[1]
    if cmd == "tune":
        O4.world(); tune_hysteresis()
    elif cmd == "train-ppo":
        O4.world()
        todo = [(k, p) for k in KAPPAS for p in PS if not os.path.exists(os.path.join(OUT, f"ppo_k{k}_p{p}.zip"))]
        with Pool(int(sys.argv[2]) if len(sys.argv) > 2 else 8, initializer=O4.world) as pool:
            for kappa, p, dt in pool.imap_unordered(_train_job, todo):
                print(f"ppo k{kappa} p{p} trained in {dt:.0f} s", flush=True)
    elif cmd == "run":
        hy = json.load(open(os.path.join(OUT, "hysteresis_tuned.json")))
        jobs = [(k, p, sch, hy[f"{k}|{p}"]) for k in KAPPAS for p in PS for sch in range(N_TEST)]
        res = {}
        with Pool(int(sys.argv[2]) if len(sys.argv) > 2 else 30, initializer=O4.world) as pool:
            for kappa, p, sch, out in pool.imap_unordered(job, jobs):
                res.setdefault(f"{kappa}|{p}", {})[sch] = out
        json.dump(res, open(os.path.join(OUT, "sessions.json"), "w"))
        print("route3a run done", flush=True)
    elif cmd == "analyse":
        import overnight4.eval4 as E4
        res = json.load(open(os.path.join(OUT, "sessions.json")))
        L = ["# Route 3a: switching cost kappa x persistence p (test schedules from the pooled test mixes; reward per decision; PPO minus the best non-learned policy with paired bootstrap 95 % CI over 50 schedules)", "",
             "| kappa | p | greedy | lookahead | hysteresis | PPO | best non-learned | PPO minus best non-learned [CI] | switches/h greedy / hysteresis / PPO |", "|---|---|---|---|---|---|---|---|---|"]
        M = {}
        for key, d in res.items():
            kappa, p = key.split("|")
            names = ["greedy", "lookahead", "hysteresis", "ppo"]
            means = {n: float(np.mean([d[s][n]["reward"] for s in d if n in d[s]])) if any(n in d[s] for s in d) else float("nan") for n in names}
            nl = max(("greedy", "lookahead", "hysteresis"), key=lambda n: means[n])
            if any("ppo" in d[s] for s in d):
                ci, diff = E4.paired_ci([d[s]["ppo"]["reward"] for s in d if "ppo" in d[s]], [d[s][nl]["reward"] for s in d if "ppo" in d[s]])
            else:
                ci, diff = (float("nan"), float("nan")), float("nan")
            sw = {n: float(np.mean([d[s][n]["switches"] for s in d if n in d[s]])) if any(n in d[s] for s in d) else float("nan") for n in names}
            M[key] = dict(means=means, best_nl=nl, diff=diff, ci=ci, passed=bool(diff >= 0.1 and ci[0] > 0), switches=sw)
            L.append(f"| {kappa} | {p} | {means['greedy']:.2f} | {means['lookahead']:.2f} | {means['hysteresis']:.2f} | {means['ppo']:.2f} | {nl} | {diff:+.2f} [{ci[0]:.2f}, {ci[1]:.2f}] | {sw['greedy']:.0f} / {sw['hysteresis']:.0f} / {sw['ppo']:.0f} |")
        passed = [k for k, v in M.items() if v["passed"]]
        L += ["", f"H-R2: cells where PPO beats the best non-learned policy by >= 0.1 per decision with CI excluding 0: {passed if passed else 'none'}."]
        open(os.path.join(OUT, "map.md"), "w").write("\n".join(L) + "\n")
        json.dump(dict(cells=M, HR2_passed_cells=passed), open(os.path.join(OUT, "map.json"), "w"), indent=1, default=float)
        print("\n".join(L[-3:]))


if __name__ == "__main__":
    main()
