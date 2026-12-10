#!/usr/bin/env python3
"""
pl_e2e_grid.py — the end-to-end configuration grid on hardware (DECISIONS.md D16): admission × queues × outer rule,
each a full tc tree on UPF2's N3 link, 4 scenarios light → stress, 3 reps. Reads testbed_live_e2e.csv and the D3 runs
it reuses (testbed_live_contention.csv, testbed_live_floortrace.csv), computes the best-effort reordering of every run
from its raw per-second file, and applies the pre-registered best-configuration rule.

    python3 pl_e2e_grid.py   -> results/csv/e2e_grid.csv, e2e_best.csv, results/E2E_GRID.md, results/figures/e2e_grid.png
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from pl_config import ROOT

C = os.path.join(ROOT, "results", "csv")
SCEN = ["light load, bursty", "colour contention, moderate", "colour contention, tight", "colour contention, tight, gaming trace"]
FROZEN = "none|Q2|O-SP"
ADM = {"none": "no bucket", "two": "two-colour", "rfc-shared": "three-colour", "rfc-queue": "three-colour + excess queue"}
QN = {"Q1": "FIFO per class", "Q2": "FIFO per flow"}
ON = {"O-SP": "strict priority", "O-SPF": "SP + 10 % BE floor", "O-WRR": "WRR (guarantee weights)", "O-FIFO": "FIFO (no scheduling)"}
MET = [("sla_beta", "β (≤ 0.05 = SLA met)"), ("sla_worst_flow", "worst-flow SLA %"), ("sla_mean_voice", "voice SLA %"), ("sla_mean_gaming", "gaming SLA %"),
       ("be_delivered", "best-effort %"), ("starvation_rate", "starved s %"), ("gaming_delay_p95", "gaming p95 ms")]


def name(u):
    k, q, o = u.split("|")
    if o == "O-FIFO":
        return "FIFO for everything, no bucket"
    return f"{ADM[k]} · {QN[q]} · {ON[o]}"


def load():
    parts = []
    for f in ("testbed_live_e2e.csv", "testbed_live_contention.csv", "testbed_live_floortrace.csv"):
        p = os.path.join(C, f)
        if os.path.exists(p):
            d = pd.read_csv(p)
            d = d[d.hw_error.isna()] if "hw_error" in d else d
            parts.append(d.assign(source=f))
    d = pd.concat(parts, ignore_index=True)
    d = d[d.traffic_model.isin(SCEN)].drop_duplicates(["traffic_model", "unit", "rep"], keep="first")
    reo = []
    for r in d.itertuples():
        f = os.path.join(ROOT, r.raw_dir, "persecond_flows.csv")
        x = pd.read_csv(f) if os.path.exists(f) else None
        if x is None or "packets_reordered_ext3" not in x:
            reo.append(np.nan); continue
        x = x[(x.t >= 5) & (x["class"] == "be")]
        g = x.groupby("flow").agg(rx=("packets_received", "sum"), r3=("packets_reordered_ext3", "sum"))
        g = g[g.rx > 0]
        reo.append(float(100 * (g.r3 / g.rx).max()) if len(g) else 0.0)
    d["be_reordered_ext3_max_pct"] = reo
    n = d["n_gbr_flow_seconds"].astype(float)                 # β: bad ÷ active guaranteed flow-seconds (pl_beta.py)
    d["sla_beta"] = 1.0 - d["n_gbr_flow_seconds_ok"].astype(float) / n.where(n > 0)
    # SPF is not run at the moderate load (the floor never binds there, D3/D16): the SP runs stand for it
    mod = d[(d.traffic_model == "colour contention, moderate") & d.unit.str.endswith("|O-SP")]
    extra = mod.assign(unit=mod.unit.str.replace("|O-SP", "|O-SPF", regex=False), source="= O-SP (floor never binds)")
    have = set(zip(d.traffic_model, d.unit))
    extra = extra[[(m, u) not in have for m, u in zip(extra.traffic_model, extra.unit)]]
    return pd.concat([d, extra], ignore_index=True)


def main():
    d = load()
    agg = []
    for (m, u), g in d.groupby(["traffic_model", "unit"], sort=False):
        r = dict(scenario=m, unit=u, configuration=name(u), reps=len(g), source=";".join(sorted(set(g.source))),
                 be_reordered_ext3_max_pct=float(g.be_reordered_ext3_max_pct.max()))
        for k, _ in MET:
            r[k] = float(g[k].mean()); r[k + "_min"] = float(g[k].min()); r[k + "_max"] = float(g[k].max())
        agg.append(r)
    A = pd.DataFrame(agg)
    A.to_csv(os.path.join(C, "e2e_grid.csv"), index=False)
    best, cand = [], {}
    for m in SCEN:
        a = A[A.scenario == m]
        if a.empty:
            continue
        top = a.sla_worst_flow.max()
        c = a[(a.sla_worst_flow >= top - 2.0) & (a.be_reordered_ext3_max_pct.fillna(0) <= 1.0)]
        cand[m] = set(c.unit)
        b = c.sort_values("be_delivered", ascending=False).iloc[0] if len(c) else None
        best.append(dict(scenario=m, best_worst_flow_sla=top, best_unit=None if b is None else b.unit,
                         best_configuration=None if b is None else b.configuration,
                         best_be=None if b is None else b.be_delivered, candidates=len(c)))
    B = pd.DataFrame(best)
    # overall: smallest worst-case SLA shortfall; ties within 1 pp -> mean best-effort; reordering > 1 % anywhere disqualifies
    full = [m for m in tops0(A)]                          # scenarios with every configuration measured (partial runs: interim)
    tops = {r.scenario: r.best_worst_flow_sla for r in B.itertuples() if r.scenario in full}
    ov = []
    for u, g in A.groupby("unit"):
        g = g[g.scenario.isin(tops)]
        if set(g.scenario) != set(tops) or not tops:
            continue
        short = max(tops[r.scenario] - r.sla_worst_flow for r in g.itertuples())
        ov.append(dict(unit=u, configuration=name(u), worst_case_sla_shortfall=short, mean_be=g.be_delivered.mean(),
                       max_reorder=g.be_reordered_ext3_max_pct.max(), disq=bool(g.be_reordered_ext3_max_pct.max() > 1.0)))
    O = pd.DataFrame(ov, columns=["unit", "configuration", "worst_case_sla_shortfall", "mean_be", "max_reorder", "disq"])
    ok = O[~O.disq.astype(bool)]
    win = None
    if len(ok):
        mins = ok.worst_case_sla_shortfall.min()
        win = ok[ok.worst_case_sla_shortfall <= mins + 1.0].sort_values("mean_be", ascending=False).iloc[0]
    O = O.sort_values(["disq", "worst_case_sla_shortfall", "mean_be"], ascending=[True, True, False])
    O["overall_rank"] = range(1, len(O) + 1)
    O.to_csv(os.path.join(C, "e2e_overall.csv"), index=False)
    B.to_csv(os.path.join(C, "e2e_best.csv"), index=False)
    # paired, rep by rep: overall winner vs the frozen design
    pr = []
    if win is not None and win.unit != FROZEN:
        for m in SCEN:
            a = d[(d.traffic_model == m) & (d.unit == win.unit)].set_index("rep"); b = d[(d.traffic_model == m) & (d.unit == FROZEN)].set_index("rep")
            reps = a.index.intersection(b.index)
            row = dict(scenario=m)
            for k, lab in MET[1:2] + MET[4:6]:
                dd = [float(a.loc[x, k] - b.loc[x, k]) for x in reps]
                row[lab] = ", ".join(f"{v:+.1f}" for v in dd)
                row[lab + " consistent"] = bool(len(dd) >= 3 and (all(v >= 0.5 for v in dd) or all(v <= -0.5 for v in dd)))
            pr.append(row)
    P = pd.DataFrame(pr)
    report(A, B, O, win, P, cand)
    figure(A, B)


def tops0(A):
    n = A.groupby("scenario").unit.nunique()
    return [m for m in SCEN if n.get(m, 0) >= 25]


def fmt(r, k, nd=1):
    nd = 3 if k == "sla_beta" else nd
    return f"{r[k]:.{nd}f} [{r[k + '_min']:.{nd}f}, {r[k + '_max']:.{nd}f}]"


def report(A, B, O, win, P, cand):
    L = ["# End-to-end configurations on the testbed: which pipeline is best? (DECISIONS.md D16)\n",
         "Every row is one complete downlink pipeline — **admission** (per best-effort UE token bucket) → **queueing** → "
         "**scheduling** — built as one tc tree on UPF2's N3 link and measured end to end with sequenced UDP (exact loss, "
         "one-way delay per packet). Mean [min, max] over 3 reps. Bucket rates per best-effort flow: CIR = residual / n_BE, "
         "PIR = 2 × CIR (two-colour at PIR); in Mbps per scenario below. Reordering = worst best-effort flow's share of "
         "packets arriving ≥ 3 behind (TCP's retransmit threshold); > 1 % disqualifies (D2). Generated by "
         "`scripts/rl/pl_e2e_grid.py` from `results/csv/e2e_grid.csv`.\n"]
    L.append("## Answer\n")
    if win is None:
        L.append(f"**Interim** — the overall rule needs every configuration in every scenario; complete so far: "
                 f"{', '.join(tops0(A)) or 'none'}. Per-scenario results below are final for the scenarios shown.\n")
    else:
        L.append(f"**Overall best configuration: {win.configuration}** (`{win.unit}`) — worst-case shortfall in worst-flow SLA "
                 f"against each scenario's best: {win.worst_case_sla_shortfall:.1f} pp; mean best-effort delivered over the "
                 f"scenarios {win.mean_be:.1f} %; best-effort reordering ≤ {win.max_reorder:.2f} %.\n")
    if win is not None and win.unit == "none|Q2|O-SP":
        L.append("This is the frozen design: the end-to-end grid confirms the freeze.\n")
    elif len(P):
        L.append(f"It differs from the frozen design (no bucket · FIFO per flow · strict priority). Rep-by-rep difference "
                 f"(winner − frozen; consistent = same sign on every rep and ≥ 0.5 pp):\n")
        L.append("| " + " | ".join(P.columns) + " |"); L.append("|" + "---|" * len(P.columns))
        for _, r in P.iterrows():
            L.append("| " + " | ".join(str(v) for v in r.values) + " |")
        L.append("")
    L.append("**Best per scenario** (rule: within 2 pp of the best worst-flow SLA and reordering ≤ 1 %, then most best-effort):\n")
    L.append("| scenario | best worst-flow SLA % in the grid | best configuration | its best-effort % | configurations within 2 pp |")
    L.append("|---|---|---|---|---|")
    for r in B.itertuples():
        L.append(f"| {r.scenario} | {r.best_worst_flow_sla:.1f} | {r.best_configuration} | {r.best_be:.1f} | {r.candidates} |")
    L.append("\n**Overall ranking** (all 25 configurations):\n")
    L.append("| rank | configuration | worst-case SLA shortfall pp | mean best-effort % | max BE reordering % | disqualified |")
    L.append("|---|---|---|---|---|---|")
    for r in O.itertuples():
        L.append(f"| {r.overall_rank} | {r.configuration} | {r.worst_case_sla_shortfall:.1f} | {r.mean_be:.1f} | {r.max_reorder:.2f} | {'yes' if r.disq else ''} |")
    for m in dict.fromkeys(A.scenario):
        a = A[A.scenario == m].copy()
        a["o"] = a.unit.str.split("|").str[2].map({"O-SP": 0, "O-SPF": 1, "O-WRR": 2, "O-FIFO": 3})
        a["k"] = a.unit.str.split("|").str[0].map({"none": 0, "two": 1, "rfc-shared": 2, "rfc-queue": 3})
        a = a.sort_values(["o", "unit"])
        import pl_testbed_live as Lv
        cell = [c for mm, s, c in Lv.scenarios_for("e2e") if mm == m][0]
        p = Lv.e2e_arm(cell, "rfc-shared", "Q2", "O-SP")["adm2698"]
        L.append(f"\n## {m}\n")
        L.append(f"Mix (voice, gaming, best-effort) {cell.mix}, link {cell.capacity_mbps() * 512 / 576:.1f} Mbit/s payload; bucket per "
                 f"best-effort flow: CIR {p['cir']:.2f} Mbit/s, PIR {p['pir']:.2f} Mbit/s (two-colour: {p['pir']:.2f}). "
                 "**Bold** = the scenario's best; ✓ = within 2 pp of the best worst-flow SLA and reordering ≤ 1 %.\n")
        head = ["configuration"] + [lab for _, lab in MET] + ["BE reordering %", "reps"]
        L.append("| " + " | ".join(head) + " |"); L.append("|" + "---|" * len(head))
        bu = B[B.scenario == m].best_unit.iloc[0] if (B.scenario == m).any() else None
        for _, r in a.iterrows():
            nm = r.configuration + (" ✓" if r.unit in cand.get(m, set()) else "")
            nm = f"**{nm}**" if r.unit == bu else nm
            src = " (= SP)" if "floor never binds" in r.source else ""
            L.append("| " + " | ".join([nm + src] + [fmt(r, k, 1) for k, _ in MET] + [f"{r.be_reordered_ext3_max_pct:.2f}", str(r.reps)]) + " |")
    L.append("\n## How to read this\n")
    L.append("- **worst-flow SLA %**: share of seconds in which the worst voice/gaming flow met its SLA (rate, delay budget, "
             "in-profile loss) — the guarantee. **best-effort %**: best-effort bytes delivered / offered. **starved s %**: "
             "best-effort flow-seconds that got < 10 % of their demand. Objectives are never combined into one score; the rule "
             "ranks by the guarantee first and uses best-effort only among configurations that keep it.")
    L.append("- The bucket is the PCF's knob (CIR ↔ GFBR, PIR ↔ MFBR/MBR). A bucket row winning means *the PCF should set "
             "such rates* in that situation; queues and scheduler are fixed UPF choices.")
    L.append("- Cells marked (= SP): at the moderate load the 10 % floor never binds, so SP + floor behaves as SP; the SP runs are shown.")
    open(os.path.join(ROOT, "results", "E2E_GRID.md"), "w").write("\n".join(L) + "\n")
    print("wrote results/E2E_GRID.md")


def figure(A, B):
    sc = [m for m in SCEN if (A.scenario == m).any()]
    fig, axs = plt.subplots(1, len(sc), figsize=(5.2 * len(sc), 4.6), squeeze=False)
    mk = {"none": "o", "two": "s", "rfc-shared": "^", "rfc-queue": "X"}
    col = {"O-SP": "#1f77b4", "O-SPF": "#ff7f0e", "O-WRR": "#2ca02c", "O-FIFO": "#7f7f7f"}
    for ax, m in zip(axs[0], sc):
        a = A[A.scenario == m]
        for r in a.itertuples():
            k, q, o = r.unit.split("|")
            ax.errorbar(r.sla_worst_flow, r.be_delivered, xerr=[[r.sla_worst_flow - r.sla_worst_flow_min], [r.sla_worst_flow_max - r.sla_worst_flow]],
                        yerr=[[r.be_delivered - r.be_delivered_min], [r.be_delivered_max - r.be_delivered]], fmt=mk[k], ms=7 if q == "Q2" else 5,
                        mfc=col[o] if q == "Q2" else "white", mec=col[o], ecolor=col[o], elinewidth=0.6, capsize=1.5)
        bu = B[B.scenario == m].best_unit.iloc[0]
        b = a[a.unit == bu].iloc[0]
        ax.annotate("best", (b.sla_worst_flow, b.be_delivered), xytext=(8, 8), textcoords="offset points", fontsize=8, arrowprops=dict(arrowstyle="-", lw=0.6))
        ax.set_title(m, fontsize=9); ax.grid(alpha=0.25); ax.tick_params(labelsize=7)
        ax.set_xlabel("worst-flow SLA % (voice/gaming)", fontsize=8); ax.set_ylabel("best-effort delivered %", fontsize=8)
    from matplotlib.lines import Line2D
    h = [Line2D([], [], marker=mk[k], ls="", color="k", mfc="white", label=ADM[k]) for k in mk] + \
        [Line2D([], [], marker="o", ls="", color=col[o], label=ON[o]) for o in col] + \
        [Line2D([], [], marker="o", ls="", color="k", label="filled = FIFO per flow"), Line2D([], [], marker="o", ls="", color="k", mfc="white", label="hollow = FIFO per class")]
    fig.legend(handles=h, loc="lower center", ncol=5, fontsize=7, frameon=False)
    fig.suptitle("End-to-end configurations on the testbed (mean, bars = min–max over 3 reps)", fontsize=10)
    fig.tight_layout(rect=(0, 0.1, 1, 0.95))
    p = os.path.join(ROOT, "results", "figures", "e2e_grid.png")
    fig.savefig(p, dpi=140); plt.close(fig)
    print("wrote", p)


if __name__ == "__main__":
    main()
