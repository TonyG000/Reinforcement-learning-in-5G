#!/usr/bin/env python3
"""results/v7/summary7.md: the multi-SLA testbed ramp per distribution and arm: per-window score7 overall and per
intensity segment, per-class late-or-lost %, voice-violation windows, installs; paired block-bootstrap (3-window blocks,
2000 resamples) 95 % CIs of each arm minus the fixed best-single-safe arm and minus the threshold rule. Every number comes
from results/v7/testbed/runs/*/metrics7.json. Usage: python3 overnight7/summary7.py"""
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight7.multi as M                                       # noqa: E402

V7 = M.OUT
RUNS = os.path.join(V7, "testbed", "runs")
ARMS = [("fixed", "best single safe (fixed)"), ("rule", "threshold rule (best setup per regime)"), ("upf", "UPF policy (argmax over safe setups, 10 s, confirm 2)"), ("pcf", "emulated PCF policy (8 PCF-reach setups, 60 s)"), ("upfx", "UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory)"), ("pcf10", "emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm)"), ("fqi", "FQI RL-UPF (sequential, installed at once; post-hoc)"), ("upfb", "bandit RL-UPF (partial feedback, 10 s, confirm 2)"), ("pcfb", "bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s)"), ("ppo", "PPO RL-UPF (deep RL, 10 s)"), ("dqn", "DQN RL-UPF (deep RL, 10 s)"), ("ppopcf", "PPO RL-PCF (deep RL, 8 configurations, 10 s)"), ("dqnpcf", "DQN RL-PCF (deep RL, 8 configurations, 10 s)")]
CLS = M.NAMES + ["gaming_heavy"]


def block_boot(diff, block=3, n=2000, seed=0):
    d = np.asarray(diff, float)
    d = d[~np.isnan(d)]
    if len(d) < block * 2:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(len(d) / block))
    starts = np.arange(0, len(d) - block + 1)
    means = []
    for _ in range(n):
        idx = np.concatenate([np.arange(s, s + block) for s in rng.choice(starts, nb)])[:len(d)]
        means.append(d[idx].mean())
    return (float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5)))


def load_runs():
    out = {}
    for p in sorted(glob.glob(os.path.join(RUNS, "*", "metrics7.json")) + glob.glob(os.path.join(RUNS, "*_results", "v7", "*", "metrics7.json"))):
        m = json.load(open(p))
        if m["run"].startswith("live7_smoke") or m["run"].startswith("live7_overhead"):   # 5 Nov 14:25: the 5-min overhead cells are not ramp runs
            continue
        out.setdefault(m["dist"], {}).setdefault(m["arm"], []).append(m)
    return out


def ws_of(m, label=None):
    return [w for w in m["windows"] if not w["settle"] and not np.isnan(w["score"]) and (label is None or w["label"] == label)]


def arm_table(runs, label=None):
    L = ["| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | " + " | ".join(f"{c} lol %" for c in CLS) + " | installs/h |", "|---|---|---|---|---|" + "---|" * len(CLS) + "---|"]
    for key, name in ARMS:
        ms = runs.get(key)
        if not ms:
            L.append(f"| {name} | not run | | | | " + " | ".join("" for _ in CLS) + " | |"); continue
        m = ms[-1]
        ws = ws_of(m, label)
        if not ws:
            L.append(f"| {name} | 0 | | | | " + " | ".join("" for _ in CLS) + " | |"); continue
        lol = []
        for c in CLS:
            sent = sum(w[c]["sent"] for w in ws)
            lol.append(f"{100 * sum(w[c]['sent'] * (w[c]['lost_pct'] + w[c]['late_pct']) / 100 for w in ws if w[c]['sent']) / sent:.1f}" if sent else "-")
        L.append(f"| {name} | {len(ws)} | {np.mean([w['score'] for w in ws]):.2f} | {np.mean([w['score7'] for w in ws]):.2f} | {100 * np.mean([w['voice_violation'] for w in ws]):.0f} % | " + " | ".join(lol)
                 + f" | {sum(w['installs'] for w in ws) * 360.0 / len(ws):.0f} |")
    return L


def paired(runs, a, b, label=None):
    if a not in runs or b not in runs:
        return None
    wa = {w["t"]: w for w in ws_of(runs[a][-1], label)}
    wb = {w["t"]: w for w in ws_of(runs[b][-1], label)}
    ts = sorted(set(wa) & set(wb))
    d = np.array([wa[t]["score"] - wb[t]["score"] for t in ts], float)
    return dict(mean=float(np.mean(d)) if len(d) else float("nan"), ci=block_boot(d), n=len(ts), viol_a=sum(wa[t]["voice_violation"] for t in ts), viol_b=sum(wb[t]["voice_violation"] for t in ts))


def main():
    R = load_runs()
    pol = json.load(open(os.path.join(V7, "policy7.json"))) if os.path.exists(os.path.join(V7, "policy7.json")) else {}
    L = [f"# Multi-SLA testbed ramp: summary (objective `{M.OBJ}`, eight classes)", "",
         "Eight scheduler classes (5QI 65, 1, 3, 2, 4, 6, 7, 9), 20 flows, intensity 0.6 -> 0.8 -> 1.0 -> 1.2 -> 1.4 in 4-minute segments; windows of 10 s after a 20-s settle at the start of each segment. "
         "Objective `sla` = threshold SLAs with penalties (push-to-talk 100 at 1 %, voice 100 at 1 %, gaming 50 at 2 %, conversational video 30 at 3 %, buffered video 20 at 5 %, interactive gaming 10 at 5 %, TCP buffered 5 at 10 %) plus 0.2 x the equal-weight sum of late-or-lost %; score7 (the equal-weight sum alone, voice hard at 1 %) is reported beside it. "
         f"Policy and rule frozen in results/v7/policy7.json (best single safe `{pol.get('bss')}`; rule {pol.get('rule')}).", ""]
    verdict = []
    LEARNED = [("upf", "UPF policy"), ("upfb", "bandit RL-UPF"), ("ppo", "PPO RL-UPF"), ("dqn", "DQN RL-UPF"), ("pcf", "PCF policy"), ("ppopcf", "PPO RL-PCF"), ("dqnpcf", "DQN RL-PCF")]
    for dist, runs in R.items():
        for key, lab in LEARNED:
            if all(k in runs for k in (key, "fixed", "rule")):
                p1, p2 = paired(runs, key, "fixed"), paired(runs, key, "rule")
                win = p1["ci"][0] > 0 and p2["ci"][0] > 0 and p2["viol_a"] <= p2["viol_b"]
                tie = (p1["ci"][0] <= 0 <= p1["ci"][1]) or (p2["ci"][0] <= 0 <= p2["ci"][1])
                verdict.append(f"{dist}: {lab} minus fixed {p1['mean']:+.2f} [{p1['ci'][0]:+.2f}, {p1['ci'][1]:+.2f}] over {p1['n']} windows; minus rule {p2['mean']:+.2f} [{p2['ci'][0]:+.2f}, {p2['ci'][1]:+.2f}]; "
                               f"voice-violation windows {lab} {p2['viol_a']} vs rule {p2['viol_b']} -> " + (f"{lab} WINS" if win else ("TIE (a confidence interval covers zero)" if tie else f"{lab} does NOT win")))
            elif key == "upf":
                verdict.append(f"{dist}: incomplete (arms present: {sorted(runs)})")
    L += ["## Verdict per distribution", ""] + [f"- {v}" for v in verdict] + [""]
    for dist, runs in R.items():
        L += [f"## {dist}", "", "### Overall", ""] + arm_table(runs)
        for rho in M.RHOS:
            L += ["", f"### rho {rho:.1f}", ""] + arm_table(runs, f"rho{rho:.1f}")
        L += ["", "### Paired block-bootstrap 95 % CIs (arm minus reference, objective per window)", "", "| arm | vs fixed | vs rule |", "|---|---|---|"]
        f = lambda p: f"{p['mean']:+.2f} [{p['ci'][0]:+.2f}, {p['ci'][1]:+.2f}] (n {p['n']})" if p and p["n"] else "n/a"
        for key, name in ARMS[1:]:
            L.append(f"| {name} | {f(paired(runs, key, 'fixed'))} | {f(paired(runs, key, 'rule'))} |")
            for rho in M.RHOS:
                p1, p2 = paired(runs, key, "fixed", f"rho{rho:.1f}"), paired(runs, key, "rule", f"rho{rho:.1f}")
                if p1 and p1["n"]:
                    L.append(f"| {name} [rho {rho:.1f}] | {f(p1)} | {f(p2)} |")
        L.append("")
    plog = os.path.join(V7, "testbed", "phase_log.jsonl")
    failed = [json.loads(x) for x in open(plog)] if os.path.exists(plog) else []
    failed = [e for e in failed if e.get("event") in ("FAILED", "skip")]
    L += ["## Limits", "", "- 20-minute runs, one repetition per arm and distribution unless stated: only large differences count. Frozen policy, no online learning. The PCF arm is emulated (same model, 8 setups, 60-s decisions). The rates are scaled along the ramp with the flow set fixed; guaranteed rates are the rates at intensity 1.0, so above it every flow exceeds its guarantee. Conversational and buffered video use synthetic frame-size models (lognormal), not traces.", "",
          "## What did not finish", ""] + ([f"- {e['t']}: {e['event']} {e.get('arm') or e.get('tag')}: {e.get('why') or e.get('error')}" for e in failed] or ["- nothing recorded as failed or skipped"])
    open(os.path.join(V7, "summary7.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L[:14]))


if __name__ == "__main__":
    main()
