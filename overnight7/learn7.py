#!/usr/bin/env python3
"""Learning curves: rollouts and steps to converge, RL-UPF vs RL-PCF, against a heuristic and a fixed baseline.

Environment = the training table of the multi-SLA study (results/v7/train_sweep.jsonl: score7 of every setup on every
training mix, one seed). A rollout = one 4-minute segment on a mix drawn at random from the training mixes; within it the
learner makes one decision per decision interval (RL-UPF: 10 s -> 24 steps; RL-PCF: 60 s -> 4 steps), each observing the
mix's state with 5 % measurement noise on the loads and receiving score7 of the chosen setup plus N(0, 0.5) noise. The
learner is the deployed policy's own model (gradient-boosted regressor of score7 from state and setup features) trained
online: epsilon-greedy (0.1) over its action set, refit after every rollout (every 5th after rollout 20). Performance =
mean gap to the oracle on the 15 held-out ramp points (results/v7/sweep.jsonl, two seeds), evaluated after each refit.
Converged = first rollout after which the gap stays within 1 point of its final level (mean of the last 20 % of rollouts).
References: the threshold heuristic (best training setup per regime), strict priority with the vendor default, the best
single safe setup. Three learner seeds; the band is min-max over seeds.
Usage: python3 overnight7/learn7.py [rollouts]   -> results/v7/convergence7.{json,md,png}"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight7.multi as M                                       # noqa: E402
import overnight7.train7 as T7                                     # noqa: E402

OUT = M.OUT
ARMS = {"RL-UPF": dict(actions=None, decide_s=10.0, label="RL-UPF (all 528 setups, 10 s)"),
        "RL-PCF": dict(actions=T7.PCF8, decide_s=60.0, label="RL-PCF (8 PCF-reach setups, 60 s)")}
SEG_S = 240.0
EPS = 0.10
OBS_NOISE, REW_NOISE = 0.05, 0.5


def tables():
    mixes = {m["label"]: m for m in T7.load_mixes()}
    T = {}
    for ln in open(T7.TRAIN_SWEEP):
        r = json.loads(ln)
        if "error" in r:
            continue
        T.setdefault(r["mix"], {})[r["cid"]] = M.obj_of(r)
    Rt, _ = M.load()
    Tt = {}
    for r in Rt:
        Tt.setdefault(r["mix"], {}).setdefault(r["cid"], []).append(M.obj_of(r))
    Tt = {k: {c: float(np.mean(v)) for c, v in d.items()} for k, d in Tt.items()}
    pts = {mx["label"]: mx for mx in M.points() if mx["label"] in Tt}
    return mixes, T, Tt, pts


def refs(mixes, T, Tt, pts):
    J = json.load(open(os.path.join(OUT, "policy7.json")))
    out = {}
    gap = lambda pick: float(np.mean([max(Tt[k].values()) - Tt[k][pick(k)] for k in pts]))
    out["threshold heuristic"] = gap(lambda k: J["rule"][M.regime(pts[k]["rho_ach"])])
    out["strict priority (vendor default)"] = gap(lambda k: "1pc|-|SP|FIFO|tail|none")
    out["best single safe (fixed)"] = gap(lambda k: J["bss"])
    return out


class Learner:
    def __init__(self, actions, seed):
        from sklearn.ensemble import HistGradientBoostingRegressor
        self.actions = list(actions)
        self.SF = np.array([T7.setup_feats(c) for c in self.actions], float)
        self.rng = np.random.default_rng(seed)
        self.X, self.y = [], []
        self.model = None
        self.mk = lambda: HistGradientBoostingRegressor(max_iter=100, learning_rate=0.12, max_leaf_nodes=31, min_samples_leaf=5, early_stopping=False, random_state=seed)

    def act(self, x):
        if self.model is None or self.rng.random() < EPS:
            return int(self.rng.integers(len(self.actions)))
        p = self.model.predict(np.hstack([np.repeat([x], len(self.actions), 0), self.SF]))
        return int(np.argmax(p))

    def observe(self, x, a, r):
        self.X.append(list(x) + list(self.SF[a]))
        self.y.append(r)

    def refit(self):
        self.model = self.mk().fit(np.array(self.X), np.array(self.y))

    def greedy(self, x):
        if self.model is None:
            return self.actions[0]
        p = self.model.predict(np.hstack([np.repeat([x], len(self.actions), 0), self.SF]))
        return self.actions[int(np.argmax(p))]


LAST = {}


def run_curve(name, mixes, T, Tt, pts, rollouts, seed):
    A = ARMS[name]
    actions = A["actions"] or sorted(next(iter(T.values())))
    steps_per = int(SEG_S / A["decide_s"])
    L = Learner(actions, seed)
    rng = np.random.default_rng(1000 + seed)
    keys = sorted(T)
    X_test = {k: np.array(T7.state_feats(pts[k])) for k in pts}
    orc = {k: max(Tt[k].values()) for k in pts}
    curve, steps = [], 0
    t = time.time()
    for r in range(1, rollouts + 1):
        k = keys[int(rng.integers(len(keys)))]
        x0 = np.array(T7.state_feats(mixes[k]))
        for _ in range(steps_per):
            x = x0 * (1 + OBS_NOISE * rng.standard_normal(len(x0)))
            a = L.act(x)
            L.observe(x, a, T[k][actions[a]] + REW_NOISE * rng.standard_normal())
            steps += 1
        if r <= 20 or r % 5 == 0 or r == rollouts:
            L.refit()
            gap = float(np.mean([orc[k2] - Tt[k2][L.greedy(X_test[k2])] for k2 in pts]))
            curve.append(dict(rollout=r, steps=steps, gap=gap))
    print(f"{name} seed {seed}: {rollouts} rollouts, {steps} steps, final gap {curve[-1]['gap']:.2f}, {time.time() - t:.0f} s", flush=True)
    LAST[(name, seed)] = L                                          # the trained learner (saved by main for RL-UPF: bandit_rl_upf_seed<s>.pkl)
    return curve


def converged(curve, tol=1.0):
    g = np.array([c["gap"] for c in curve])
    final = float(np.mean(g[-max(1, len(g) // 5):]))
    ok = g <= final + tol
    for i in range(len(g)):
        if ok[i:].all():
            return curve[i]["rollout"], curve[i]["steps"], final
    return None, None, final


def main(rollouts=300, seeds=(0, 1, 2)):
    mixes, T, Tt, pts = tables()
    R = refs(mixes, T, Tt, pts)
    res = {}
    for name in ARMS:
        cs = [run_curve(name, mixes, T, Tt, pts, rollouts, s) for s in seeds]
        conv = [converged(c) for c in cs]
        res[name] = dict(curves=cs, converged=[dict(rollouts=a, steps=b, final_gap=f) for a, b, f in conv],
                         rollouts_to_converge=float(np.mean([a for a, _, _ in conv if a is not None])) if any(a is not None for a, _, _ in conv) else None,
                         steps_to_converge=float(np.mean([b for _, b, _ in conv if b is not None])) if any(b is not None for _, b, _ in conv) else None,
                         final_gap=float(np.mean([f for _, _, f in conv])), label=ARMS[name]["label"])
    json.dump(dict(arms=res, references=R, rollouts=rollouts, seeds=list(seeds), eps=EPS, obs_noise=OBS_NOISE, rew_noise=REW_NOISE), open(os.path.join(OUT, "convergence7.json"), "w"), indent=1)
    import pickle
    for (name, seed), L in LAST.items():                           # partial-feedback (bandit) policies, same pickle layout as dm7.pkl
        if L.model is not None:
            pickle.dump(dict(model=L.model, setups=L.actions, safe=L.actions, trained="online epsilon-greedy, partial feedback", rollouts=rollouts, seed=seed),
                        open(os.path.join(OUT, f"bandit_{name.lower().replace('-', '_')}_seed{seed}.pkl"), "wb"))
    # figure
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    cols = {"RL-UPF": "tab:blue", "RL-PCF": "tab:orange"}
    for name, d in res.items():
        xs = np.array([c["rollout"] for c in d["curves"][0]])
        G = np.array([[c["gap"] for c in cv] for cv in d["curves"]])
        ax.plot(xs, G.mean(0), color=cols[name], label=d["label"])
        ax.fill_between(xs, G.min(0), G.max(0), color=cols[name], alpha=0.2)
        if d["rollouts_to_converge"] is not None:
            ax.axvline(d["rollouts_to_converge"], color=cols[name], ls=":", lw=1)
    for (nm, g), ls in zip(R.items(), ("--", "-.", ":")):
        ax.axhline(g, color="gray", ls=ls, lw=1, label=f"{nm} ({g:.1f})")
    ax.set_xlabel("rollouts (4-minute segments of traffic)")
    ax.set_ylabel(f"mean gap to oracle on the ramp points ({M.OBJ})")
    ax.set_ylim(bottom=0)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7)
    top = ax.secondary_xaxis("top", functions=(lambda r: r * SEG_S / 3600.0, lambda h: h * 3600.0 / SEG_S))
    top.set_xlabel("hours of traffic seen")
    fig.suptitle("Online learning on the multi-SLA training table: gap to the oracle against traffic seen (3 seeds, min-max band; dotted = converged)", fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "convergence7.png"), dpi=150)
    L = [f"# Convergence: RL-UPF vs RL-PCF (simulator table, objective `{M.OBJ}`)", "", open(__file__).read().split('"""')[1].strip(), "",
         "| learner | action set | decision interval | rollouts to converge | steps to converge | final gap to oracle (ramp points) |", "|---|---|---|---|---|---|"]
    for name, d in res.items():
        L.append(f"| {name} | {len(ARMS[name]['actions'] or sorted(next(iter(T.values()))))} setups | {ARMS[name]['decide_s']:.0f} s | {d['rollouts_to_converge']} | {d['steps_to_converge']} | {d['final_gap']:.2f} |")
    L += ["", "References (no learning): " + "; ".join(f"{k} {v:.2f}" for k, v in R.items()) + ".", "", "![convergence](convergence7.png)"]
    open(os.path.join(OUT, "convergence7.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L[-8:]))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 300)
