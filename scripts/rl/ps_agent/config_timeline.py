#!/usr/bin/env python3
"""Figure: the agent's configuration follows the traffic (14 Oct 2026). For one live run and the fixed policies of the
same repetition: top, the traffic mix per 5-minute period (calls, gaming flows, gaming load, heavy flow); middle, the
configuration the agent is running over the hour as coloured bands (colour = outer rule + drop rule + token bucket, the
parts that decide who loses), with the configuration name at each change; bottom, gaming misses per period of the agent
and of the fixed policies. Usage: config_timeline.py <agent run dir> <out.png>"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                     # noqa: E402
import numpy as np                                                  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import ps_study3 as S                                               # noqa: E402

LIVE = os.path.join(S.P.ROOT, "results", "pktsched", "live_cont")
FAM = {"SP": "strict priority", "WFQ-gbr": "WFQ, guaranteed-rate weights", "WFQ-pdb": "WFQ, delay-budget weights", "WFQ-prio": "WFQ, priority-level weights"}
COL = {"SP": "#9e9e9e", "WFQ-gbr": "#1f77b4", "WFQ-pdb": "#2ca02c", "WFQ-prio": "#9467bd"}


def family(cid):
    d = S.parse_cid(cid)
    o = d["outer"] + (f"-{d['wfq']}" if d["wfq"] else "")
    return o, d["drop"], d["tb"]


def main(d, out):
    meta = json.load(open(os.path.join(d, "meta.json")))
    plan = meta["periods"]
    dec = [json.loads(x) for x in open(os.path.join(d, "decisions.jsonl"))]
    rep = meta["rep"]
    R = json.load(open(os.path.join(LIVE, "live_report.json" if rep == 1 else f"live_report_r{rep}.json")))
    pol = meta["policy"]
    # running configuration over time (switch events)
    segs, cur, t = [], meta["initial_cfg"], plan[0]["t0"]
    for e in dec:
        if e["kind"] == "decide" and e.get("action") in ("reinstall", "inplace", "switch") and e["running"] != cur:
            segs.append((t, e["tau"], cur))
            cur, t = e["running"], e["tau"]
    segs.append((t, plan[-1]["t1"], cur))
    fig, ax = plt.subplots(3, 1, figsize=(13, 8.2), sharex=True, gridspec_kw=dict(height_ratios=[1.1, 1.6, 1.6]))
    t0 = plan[0]["t0"]
    for p in plan:
        for a in ax:
            a.axvline((p["t0"] - t0) / 60, color="#bbb", lw=0.8)
        nv, ng, g, h = p["mix"]
        ax[0].text((p["t0"] + p["t1"]) / 2 / 60 - t0 / 60, 0.5, f"{nv} calls\n{ng} games\nload {g:.2f}" + (f"\n1 flow at {h}x" if h else ""),
                   ha="center", va="center", fontsize=7.5)
    ax[0].set_ylim(0, 1)
    ax[0].set_yticks([])
    ax[0].set_title(f"The agent's configuration follows the traffic: live hour, repetition {rep}, {os.path.basename(d)}", fontsize=10)
    ax[0].set_ylabel("traffic mix", fontsize=8)
    for (a, b, c) in segs:
        o, drop, tb = family(c)
        ax[1].axvspan((a - t0) / 60, (b - t0) / 60, ymin=0.05, ymax=0.95, color=COL.get(o, "#333"), alpha=0.9 if drop == "late" else 0.45,
                      hatch="//" if tb != "none" else None, lw=0)
    shown = None
    for (a, b, c) in segs:
        if b - a >= 40 and c != shown:
            ax[1].text((a - t0) / 60 + 0.1, 0.5, c, rotation=90, fontsize=5.5, va="center", ha="left", color="k")
            shown = c
    ax[1].set_yticks([])
    ax[1].set_ylabel("configuration the agent runs", fontsize=8)
    for o, cname in COL.items():
        ax[1].plot([], [], color=cname, lw=8, label=FAM[o])
    ax[1].plot([], [], color="#888", lw=8, alpha=0.45, label="lighter = drop when full; darker = drop late")
    ax[1].bar([0], [0], color="#888", hatch="//", label="hatched = token bucket")
    ax[1].legend(fontsize=6.5, loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=3, frameon=False)
    x = [(p["t0"] + p["t1"]) / 2 / 60 - t0 / 60 for p in plan]
    mark = {pol: ("agent + shield", "k", "o")}
    for q in R["policies"]:
        if q.startswith("fixed:"):
            mark[q] = (q[6:], "#d62728" if "SP|FIFO|tail|none" in q else ("#ff7f0e" if "1q|" in q else "#1f77b4"), "s")
    for q, (lab, col, m) in mark.items():
        if q not in R["policies"]:
            continue
        ys = [r[q]["whole"]["gaming"] for r in R["per_period"]]
        fails = [bool(r[q]["whole"].get("fail")) for r in R["per_period"]]
        ax[2].plot(x, ys, marker=m, color=col, lw=1.2, label=lab, ms=5)
        for xi, yi, f in zip(x, ys, fails):
            if f:
                ax[2].annotate("gate\nfail", (xi, yi), textcoords="offset points", xytext=(0, 6), fontsize=6, ha="center", color=col)
    ax[2].set_ylabel("gaming misses % (period)", fontsize=8)
    ax[2].set_xlabel("minutes into the hour")
    ax[2].legend(fontsize=6.5)
    ax[2].grid(alpha=0.3)
    fig.subplots_adjust(hspace=0.35, top=0.95, bottom=0.07, left=0.06, right=0.99)
    fig.savefig(out, dpi=140)
    print("wrote", out, len(segs) - 1, "switches")


if __name__ == "__main__":
    main(*sys.argv[1:])
