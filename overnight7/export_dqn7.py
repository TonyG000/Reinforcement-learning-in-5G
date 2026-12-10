#!/usr/bin/env python3
"""Export (5 Nov 14:15), from stored results only: the DQN testbed rows per load level and per class, four CSVs for the
paper's figures, and the checkpoint identity of each DQN testbed arm. Writes results/v7/export/*.csv and
results/v7/export/dqn_testbed7.md. Usage: python3 overnight7/export_dqn7.py"""
import csv
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
import overnight7.multi as M                                       # noqa: E402
import summary7 as S                                               # noqa: E402

OUT = os.path.join(ROOT, "results", "v7", "export")
os.makedirs(OUT, exist_ok=True)
DISTS = ["balanced", "gaming-heavy", "video-heavy", "voice-video"]
RHOS = [0.6, 0.8, 1.0, 1.2, 1.4]
ARMS = [("fixed", "fixed"), ("rule", "rule"), ("dqnpcf", "DQN RL-PCF"), ("dqn", "DQN RL-UPF")]
CLS = ["ptt", "voice", "gaming", "cvideo", "bvideo", "tcp", "igame", "be"]
BASE = {"fixed": 35.8, "rule": 31.5}                               # held-out stories (results/v7/ppo/baselines.json)


def pen(ws):
    return -float(np.mean([w["score"] for w in ws])) if ws else float("nan")


def lol(ws, c):
    sent = sum(w[c]["sent"] for w in ws)
    return 100 * sum(w[c]["sent"] * (w[c]["lost_pct"] + w[c]["late_pct"]) / 100 for w in ws if w[c]["sent"]) / sent if sent else float("nan")


def main():
    R = S.load_runs()
    L = ["# DQN testbed rows, exported from the stored runs (penalty per 10-s window, lower is better; 22 windows per load level, 110 per run)", ""]
    # (a) penalty per load level
    rows_a = []
    L += ["## Penalty by intensity", "", "| distribution | arm | 0.6 | 0.8 | 1.0 | 1.2 | 1.4 | mean |", "|---|---|---|---|---|---|---|---|"]
    for d in DISTS:
        for key, lab in ARMS:
            if key not in R.get(d, {}):
                continue
            ws = S.ws_of(R[d][key][-1])
            per = [pen([w for w in ws if abs(w["rho"] - r) < 1e-6]) for r in RHOS]
            rows_a.append([d, lab] + [f"{x:.2f}" for x in per] + [f"{pen(ws):.2f}"])
            L.append(f"| {d} | {lab} | " + " | ".join(f"{x:.1f}" for x in per) + f" | {pen(ws):.1f} |")
    for key, lab in ARMS:                                            # mean over the four distributions, per load level
        if all(key in R.get(d, {}) for d in DISTS):
            per = [np.mean([pen([w for w in S.ws_of(R[d][key][-1]) if abs(w["rho"] - r) < 1e-6]) for d in DISTS]) for r in RHOS]
            tot = np.mean([pen(S.ws_of(R[d][key][-1])) for d in DISTS])
            rows_a.append(["mean of four", lab] + [f"{x:.2f}" for x in per] + [f"{tot:.2f}"])
            L.append(f"| mean of four | {lab} | " + " | ".join(f"{x:.1f}" for x in per) + f" | {tot:.1f} |")
    with open(os.path.join(OUT, "testbed_penalty_by_load.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["distribution", "arm"] + [f"rho_{r}" for r in RHOS] + ["mean"]); w.writerows(rows_a)
    # (b) per-class late-or-lost
    L += ["", "## Per-class late-or-lost % over the 110 scored windows", "", "| distribution | arm | " + " | ".join(CLS) + " |", "|---|---|" + "---|" * len(CLS)]
    rows_b = []
    for d in DISTS:
        for key, lab in ARMS:
            if key not in R.get(d, {}):
                continue
            ws = S.ws_of(R[d][key][-1])
            v = [lol(ws, c) for c in CLS]
            rows_b.append([d, lab] + [f"{x:.2f}" for x in v])
            L.append(f"| {d} | {lab} | " + " | ".join(f"{x:.1f}" for x in v) + " |")
    with open(os.path.join(OUT, "testbed_lol_by_class.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["distribution", "arm"] + CLS); w.writerows(rows_b)
    # (d) mean penalty per distribution
    with open(os.path.join(OUT, "testbed_mean_penalty.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["distribution"] + [lab for _, lab in ARMS])
        for d in DISTS:
            w.writerow([d] + [f"{pen(S.ws_of(R[d][key][-1])):.2f}" if key in R.get(d, {}) else "" for key, _ in ARMS])
    # (c) held-out curves
    with open(os.path.join(OUT, "dqn_heldout_curves.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["agent", "seed", "decisions", "rollouts", "hours_of_traffic", "epsilon", "heldout_penalty", "switches_per_episode"])
        for p in sorted(glob.glob(os.path.join(ROOT, "results", "v7", "ppo", "dqn_*_seed?_curve.json"))):
            d = json.load(open(p)); agent = "RL-PCF" if d["agent"] == "pcf" or "_pcf_" in p else "RL-UPF"
            for c in d["curve"]:
                w.writerow([agent, d["seed"], c["steps"], c["steps"] / 48, f"{c['steps'] * 10 / 3600:.1f}", c.get("eps", ""), f"{c['penalty']:.3f}", f"{c.get('switches', float('nan')):.2f}"])
        for k, v in BASE.items():
            w.writerow([k, "", "", "", "", "", v, ""])
    # 3. checkpoint identity
    L += ["", "## Checkpoints used by the DQN testbed arms", ""]
    for tag, lab, note in (("dqn_upf_seed0", "DQN RL-UPF", "the best checkpoint at the time of the runs (07:48 to 09:11); its file was later overwritten by the extension, see DECISIONS7 34"),
                           ("dqn_pcf_seed2", "DQN RL-PCF", "frozen copy results/v7/ppo/dqn_pcf_seed2_best_testbed.zip, stored as policy.zip in each run folder")):
        c = json.load(open(os.path.join(ROOT, "results", "v7", "ppo", f"{tag}_curve.json")))["curve"]
        if tag == "dqn_upf_seed0":
            pre = [x for x in c if x["steps"] <= 300_000]; b = min(pre, key=lambda x: x["penalty"])
        else:
            b = json.load(open(os.path.join(ROOT, "results", "v7", "ppo", f"{tag}_best_testbed.json"))); b = dict(steps=b["steps"], penalty=b["penalty"])
        L.append(f"- {lab}: seed {tag[-1]}, checkpoint at {b['steps']:,} decisions ({b['steps'] / 48:.0f} rollouts, {b['steps'] * 10 / 3600:.0f} h of traffic), held-out penalty {b['penalty']:.1f}; {note}.")
    open(os.path.join(OUT, "dqn_testbed7.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))
    print("\nCSV files:", sorted(os.listdir(OUT)))


if __name__ == "__main__":
    main()
