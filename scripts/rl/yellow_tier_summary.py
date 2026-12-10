#!/usr/bin/env python3
"""yellow_tier_summary.py — what the lowest-priority yellow tier (gate=lowprio) changes in the admission grids:
oracle vs best fixed config with / without the yellow tier, per grid. -> figures/rr3/yellow_tier_summary.json"""
import json, os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EPS = 0.02
GRIDS = [("synthetic", "admission_grid"), ("synthetic, strict 1% loss", "admission_grid_strict"),
         ("best-effort traces", "admission_grid_traces"), ("gaming traces", "admission_grid_traces_gtrace")]


def summarize(d):
    g = json.load(open(os.path.join(ROOT, "sla_compare_rr3", d, "grid_analysis.json")))
    agg = g["agg"]
    cells = list(agg)
    configs = [c for c in agg[cells[0]] if all(c in agg[x] for x in cells)]
    G = {cfg: np.array([agg[c][cfg]["gbr_score"] for c in cells]) for cfg in configs}
    B = {cfg: np.array([agg[c][cfg]["be_frac"] for c in cells]) for cfg in configs}
    best_g = np.max(np.array([G[c] for c in configs]), axis=0)
    ob = np.array([max(B[cfg][i] for cfg in configs if G[cfg][i] >= best_g[i] - EPS) for i in range(len(cells))])
    allc = [c for c in configs if c != "none"]
    pools = {"all": allc, "no_lowprio": [c for c in allc if "lowprio" not in c], "lowprio": [c for c in allc if "lowprio" in c]}
    out = dict(grid=d, n_cells=len(cells), n_configs=len(configs), oracle=dict(gbr=float(best_g.mean()), be=float(ob.mean())),
               none=dict(gbr=float(G["none"].mean()), be=float(B["none"].mean())), best_fixed={})
    for name, pool in pools.items():
        rows = sorted(((G[c].mean() + 0.25 * B[c].mean(), c) for c in pool), reverse=True)
        J, cfg = rows[0]
        out["best_fixed"][name] = dict(config=cfg, gbr=float(G[cfg].mean()), gbr_min_cell=float(G[cfg].min()), be=float(B[cfg].mean()),
                                       within_eps_cells=float(np.mean(G[cfg] >= best_g - EPS)),
                                       be_gap_to_oracle_pp=float(100 * (ob.mean() - B[cfg].mean())),
                                       max_be_gap_pp=float(100 * np.max(ob - B[cfg])))
    lp = pools["lowprio"]; nolp = pools["no_lowprio"]
    attains = lambda cfg, i: G[cfg][i] >= best_g[i] - EPS and B[cfg][i] >= ob[i] - 0.005
    out["lowprio_attains_oracle_cells"] = int(sum(any(attains(c, i) for c in lp) for i in range(len(cells))))
    out["only_lowprio_attains_oracle_cells"] = int(sum(not any(attains(c, i) for c in nolp) for i in range(len(cells))))
    out["oracle_uses_lowprio_cells"] = int(sum(1 for i in range(len(cells))
                                              if max(((B[c][i], "lowprio" in c) for c in configs if G[c][i] >= best_g[i] - EPS))[1]))
    # the yellow tier's cost: gaming loss / RTT of the best lowprio fixed vs the best non-lowprio fixed
    for name in ("lowprio", "no_lowprio"):
        cfg = out["best_fixed"][name]["config"]
        out["best_fixed"][name]["gaming_loss"] = float(np.mean([agg[c][cfg]["gaming_loss"] for c in cells]))
        out["best_fixed"][name]["gaming_rtt_ms"] = float(np.mean([agg[c][cfg]["gaming_delay_rtt_ms"] for c in cells]))
        out["best_fixed"][name]["be_shaper_delay_ms"] = float(np.mean([agg[c][cfg]["be_shaper_delay_ms"] for c in cells]))
        out["best_fixed"][name]["be_queue_rtt_ms"] = float(np.mean([agg[c][cfg]["be_queue_delay_rtt_ms"] for c in cells]))
    return out


def main():
    res = {}
    for label, d in GRIDS:
        s = summarize(d); res[d] = dict(label=label, **s)
        bf = s["best_fixed"]
        print(f"== {label} ({s['n_cells']} cells x {s['n_configs']} configs)")
        print(f"   oracle (per-cell best)          GBR {s['oracle']['gbr']:.3f}   BE {100*s['oracle']['be']:4.1f}%")
        for name, lbl in (("no_lowprio", "best fixed, 2/3-colour gated"), ("lowprio", "best fixed, yellow lowest-prio"), ("all", "best fixed, any")):
            b = bf[name]
            print(f"   {lbl:31s} {b['config']:26s} GBR {b['gbr']:.3f} (min cell {b['gbr_min_cell']:.2f})  BE {100*b['be']:4.1f}%  "
                  f"gap {b['be_gap_to_oracle_pp']:4.1f} pp (max {b['max_be_gap_pp']:4.1f})  in-eps {100*b['within_eps_cells']:3.0f}%")
        print(f"   no admission                    GBR {s['none']['gbr']:.3f}   BE {100*s['none']['be']:4.1f}%")
        print(f"   yellow tier attains the oracle in {s['lowprio_attains_oracle_cells']}/{s['n_cells']} cells; nothing else does in "
              f"{s['only_lowprio_attains_oracle_cells']}; the oracle itself picks lowprio in {s['oracle_uses_lowprio_cells']}")
        print(f"   cost: gaming loss {100*bf['lowprio']['gaming_loss']:.2f}% RTT {bf['lowprio']['gaming_rtt_ms']:.1f} ms (vs {100*bf['no_lowprio']['gaming_loss']:.2f}% / "
              f"{bf['no_lowprio']['gaming_rtt_ms']:.1f} ms); BE queue RTT {bf['lowprio']['be_queue_rtt_ms']:.0f} ms vs shaper delay {bf['no_lowprio']['be_shaper_delay_ms']:.0f} ms")
    os.makedirs(os.path.join(ROOT, "figures", "rr3"), exist_ok=True)
    with open(os.path.join(ROOT, "figures", "rr3", "yellow_tier_summary.json"), "w") as f:
        json.dump(res, f, indent=1)
    print("saved figures/rr3/yellow_tier_summary.json")


if __name__ == "__main__":
    main()
