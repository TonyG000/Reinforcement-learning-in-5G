#!/usr/bin/env python3
"""Phase 4: greedy evaluation of the FQI policies in the sequential simulator with the flush on, each distribution as one
continuous ramp episode (0.6 -> 1.4, 4 min per intensity, 10-s decisions). Policies: FQI RL-UPF and RL-PCF (gamma 0.9,
3 seeds), the gamma 0 ablation (with and without the deployed two-in-a-row rule), the offline full-information fit
dm7.pkl (UPF with its deployed two-in-a-row rule; PCF-reach with the rule), the best single safe fixed setup and the
threshold rule. Held-out sets: the 4 testbed distributions and gen7's 30 random distributions. Metrics per policy:
excess penalty per window against the static oracle of the point (mean over seeds, per-seed range), switches per
20-min ramp, packets flushed at switches, and from the training curves rollouts and hours of traffic to converge.
Usage: python3 overnight7/fqi_eval7.py [workers]  -> results/v7/fqi/eval7.{md,json}"""
import glob
import json
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight7.fqi_env as E                                     # noqa: E402
import overnight7.fqi7 as F                                        # noqa: E402
import overnight7.multi as M                                       # noqa: E402
import overnight7.train7 as T7                                     # noqa: E402

OUT = F.OUT
TB_DISTS = ("gaming-heavy", "video-heavy", "balanced", "voice-video")


def gen_dists():
    import overnight7.gen7 as G
    out = {}
    for d in G.distributions():
        M.EXTRA[d["name"]] = dict(shares=d["shares"], counts=d["counts"], heavy=d["heavy"])
        out[d["name"]] = d
    return out


class SeqPol:
    """bandit-seeded sequential policy (overnight7/fqi_seq7.py): greedy over {installed} U top-5 bandit actions, no rule"""

    def __init__(self, pk):
        import overnight7.fqi_seq7 as Q7
        b = pickle.load(open(os.path.join(M.OUT, pk["bandit"]), "rb"))
        self.q = Q7.SeqQ(b, pk["actions"], pk["seed"])
        self.q.model = pk["model"]
        self.start = None
        self.pending = [None, 0]

    def __call__(self, s, cid, mx):
        if s is None:
            return self.start
        return self.q.greedy(s, cid)


class PPOPol:
    """a saved deep RL checkpoint (overnight7/ppo7.py PPO or overnight7/dqn7.py DQN) driving the ramp episodes; observation
    built as in rl_env7 (19 features + 21 one-hot setup features + 8 queued bytes)"""

    def __init__(self, path, pcf, algo="ppo", cids=None, cls=None):
        self.path, self.pcf, self.algo, self.cids = path, pcf, algo, cids   # 6 Nov 16:00: cids overrides the DQN action list (drop-late PCF reach)
        self.cls = cls                                                 # 27 Nov 2026: loader class override (safe_dqn7 ShieldDQN keeps its action mask at predict time)
        self.model = None
        self.start = None
        self.pending = [None, 0]

    def __call__(self, s, cid, mx):
        if self.model is None:
            from stable_baselines3 import PPO, DQN
            import overnight7.rl_env7 as R
            import overnight7.dqn7 as D7
            self.model = (self.cls or (DQN if self.algo == "dqn" else PPO)).load(self.path, device="cpu")
            self.R, self.D7 = R, D7
        if s is None:
            return self.start
        obs = np.asarray(list(s[:19]) + T7.setup_feats(cid) + list(s[24:]), dtype=np.float32)
        a, _ = self.model.predict(obs, deterministic=True)
        if self.algo == "dqn":
            return (self.cids or (self.D7.PCF_CIDS if self.pcf else self.D7.UPF_CIDS))[int(a)]
        return self.R.cid_of_pcf(a) if self.pcf else self.R.cid_of(a)


class Pol:
    """greedy policy with optional two-in-a-row rule; state = the 32-number env state (dm7 uses its first 19)"""

    def __init__(self, kind, model, actions, rule=False):
        self.kind, self.model, self.actions, self.rule = kind, model, list(actions), rule
        self.SF = np.array([T7.setup_feats(c) for c in self.actions], float)
        self.pending = [None, 0]
        self.start = None

    def propose(self, s):
        if self.kind == "fixed":
            return self.actions[0]
        if self.kind == "rule":
            return self.model[M.regime(s[0])]
        x = np.asarray(s, float)
        if self.kind == "dm7":
            x = x[:19]
        X = np.hstack([np.repeat([x], len(self.actions), 0), self.SF])
        return self.actions[int(np.argmax(self.model.predict(X)))]

    def __call__(self, s, cid, mx):
        if s is None:
            self.pending = [None, 0]
            return self.start or self.propose(E.state_vec(mx, {}, self.actions[0], [0.0] * 8))
        p = self.propose(s)
        if not self.rule or p == cid:
            self.pending = [None, 0]
            return p
        self.pending = [p, self.pending[1] + 1] if self.pending[0] == p else [p, 1]
        if self.pending[1] >= 2:
            self.pending = [None, 0]
            return p
        return cid


def policies():
    pol7 = json.load(open(os.path.join(M.OUT, "policy7.json")))
    dm = pickle.load(open(os.path.join(M.OUT, "dm7.pkl"), "rb"))
    P = {}
    for agent in ("upf", "pcf"):
        acts = E.ALL if agent == "upf" else E.PCF8
        for p in sorted(glob.glob(os.path.join(OUT, f"q_{agent}_g0.9_seed*.pkl"))):
            q = pickle.load(open(p, "rb"))
            P[f"FQI RL-{agent.upper()} seed{q['seed']}"] = Pol("q", q["model"], acts)
        for p in sorted(glob.glob(os.path.join(OUT, f"q_{agent}_g0_seed*.pkl"))):
            q = pickle.load(open(p, "rb"))
            P[f"gamma0 RL-{agent.upper()} no rule"] = Pol("q", q["model"], acts)
            P[f"gamma0 RL-{agent.upper()} two-in-a-row"] = Pol("q", q["model"], acts, rule=True)
    for agent in ("upf", "pcf"):                                   # policies trained from partial feedback only (learn7, epsilon-greedy)
        for p in sorted(glob.glob(os.path.join(M.OUT, f"bandit_rl_{agent}_seed*.pkl"))):
            q = pickle.load(open(p, "rb"))
            P[f"bandit RL-{agent.upper()} seed{q['seed']} two-in-a-row"] = Pol("dm7", q["model"], q["setups"], rule=True)
    for agent in ("upf", "pcf"):                                   # bandit-seeded sequential policies (learned switching, no rule)
        for p in sorted(glob.glob(os.path.join(OUT, f"qseq_{agent}_seed*.pkl"))):
            pk = pickle.load(open(p, "rb"))
            if pk["model"] is not None:
                P[f"seq RL-{agent.upper()} seed{pk['seed']} (bandit-seeded, learned switching)"] = SeqPol(pk)
    for algo in ("ppo", "dqn"):                                     # deep RL best checkpoints (lowest held-out penalty; 4 Nov 23:10)
        for z in sorted(glob.glob(os.path.join(M.OUT, "ppo", f"{algo}_*_seed*_best.zip"))):
            tag = os.path.basename(z)[:-9]
            P[f"{algo.upper()} RL-{'PCF' if '_pcf_' in tag else 'UPF'} {tag.split('_')[-1]} best"] = PPOPol(z, "_pcf_" in tag, algo)
    P["dm7 RL-UPF two-in-a-row (deployed)"] = Pol("dm7", dm["model"], dm["safe"], rule=True)
    P["dm7 RL-PCF two-in-a-row"] = Pol("dm7", dm["model"], E.PCF8, rule=True)
    P["best single safe (fixed)"] = Pol("fixed", None, [pol7["bss"]])
    for c in E.PCF8:                                                # every fixed PCF-reachable configuration (no switching)
        P[f"fixed PCF-reach {c}"] = Pol("fixed", None, [c])
    P["threshold rule"] = Pol("rule", pol7["rule"], E.ALL)
    for c in [x for x in os.environ.get("EXTRA_FIXED", "").split(",") if x]:   # 6 Nov 15:10: extra static configurations (drop-late ablation)
        P[f"fixed {c}"] = Pol("fixed", None, [c])
    for p in P.values():
        p.start = pol7["bss"]
    return P


_PJ = {}


def _job(task):
    name, dist = task
    if "P" not in _PJ:
        _PJ["P"] = policies()
        gen_dists()
    pol = _PJ["P"][name]
    pol.pending = [None, 0]
    recs = E.ramp_episode(dist, pol, rep=1, cid0=pol.start, noflush=bool(os.environ.get("PCF_NOFLUSH")) and "PCF" in name)
    return name, dist, [(r["rho"], r["penalty"], r["flushed"]) for r in recs]


def factorial(res, P, noflush):
    """SLA penalty per 10-s window (lower is better) per (distribution, intensity): view A per testbed distribution against
    intensity; view B per intensity across the 30 random distributions (mean, and how often each policy is the best)"""
    cell = {}
    for name, dist, recs in res:
        for rho, pen, fl in recs:
            cell.setdefault((name, dist, round(rho, 1)), []).append(pen)
    names = list(P)
    L = ["# Factorial view: SLA penalty per 10-s window (lower is better); reward is only the training signal", "",
         "## A. Each testbed distribution, penalty against intensity", ""]
    for dist in TB_DISTS:
        L += [f"### {dist}", "", "| policy | " + " | ".join(f"rho {r:.1f}" for r in M.RHOS) + " | mean |", "|---|" + "---|" * (len(M.RHOS) + 1)]
        for n in names:
            vals = [np.mean(cell.get((n, dist, r), [np.nan])) for r in M.RHOS]
            L.append(f"| {n} | " + " | ".join(f"{v:.1f}" for v in vals) + f" | {np.nanmean(vals):.1f} |")
        L.append("")
    gen = sorted({d for _, d, _ in res if d not in TB_DISTS})
    if gen:
        L += ["## B. Each intensity, across the 30 random distributions: mean penalty, and the number of distributions where the policy is the best of all", ""]
        for r in M.RHOS:
            L += [f"### rho {r:.1f}", "", "| policy | mean penalty over 30 distributions | best on (of 30) |", "|---|---|---|"]
            best = {}
            for d in gen:
                vals = {n: np.mean(cell.get((n, d, r), [np.nan])) for n in names}
                b = min(vals, key=lambda k: (np.nan_to_num(vals[k], nan=1e9)))
                best[b] = best.get(b, 0) + 1
            for n in names:
                L.append(f"| {n} | {np.nanmean([np.mean(cell.get((n, d, r), [np.nan])) for d in gen]):.1f} | {best.get(n, 0)} |")
            L.append("")
    suffix = ("_pcfnoflush" if noflush else "")
    open(os.path.join(OUT, f"eval7_factorial{suffix}.md"), "w").write("\n".join(L) + "\n")


def main(workers=24):
    import multiprocessing as mp
    P = policies()
    G = gen_dists()
    orc = F._oracle_pen()
    # static oracle for gen distributions (gen_sweep.jsonl) and the extra testbed distribution (sweep_extra.jsonl)
    for fn in ("gen_sweep.jsonl", "sweep_extra.jsonl"):
        fp = os.path.join(M.OUT, fn)
        if not os.path.exists(fp):
            continue
        for ln in open(fp):
            r = json.loads(ln)
            if "error" in r:
                continue
            k = (r["dist"], round(r["rho"], 1))
            v = -M.obj_of(r)
            orc[k] = min(orc.get(k, 1e9), v)
    only = os.environ.get("EVAL_ONLY")                             # e.g. "bandit,dm7,best single safe,threshold rule"
    if only:
        P = {n: p for n, p in P.items() if any(n.startswith(k) for k in only.split(","))}
    dists = list(TB_DISTS) + ([] if os.environ.get("EVAL_TESTBED_ONLY") else sorted(G))
    tasks = [(n, d) for n in P for d in dists]
    raw = os.environ.get("EVAL_FROM_RAW")                          # 5 Nov 16:50: re-aggregate a stored eval7_raw*.json (no simulation)
    if raw:
        res = [(r["name"], r["dist"], [tuple(x) for x in r["recs"]]) for r in json.load(open(raw))]
    else:
        ctx = mp.get_context("spawn")
        with ctx.Pool(workers) as pool:
            res = pool.map(_job, tasks, chunksize=2)
        json.dump([dict(name=n, dist=d, recs=r) for n, d, r in res], open(os.path.join(OUT, f"eval7_raw{os.environ.get('EVAL_SUFFIX', '')}.json"), "w"))   # 6 Nov 15:10: suffix so stored raws are not overwritten
        factorial(res, P, os.environ.get("PCF_NOFLUSH"))
    R = {}
    for name, dist, recs in res:
        ex = [pen - orc.get((dist, round(rho, 1)), float("nan")) for rho, pen, _ in recs]
        R.setdefault(name, {})[dist] = dict(excess=float(np.mean(ex)), penalty=float(np.mean([p for _, p, _ in recs])), switches=int(sum(1 for _, _, f in recs if f)), flushed=int(sum(f for _, _, f in recs)))
    # curves
    conv = {}
    for p in sorted(glob.glob(os.path.join(OUT, "curve_*.json"))):
        c = json.load(open(p))
        conv[(c.get("agent"), c.get("gamma"), c.get("seed"))] = c   # 5 Nov: sequential-learner curves have no gamma key

    def agg(names, dists):
        vals = [np.mean([R[n][d]["excess"] for d in dists]) for n in names]
        sw = [np.mean([R[n][d]["switches"] for d in dists]) for n in names]
        fl = [np.mean([R[n][d]["flushed"] for d in dists]) for n in names]
        return float(np.mean(vals)), (float(min(vals)), float(max(vals))), float(np.mean(sw)), float(np.mean(fl))
    groups = [("PPO RL-UPF (best checkpoints, seeds)", [n for n in R if n.startswith("PPO RL-UPF")], None),
              ("PPO RL-PCF (best checkpoints, seeds)", [n for n in R if n.startswith("PPO RL-PCF")], None),
              ("DQN RL-UPF (best checkpoints, seeds)", [n for n in R if n.startswith("DQN RL-UPF")], None),
              ("DQN RL-PCF (best checkpoints, seeds)", [n for n in R if n.startswith("DQN RL-PCF")], None),
              ("seq RL-UPF, bandit-seeded, learned switching (gamma 0.9)", [n for n in R if n.startswith("seq RL-UPF")], None),
              ("seq RL-PCF, bandit-seeded, learned switching (gamma 0.9)", [n for n in R if n.startswith("seq RL-PCF")], None),
              ("bandit RL-UPF, two-in-a-row (partial feedback, 3 seeds)", [n for n in R if n.startswith("bandit RL-UPF")], None),
              ("bandit RL-PCF, two-in-a-row (partial feedback, 3 seeds)", [n for n in R if n.startswith("bandit RL-PCF")], None),
              ("FQI RL-UPF (gamma 0.9, 3 seeds)", [n for n in R if n.startswith("FQI RL-UPF")], ("upf", 0.9)),
              ("FQI RL-PCF (gamma 0.9, 3 seeds)", [n for n in R if n.startswith("FQI RL-PCF")], ("pcf", 0.9)),
              ("gamma 0 RL-UPF, no rule", [n for n in R if n == "gamma0 RL-UPF no rule"], ("upf", 0.0)),
              ("gamma 0 RL-UPF, two-in-a-row", [n for n in R if n == "gamma0 RL-UPF two-in-a-row"], ("upf", 0.0)),
              ("gamma 0 RL-PCF, no rule", [n for n in R if n == "gamma0 RL-PCF no rule"], ("pcf", 0.0)),
              ("gamma 0 RL-PCF, two-in-a-row", [n for n in R if n == "gamma0 RL-PCF two-in-a-row"], ("pcf", 0.0)),
              ("dm7 RL-UPF, two-in-a-row (deployed)", ["dm7 RL-UPF two-in-a-row (deployed)"], None),
              ("dm7 RL-PCF, two-in-a-row", ["dm7 RL-PCF two-in-a-row"], None),
              ("best single safe (fixed)", ["best single safe (fixed)"], None)] + [(f"fixed PCF-reach {c}", [f"fixed PCF-reach {c}"], None) for c in E.PCF8 if f"fixed PCF-reach {c}" in R] + [
              ("threshold rule", ["threshold rule"], None)]
    groups = [(t, [n for n in names if n in R], k) for t, names, k in groups]   # 5 Nov 16:50: EVAL_ONLY runs leave hard-coded members out
    L = ["# FQI evaluation in the sequential simulator (continuous ramps, flush on; 4 testbed distributions and 30 random ones)", "",
         "excess = penalty per 10-s window above the static oracle of the point (lower is better); switches and flushed packets per 20-min ramp; convergence from the training curves (within 1 point of the final value, learn7's rule). Per-seed range in brackets where 3 seeds exist.", "",
         "| policy | excess, 4 testbed dists | excess, 30 random dists | switches / ramp | packets flushed / ramp | rollouts to converge (per seed) | hours of traffic | converged |", "|---|---|---|---|---|---|---|---|"]
    J = {}
    for title, names, key in groups:
        if not names:
            continue
        a = agg(names, TB_DISTS); b = agg(names, sorted(G)) if not os.environ.get("EVAL_TESTBED_ONLY") else (float("nan"), (float("nan"), float("nan")), float("nan"), float("nan"))
        cv = [conv[k] for k in conv if key and k[0] == key[0] and k[1] == key[1]] if key else []
        rr = [c.get("rollouts_to_converge") for c in cv]
        hrs = [c.get("hours_to_converge") for c in cv]
        L.append(f"| {title} | {a[0]:.2f} [{a[1][0]:.2f}, {a[1][1]:.2f}] | {b[0]:.2f} [{b[1][0]:.2f}, {b[1][1]:.2f}] | {a[2]:.1f} | {a[3]:.0f} | "
                 + (", ".join(str(x) for x in rr) if cv else "-") + " | " + (", ".join(f"{h:.1f}" if h else "-" for h in hrs) if cv else "-") + " | " + (", ".join("yes" if c.get("converged") else "no (cap)" for c in cv) if cv else "-") + " |")
        J[title] = dict(testbed=a, gen=b, per_policy={n: R[n] for n in names}, curves=[dict(seed=c["seed"], final=c.get("final_excess"), rollouts=c.get("rollouts_to_converge"), converged=c.get("converged")) for c in cv])
    L += ["", "Per distribution (excess, testbed four):", "", "| policy | " + " | ".join(TB_DISTS) + " |", "|---|" + "---|" * len(TB_DISTS)]
    for title, names, _ in groups:
        if names:
            L.append(f"| {title} | " + " | ".join(f"{np.mean([R[n][d]['excess'] for n in names]):.1f}" for d in TB_DISTS) + " |")
    suffix = os.environ.get("EVAL_SUFFIX") or (("_bandit" if only else "") + ("_pcfnoflush" if os.environ.get("PCF_NOFLUSH") else ""))
    json.dump(J, open(os.path.join(OUT, f"eval7{suffix}.json"), "w"), indent=1)
    open(os.path.join(OUT, f"eval7{suffix}.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 24)
