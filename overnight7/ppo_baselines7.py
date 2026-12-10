#!/usr/bin/env python3
"""Reference policies on the PPO environment's held-out stories (same 8 stories, same traffic draws as ppo7.evaluate):
best single safe (fixed), threshold rule, the one-step bandit RL-UPF / RL-PCF with the two-in-a-row rule, and, as a
labelled-reference line, dm7 with the rule. Metrics as in the PPO curves: mean reward per step, mean penalty, switches
per episode. Output: results/v7/ppo/baselines.{json,md}. Usage: python3 overnight7/ppo_baselines7.py"""
import json
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight7.rl_env7 as R                                     # noqa: E402
import overnight7.multi as M                                       # noqa: E402
import overnight7.train7 as T7                                     # noqa: E402
import overnight7.fqi_eval7 as X                                   # noqa: E402

OUT = os.path.join(ROOT, "results", "v7", "ppo")


class Wrap:
    """fqi_eval7.Pol policies drive the gym env through the configuration id"""

    def __init__(self, pol, pcf):
        self.pol, self.pcf = pol, pcf

    def run(self, stories, seed=0):
        env = R.UpfEnv(seed=seed, pcf=self.pcf, stories=stories)
        rews, pens, sw = [], [], []
        for _ in range(len(stories)):
            obs, _ = env.reset()
            self.pol.pending = [None, 0]
            done, n_sw, last = False, 0, None
            while not done:
                s = env.env.observe(env.rates)                     # 32-number state for the policy
                cid = self.pol(s, env.env.cid, env.env.mx)
                r, s2, d, info = env.env.step(cid)
                env.k += 1
                env.rates = env.env._last_rates
                rews.append(r); pens.append(info["penalty"])
                if last is not None and cid != last:
                    n_sw += 1
                last = cid
                done = env.k >= env.n_steps
            sw.append(n_sw)
        return dict(reward=float(np.mean(rews)), penalty=float(np.mean(pens)), switches=float(np.mean(sw)))


def main():
    stories = R.held_out_stories(8)
    pol7 = json.load(open(os.path.join(M.OUT, "policy7.json")))
    P = {"best single safe (fixed)": (X.Pol("fixed", None, [pol7["bss"]]), False),
         "threshold rule": (X.Pol("rule", pol7["rule"], X.E.ALL), False)}
    for a, pcf in (("upf", False), ("pcf", True)):
        for p in sorted(__import__("glob").glob(os.path.join(M.OUT, f"bandit_rl_{a}_seed*.pkl"))):
            q = pickle.load(open(p, "rb"))
            P[f"bandit RL-{a.upper()} seed{q['seed']} + two-in-a-row"] = (X.Pol("dm7", q["model"], q["setups"], rule=True), pcf)
    dm = pickle.load(open(os.path.join(M.OUT, "dm7.pkl"), "rb"))
    P["dm7 (labelled reference) RL-UPF + two-in-a-row"] = (X.Pol("dm7", dm["model"], dm["safe"], rule=True), False)
    for p, _ in P.values():
        p.start = pol7["bss"]
    res = {}
    for name, (pol, pcf) in P.items():
        res[name] = Wrap(pol, pcf).run(stories)
        print(f"{name}: reward {res[name]['reward']:.3f} penalty {res[name]['penalty']:.1f} switches/episode {res[name]['switches']:.1f}", flush=True)
    json.dump(res, open(os.path.join(OUT, "baselines.json"), "w"), indent=1)
    L = ["# Reference policies on the PPO held-out stories (8 stories, 8 minutes each, flush on)", "", "| policy | reward per step | penalty per window | switches per episode |", "|---|---|---|---|"]
    for name, r in res.items():
        L.append(f"| {name} | {r['reward']:.3f} | {r['penalty']:.1f} | {r['switches']:.1f} |")
    open(os.path.join(OUT, "baselines.md"), "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
