#!/usr/bin/env python3
"""Pick the deep RL checkpoints for the testbed from the factorial ramp evaluation (results/v7/fqi/eval7_raw.json):
for each agent (UPF, PCF) the PPO/DQN best checkpoint with the lowest mean SLA penalty over the four testbed
distributions and the five ramp intensities. Writes results/v7/ppo/selected.json and prints the arm specs."""
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW = os.path.join(ROOT, "results", "v7", "fqi", "eval7_raw.json")
TB = ("balanced", "gaming-heavy", "video-heavy", "voice-video")
res = json.load(open(RAW))
mean = {}
for r in res:
    if r["dist"] in TB and (r["name"].startswith("PPO RL-") or r["name"].startswith("DQN RL-")):
        mean.setdefault(r["name"], []).append(np.mean([p for _, p, _ in r["recs"]]))
mean = {n: float(np.mean(v)) for n, v in mean.items() if len(v) == len(TB)}


def mature(name):
    """5 Nov 01:00: only runs past 100k decisions with exploration finished (or with a convergence verdict) are candidates;
    a DQN still in its epsilon schedule has a meaningless best-so-far checkpoint"""
    algo, agent, seed = name.split()[0].lower(), name.split()[1].split("-")[1].lower(), name.split()[2]
    base = os.path.join(ROOT, "results", "v7", "ppo", f"{algo}_{agent}_{seed}")
    if os.path.exists(base + "_final.json"):
        return True
    try:
        last = json.load(open(base + "_curve.json"))["curve"][-1]
    except Exception:
        return False
    return last["steps"] >= 100_000 and last.get("eps", 0.0) <= 0.1


sel = {}
for agent in ("UPF", "PCF"):
    cands = {n: m for n, m in mean.items() if f"RL-{agent} " in n and mature(n)}
    for n in mean:
        if f"RL-{agent} " in n and n not in cands:
            print(f"   {n}: not mature yet, skipped")
    if not cands:
        continue
    name = min(cands, key=cands.get)
    algo, seed = name.split()[0].lower(), name.split()[2]
    z = os.path.join(ROOT, "results", "v7", "ppo", f"{algo}_{agent.lower()}_{seed}_best.zip")
    arm = (algo if agent == "UPF" else algo + "pcf") + ":" + os.path.relpath(z, ROOT)
    sel[agent] = dict(name=name, mean_penalty=cands[name], arm=arm, ranking=sorted(cands.items(), key=lambda kv: kv[1]))
json.dump(sel, open(os.path.join(ROOT, "results", "v7", "ppo", "selected.json"), "w"), indent=1)
for agent, d in sel.items():
    print(f"{agent}: {d['name']} mean penalty {d['mean_penalty']:.1f} -> {d['arm']}")
    for n, m in d["ranking"]:
        print(f"   {n}: {m:.1f}")
