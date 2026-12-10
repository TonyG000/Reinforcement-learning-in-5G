#!/usr/bin/env python3
"""
pressured_reanalysis.py — every headline number in the report, recomputed on the PRESSURED SUBSET of cells
(where gaming is actually under pressure: the 'none' policy's GBR score < 0.95) instead of averaged across all
189 cells. The full-grid mean compresses every policy toward 1.0 because half the cells need no admission at
all (none scores exactly 1.0 there) -- averaging in cells where the answer doesn't matter dilutes the signal
about cells where it does. This also reports MIN (worst-cell) GBR alongside the mean everywhere, and the strict
(1% loss tolerance) grid's numbers side by side with the default (10%) grid's, since the strict grid separates
policies far better (oracle mean GBR 0.81 vs 0.97) -- worth featuring, not footnoting.

    python3 scripts/rl/pressured_reanalysis.py
Writes sla_compare_rr3/pressured_reanalysis.json and prints every table.
"""
import json, os
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PRESSURE_THRESH = 0.95   # a cell counts as 'pressured' if the no-admission policy can't hold GBR >= this


def load_grid(path):
    return json.load(open(os.path.join(ROOT, path)))


def pressured_cells(agg):
    return [c for c in agg if agg[c]["none"]["gbr_score"] < PRESSURE_THRESH]


def grid_table(grid_path, configs, labels):
    g = load_grid(grid_path)
    agg = g["agg"]
    all_cells = list(agg)
    pcells = pressured_cells(agg)
    rows = {}
    for cfg, lbl in zip(configs, labels):
        def stats(cells):
            gv = [agg[c][cfg]["gbr_score"] for c in cells if cfg in agg[c]]
            bv = [agg[c][cfg]["be_frac"] for c in cells if cfg in agg[c]]
            return dict(mean_gbr=float(np.mean(gv)), min_gbr=float(np.min(gv)), mean_be=float(np.mean(bv)))
        rows[lbl] = dict(all=stats(all_cells), pressured=stats(pcells))
    return dict(n_all=len(all_cells), n_pressured=len(pcells), rows=rows)


def eval_table(eval_path, gname, policies):
    d = json.load(open(os.path.join(ROOT, eval_path)))
    cells = d["results"][gname]
    # 'none' policy's gbr_score defines pressure here too
    pcells = {lbl: c for lbl, c in cells.items() if c["policies"]["none"]["gbr_score"] < PRESSURE_THRESH}
    rows = {}
    for p in policies:
        def stats(cs):
            gv = [c["policies"][p]["gbr_score"] for c in cs.values()]
            bv = [c["policies"][p]["be_frac"] for c in cs.values()]
            return dict(mean_gbr=float(np.mean(gv)), min_gbr=float(np.min(gv)), mean_be=float(np.mean(bv)))
        rows[p] = dict(all=stats(cells), pressured=stats(pcells))
    return dict(n_all=len(cells), n_pressured=len(pcells), rows=rows)


def print_table(title, t):
    print(f"\n== {title} ({t['n_pressured']} of {t['n_all']} cells pressured) ==")
    print(f"{'policy':32s} {'ALL: mean':>10s} {'min':>6s} {'BE%':>5s}   {'PRESSURED: mean':>16s} {'min':>6s} {'BE%':>5s}")
    for lbl, r in t["rows"].items():
        a, p = r["all"], r["pressured"]
        print(f"{lbl:32s} {a['mean_gbr']:10.3f} {a['min_gbr']:6.2f} {100*a['mean_be']:4.0f}%   "
              f"{p['mean_gbr']:16.3f} {p['min_gbr']:6.2f} {100*p['mean_be']:4.0f}%")


def main():
    out = {}

    # 1. Main policy comparison, default (10% loss) vs strict (1% loss) grid
    configs = ["none", "calculus", "best_fixed"]
    # best_fixed varies by grid; resolve the actual winning config name per grid from value_of_adaptation
    for tag, path in (("default", "sla_compare_rr3/admission_grid/grid_analysis.json"),
                       ("strict", "sla_compare_rr3/admission_grid_strict/grid_analysis.json")):
        g = load_grid(path)
        bf_cfg = g["value_of_adaptation"]["bestfixed_config"]
        cfgs = ["none", "calculus", bf_cfg]
        labels = ["No admission", "Calculus (Silo point)", f"Best fixed ({bf_cfg})"]
        # add the true oracle: per-cell best config (need to recompute min/max over configs per cell for 'oracle')
        agg = g["agg"]
        oracle_gbr_all, oracle_gbr_p, oracle_be_all, oracle_be_p = [], [], [], []
        pcells = pressured_cells(agg)
        for c in agg:
            best_g = max(v["gbr_score"] for v in agg[c].values())
            near = [v for v in agg[c].values() if v["gbr_score"] >= best_g - 0.02]
            best = max(near, key=lambda v: v["be_frac"])
            oracle_gbr_all.append(best_g); oracle_be_all.append(best["be_frac"])
            if c in pcells:
                oracle_gbr_p.append(best_g); oracle_be_p.append(best["be_frac"])
        t = grid_table(path, cfgs, labels)
        t["rows"]["Oracle (per-cell best)"] = dict(
            all=dict(mean_gbr=float(np.mean(oracle_gbr_all)), min_gbr=float(np.min(oracle_gbr_all)), mean_be=float(np.mean(oracle_be_all))),
            pressured=dict(mean_gbr=float(np.mean(oracle_gbr_p)), min_gbr=float(np.min(oracle_gbr_p)), mean_be=float(np.mean(oracle_be_p))))
        print_table(f"Main grids, {tag} objective ({'10%' if tag=='default' else '1%'} loss tolerance)", t)
        out[f"grid_{tag}"] = t

    # 2. Yellow-tier comparison (default grid; strict grid shares the same lowprio configs)
    t = grid_table("sla_compare_rr3/admission_grid/grid_analysis.json",
                   ["none", "r0.5_b0.01_protected10_police", "r0.5_b0.01_lowprio_shape"],
                   ["No admission", "Best fixed, 2/3-colour", "Fixed yellow tier"])
    print_table("Yellow tier, default objective", t)
    out["yellow_default"] = t
    t = grid_table("sla_compare_rr3/admission_grid_strict/grid_analysis.json",
                   ["none", "r0.5_b0.01_protected10_police", "r0.5_b0.01_lowprio_shape"],
                   ["No admission", "Best fixed, 2/3-colour", "Fixed yellow tier"])
    print_table("Yellow tier, strict (1% loss) objective", t)
    out["yellow_strict"] = t

    # 3. Agent comparison (eval_yellow.json), both grids
    for gname in ("synthetic", "traces"):
        t = eval_table("sla_compare_rr3/admission_agent/eval_yellow.json", gname,
                       ["none", "best_fixed", "feedback_shape", "yellow_fixed", "agent", "oracle_any"])
        print_table(f"Agent comparison, {gname} grid (10% loss tolerance -- this grid's own objective)", t)
        out[f"agent_{gname}"] = t

    os.makedirs(os.path.join(ROOT, "sla_compare_rr3"), exist_ok=True)
    with open(os.path.join(ROOT, "sla_compare_rr3", "pressured_reanalysis.json"), "w") as f:
        json.dump(out, f, indent=1, default=float)
    print("\nsaved sla_compare_rr3/pressured_reanalysis.json")


if __name__ == "__main__":
    main()
