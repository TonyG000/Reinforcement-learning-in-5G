#!/usr/bin/env python3
"""T3 analysis: gap table, regime map, lambda sweep, Eq. 3 check, gates G1-G3, from results/grid_sweep/grid/*.csv.gz.
Usage: python3 overnight/analyse_grid.py [--nn results/grid_sweep/nn_picks.json]
Outputs in results/grid_sweep/: grid_summary.csv.gz (per setup x cell means), gap_table.md, regime_map.csv/.png,
lambda_sweep.md, eq3_check.md, gates.json; and the headline block for overnight/SUMMARY.md (printed)."""
import csv
import glob
import gzip
import json
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p))
sys.path.insert(0, ROOT)
import overnight.sla as sla                                        # noqa: E402
import overnight.grid as G                                         # noqa: E402

OUT = os.path.join(ROOT, "results", "grid_sweep")
TABLE = os.path.join(OUT, "grid")


def load_runs(table=TABLE):
    """-> runs[scn][cfg][rep] = dict of floats"""
    R = defaultdict(lambda: defaultdict(dict))
    n_err = 0
    for f in sorted(glob.glob(os.path.join(table, "*.csv.gz"))):
        with gzip.open(f, "rt") as fh:
            for r in csv.DictReader(fh):
                if r["error"]:
                    n_err += 1
                    continue
                be_share = float(r["be_share_median"])
                backlogged = not np.isnan(be_share)
                be_bps = be_share * sla.C_BPS if backlogged else float("nan")
                v, g = float(r["voice_lol_pct"]), float(r["gaming_lol_pct"])
                row = dict(voice=v, gaming=g, voice_legacy=float(r["voice_lol_legacy_pct"]), gaming_legacy=float(r["gaming_lol_legacy_pct"]),
                           be_bps=be_bps, backlogged=backlogged, be_thr=float(r["be_thr_mbps"]), be_off=float(r["be_off_mbps"]),
                           gaming_lost=float(r["gaming_lost_pct"]), gaming_late=float(r["gaming_late_pct"]), p99=float(r["gaming_d_p99_ms"]),
                           heavy=float(r.get("gaming_heavy_lol_pct") or "nan"),
                           viol=sla.voice_violation(v), starved=sla.be_starved(be_bps, be_backlogged=backlogged, be_offered_bps=float(r["be_off_mbps"]) * 1e6))
                for lam in sla.LAMBDAS:
                    row[f"s{lam:g}"] = sla.score(g, v, be_bps, lam=lam, be_backlogged=backlogged, be_offered_bps=float(r["be_off_mbps"]) * 1e6)
                R[r["scn"]][r["cfg"]][int(r["rep"])] = row
    return R, n_err


def summarise(R, cells):
    """M[scn][cfg] = means over seeds + counts"""
    M = {}
    for k in cells:
        M[k] = {}
        for c, runs in R[k].items():
            xs = list(runs.values())
            m = {f: float(np.mean([x[f] for x in xs])) for f in ("voice", "gaming", "voice_legacy", "gaming_legacy", "be_thr", "be_off", "gaming_lost", "gaming_late", "p99")}
            m.update({f"s{lam:g}": float(np.mean([x[f"s{lam:g}"] for x in xs])) for lam in sla.LAMBDAS})
            m["viol"] = int(sum(x["viol"] for x in xs))
            m["starved"] = int(sum(x["starved"] for x in xs))
            m["n"] = len(xs)
            m["be_bps"] = float(np.nanmean([x["be_bps"] for x in xs])) if any(x["backlogged"] for x in xs) else float("nan")
            M[k][c] = m
    return M


def words(cid):
    import ps_study3 as S
    d = S.parse_cid(cid)
    names = {"1pc": "1 queue per class", "1pf": "1 queue per flow", "1q": "one shared queue"}
    setup = names[d["setup"]] if d["setup"] in names else "4 queues per class (" + d["setup"].split(".")[1] + ")"
    outer = {"SP": "strict priority", "WFQ": {"gbr": "WFQ guaranteed-rate", "prio": "WFQ priority-level", "pdb": "WFQ delay-budget"}.get(d["wfq"], "WFQ"), "-": "none"}.get(d["outer"], d["outer"])
    drop = {"tail": "drop when full", "late": "drop late"}[d["drop"]]
    tb = {"none": "no bucket", "flow": "bucket per flow", "class": "bucket per class"}[d["tb"]]
    inner = {"RR": "round robin", "LQF": "largest queue first", "OHOL": "oldest head of line", "-": ""}[d["inner"]]
    return f"{outer}, {setup}{(', ' + inner) if inner else ''}, {drop}, {tb}"


def outer_of(cid):
    import ps_study3 as S
    d = S.parse_cid(cid)
    return d["outer"] + (("-" + d["wfq"]) if d["wfq"] else "")


def main():
    nn_path = None
    for i, a in enumerate(sys.argv):
        if a == "--nn":
            nn_path = sys.argv[i + 1]
    J = G.register_all()
    cells = list(J["grid"])
    reg = {k: sla.regime(J["grid"][k]["vg_target"]) for k in cells}
    vg_ach = {k: J["grid"][k]["vg_ach"] for k in cells}
    R, n_err = load_runs()
    M = summarise(R, cells)
    setups = sorted(set.intersection(*[set(M[k]) for k in cells]) - {sla.SHARED_QUEUE})
    n_seeds = {k: max(m["n"] for m in M[k].values()) for k in cells}
    lam_key = f"s{sla.LAMBDA:g}"
    # ---- policies: cell -> cfg
    def best_in(cands, k, key=lam_key):
        return max(cands, key=lambda c: (M[k][c][key], -M[k][c]["gaming"], M[k][c]["be_thr"]))
    oracle = {k: best_in(setups, k) for k in cells}
    safe = [c for c in setups if all(M[k][c]["viol"] == 0 for k in cells)]
    bss = max(safe, key=lambda c: float(np.mean([M[k][c][lam_key] for k in cells])))
    pol = {"oracle (best setup per cell)": oracle,
           "best single safe setup": {k: bss for k in cells},
           "PCF-reach strict (best of 4 per cell)": {k: best_in(sla.PCF_STRICT, k) for k in cells},
           "PCF-reach generous (best of 8 per cell)": {k: best_in(sla.PCF_GENEROUS, k) for k in cells},
           "nearest-neighbour lookup": None,
           "closed-form rule": {k: sla.rule_cid(vg_ach[k]) for k in cells},
           "strict priority (vendor default)": {k: sla.STRICT_PRIORITY for k in cells},
           "shared queue (no scheduler)": {k: sla.SHARED_QUEUE for k in cells},
           "7 Oct one-setting-for-all": {k: sla.V3_ONE_SETTING for k in cells}}
    if nn_path and os.path.exists(nn_path):
        nn = json.load(open(nn_path))
        pol["nearest-neighbour lookup"] = {k: nn["picks"][k] for k in cells}
    # ---- gap table
    def agg(P_, ks):
        if P_ is None:
            return None
        gg = [M[k][P_[k]]["gaming"] - M[k][oracle[k]]["gaming"] for k in ks]
        sg = [M[k][oracle[k]][lam_key] - M[k][P_[k]][lam_key] for k in ks]
        return dict(gaming_gap=float(np.mean(gg)), score_gap=float(np.mean(sg)), viol=int(sum(M[k][P_[k]]["viol"] for k in ks)),
                    starved=int(sum(M[k][P_[k]]["starved"] for k in ks)), gaming=float(np.mean([M[k][P_[k]]["gaming"] for k in ks])),
                    voice=float(np.mean([M[k][P_[k]]["voice"] for k in ks])), be=float(np.mean([M[k][P_[k]]["be_thr"] for k in ks])))
    groups = [(r, [k for k in cells if reg[k] == r]) for r in sla.REGIMES] + [("average (12 cells)", cells), ("hard cells (6)", [k for k in cells if reg[k] in sla.HARD])]
    res = {name: {gname: agg(P_, ks) for gname, ks in groups} for name, P_ in pol.items()}
    lines = ["# Gap table (T3): core20 profile, lambda = 20, 12 grid cells x seeds, gap to the oracle per cell", "",
             f"Runs loaded: {sum(len(v) for k in cells for v in R[k].values())} ({n_err} simulator errors); setups {len(setups)} + shared queue; seeds per cell {min(n_seeds.values())}-{max(n_seeds.values())}.",
             f"Regimes by target voice+gaming load: light {[k for k in cells if reg[k] == 'light']}; near capacity {[k for k in cells if reg[k] == 'near capacity']}; overload {[k for k in cells if reg[k] == 'overload']} (grid-r1.2-g75 achieved 0.931, borderline).",
             f"Best single safe setup (no voice violation in any run, best mean score): `{bss}` = {words(bss)}.", "",
             "Values: gaming late-or-lost pp above the oracle | score gap (oracle - policy, pp) | voice violations (runs with > 1 % voice late-or-lost) | best-effort starvation (runs under 5 % of the link while backlogged).", "",
             "| policy | light (6) | near capacity (4) | overload (2) | average (12) | hard cells (6) |", "|---|---|---|---|---|---|"]
    for name, rr in res.items():
        if rr[groups[0][0]] is None:
            lines.append(f"| {name} | after T4 | after T4 | after T4 | after T4 | after T4 |")
            continue
        cellsx = [f"{rr[g]['gaming_gap']:+.2f} / {rr[g]['score_gap']:.2f} / {rr[g]['viol']} / {rr[g]['starved']}" for g, _ in groups]
        lines.append(f"| {name} | " + " | ".join(cellsx) + " |")
    lines += ["", "Absolute gaming late-or-lost % (mean over the cells of the group) / voice % / best-effort delivered Mbit/s:", "",
              "| policy | light | near capacity | overload | average |", "|---|---|---|---|---|"]
    for name, rr in res.items():
        if rr[groups[0][0]] is None:
            continue
        lines.append(f"| {name} | " + " | ".join(f"{rr[g]['gaming']:.2f} / {rr[g]['voice']:.2f} / {rr[g]['be']:.2f}" for g, _ in groups[:4]) + " |")
    # per-cell detail
    lines += ["", "## Per cell (lambda = 20): oracle setup and the gaming gap of each policy", "",
              "| cell | regime | voice+gaming achieved | oracle setup | oracle gaming % | " + " | ".join(n for n in pol if pol[n] is not None and not n.startswith("oracle")) + " |",
              "|---|---|---|---|---|" + "---|" * sum(1 for n in pol if pol[n] is not None and not n.startswith("oracle"))]
    for k in cells:
        row = [k, reg[k], f"{vg_ach[k]:.3f}", words(oracle[k]), f"{M[k][oracle[k]]['gaming']:.2f}"]
        for n, P_ in pol.items():
            if P_ is None or n.startswith("oracle"):
                continue
            row.append(f"{M[k][P_[k]]['gaming'] - M[k][oracle[k]]['gaming']:+.2f}" + ("!" if M[k][P_[k]]["viol"] else ""))
        lines.append("| " + " | ".join(row) + " |")
    lines.append("\n`!` = at least one seed with a voice violation under that policy in that cell.")
    open(os.path.join(OUT, "gap_table.md"), "w").write("\n".join(lines) + "\n")
    # ---- gates
    hard = [k for k in cells if reg[k] in sla.HARD]
    near = [k for k in cells if reg[k] == "near capacity"]
    g1 = res["best single safe setup"]["hard cells (6)"]["gaming_gap"]
    g2_rule = res["closed-form rule"]["hard cells (6)"]["gaming_gap"]
    g2_nn = res["nearest-neighbour lookup"]["hard cells (6)"]["gaming_gap"] if pol["nearest-neighbour lookup"] else None
    g3 = res["PCF-reach strict (best of 4 per cell)"]["near capacity"]["gaming_gap"]
    g3g = res["PCF-reach generous (best of 8 per cell)"]["near capacity"]["gaming_gap"]
    gates = dict(G1=dict(value=g1, threshold=0.5, passed=bool(g1 >= 0.5), rule="best single safe gaming gap >= 0.5 pp over the hard cells"),
                 G2=dict(rule_gap=g2_rule, nn_gap=g2_nn, threshold=0.3, rule_passed=bool(g2_rule >= 0.3), nn_passed=(bool(g2_nn >= 0.3) if g2_nn is not None else None),
                         passed=(bool(g2_rule >= 0.3 and (g2_nn is None or g2_nn >= 0.3))), provisional=g2_nn is None, rule="rule gap >= 0.3 AND nearest-neighbour gap >= 0.3 over the hard cells"),
                 G3=dict(value=g3, generous=g3g, verdict=("UPF angle stands" if g3 >= 1.5 else ("does not stand" if g3 <= 0.5 else "inconclusive")), rule="PCF-reach strict gaming gap in the near-capacity cells: >= 1.5 stands, <= 0.5 does not"),
                 score_gaps=dict(best_single_hard=res["best single safe setup"]["hard cells (6)"]["score_gap"], rule_hard=res["closed-form rule"]["hard cells (6)"]["score_gap"],
                                 pcf_strict_near=res["PCF-reach strict (best of 4 per cell)"]["near capacity"]["score_gap"]))
    json.dump(dict(gates=gates, oracle=oracle, best_single_safe=bss, policies={n: P_ for n, P_ in pol.items() if P_}, results=res), open(os.path.join(OUT, "gates.json"), "w"), indent=1)
    # ---- regime map csv + png
    with open(os.path.join(OUT, "regime_map.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["cell", "rho", "split", "regime", "vg_target", "vg_achieved", "oracle_setup", "oracle_outer", "oracle_drop", "oracle_queues", "oracle_gaming_pct",
                    "gap_best_single_safe", "gap_pcf_strict", "gap_rule", "gap_nn", "gap_pcf_generous", "gap_strict_priority", "gap_shared_queue"])
        for k in cells:
            d = J["grid"][k]
            import ps_study3 as S
            pc = S.parse_cid(oracle[k])
            gp = lambda n: (f"{M[k][pol[n][k]]['gaming'] - M[k][oracle[k]]['gaming']:.3f}" if pol[n] else "")
            w.writerow([k, d["rho"], "/".join(map(str, d["split"])), reg[k], f"{d['vg_target']:.3f}", f"{d['vg_ach']:.3f}", oracle[k], outer_of(oracle[k]), pc["drop"], pc["setup"],
                        f"{M[k][oracle[k]]['gaming']:.3f}", gp("best single safe setup"), gp("PCF-reach strict (best of 4 per cell)"), gp("closed-form rule"),
                        gp("nearest-neighbour lookup"), gp("PCF-reach generous (best of 8 per cell)"), gp("strict priority (vendor default)"), gp("shared queue (no scheduler)")])
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(13, 7.5))
        col = {"SP": "#9e9e9e", "WFQ-gbr": "#1f77b4", "WFQ-prio": "#9467bd", "WFQ-pdb": "#2ca02c"}
        for i, rho in enumerate(G.RHOS):
            for jx, (vs, gs, bs) in enumerate(G.SPLITS):
                k = f"grid-r{rho:.1f}-g{gs}"
                import ps_study3 as S
                pc = S.parse_cid(oracle[k])
                ax.add_patch(plt.Rectangle((i, jx), 1, 1, facecolor=col.get(outer_of(oracle[k]), "#ffffff"), alpha=0.35 if pc["drop"] == "tail" else 0.7, edgecolor="k"))
                txt = (f"{reg[k]}  (v+g {vg_ach[k]:.2f})\n{words(oracle[k])}\noracle gaming {M[k][oracle[k]]['gaming']:.2f} %\n"
                       f"best single {M[k][pol['best single safe setup'][k]]['gaming'] - M[k][oracle[k]]['gaming']:+.2f}  PCF strict {M[k][pol['PCF-reach strict (best of 4 per cell)'][k]]['gaming'] - M[k][oracle[k]]['gaming']:+.2f}\n"
                       f"rule {M[k][pol['closed-form rule'][k]]['gaming'] - M[k][oracle[k]]['gaming']:+.2f}  NN " +
                       (f"{M[k][pol['nearest-neighbour lookup'][k]]['gaming'] - M[k][oracle[k]]['gaming']:+.2f}" if pol["nearest-neighbour lookup"] else "n/a"))
                import textwrap
                txt = "\n".join(textwrap.fill(line, 38) for line in txt.split("\n"))
                ax.text(i + 0.5, jx + 0.5, txt, ha="center", va="center", fontsize=6.6)
        ax.set_xlim(0, 4)
        ax.set_ylim(0, 3)
        ax.set_xticks([i + 0.5 for i in range(4)])
        ax.set_xticklabels([f"rho = {r}" for r in G.RHOS])
        ax.set_yticks([j + 0.5 for j in range(3)])
        ax.set_yticklabels(["/".join(map(str, s)) for s in G.SPLITS])
        ax.set_xlabel("total offered load / link")
        ax.set_ylabel("byte split voice / gaming / best effort (%)")
        ax.set_title("Regime map (core20, lambda = 20): the oracle's setup per cell and the gaming gap (pp) of fixed policies to it\n"
                     "colour = oracle outer rule (grey strict priority, blue WFQ guaranteed-rate, purple priority-level, green delay-budget); darker = drop late")
        fig.tight_layout()
        fig.savefig(os.path.join(OUT, "regime_map.png"), dpi=130)
    except Exception as e:
        print("regime map png failed:", repr(e))
    # ---- lambda sweep
    over = [k for k in cells if reg[k] == "overload"]
    L = ["# Lambda sweep (T3c): oracle's pick and the best-single-safe gap as the best-effort penalty weight changes", "",
         "Best single safe setup is re-chosen for each lambda (best mean score with no voice violation).", "",
         "| lambda | " + " | ".join(f"oracle at {k}" for k in over) + " | best single safe | gaming gap, overload (pp) | score gap, overload | gaming gap, all 12 | score gap, all 12 | PCF strict gaming gap, near cap. |", "|---|" + "---|" * (len(over) + 6)]
    for lam in sla.LAMBDAS:
        key = f"s{lam:g}"
        orc_l = {k: best_in(setups, k, key) for k in cells}
        bss_l = max(safe, key=lambda c: float(np.mean([M[k][c][key] for k in cells])))
        pcf_l = {k: best_in(sla.PCF_STRICT, k, key) for k in cells}
        gg_o = float(np.mean([M[k][bss_l]["gaming"] - M[k][orc_l[k]]["gaming"] for k in over]))
        sg_o = float(np.mean([M[k][orc_l[k]][key] - M[k][bss_l][key] for k in over]))
        gg_a = float(np.mean([M[k][bss_l]["gaming"] - M[k][orc_l[k]]["gaming"] for k in cells]))
        sg_a = float(np.mean([M[k][orc_l[k]][key] - M[k][bss_l][key] for k in cells]))
        gp_n = float(np.mean([M[k][pcf_l[k]]["gaming"] - M[k][orc_l[k]]["gaming"] for k in near]))
        L.append(f"| {lam:g} | " + " | ".join(f"{words(orc_l[k])} ({M[k][orc_l[k]]['gaming']:.2f} %, BE {M[k][orc_l[k]]['be_thr']:.2f} Mbit/s)" for k in over) +
                 f" | {words(bss_l)} | {gg_o:+.2f} | {sg_o:.2f} | {gg_a:+.2f} | {sg_a:.2f} | {gp_n:+.2f} |")
    L += ["", "Oracle picks that change with lambda (any cell):"]
    base = {k: best_in(setups, k, "s20") for k in cells}
    for lam in sla.LAMBDAS:
        ch = [k for k in cells if best_in(setups, k, f"s{lam:g}") != base[k]]
        L.append(f"- lambda {lam:g}: {len(ch)} cells differ from lambda 20: " + ", ".join(f"{k} -> {words(best_in(setups, k, f's{lam:g}'))}" for k in ch))
    open(os.path.join(OUT, "lambda_sweep.md"), "w").write("\n".join(L) + "\n")
    # ---- Eq. 3 check
    E = ["# Eq. 3 check (T3d): is strict priority the oracle's outer rule below 0.95 of the link and WFQ above?", "",
         "Eq. 3: lambda_g <= 0.95 C - lambda_v, i.e. voice + gaming offered load <= 0.95 of the link. Achieved loads.", "",
         "| cell | voice+gaming achieved | predicted outer rule | oracle outer rule (lambda 20) | oracle setup | agrees | best SP setup gaming % | best WFQ setup gaming % | SP voice violations |", "|---|---|---|---|---|---|---|---|---|"]
    agree, ties = 0, 0
    for k in cells:
        pred = "SP" if vg_ach[k] <= 0.95 else "WFQ"
        oo = outer_of(oracle[k])
        ok = (pred == "SP" and oo == "SP") or (pred == "WFQ" and oo.startswith("WFQ"))
        sp_best = best_in([c for c in setups if outer_of(c) == "SP"], k)
        wfq_best = best_in([c for c in setups if outer_of(c).startswith("WFQ")], k)
        tie = abs(M[k][sp_best]["gaming"] - M[k][wfq_best]["gaming"]) <= 0.05 and abs(M[k][sp_best][lam_key] - M[k][wfq_best][lam_key]) <= 0.05
        ties += tie
        agree += ok and not tie
        E.append(f"| {k} | {vg_ach[k]:.3f} | {pred} | {oo} | {words(oracle[k])} | {'tie (both rules within 0.05 pp)' if tie else ('yes' if ok else 'no')} | {M[k][sp_best]['gaming']:.2f} ({words(sp_best)}) | {M[k][wfq_best]['gaming']:.2f} ({words(wfq_best)}) | {sum(M[k][c]['viol'] for c in setups if outer_of(c) == 'SP')} |")
    E += ["", f"Agreement: {agree} of {len(cells) - ties} decisive cells ({ties} ties where the best strict-priority and the best WFQ setup are within 0.05 pp of gaming misses and of score)."]
    # drop-late dominance: the oracle's drop rule, and the best drop-when-full setup against the oracle per regime
    import ps_study3 as S
    n_late = sum(S.parse_cid(oracle[k])["drop"] == "late" for k in cells)
    E += ["", "## Drop rule", "", f"Oracle picks with drop late: {n_late} of {len(cells)} cells.", "",
          "| regime | best drop-when-full setup, gaming gap to the oracle (pp, mean) | best drop-late setup, gap | best setup without any bucket, gap | best 1-queue-per-class setup, gap |", "|---|---|---|---|---|"]
    for gname, ks in groups[:4]:
        def gap_sub(pred):
            return float(np.mean([M[k][best_in([c for c in setups if pred(S.parse_cid(c))], k)]["gaming"] - M[k][oracle[k]]["gaming"] for k in ks]))
        E.append(f"| {gname} | {gap_sub(lambda d: d['drop'] == 'tail'):+.2f} | {gap_sub(lambda d: d['drop'] == 'late'):+.2f} | {gap_sub(lambda d: d['tb'] == 'none'):+.2f} | {gap_sub(lambda d: d['setup'] == '1pc'):+.2f} |")
    E += ["", "Per cell: the best drop-when-full setup and the best PCF-reach strict setup against the oracle (gaming pp):", "",
          "| cell | oracle | best drop-when-full setup | gap | best PCF-reach strict setup | gap |", "|---|---|---|---|---|---|"]
    for k in cells:
        bt = best_in([c for c in setups if S.parse_cid(c)["drop"] == "tail"], k)
        bp = pol["PCF-reach strict (best of 4 per cell)"][k]
        E.append(f"| {k} | {words(oracle[k])} ({M[k][oracle[k]]['gaming']:.2f} %) | {words(bt)} | {M[k][bt]['gaming'] - M[k][oracle[k]]['gaming']:+.2f} | {words(bp)} | {M[k][bp]['gaming'] - M[k][oracle[k]]['gaming']:+.2f} |")
    gates["eq3"] = dict(agree=agree, ties=ties, oracle_drop_late=n_late)
    open(os.path.join(OUT, "eq3_check.md"), "w").write("\n".join(E) + "\n")
    json.dump(dict(gates=gates, oracle=oracle, best_single_safe=bss, policies={n: P_ for n, P_ in pol.items() if P_}, results=res), open(os.path.join(OUT, "gates.json"), "w"), indent=1)
    # ---- summary csv of means
    with gzip.open(os.path.join(OUT, "grid_summary.csv.gz"), "wt", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["scn", "cfg", "n", "gaming", "voice", "gaming_legacy", "voice_legacy", "be_thr", "be_off", "be_bps", "viol", "starved", "p99"] + [f"s{lam:g}" for lam in sla.LAMBDAS])
        for k in cells:
            for c, m in M[k].items():
                w.writerow([k, c, m["n"], f"{m['gaming']:.4f}", f"{m['voice']:.4f}", f"{m['gaming_legacy']:.4f}", f"{m['voice_legacy']:.4f}", f"{m['be_thr']:.4f}", f"{m['be_off']:.4f}",
                            f"{m['be_bps']:.1f}", m["viol"], m["starved"], f"{m['p99']:.3f}"] + [f"{m[f's{lam:g}']:.4f}" for lam in sla.LAMBDAS])
    # ---- headline
    H = [f"G1 adaptation pays: best single safe gaming gap over the 6 hard cells = {g1:+.2f} pp (threshold 0.5) -> {'PASS' if gates['G1']['passed'] else 'FAIL'}",
         f"G2 learning has room: closed-form rule gap = {g2_rule:+.2f} pp (threshold 0.3) -> {'PASS' if gates['G2']['rule_passed'] else 'FAIL'}; nearest-neighbour gap = " +
         (f"{g2_nn:+.2f} pp -> {'PASS' if gates['G2']['nn_passed'] else 'FAIL'}" if g2_nn is not None else "pending T4") + f"; G2 overall {'PASS' if gates['G2']['passed'] else 'FAIL'}{' (provisional)' if gates['G2']['provisional'] else ''}",
         f"G3 UPF internals matter: PCF-reach strict gap in the 4 near-capacity cells = {g3:+.2f} pp (generous {g3g:+.2f}) -> {gates['G3']['verdict']}",
         f"Oracle gaming late-or-lost %, mean per regime: light {res['oracle (best setup per cell)']['light']['gaming']:.2f}, near capacity {res['oracle (best setup per cell)']['near capacity']['gaming']:.2f}, overload {res['oracle (best setup per cell)']['overload']['gaming']:.2f}",
         f"Best single safe setup: {words(bss)}; gaps light {res['best single safe setup']['light']['gaming_gap']:+.2f}, near {res['best single safe setup']['near capacity']['gaming_gap']:+.2f}, overload {res['best single safe setup']['overload']['gaming_gap']:+.2f}, average {res['best single safe setup']['average (12 cells)']['gaming_gap']:+.2f} pp",
         f"Strict priority: {res['strict priority (vendor default)']['average (12 cells)']['viol']} voice violations, {res['strict priority (vendor default)']['average (12 cells)']['starved']} best-effort starvations of {sum(n_seeds.values())} runs; shared queue: {res['shared queue (no scheduler)']['average (12 cells)']['viol']} voice violations",
         f"Eq. 3 check: oracle outer rule agrees with the 0.95 boundary in {agree} of {12 - ties} decisive cells ({ties} ties); oracle picks drop late in {n_late} of 12 cells"]
    print("\n".join(H))
    json.dump(H, open(os.path.join(OUT, "headline.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
