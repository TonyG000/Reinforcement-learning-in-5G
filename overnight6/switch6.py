#!/usr/bin/env python3
"""Phase 1b analysis: switching cost from the cycle6 runs (per-second metrics6_1s.json). Transient cost of a switch at
t_s = sum over the 45 s after it of (gaming late-or-lost % in that second minus the mean over the last 15 s of the
45-s period), divided by 10 (score points per switch); the voice transient the same way, separately. Path (reinstall or in
place) and install time from decisions.jsonl. Output results/v6/switching_cost_testbed.csv and .md."""
import csv
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight6.score6 as S6                                     # noqa: E402

TB = os.path.join(S6.V6, "testbed", "runs")


def main():
    rows = []
    for d in sorted(glob.glob(os.path.join(TB, "*p1s_pair*"))):
        p1 = os.path.join(d, "metrics6_1s.json")
        if not os.path.exists(p1):
            continue
        m = json.load(open(p1))
        meta = json.load(open(os.path.join(d, "meta.json")))
        dec = [json.loads(x) for x in open(os.path.join(d, "decisions.jsonl"))]
        switches = [e for e in dec if e["kind"] == "decide" and e["action"] in ("reinstall", "inplace")]
        ws = {int(round(w["t"])): w for w in m["windows"]}
        for i, e in enumerate(switches):
            ts = int(round(e["tau"]))
            after = [ws[t] for t in range(ts + 1, ts + 46) if t in ws]
            if len(after) < 30:
                continue
            for cls in ("gaming", "voice"):
                vals = np.array([w[cls]["lol_pct"] for w in after], float)
                vals = np.where(np.isnan(vals), 0.0, vals)
                base = vals[-15:].mean()
                cost = float((vals - base).sum() / 10.0)
                rows.append(dict(run=meta["run"], pair=meta.get("arm6", meta["policy"]), switch=i + 1, t_switch=ts, cls=cls, transient_cost_points=cost, baseline_lol=float(base),
                                 path=e["action"], install_s=(e.get("info") or {}).get("seconds"), to_setup=e["cfg"], from_setup=e.get("running")))
    os.makedirs(S6.V6, exist_ok=True)
    with open(os.path.join(S6.V6, "switching_cost_testbed.csv"), "w", newline="") as fh:
        if rows:
            w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    L = ["# Phase 1b: switching cost on the testbed (near-capacity cell; score points per switch; 45-s windows)", "", "| pair | class | switches | mean transient cost | min | max | paths | mean install s |", "|---|---|---|---|---|---|---|---|"]
    by = {}
    for r in rows:
        by.setdefault((r["pair"], r["cls"]), []).append(r)
    for (pair, cls), rr in by.items():
        c = [x["transient_cost_points"] for x in rr]
        L.append(f"| {pair} | {cls} | {len(rr)} | {np.mean(c):+.2f} | {min(c):+.2f} | {max(c):+.2f} | {sorted({x['path'] for x in rr})} | {np.mean([x['install_s'] or 0 for x in rr]):.2f} |")
    if rows:
        g = [r["transient_cost_points"] for r in rows if r["cls"] == "gaming"]
        L.append(f"\nAll pairs, gaming: mean {np.mean(g):+.2f} points per switch over {len(g)} switches.")
    else:
        L.append("\nno switching runs found")
    open(os.path.join(S6.V6, "switching_cost_testbed.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
