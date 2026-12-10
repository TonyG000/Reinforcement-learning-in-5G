#!/usr/bin/env python3
"""Which objective makes a state-dependent policy necessary? From the stored per-class results of the training sweep
(every setup on every training mix) and the ramp sweep, three objectives are evaluated without re-simulating:
  - sum: score7 (minus the equal-weight sum of the five QoS classes' late-or-lost %, voice classes hard at 1 %)
  - prio: the same sum weighted by 3GPP priority (weight 90 / priority level: gaming 3, conversational video 2.25, buffered
    video 1.8, TCP buffered 1.5, interactive gaming 1.29)
  - sla: threshold SLAs with penalties: a class pays its penalty when its late-or-lost % exceeds its threshold
    (push-to-talk 100 at 1 %, voice 100 at 1 %, gaming 50 at 2 %, conversational video 30 at 3 %, buffered video 20 at 5 %,
    interactive gaming 10 at 5 %, TCP buffered 5 at 10 %) plus 0.2 x the equal-weight sum as a tie-breaker.
For each: the gap to the oracle of the best single safe setup (chosen on the training mixes), of the best fixed setup per
regime, and per distribution on the ramp points; the share of training mixes where the best single setup is more than 2
points behind. Usage: python3 overnight7/objectives7.py -> results/v7/objectives7.md"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight7.multi as M                                       # noqa: E402
import overnight7.train7 as T7                                     # noqa: E402

PRIO_W = {n: 90.0 / M.BY[n]["prio"] for n in M.SCORED}
SLA = {"ptt": (1.0, 100.0), "voice": (1.0, 100.0), "gaming": (2.0, 50.0), "cvideo": (3.0, 30.0), "bvideo": (5.0, 20.0), "igame": (5.0, 10.0), "tcp": (10.0, 5.0)}


def lol(g, n):
    return g[n]["lol_pct"] if n in g else 0.0


def objective(kind, g):
    hard = sum(100.0 for n in M.HARD if n in g and g[n]["lol_pct"] > 1.0)
    if kind == "sum":
        return -sum(lol(g, n) for n in M.SCORED) - hard
    if kind == "prio":
        return -sum(PRIO_W[n] * lol(g, n) for n in M.SCORED) - hard
    if kind == "sla":
        return -sum(pen for n, (thr, pen) in SLA.items() if n in g and g[n]["lol_pct"] > thr) - 0.2 * sum(lol(g, n) for n in M.SCORED)
    raise ValueError(kind)


def load_table(path):
    T = {}
    for ln in open(path):
        r = json.loads(ln)
        if "error" in r:
            continue
        T.setdefault(r["mix"], {}).setdefault(r["cid"], []).append(r)
    return T


def scores(T, kind):
    return {m: {c: float(np.mean([objective(kind, r["groups"]) for r in rs])) for c, rs in d.items()} for m, d in T.items()}


def main():
    Ttr = load_table(T7.TRAIN_SWEEP)
    Tte = load_table(os.path.join(M.OUT, "sweep.jsonl"))
    mixes = {m["label"]: m for m in T7.load_mixes()}
    pts = {mx["label"]: mx for mx in M.points()}
    cids = sorted(set.intersection(*[set(d) for d in Ttr.values()]))
    L = ["# Objectives and the need for a state-dependent policy (simulator tables)", "", f"Training mixes: {len(Ttr)}; ramp points: {len(Tte)}; setups: {len(cids)}.", ""]
    J = {}
    for kind in ("sum", "prio", "sla"):
        Str, Ste = scores(Ttr, kind), scores(Tte, kind)
        viol = {c: any(any(r["viol"] for r in Ttr[m][c]) for m in Ttr) for c in cids}
        safe = [c for c in cids if not viol[c]]
        mean_tr = {c: np.mean([Str[m][c] for m in Ttr]) for c in cids}
        bss = max(safe or cids, key=lambda c: mean_tr[c])
        reg = {m: M.regime(mixes[m]["rho_ach"]) for m in Ttr}
        rule = {rg: max(cids, key=lambda c: np.mean([Str[m][c] for m in Ttr if reg[m] == rg] or [0])) for rg in ("light", "near capacity", "overload")}
        gaps_bss = [max(Str[m].values()) - Str[m][bss] for m in Ttr]
        gaps_rule = [max(Str[m].values()) - Str[m][rule[reg[m]]] for m in Ttr]
        rows = []
        for k in sorted(Tte, key=lambda k: (pts[k]["dist"], pts[k]["rho"])):
            d = Ste[k]
            orc = max(d, key=d.get)
            rows.append((k, M.regime(pts[k]["rho_ach"]), orc, d[orc], d[orc] - d[bss], d[orc] - d[rule[M.regime(pts[k]["rho_ach"])]], d[orc] - d["1pc|-|SP|FIFO|tail|none"]))
        J[kind] = dict(bss=bss, rule=rule, gap_bss_train=float(np.mean(gaps_bss)), gap_rule_train=float(np.mean(gaps_rule)), share_hard=float(np.mean([g > 2 for g in gaps_bss])),
                       ramp={r[0]: dict(oracle=r[2], gap_bss=r[4], gap_rule=r[5], gap_sp=r[6]) for r in rows})
        L += [f"## Objective `{kind}`", "", f"- Best single safe setup on the training mixes: `{bss}`; its mean gap to the oracle on the training mixes {np.mean(gaps_bss):.2f} (max {np.max(gaps_bss):.2f}); mixes where it is more than 2 points behind: {100 * np.mean([g > 2 for g in gaps_bss]):.0f} %.",
              f"- Threshold rule (best fixed setup per regime: " + "; ".join(f"{k} `{v}`" for k, v in rule.items()) + f"): mean gap {np.mean(gaps_rule):.2f}.", "",
              "| ramp point | regime | oracle | oracle value | gap best single safe | gap rule | gap strict priority |", "|---|---|---|---|---|---|---|"]
        for r in rows:
            L.append(f"| {r[0]} | {r[1]} | `{r[2]}` | {r[3]:.2f} | {r[4]:.2f} | {r[5]:.2f} | {r[6]:.2f} |")
        L.append("")
    json.dump(J, open(os.path.join(M.OUT, "objectives7.json"), "w"), indent=1)
    open(os.path.join(M.OUT, "objectives7.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
