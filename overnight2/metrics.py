#!/usr/bin/env python3
"""T1a: one definition for every number (overnight 2). Per (policy, cell): SLA score gap to the oracle at each lambda
(the oracle is re-chosen per lambda), gaming late-or-lost pp gap, voice violation flag, best-effort starvation flag,
best-effort delivered Mbit/s. Aggregates over light / near capacity / overload / hard / all cells, regimes by ACHIEVED
voice + gaming load against 0.95 (DECISIONS2 8). A policy is a map cell -> list of setups (several when the policy's pick
depends on the training seed or on the measured state); its metrics are the mean over the list.
Usage: python3 overnight2/metrics.py  -> results/master/master_table.md, master_table.csv, policies.json"""
import csv
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import overnight.sla as sla                                        # noqa: E402
import overnight.grid as G                                         # noqa: E402
import overnight.analyse_grid as AG                                # noqa: E402

GS = os.path.join(ROOT, "results", "grid_sweep")
OUT = os.path.join(ROOT, "results", "master")
LAMBDAS = sla.LAMBDAS
REGIMES = ("light", "near capacity", "overload")
GROUPS = ("light", "near capacity", "overload", "hard", "all")


def regime_of(vg):
    return sla.regime(vg)


class Table:
    """the grid table: M[cell][setup] = per-run means; oracle per lambda; regimes"""

    def __init__(self, table=os.path.join(GS, "grid"), J=None):
        self.J = J or G.register_all()
        self.cells = list(self.J["grid"])
        self.vg = {k: self.J["grid"][k]["vg_ach"] for k in self.cells}
        self.reg = {k: regime_of(self.vg[k]) for k in self.cells}
        R, _ = AG.load_runs(table)
        self.R = R
        self.M = AG.summarise(R, self.cells)
        self.setups = sorted(set.intersection(*[set(self.M[k]) for k in self.cells]) - {sla.SHARED_QUEUE})
        self.oracle = {f"s{l:g}": {k: self.best(self.setups, k, f"s{l:g}") for k in self.cells} for l in LAMBDAS}

    def best(self, cands, k, key="s20"):
        return max(cands, key=lambda c: (self.M[k][c][key], -self.M[k][c]["gaming"], self.M[k][c]["be_thr"]))

    def group(self, g):
        if g == "all":
            return list(self.cells)
        if g == "hard":
            return [k for k in self.cells if self.reg[k] in ("near capacity", "overload")]
        return [k for k in self.cells if self.reg[k] == g]

    def cell_metrics(self, k, picks):
        """mean over the picks of a policy in cell k"""
        picks = list(picks)
        m = {}
        for l in LAMBDAS:
            key = f"s{l:g}"
            m[f"score_gap_{l:g}"] = float(np.mean([self.M[k][self.oracle[key][k]][key] - self.M[k][c][key] for c in picks]))
        orc = self.oracle["s20"][k]
        m["gaming_gap"] = float(np.mean([self.M[k][c]["gaming"] - self.M[k][orc]["gaming"] for c in picks]))
        m["gaming"] = float(np.mean([self.M[k][c]["gaming"] for c in picks]))
        m["voice"] = float(np.mean([self.M[k][c]["voice"] for c in picks]))
        m["be_mbps"] = float(np.mean([self.M[k][c]["be_thr"] for c in picks]))
        m["voice_viol"] = float(np.mean([self.M[k][c]["viol"] > 0 for c in picks]))            # fraction of picks with >= 1 violating seed
        m["voice_viol_runs"] = float(np.mean([self.M[k][c]["viol"] for c in picks]))         # violating seeds per pick
        m["be_starved"] = float(np.mean([self.M[k][c]["starved"] > 0 for c in picks]))
        m["be_starved_runs"] = float(np.mean([self.M[k][c]["starved"] for c in picks]))
        m["n_picks"] = len(picks)
        return m

    def policy_metrics(self, picks_by_cell):
        per = {k: self.cell_metrics(k, picks_by_cell[k]) for k in self.cells}
        agg = {}
        for g in GROUPS:
            ks = self.group(g)
            agg[g] = {f: float(np.mean([per[k][f] for k in ks])) for f in per[ks[0]] if f != "n_picks"}
            agg[g]["voice_viol_runs_total"] = float(np.sum([per[k]["voice_viol_runs"] for k in ks]))
            agg[g]["be_starved_runs_total"] = float(np.sum([per[k]["be_starved_runs"] for k in ks]))
            agg[g]["n_cells"] = len(ks)
        return dict(per_cell=per, agg=agg)


def run1_policies(T):
    """every run 1 policy as cell -> [setups]"""
    gates = json.load(open(os.path.join(GS, "gates.json")))
    P = {}
    P["oracle (best setup per cell, lambda 20)"] = {k: [T.oracle["s20"][k]] for k in T.cells}
    P["best single safe setup"] = {k: [gates["best_single_safe"]] for k in T.cells}
    P["PCF-reach strict (best of 4 per cell)"] = {k: [T.best(sla.PCF_STRICT, k)] for k in T.cells}
    P["PCF-reach generous (best of 8 per cell)"] = {k: [T.best(sla.PCF_GENEROUS, k)] for k in T.cells}
    nn = json.load(open(os.path.join(GS, "nn_picks.json")))
    P["nearest-neighbour lookup (nominal state)"] = {k: [nn["picks"][k]] for k in T.cells}
    P["nearest-neighbour lookup (measured-style states)"] = {k: list(nn["measured_style_per_seed"][k].values()) for k in T.cells}
    P["closed-form rule R0"] = {k: [sla.rule_cid(T.vg[k])] for k in T.cells}
    P["strict priority (vendor default)"] = {k: [sla.STRICT_PRIORITY] for k in T.cells}
    P["shared queue (no scheduler)"] = {k: [sla.SHARED_QUEUE] for k in T.cells}
    P["7 Oct one-setting-for-all"] = {k: [sla.V3_ONE_SETTING] for k in T.cells}
    for agent, label in (("upf", "UPF agent, unmasked (run 1, 5 seeds, measured-style states)"), ("masked", "UPF agent, projection-masked (run 1)"), ("pcf", "PCF-reach agent (run 1)")):
        picks = {k: [] for k in T.cells}
        for dp in sorted(glob.glob(os.path.join(GS, "agents", f"{agent}_s*.done"))):
            d = json.load(open(dp))
            for k in T.cells:
                picks[k] += d["grid_measured"][k]["executed"]
        if all(picks[k] for k in T.cells):
            P[label] = picks
        nomp = {k: [] for k in T.cells}
        for dp in sorted(glob.glob(os.path.join(GS, "agents", f"{agent}_s*.done"))):
            d = json.load(open(dp))
            for k in T.cells:
                nomp[k].append(d["grid_nominal"][k])
        if all(nomp[k] for k in T.cells):
            P[label.replace("measured-style states", "nominal state").replace("(run 1)", "(run 1, nominal state)")] = nomp
    return P


def fmt_row(name, res):
    a = res["agg"]
    cells = []
    for g in GROUPS:
        x = a[g]
        cells.append(f"{x['score_gap_20']:.2f} / {x['gaming_gap']:+.2f} / {x['voice_viol_runs_total']:.0f} / {x['be_starved_runs_total']:.0f}")
    return f"| {name} | " + " | ".join(cells) + " |"


def write_master(T, P, out_md=os.path.join(OUT, "master_table.md"), out_csv=os.path.join(OUT, "master_table.csv")):
    os.makedirs(OUT, exist_ok=True)
    res = {n: T.policy_metrics(p) for n, p in P.items()}
    ng = {g: len(T.group(g)) for g in GROUPS}
    L = ["# Master table (overnight 2, T1a): core20 profile, 12 cells x 10 seeds, regimes by achieved voice+gaming load (0.95 line)", "",
         f"Regimes: light {T.group('light')}; near capacity {T.group('near capacity')}; overload {T.group('overload')}.",
         f"Values: SLA score gap to the oracle at lambda 20 (pp) / gaming late-or-lost pp above the oracle / voice-violating runs (sum over cells of violating seeds per pick) / best-effort-starving runs. A policy with several picks per cell (agents, measured-style lookups) is averaged over its picks.", "",
         "| policy | " + " | ".join(f"{g} ({ng[g]})" for g in GROUPS) + " |", "|---|" + "---|" * len(GROUPS)]
    for n, r in res.items():
        L.append(fmt_row(n, r))
    L += ["", "## Score gap at every lambda (hard cells; the oracle is re-chosen per lambda)", "", "| policy | lambda 0 | 5 | 20 | 100 | best-effort Mbit/s (hard) | gaming % (hard) | voice % (hard) |", "|---|---|---|---|---|---|---|---|"]
    for n, r in res.items():
        h = r["agg"]["hard"]
        L.append(f"| {n} | {h['score_gap_0']:.2f} | {h['score_gap_5']:.2f} | {h['score_gap_20']:.2f} | {h['score_gap_100']:.2f} | {h['be_mbps']:.2f} | {h['gaming']:.2f} | {h['voice']:.3f} |")
    L += ["", "## Per cell (score gap at lambda 20 / gaming gap)", "", "| cell | load | regime | " + " | ".join(res) + " |", "|---|---|---|" + "---|" * len(res)]
    for k in T.cells:
        L.append(f"| {k} | {T.vg[k]:.3f} | {T.reg[k]} | " + " | ".join(f"{r['per_cell'][k]['score_gap_20']:.2f} / {r['per_cell'][k]['gaming_gap']:+.2f}" for r in res.values()) + " |")
    open(out_md, "w").write("\n".join(L) + "\n")
    with open(out_csv, "w", newline="") as fh:
        w = csv.writer(fh)
        fields = ["score_gap_0", "score_gap_5", "score_gap_20", "score_gap_100", "gaming_gap", "gaming", "voice", "be_mbps", "voice_viol", "voice_viol_runs", "be_starved", "be_starved_runs"]
        w.writerow(["policy", "scope", "load", "regime"] + fields)
        for n, r in res.items():
            for k in T.cells:
                w.writerow([n, k, f"{T.vg[k]:.3f}", T.reg[k]] + [f"{r['per_cell'][k][f]:.4f}" for f in fields])
            for g in GROUPS:
                w.writerow([n, g, "", ""] + [f"{r['agg'][g][f]:.4f}" for f in fields])
    return res


if __name__ == "__main__":
    T = Table()
    P = run1_policies(T)
    res = write_master(T, P)
    json.dump({n: {k: v for k, v in p.items()} for n, p in P.items()}, open(os.path.join(OUT, "policies.json"), "w"), indent=1)
    for n, r in res.items():
        h = r["agg"]["hard"]
        print(f"{n:62s} hard: score gap {h['score_gap_20']:.2f}  gaming gap {h['gaming_gap']:+.2f}  starved {h['be_starved_runs_total']:.0f}  viol {h['voice_viol_runs_total']:.0f}")
