#!/usr/bin/env python3
"""results/v7/multi_sweep.md and multi_sweep.json: is a learned policy needed on the multi-SLA ramp?

Per (distribution, intensity) point, averaged over seeds: the oracle (best of the 528 setups under score7), strict priority
with the vendor default, the best PCF-reachable setup (one queue per class, drop when full, strict priority or WFQ with
guaranteed-rate / priority / delay-budget weights, with or without flow buckets), the best single safe setup (highest mean
score7 over all points among setups with no voice violation at any point), the best per-regime fixed setup (one setup
per regime: light / near capacity / overload by achieved load; an upper bound for any threshold rule on load alone) and the
best per-distribution setup (an upper bound for a rule that knows the mix but not the load). Gaps = oracle minus each.
Usage: python3 overnight7/report7.py"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import overnight7.multi as M                                       # noqa: E402

PCF8 = [f"1pc|-|{o}|FIFO|tail|{tb}" for o in ("SP", "WFQ-gbr", "WFQ-prio", "WFQ-pdb") for tb in ("none", "flow")]
SP_DEFAULT = "1pc|-|SP|FIFO|tail|none"


def table(R):
    """-> {point: {cid: dict(s7 mean, viol any, groups mean lol)}}"""
    T = {}
    for r in R:
        T.setdefault(r["mix"], {}).setdefault(r["cid"], []).append(r)
    out = {}
    for pt, d in T.items():
        out[pt] = {}
        for cid, rs in d.items():
            out[pt][cid] = dict(s7=float(np.mean([M.obj_of(x) for x in rs])), viol=any(x["viol"] for x in rs), n=len(rs),
                                lol={g: float(np.mean([x["groups"][g]["lol_pct"] for x in rs if g in x["groups"]])) for g in rs[0]["groups"]},
                                rho_ach=rs[0]["rho_ach"], dist=rs[0]["dist"], rho=rs[0]["rho"])
    return out


def main():
    R, errs = M.load()
    T = table(R)
    pts = sorted(T, key=lambda p: (T[p][next(iter(T[p]))]["dist"], T[p][next(iter(T[p]))]["rho"]))
    cids = sorted(set.intersection(*[set(T[p]) for p in pts]))
    safe = [c for c in cids if not any(T[p][c]["viol"] for p in pts)]
    mean_all = {c: float(np.mean([T[p][c]["s7"] for p in pts])) for c in cids}
    bss = max(safe, key=lambda c: mean_all[c]) if safe else max(cids, key=lambda c: mean_all[c])
    reg = {p: M.regime(T[p][bss]["rho_ach"]) for p in pts}
    best_reg = {}
    for rg in set(reg.values()):
        ps = [p for p in pts if reg[p] == rg]
        best_reg[rg] = max(cids, key=lambda c: np.mean([T[p][c]["s7"] for p in ps]))
    best_dist = {}
    for dn in set(T[p][bss]["dist"] for p in pts):
        ps = [p for p in pts if T[p][bss]["dist"] == dn]
        best_dist[dn] = max(cids, key=lambda c: np.mean([T[p][c]["s7"] for p in ps]))
    rows, J = [], dict(points={}, bss=bss, best_per_regime=best_reg, best_per_dist=best_dist, n_errors=len(errs))
    for p in pts:
        d = T[p]
        orc = max(cids, key=lambda c: (d[c]["s7"], -sum(d[c]["lol"].values())))
        pcf = max(PCF8, key=lambda c: d[c]["s7"])
        o = d[orc]["s7"]
        row = dict(point=p, dist=d[bss]["dist"], rho=d[bss]["rho"], rho_ach=d[bss]["rho_ach"], regime=reg[p], oracle=orc, oracle_s7=o,
                   oracle_lol=d[orc]["lol"], gap_sp=o - d[SP_DEFAULT]["s7"], gap_pcf=o - d[pcf]["s7"], pcf=pcf, gap_bss=o - d[bss]["s7"],
                   gap_regime=o - d[best_reg[reg[p]]]["s7"], gap_dist=o - d[best_dist[d[bss]["dist"]]]["s7"], bss_lol=d[bss]["lol"], sp_lol=d[SP_DEFAULT]["lol"],
                   top5=[(c, round(d[c]["s7"], 2)) for c in sorted(cids, key=lambda c: -d[c]["s7"])[:5]])
        rows.append(row)
        J["points"][p] = row
    L = [f"# Multi-SLA ramp in the simulator: is a learned policy needed? (objective `{M.OBJ}`, eight classes)", "",
         "Eight scheduler classes, one per 5QI of the 20-flow table; score7 = minus the sum over gaming, conversational video, buffered video, TCP buffered and interactive gaming of their late-or-lost percentages against their own UPF budgets, minus 100 per voice class (push-to-talk, voice) above 1 %; best effort unscored; the heavy gaming flow scored apart. "
         f"Seeds per point: {rows[0] and T[pts[0]][bss]['n']}. Setups: {len(cids)}. Simulator errors: {len(errs)}.", "",
         f"- Best single safe setup (highest mean objective over all {len(pts)} points, no voice violation anywhere): `{bss}` (mean {mean_all[bss]:.2f}).",
         "- Best per-regime fixed setup: " + "; ".join(f"{rg}: `{c}`" for rg, c in sorted(best_reg.items())) + ".",
         "- Best per-distribution fixed setup: " + "; ".join(f"{dn}: `{c}`" for dn, c in sorted(best_dist.items())) + ".", "",
         "## Gaps to the oracle per point (objective points; larger = more room for a policy that reads the state)", "",
         "| distribution | rho | achieved | regime | oracle | oracle value | strict priority default | best PCF-reach (8) | best single safe | best per regime | best per distribution |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['dist']} | {r['rho']:.1f} | {r['rho_ach']:.2f} | {r['regime']} | `{r['oracle']}` | {r['oracle_s7']:.2f} | {r['gap_sp']:.2f} | {r['gap_pcf']:.2f} | {r['gap_bss']:.2f} | {r['gap_regime']:.2f} | {r['gap_dist']:.2f} |")
    g = lambda k: float(np.mean([r[k] for r in rows]))
    L += ["", f"Mean gap: strict priority default {g('gap_sp'):.2f}; best PCF-reach {g('gap_pcf'):.2f}; best single safe {g('gap_bss'):.2f}; best per regime {g('gap_regime'):.2f}; best per distribution {g('gap_dist'):.2f}.", "",
          "## Per-class late-or-lost % at the oracle, the best single safe setup and strict priority (mean over seeds)", "",
          "| point | setup | " + " | ".join(M.NAMES + ["gaming_heavy"]) + " |", "|---|---|" + "---|" * (len(M.NAMES) + 1)]
    for r in rows:
        for name, lol in (("oracle", r["oracle_lol"]), ("best single safe", r["bss_lol"]), ("strict priority", r["sp_lol"])):
            L.append(f"| {r['point']} | {name} | " + " | ".join(f"{lol[n]:.1f}" if n in lol else "-" for n in M.NAMES + ["gaming_heavy"]) + " |")
    L += ["", "## Top 5 setups per point", ""]
    for r in rows:
        L.append(f"- {r['point']}: " + "; ".join(f"`{c}` {s:.2f}" for c, s in r["top5"]))
    # structure of the oracle across points
    L += ["", "## What the oracle changes along the ramp", ""]
    for r in rows:
        d = M.S.parse_cid(r["oracle"])
        L.append(f"- {r['point']}: layout {d['setup']}, inner {d['inner']}, outer {d['outer']}{'-' + d['wfq'] if d['wfq'] else ''}, drop {d['drop']}, bucket {d['tb']}")
    J["mean_gaps"] = {k: g(k) for k in ("gap_sp", "gap_pcf", "gap_bss", "gap_regime", "gap_dist")}
    json.dump(J, open(os.path.join(M.OUT, "multi_sweep.json"), "w"), indent=1)
    open(os.path.join(M.OUT, "multi_sweep.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L[:len(rows) + 14]))


if __name__ == "__main__":
    main()
