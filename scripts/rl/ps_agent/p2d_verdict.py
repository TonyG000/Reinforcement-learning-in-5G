#!/usr/bin/env python3
"""Verdict on one live run of an agent against the fixed policies of the same repetition and the criteria of the
phase-2d plan: switches, false heavy-flow reactions (a token bucket per flow installed in a period with no heavy flow),
gaming misses against the best single safe configuration, gate failures; per traffic type; the configuration-timeline
figure. Usage: p2d_verdict.py <agent run dir> [label]"""
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import ps_study3 as S                                               # noqa: E402

LIVE = os.path.join(S.P.ROOT, "results", "pktsched", "live_cont")
TYPES = [("light", [0, 1, 6, 7, 10]), ("near capacity", [2, 3, 8, 11]), ("overload", [4]), ("one flow above its guarantee", [5, 9])]
BEST = "fixed:1pf|OHOL|WFQ-pdb|FIFO|late|none"
SP = "fixed:1pc|-|SP|FIFO|tail|none"


def main(d, label="agent"):
    if not os.path.exists(os.path.join(d, "analysis.json")):
        subprocess.run([sys.executable, os.path.join(HERE, "live_cont.py"), "analyse", d], check=True, capture_output=True)
    a = json.load(open(os.path.join(d, "analysis.json")))
    meta = json.load(open(os.path.join(d, "meta.json")))
    rep = meta["rep"]
    subprocess.run([sys.executable, os.path.join(HERE, "live_cont.py"), "report", str(rep)], check=True, capture_output=True)
    R = json.load(open(os.path.join(LIVE, "live_report.json" if rep == 1 else f"live_report_r{rep}.json")))
    pol = meta["policy"]
    t = a["total"]
    print(f"== {label}, rep {rep}, {os.path.basename(d)}")
    print(f"gaming {t['gaming']:.2f} %  voice {t['voice']:.3f} %  heavy {t['gaming_heavy']:.1f} %  best-effort {t['be_mbps']:.2f} Mbit/s  "
          f"switches {a['n_policy_switches']}  gate fails {sum(bool(p['whole'].get('fail')) for p in a['periods'])}/12  hidden drops {a['hidden_socket_drops']}")
    for q, lab in ((BEST, "best single"), (SP, "strict priority")):
        if q in R["totals"]:
            tq = R["totals"][q]
            print(f"   vs {lab:16s}: gaming {tq['gaming']:.2f} %  best-effort {tq['be_mbps']:.2f}  gate fails {sum(bool(r[q]['whole'].get('fail')) for r in R['per_period'])}/12")
    false_heavy = []
    for p in a["periods"]:
        if p["mix"][3] is None and any(S.parse_cid(c)["tb"] == "flow" for c in p["configs_run"]):
            false_heavy.append(p["period"] + 1)
    print(f"periods with a per-flow bucket but no heavy flow: {false_heavy or 'none'}")
    print("\nper period: mix | switches | agent gaming % | best single | strict priority | configurations run")
    for p in a["periods"]:
        i = p["period"]
        r = R["per_period"][i]
        b = r[BEST]["whole"]["gaming"] if BEST in r else float("nan")
        s_ = r[SP]["whole"]["gaming"] if SP in r else float("nan")
        print(f"  {i + 1:2d} {str(p['mix']):22s} {p['switches']:2d}  {p['whole']['gaming']:6.2f}  {b:6.2f}  {s_:6.2f}  {len(p['configs_run'])} cfgs: " + "; ".join(p["configs_run"]))
    print("\nper traffic type (gaming misses %, mean of periods): agent / best single / strict priority")
    for tn, idx in TYPES:
        g = np.mean([a["periods"][i]["whole"]["gaming"] for i in idx])
        b = np.mean([R["per_period"][i][BEST]["whole"]["gaming"] for i in idx]) if BEST in R["totals"] else float("nan")
        s_ = np.mean([R["per_period"][i][SP]["whole"]["gaming"] for i in idx]) if SP in R["totals"] else float("nan")
        print(f"  {tn:30s} {g:6.2f} / {b:6.2f} / {s_:6.2f}")
    out = os.path.join(LIVE, f"config_timeline_{label}_r{rep}.png")
    subprocess.run([sys.executable, os.path.join(HERE, "config_timeline.py"), d, out], check=True, capture_output=True)
    print("figure:", out)
    crit = dict(switches_fewer_than_old=a["n_policy_switches"] < (44 if rep == 1 else 59), no_false_heavy=not false_heavy,
                beats_best_single=(t["gaming"] < R["totals"][BEST]["gaming"]) if BEST in R["totals"] else None,
                gate_failures_zero=sum(bool(p["whole"].get("fail")) for p in a["periods"]) == 0)
    print("criteria:", json.dumps(crit))


if __name__ == "__main__":
    main(*sys.argv[1:])
