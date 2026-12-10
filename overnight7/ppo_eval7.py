#!/usr/bin/env python3
"""Evaluate saved PPO checkpoints and the reference policies on the HARD held-out stories (intensity 1.0-1.4, heavy flows,
gaming/video-heavy shares; overnight7/rl_env7.held_out_stories(hard=True)) and on the random set. Penalty per window is
the number to read; reward = 1 - P/315 is shown beside it. Output: results/v7/ppo/eval_hard.{md,json}.
Usage: python3 overnight7/ppo_eval7.py [n_stories=8]"""
import glob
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
import overnight7.fqi_eval7 as X                                   # noqa: E402
import overnight7.ppo_baselines7 as B                              # noqa: E402
import overnight7.ppo7 as P7                                       # noqa: E402

OUT = os.path.join(ROOT, "results", "v7", "ppo")


def main(n=8):
    from stable_baselines3 import PPO
    sets = {"hard": R.held_out_stories(n, hard=True), "random": R.held_out_stories(n)}
    pol7 = json.load(open(os.path.join(M.OUT, "policy7.json")))
    refs = {"best single safe (fixed)": (X.Pol("fixed", None, [pol7["bss"]]), False), "threshold rule": (X.Pol("rule", pol7["rule"], X.E.ALL), False)}
    for a, pcf in (("upf", False), ("pcf", True)):
        for p in sorted(glob.glob(os.path.join(M.OUT, f"bandit_rl_{a}_seed*.pkl"))):
            q = pickle.load(open(p, "rb"))
            refs[f"bandit RL-{a.upper()} seed{q['seed']} + two-in-a-row"] = (X.Pol("dm7", q["model"], q["setups"], rule=True), pcf)
    for p, _ in refs.values():
        p.start = pol7["bss"]
    res = {}
    for name, (pol, pcf) in refs.items():
        res[name] = {k: B.Wrap(pol, pcf).run(st) for k, st in sets.items()}
        print(name, {k: (round(v["penalty"], 1), round(v["switches"], 1)) for k, v in res[name].items()}, flush=True)
    for z in sorted(glob.glob(os.path.join(OUT, "ppo_*_seed*.zip"))):
        tag = os.path.basename(z)[:-4]
        pcf = "_pcf_" in tag
        model = PPO.load(z, device="cpu")
        res[f"PPO {tag} (latest checkpoint)"] = {k: P7.evaluate(model, pcf, st) for k, st in sets.items()}
        print(tag, {k: (round(v["penalty"], 1), round(v["switches"], 1)) for k, v in res[f"PPO {tag} (latest checkpoint)"].items()}, flush=True)
    json.dump(res, open(os.path.join(OUT, "eval_hard.json"), "w"), indent=1)
    L = ["# Hard held-out stories (intensity 1.0-1.4, heavy flows, gaming/video-heavy) and random stories: penalty per window (lower is better)", "",
         "| policy | hard: penalty | hard: switches / episode | hard: reward | random: penalty | random: switches | random: reward |", "|---|---|---|---|---|---|---|"]
    for name, r in res.items():
        L.append(f"| {name} | {r['hard']['penalty']:.1f} | {r['hard']['switches']:.1f} | {r['hard']['reward']:.3f} | {r['random']['penalty']:.1f} | {r['random']['switches']:.1f} | {r['random']['reward']:.3f} |")
    open(os.path.join(OUT, "eval_hard.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 8)
