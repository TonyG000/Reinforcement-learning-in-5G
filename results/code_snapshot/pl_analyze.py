#!/usr/bin/env python3
"""
pl_analyze.py — tables and figures from the fixed-design sweep (spec G6, G7, S3, S4, S5).

  python3 pl_analyze.py [--csv results/csv/fixed_designs.csv]

Writes (all derived only from the CSV):
  results/csv/oracle_per_scenario.csv       the oracle design of every scenario (G6)
  results/csv/oracle_match.csv              oracle match rate per design x traffic model (G7.3)
  results/csv/design_summary.csv            mean + 95 % bootstrap CI per design x traffic model x metric (G7.1)
  results/csv/paired_S3.csv, paired_S4.csv  paired differences with 95 % CI (S3 queue count / buffer, S4 outer rules)
  results/tables/*.md                       the same as markdown
  results/figures/pareto_<regime>.png       G7.2
  results/figures/oracle_match.png          G7.3

ORACLE (G6): per scenario, among ALL fixed designs of the sweep: keep designs whose worst-flow SLA satisfaction is within
epsilon = 2 percentage points of the best; among them the highest best-effort delivered; tie-break lowest starvation rate.
A design MATCHES the oracle in a scenario if it is in the kept set AND its best-effort delivered is within
max(1 pp, 5 % of the oracle's value) of the oracle's (5 % = the claim threshold) (so designs identical to the oracle, e.g. O-WFQ vs O-WRR in the fluid
model, all match).
"""
from __future__ import annotations
import argparse, json, os, sys, textwrap

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pl_config import CFG, ROOT                                    # noqa: E402
from pl_stats import boot_ci, paired, fmt                          # noqa: E402

EPS_PP = 100.0 * CFG["oracle_epsilon"]
TAG = ""                                   # output-name suffix: "" (natural draws), "seen", "unseen" (paired sets)


def nm(name):
    if not TAG:
        return name
    b, e = os.path.splitext(name)
    return f"{b}_{TAG}{e}"
ORACLE_MATCH_BE_TOL = 1.0          # pp, absolute floor of the tolerance
ORACLE_MATCH_BE_REL = CFG["improvement_rule"]["min_relative"]   # and 5 % relative: a design whose best-effort is within the
                                                                 # claim threshold of the oracle's is not distinguishable from it
KEY = ["traffic_model", "seed"]
MAIN = ["sla_mean_all", "sla_mean_voice", "sla_mean_gaming", "sla_worst_flow", "be_delivered", "starvation_rate",
        "worst_be_second", "gaming_delay_p95", "gaming_delay_p99", "loss_gaming_queue", "loss_be_admission", "loss_be_queue",
        "gaming_delivery_ratio", "voice_delivery_ratio", "worst_flow_delivery_ratio", "be_delay_p50", "be_delay_p95", "be_delay_p99"]
NICE = {"sla_mean_all": "SLA met, all flow-seconds (%)", "sla_mean_voice": "SLA met, voice (%)",
        "sla_mean_gaming": "SLA met, gaming (%)", "sla_worst_flow": "SLA met, worst flow (%)",
        "be_delivered": "best-effort delivered (%)", "starvation_rate": "starved seconds (%)",
        "worst_be_second": "worst best-effort second (%)", "gaming_delay_p95": "gaming delay p95 (ms)",
        "gaming_delay_p99": "gaming delay p99 (ms)", "loss_gaming_queue": "gaming queue loss (%)",
        "loss_be_admission": "best-effort admission loss (%)", "loss_be_queue": "best-effort queue loss (%)",
        "switches": "switches per run", "gaming_delivery_ratio": "gaming delivered / entitled (%)",
        "voice_delivery_ratio": "voice delivered / entitled (%)", "worst_flow_delivery_ratio": "worst flow delivered / entitled (%)",
        "sla_mean_voice": "SLA met, voice (%)", "sla_mean_gaming": "SLA met, gaming (%)",
        "be_delay_p50": "best-effort delay p50 (ms)", "be_delay_p95": "best-effort delay p95 (ms)", "be_delay_p99": "best-effort delay p99 (ms)"}


def oracle(d: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (m, s), g in d.groupby(KEY):
        best = g.sla_worst_flow.max()
        kept = g[g.sla_worst_flow >= best - EPS_PP - 1e-9]
        o = kept.sort_values(["be_delivered", "starvation_rate"], ascending=[False, True]).iloc[0]
        match = kept[kept.be_delivered >= o.be_delivered - max(ORACLE_MATCH_BE_TOL, ORACLE_MATCH_BE_REL * o.be_delivered)].pipeline.tolist()
        rows.append(dict(traffic_model=m, seed=s, regime=o.regime, seen_or_unseen=o.seen_or_unseen, oracle=o.pipeline, best_sla=best, feasibility=o.feasibility, gbr_load=o.gbr_load,
                         **{k: o[k] for k in MAIN}, matching=";".join(sorted(match))))
    return pd.DataFrame(rows)


def match_table(d, orc):
    """match of every design (also designs outside the oracle's candidate set) against the oracle of each scenario:
    worst-flow SLA >= oracle's best - epsilon ... evaluated with the candidate set's best SLA."""
    designs = sorted(d.pipeline.unique())
    dd = d.set_index(KEY + ["pipeline"])
    best = orc.set_index(KEY)
    ok = {}
    for (m, s_, p), r in dd.iterrows():
        o = best.loc[(m, s_)]
        ok[(m, s_, p)] = bool(r.sla_worst_flow >= o.best_sla - EPS_PP - 1e-9 and r.be_delivered >= o.be_delivered - max(ORACLE_MATCH_BE_TOL, ORACLE_MATCH_BE_REL * o.be_delivered))
    orc = orc.assign(matching=[";".join(sorted(p for p in designs if ok.get((r.traffic_model, r.seed, p), False))) for _, r in orc.iterrows()])
    out = []
    for m, g in orc.groupby("traffic_model"):
        for p in designs:
            out.append(dict(traffic_model=m, pipeline=p, match_rate=100.0 * g.matching.str.split(";").apply(lambda L: p in L).mean(),
                            n=len(g)))
    for lab, sub in (("ALL", orc), ("ALL feasible", orc[orc.feasibility == "feasible"]), ("ALL infeasible", orc[orc.feasibility == "infeasible"])):
        for p in designs:
            out.append(dict(traffic_model=lab, pipeline=p, n=len(sub),
                            match_rate=100.0 * sub.matching.str.split(";").apply(lambda L: p in L).mean() if len(sub) else float("nan")))
    return pd.DataFrame(out)


def summary(d):
    rows = []
    strata = [(("ALL", p), g) for p, g in d.groupby("pipeline")] + \
             [((f"ALL {fz}", p), g) for (fz, p), g in d.groupby(["feasibility", "pipeline"])]
    for (m, p), g in list(d.groupby(["traffic_model", "pipeline"])) + strata:
        r = dict(traffic_model=m, pipeline=p, n=len(g))
        for k in MAIN:
            mu, lo, hi = boot_ci(g[k].values)
            r[k], r[k + "_lo"], r[k + "_hi"] = mu, lo, hi
        rows.append(r)
    return pd.DataFrame(rows)


def paired_table(d, pairs, models):
    rows = []
    piv = {k: d.pivot_table(index=KEY, columns="pipeline", values=k) for k in MAIN}
    feas = d.drop_duplicates(KEY).set_index(KEY).feasibility
    for a, b in pairs:
        for m in models + ["ALL", "ALL feasible", "ALL infeasible"]:
            for k in ("sla_worst_flow", "sla_mean_all", "sla_mean_voice", "sla_mean_gaming", "be_delivered", "starvation_rate",
                      "gaming_delay_p95", "gaming_delay_p99", "loss_gaming_queue", "worst_flow_delivery_ratio", "be_delay_p50",
                      "be_delay_p95", "be_delay_p99"):
                if m == "ALL":
                    P = piv[k]
                elif m.startswith("ALL "):
                    P = piv[k][feas.reindex(piv[k].index).values == m.split()[1]]
                else:
                    P = piv[k].loc[m]
                mu, lo, hi, rel = paired(P[a].values, P[b].values)
                rows.append(dict(A=a, B=b, traffic_model=m, metric=k, mean_A=float(np.nanmean(P[a])), mean_B=float(np.nanmean(P[b])),
                                 diff_B_minus_A=mu, ci_lo=lo, ci_hi=hi, rel_pct=rel,
                                 ci_excludes_zero=bool(lo > 0 or hi < 0), n_pairs=int(np.sum(~np.isnan(P[a].values - P[b].values)))))
    return pd.DataFrame(rows)


def md_table(df, cols, header=None):
    header = header or cols
    s = "| " + " | ".join(header) + " |\n|" + "---|" * len(cols) + "\n"
    for _, r in df.iterrows():
        s += "| " + " | ".join(str(r[c]) for c in cols) + " |\n"
    return s


def pareto_plot(summ, regime_models, fname, title):
    fig, ax = plt.subplots(figsize=(15, 6.5))
    sub = summ[summ.traffic_model.isin(regime_models)]
    agg = sub.groupby("pipeline")[["sla_worst_flow", "be_delivered", "starvation_rate"]].mean()
    sc = ax.scatter(agg.sla_worst_flow, agg.be_delivered, c=agg.starvation_rate, cmap="viridis_r", s=70, edgecolor="k",
                    vmin=0, vmax=max(1.0, agg.starvation_rate.max()))
    # Pareto front (maximise both)
    pts = agg.sort_values("sla_worst_flow", ascending=False)
    front, best_be = [], -1
    for p, r in pts.iterrows():
        if r.be_delivered > best_be:
            front.append(p); best_be = r.be_delivered
    fr = agg.loc[front].sort_values("sla_worst_flow")
    ax.plot(fr.sla_worst_flow, fr.be_delivered, "--", color="grey", lw=1, zorder=0, label="Pareto front")
    # label only the Pareto-front designs (numbered, key in the side box) so labels never overlap
    key = []
    for i, p in enumerate(fr.index, 1):
        r = agg.loc[p]
        ax.annotate(str(i), (r.sla_worst_flow, r.be_delivered), fontsize=8, fontweight="bold", xytext=(4, 4), textcoords="offset points")
        key.append(f"{i}: {p}  (SLA {r.sla_worst_flow:.1f}, BE {r.be_delivered:.1f}, starved {r.starvation_rate:.1f})")
    ax.text(1.28, 1.0, "Pareto-front designs\n" + "\n".join(key), transform=ax.transAxes, fontsize=7, va="top", family="monospace")
    plt.colorbar(sc, label="starved seconds (% of seconds with best-effort delivered < 10 % of its demand)")
    ax.set_xlabel("SLA satisfaction of the worst voice/gaming flow (% of its flow-seconds meeting rate, delay and loss)")
    ax.set_ylabel("best-effort delivered (% of offered bytes)")
    ax.set_title(title, fontsize=10)
    ax.legend(fontsize=8, loc="lower left")
    ax.grid(alpha=0.3)
    fig.subplots_adjust(left=0.07, right=0.55, top=0.85); fig.savefig(fname, dpi=140); plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=os.path.join(ROOT, "results", "csv", "fixed_designs.csv"))
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    global TAG
    TAG = a.tag
    d = pd.read_csv(a.csv)
    R = os.path.join(ROOT, "results")
    for sub in ("csv", "tables", "figures"):
        os.makedirs(os.path.join(R, sub), exist_ok=True)
    models = sorted(d.traffic_model.unique())
    h = d.config_hash.iloc[0]
    # primary oracle: the spec's designs only (S3, S4, S5); the legacy low-priority-overflow design is an admission-stage
    # mechanism outside the spec grid, so it is compared against this oracle instead of being part of it; a second oracle
    # that includes it is also written (oracle_with_legacy_*) so its effect is visible
    dg = d[d.design_group != "legacy"]
    orc = oracle(dg); orc["config_hash"] = h
    orc.to_csv(os.path.join(R, "csv", nm("oracle_per_scenario.csv")), index=False)
    mt = match_table(d, orc); mt["config_hash"] = h
    mt.to_csv(os.path.join(R, "csv", nm("oracle_match.csv")), index=False)
    # oracle and match rates at EQUAL memory budget (round 3): candidates restricted to one memory budget at a time
    mb_rows, mb_flags = [], []
    for mb, g_ in dg.groupby("memory_budget"):
        if g_.pipeline.nunique() < 2:
            continue
        o_ = oracle(g_); m_ = match_table(g_, o_); m_["memory_budget"] = mb; mb_rows.append(m_)
        # per-scenario match flags (round 7: bootstrap CIs on match rates, paired tie tests)
        ob = o_.set_index(KEY)
        fl_ = g_.join(ob[["best_sla", "be_delivered"]].rename(columns={"be_delivered": "oracle_be"}), on=KEY)
        fl_["match"] = (fl_.sla_worst_flow >= fl_.best_sla - EPS_PP - 1e-9) & \
                       (fl_.be_delivered >= fl_.oracle_be - np.maximum(ORACLE_MATCH_BE_TOL, ORACLE_MATCH_BE_REL * fl_.oracle_be))
        mb_flags.append(fl_[KEY + ["pipeline", "feasibility", "match"]].assign(memory_budget=mb))
    if mb_rows:
        mbt = pd.concat(mb_rows); mbt["config_hash"] = h
        pd.concat(mb_flags).assign(config_hash=h).to_csv(os.path.join(R, "csv", nm("oracle_match_by_memory_scenarios.csv")), index=False)
        mbt.to_csv(os.path.join(R, "csv", nm("oracle_match_by_memory.csv")), index=False)
        with open(os.path.join(R, "tables", nm("oracle_match_by_memory.md")), "w") as f:
            f.write(f"# Oracle match at equal memory budget\n\nSource: results/csv/{nm('oracle_match_by_memory.csv')}, config {h}, "
                    "script scripts/rl/pl_analyze.py. For each memory budget (total class buffer relative to the standard class "
                    "buffer: 1x, 2x, 3x, n x) the oracle is recomputed over the designs with that budget only.\n\n")
            for mb, g_ in mbt.groupby("memory_budget"):
                pv = g_[g_.traffic_model.str.startswith("ALL")].pivot(index="pipeline", columns="traffic_model", values="match_rate")
                pv = pv.sort_values("ALL", ascending=False).head(8)
                f.write(f"## memory budget {mb}\n\n| design | " + " | ".join(pv.columns) + " |\n|" + "---|" * (len(pv.columns) + 1) + "\n")
                for pp, r in pv.iterrows():
                    f.write(f"| {pp} | " + " | ".join(f"{v:.1f}" for v in r.values) + " |\n")
                f.write("\n")
    orc_l = oracle(d); orc_l["config_hash"] = h
    orc_l.to_csv(os.path.join(R, "csv", nm("oracle_with_legacy_per_scenario.csv")), index=False)
    mt_l = match_table(d, orc_l); mt_l["config_hash"] = h
    mt_l.to_csv(os.path.join(R, "csv", nm("oracle_with_legacy_match.csv")), index=False)
    summ = summary(d); summ["config_hash"] = h
    summ.to_csv(os.path.join(R, "csv", nm("design_summary.csv")), index=False)

    Q = "ADM-0|Q1|O-SP"
    s3 = [(Q, "ADM-0|K3/split|O-SP"), (Q, "ADM-0|K3/full|O-SP"), (Q, "ADM-0|Q2/split|O-SP"), (Q, "ADM-0|Q2/full|O-SP"),
          ("ADM-0|K3/split|O-SP", "ADM-0|K3/full|O-SP"), ("ADM-0|Q2/split|O-SP", "ADM-0|Q2/full|O-SP"),
          (Q, "ADM-0|Q1/scaled|O-SP"), ("ADM-0|Q1/scaled|O-SP", "ADM-0|Q2/full|O-SP"),
          (Q, "ADM-0|Q1/x2|O-SP"), ("ADM-0|Q1/x2|O-SP", "ADM-0|Q2/x2|O-SP"), ("ADM-0|Q1/x2|O-SP", "ADM-0|Q1/scaled|O-SP")]
    s4 = [(Q, "ADM-0|Q1|O-SPF"), (Q, "ADM-0|Q1|O-WRR"), (Q, "ADM-0|Q1|O-WFQ"), (Q, "ADM-0|Q1|O-FIFO"), (Q, "ADM-0|Q1|O-SP-G"),
          ("ADM-0|Q1|O-WRR", "ADM-0|Q1|O-WFQ"), ("ADM-0|Q1|O-WFQ", "ADM-0|Q1|O-WFQ-g1.5"), (Q, "ADM-2P@1|Q1|O-SP"),
          ("ADM-0|Q1|O-WRR", "ADM-2P@1|Q1|O-WRR"), (Q, "LEGACY-OVF@0.5|Q1|O-SP"), (Q, "ADM-0|Q1|O-WFQ-D"),
          ("ADM-0|Q1|O-WFQ", "ADM-0|Q1|O-WFQ-D")]
    p3 = paired_table(d, s3, models); p3["config_hash"] = h; p3.to_csv(os.path.join(R, "csv", nm("paired_S3.csv")), index=False)
    p4 = paired_table(d, s4, models); p4["config_hash"] = h; p4.to_csv(os.path.join(R, "csv", nm("paired_S4.csv")), index=False)

    # ---- S5.4: best fixed design when starvation is forbidden. Strict version: the design must have 0 starved seconds in
    # EVERY scenario; relaxed version: mean starvation rate <= 2 % of seconds. Among qualifying designs, highest mean
    # worst-flow SLA, then highest best-effort. Its cost vs the unconstrained fixed winner is a paired difference per model.
    g = dg.groupby("pipeline").agg(free=("starvation_rate", lambda x: 100.0 * (x <= 0).mean()), st=("starvation_rate", "mean"),
                                   sla=("sla_worst_flow", "mean"), be=("be_delivered", "mean"))
    g.to_csv(os.path.join(R, "csv", nm("starvation_by_design.csv")))
    strict = g[g.free >= 100.0 - 1e-9].sort_values(["sla", "be"], ascending=False).index[0]
    relaxed = g[g.st <= 2.0].sort_values(["sla", "be"], ascending=False).index[0]
    winner = mt[(mt.traffic_model == "ALL") & (mt.pipeline.isin(dg.pipeline.unique()))].sort_values("match_rate", ascending=False).pipeline.iloc[0]
    p5 = paired_table(d, [(winner, strict), (winner, relaxed)], models); p5["config_hash"] = h
    p5.to_csv(os.path.join(R, "csv", nm("paired_S5_nostarvation.csv")), index=False)
    with open(os.path.join(R, "tables", nm("no_starvation.md")), "w") as f:
        f.write(f"# S5.4 best fixed design when starvation is forbidden\n\nSource: results/csv/starvation_by_design.csv, "
                f"paired_S5_nostarvation.csv (config {h}), script scripts/rl/pl_analyze.py. A starved second = best-effort "
                f"delivered < {100 * CFG['starvation_threshold']:g} % of its offered demand in that second.\n\n"
                f"- strict (0 starved seconds in every one of the {dg.groupby(KEY).ngroups} scenarios): **{strict}**\n"
                f"- relaxed (mean starved seconds <= 2 %): **{relaxed}**\n- unconstrained fixed winner (highest oracle match): **{winner}**\n\n"
                "| design | scenarios with 0 starved seconds % | mean starved seconds % | mean worst-flow SLA % | mean best-effort % |\n|---|---|---|---|---|\n")
        for pp, r in g.sort_values("free", ascending=False).iterrows():
            f.write(f"| {pp} | {r.free:.1f} | {r.st:.1f} | {r.sla:.1f} | {r.be:.1f} |\n")
        for B in (strict, relaxed):
            f.write(f"\n## Cost of {B} vs {winner}, paired differences B - A, mean [95 % CI]\n\n| traffic model | worst-flow SLA (pp) | best-effort (pp) | starvation (pp) |\n|---|---|---|---|\n")
            for m in models + ["ALL"]:
                gg = p5[(p5.traffic_model == m) & (p5.B == B)].set_index("metric")
                f.write(f"| {m} | " + " | ".join(fmt(gg.loc[k, 'diff_B_minus_A'], gg.loc[k, 'ci_lo'], gg.loc[k, 'ci_hi']) for k in ("sla_worst_flow", "be_delivered", "starvation_rate")) + " |\n")
    # ---- G4 difficulty of the seen / unseen scenarios in this (natural-draw) set
    with open(os.path.join(R, "tables", nm("difficulty_natural.md")), "w") as f:
        base = dg[dg.pipeline == Q]
        f.write(f"# G4 difficulty check, natural draws (fixed-design sweep)\n\nSource: results/csv/fixed_designs.csv + oracle_per_scenario.csv, config {h}.\n\n"
                "| set | scenarios | models | mean rho | BE peak-to-mean | BE CV | oracle worst-flow SLA % | oracle best-effort % |\n|---|---|---|---|---|---|---|---|\n")
        for sp in ("seen", "unseen"):
            b = base[base.seen_or_unseen == sp]; o = orc[orc.seen_or_unseen == sp]
            f.write(f"| {sp} | {len(b)} | {b.traffic_model.nunique()} | {b.rho.mean():.3f} | {b.be_peak_to_mean.mean():.2f} | {b.be_cv.mean():.2f} | "
                    f"{fmt(*boot_ci(o.sla_worst_flow.values))} | {fmt(*boot_ci(o.be_delivered.values))} |\n")
    # ---- markdown tables
    T = os.path.join(R, "tables")
    with open(os.path.join(T, nm("per_model_designs.md")), "w") as f:
        f.write(f"# Fixed designs per traffic model (mean [95 % bootstrap CI over {d.seed.nunique()} seeds])\n\n"
                f"Source: results/csv/design_summary.csv (from results/csv/fixed_designs.csv, config {h}), script scripts/rl/pl_analyze.py\n\n")
        for m in ["ALL", "ALL feasible", "ALL infeasible"] + models:
            g = summ[summ.traffic_model == m].sort_values("sla_worst_flow", ascending=False)
            if g.empty:
                continue
            f.write(f"## {m}" + (f" ({d[d.feasibility == m.split()[1]].groupby(KEY).ngroups} scenarios; feasible = mean voice+gaming demand <= link capacity)" if m.startswith("ALL ") else "") + (f" (regime: {d[d.traffic_model == m].regime.iloc[0]}, mean rho {d[d.traffic_model == m].rho.mean():.2f}, "
                                   f"{(d[(d.traffic_model == m) & (d.pipeline == Q)].seen_or_unseen == 'unseen').sum()} of "
                                   f"{d.seed.nunique()} scenarios unseen)" if not m.startswith("ALL") else (" traffic models pooled" if m == "ALL" else "")) + "\n\n")
            g = g.assign(**{k + "_s": [fmt(r[k], r[k + "_lo"], r[k + "_hi"]) for _, r in g.iterrows()] for k in
                            ("sla_worst_flow", "sla_mean_all", "sla_mean_voice", "sla_mean_gaming", "be_delivered", "starvation_rate", "gaming_delay_p95", "worst_flow_delivery_ratio", "be_delay_p95")})
            f.write(md_table(g, ["pipeline", "sla_worst_flow_s", "sla_mean_all_s", "sla_mean_voice_s", "sla_mean_gaming_s", "be_delivered_s",
                                 "starvation_rate_s", "gaming_delay_p95_s", "worst_flow_delivery_ratio_s", "be_delay_p95_s"],
                             ["design", "SLA worst flow %", "SLA mean %", "SLA voice %", "SLA gaming %", "best-effort %", "starved s %",
                              "gaming p95 ms", "worst flow delivered/entitled %", "best-effort p95 ms"]) + "\n")
    with open(os.path.join(T, nm("oracle_match.md")), "w") as f:
        f.write(f"# Oracle match rate per traffic model (% of scenarios in which the design matches the oracle)\n\n"
                f"Source: results/csv/oracle_match.csv, config {h}, script scripts/rl/pl_analyze.py. Oracle over the "
                f"{dg.pipeline.nunique()} spec designs (legacy design evaluated against it, not a candidate); epsilon = {EPS_PP:g} pp worst-flow SLA; match = in the epsilon set and "
                f"best-effort within max({ORACLE_MATCH_BE_TOL:g} pp, {100*ORACLE_MATCH_BE_REL:g} % of the oracle's value) of the oracle's. "
                "Columns 'ALL feasible' / 'ALL infeasible' split scenarios by whether the mean voice + gaming demand fits the link "
                "(gbr_load <= 1). In infeasible scenarios no design can meet every SLA; the same lexicographic rule is applied and "
                "then only ranks degrees of failure, so match rates there say little about SLA quality (see the delivered/entitled "
                "columns of per_model_designs).\n\n")
        pv = mt.pivot(index="pipeline", columns="traffic_model", values="match_rate").round(0).astype(int)
        pv = pv.sort_values("ALL", ascending=False)
        f.write("| design | " + " | ".join(pv.columns) + " |\n|" + "---|" * (len(pv.columns) + 1) + "\n")
        for p, r in pv.iterrows():
            f.write(f"| {p} | " + " | ".join(str(v) for v in r.values) + " |\n")
    for name, P in (("paired_S3", p3), ("paired_S4", p4)):
        with open(os.path.join(T, nm(name + ".md")), "w") as f:
            f.write(f"# {name}: paired differences B - A (same scenarios and seeds), mean [95 % bootstrap CI]\n\n"
                    f"Source: results/csv/{nm(name + ".csv")}, config {h}, script scripts/rl/pl_analyze.py\n\n")
            for (A, B), g in P.groupby(["A", "B"], sort=False):
                f.write(f"## B = {B} vs A = {A}\n\n")
                g = g.assign(d=[fmt(r.diff_B_minus_A, r.ci_lo, r.ci_hi) for _, r in g.iterrows()],
                             rel=[f"{r.rel_pct:.1f}" if r.rel_pct == r.rel_pct else "n/a" for _, r in g.iterrows()])
                pv = g.pivot(index="traffic_model", columns="metric", values="d")
                f.write("| traffic model | " + " | ".join(NICE[c] for c in pv.columns) + " |\n|" + "---|" * (len(pv.columns) + 1) + "\n")
                for m, r in pv.iterrows():
                    f.write(f"| {m} | " + " | ".join(r.values) + " |\n")
                f.write("\n")
    # ---- figures
    F = os.path.join(R, "figures")
    for reg, ms in CFG["regimes"].items():
        pareto_plot(summ, ms, os.path.join(F, nm(f"pareto_{reg}.png")),
                    f"Fixed designs (simulator), {reg} regime: {len(ms)} traffic model(s) x {d.seed.nunique()} seeds\n"
                    + "\n".join(textwrap.wrap("models: " + "; ".join(ms), 90))
                    + "\neach point = one design, mean over the regime's scenarios; colour = starved seconds")
    pv = mt.pivot(index="pipeline", columns="traffic_model", values="match_rate")
    pv = pv.sort_values("ALL", ascending=False)
    fig, ax = plt.subplots(figsize=(12, 9))
    im = ax.imshow(pv.values, cmap="Blues", vmin=0, vmax=100, aspect="auto")
    ax.set_xticks(range(len(pv.columns))); ax.set_xticklabels(pv.columns, rotation=35, ha="right", fontsize=8)
    ax.set_yticks(range(len(pv.index))); ax.set_yticklabels(pv.index, fontsize=7.5)
    for i in range(pv.shape[0]):
        for j in range(pv.shape[1]):
            ax.text(j, i, f"{pv.values[i, j]:.0f}", ha="center", va="center", fontsize=6.5,
                    color="white" if pv.values[i, j] > 60 else "black")
    plt.colorbar(im, label="% of scenarios where the design matches the oracle")
    ax.set_title("Oracle match rate per traffic model (simulator; oracle = best fixed design per scenario: worst-flow SLA within "
                 f"{EPS_PP:g} pp of the best, then most best-effort)", fontsize=9)
    fig.tight_layout(); fig.savefig(os.path.join(F, nm("oracle_match.png")), dpi=140); plt.close(fig)
    print(open(os.path.join(T, nm("oracle_match.md"))).read()[:4000])


if __name__ == "__main__":
    main()
