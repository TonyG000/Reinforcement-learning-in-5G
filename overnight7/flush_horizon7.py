#!/usr/bin/env python3
"""How long does a configuration switch affect the reward? (4 Nov; the empirical basis for a one-step return.)
Simulator: for each testbed distribution at intensities 1.0 and 1.2, the same 4-minute traffic is run twice on the best
single safe setup: once untouched, once with a forced flush (re-install of the same setup) at decisions 6, 12 and 18.
The per-window penalty difference (flushed minus untouched) is reported at offsets 0, 1, 2, 3 windows after each flush.
Testbed: from the decision logs and 10-s windows of the stored runs of the learned arms, the mean score of windows that
contain an install, of the window after, and of windows with no install nearby.
Output: results/v7/flush_horizon7.md. Usage: python3 overnight7/flush_horizon7.py"""
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight7.fqi_env as E                                     # noqa: E402
import overnight7.multi as M                                       # noqa: E402

BSS = json.load(open(os.path.join(M.OUT, "policy7.json")))["bss"]
FLUSH_AT = (6, 12, 18)


def sim_part():
    rows_out = []
    diffs = {k: [] for k in range(4)}
    for dist in ("gaming-heavy", "video-heavy", "balanced", "voice-video"):
        for rho in (1.0, 1.2):
            mx = M.mix_named(dist, rho)
            sched = E.seg_schedule(mx, 1)
            pens = {}
            for forced in (False, True):
                env = E.Env(mx, sched, 1)
                env.reset(BSS)
                p = []
                for k in range(E.NDEC):
                    if forced and k in FLUSH_AT:
                        env._swap(BSS)                              # flush with the same configuration
                    r, s, done, info = env.step(BSS)
                    p.append(info["penalty"])
                pens[forced] = p
                fl = env.flushed_pkts
            d = np.array(pens[True]) - np.array(pens[False])
            for f in FLUSH_AT:
                for k in range(4):
                    if f + k < E.NDEC:
                        diffs[k].append(d[f + k])
            rows_out.append((dist, rho, fl, [float(np.mean([d[f + k] for f in FLUSH_AT if f + k < E.NDEC])) for k in range(4)]))
    return rows_out, {k: (float(np.mean(v)), float(np.std(v))) for k, v in diffs.items()}


def testbed_part():
    out = []
    for p in sorted(glob.glob(os.path.join(M.OUT, "testbed", "runs", "*", "metrics7.json")) + glob.glob(os.path.join(M.OUT, "testbed", "runs", "*_results", "v7", "*", "metrics7.json"))):
        m = json.load(open(p))
        if m["arm"] not in ("upf", "pcf", "upfx", "pcf10", "upfb", "pcfb") or m["run"].startswith("live7_smoke"):
            continue
        ws = [w for w in m["windows"] if not w["settle"] and not np.isnan(w["score"])]
        inst = [i for i, w in enumerate(ws) if w["installs"] > 0]
        s0 = [ws[i]["score"] for i in inst]
        s1 = [ws[i + 1]["score"] for i in inst if i + 1 < len(ws) and ws[i + 1]["installs"] == 0]
        s2 = [ws[i + 2]["score"] for i in inst if i + 2 < len(ws) and ws[i + 1]["installs"] == 0 and ws[i + 2]["installs"] == 0]
        quiet = [w["score"] for i, w in enumerate(ws) if all(ws[j]["installs"] == 0 for j in range(max(0, i - 2), i + 1))]
        if s0 and quiet:
            out.append((m["dist"], m["arm"], len(inst), float(np.mean(s0)), float(np.mean(s1)) if s1 else float("nan"), float(np.mean(s2)) if s2 else float("nan"), float(np.mean(quiet))))
    return out


def main():
    rows, agg = sim_part()
    tb = testbed_part()
    L = ["# How long a configuration switch affects the reward (basis for the one-step return)", "",
         "## Simulator: forced flush of the same setup at decisions 6, 12, 18 (best single safe setup, 4 testbed distributions x intensities 1.0, 1.2)", "",
         "Penalty difference (flushed run minus untouched run) by window offset after the flush; offset 0 = the window of the flush.", "",
         "| distribution | rho | packets flushed (3 flushes) | offset 0 | offset 1 | offset 2 | offset 3 |", "|---|---|---|---|---|---|---|"]
    for dist, rho, fl, d in rows:
        L.append(f"| {dist} | {rho:.1f} | {fl} | {d[0]:+.2f} | {d[1]:+.2f} | {d[2]:+.2f} | {d[3]:+.2f} |")
    L += ["", "Mean over all flushes: " + "; ".join(f"offset {k}: {m:+.2f} (sd {s:.2f})" for k, (m, s) in agg.items()) + ".", "",
          "## Testbed: stored runs of the learned arms, mean score of windows with an install, the window after, two after, and quiet windows (no install in the last three)", "",
          "| distribution | arm | installs | install window | +1 | +2 | quiet windows |", "|---|---|---|---|---|---|---|"]
    for dist, arm, n, a, b, c, q in tb:
        L.append(f"| {dist} | {arm} | {n} | {a:.1f} | {b:.1f} | {c:.1f} | {q:.1f} |")
    open(os.path.join(M.OUT, "flush_horizon7.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
