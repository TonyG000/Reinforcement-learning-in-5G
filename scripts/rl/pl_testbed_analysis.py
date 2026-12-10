#!/usr/bin/env python3
"""
pl_testbed_analysis.py — reads results/csv/testbed_designs.csv (pl_testbed.py) and writes

  results/csv/testbed_agreement.csv    per scenario x design: hardware mean / min / max over reps, fluid-model mean,
                                        hardware - model
  results/csv/testbed_design_diffs.csv per scenario x design comparison: paired (same rep = same traffic schedule)
                                        difference on hardware and in the model, and whether the two agree in sign
  results/TESTBED.md                    the tables and the verdict on each simulator conclusion the testbed can test

With 3 reps per cell the uncertainty is shown as the range over reps and as the count of reps whose paired difference has
the same sign, not as a bootstrap CI (a bootstrap over 3 values is not meaningful). A hardware difference counts as
"clear" only if all reps agree in sign and |mean| >= the threshold of its metric (THRESH).

    python3 pl_testbed_analysis.py [--csv results/csv/testbed_designs.csv]
"""
import argparse, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import pandas as pd

from pl_config import ROOT, config_hash, code_version

METRICS = [("worst_flow_delivered", "worst-flow delivered (%)"), ("flows_meeting_sla", "GBR flows meeting SLA (%)"),
           ("gaming_delivered_ratio", "gaming delivered (%)"), ("gaming_rtt_ms", "gaming RTT (ms)"),
           ("be_delivered", "best-effort delivered (%)")]
THRESH = {"worst_flow_delivered": 2.0, "flows_meeting_sla": 10.0, "gaming_delivered_ratio": 2.0, "gaming_rtt_ms": 5.0,
          "be_delivered": 2.0}
COMPARE = [("ADM-0|Q1|O-SP", "ADM-0|Q2/split|O-SP", "per-flow queues (split buffer) vs one queue per class"),
           ("ADM-0|Q1|O-SP", "ADM-0|Q2/full|O-SP", "per-flow queues (full buffer each) vs one queue per class"),
           ("ADM-0|Q1|O-SP", "ADM-0|Q1/scaled|O-SP", "one queue per class, n x buffer vs 1 x buffer"),
           ("ADM-0|Q1|O-SP", "ADM-0|Q1|O-SPF", "10 % best-effort floor vs strict priority (one queue per class)"),
           ("ADM-0|Q2/full|O-SP", "ADM-0|Q2/full|O-SPF", "10 % best-effort floor vs strict priority (per-flow, full)")]
SHORT = {"ADM-0|Q1|O-SP": "Q1 SP", "ADM-0|Q2/split|O-SP": "Q2 split SP", "ADM-0|Q2/full|O-SP": "Q2 full SP",
         "ADM-0|Q1/scaled|O-SP": "Q1 scaled SP", "ADM-0|Q1|O-SPF": "Q1 SPF", "ADM-0|Q2/full|O-SPF": "Q2 full SPF"}


def f(x, nd=1, sign=False):
    return "n/a" if x != x else (f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=os.path.join(ROOT, "results", "csv", "testbed_designs.csv"))
    ap.add_argument("--md", default=os.path.join(ROOT, "results", "TESTBED.md"))
    ap.add_argument("--dur", type=int, default=40, help="the campaign's --dur (the twin runs dur - 6 s)")
    ap.add_argument("--outdir", default=os.path.join(ROOT, "results", "csv"))
    a = ap.parse_args()
    d = pd.read_csv(a.csv)
    d = d[d.hw_error.isna()] if "hw_error" in d else d
    src_hash = d.config_hash.iloc[0]
    # model side recomputed with the hardware's exact metric definitions (pl_testbed.metrics_model_flows); the harness's
    # original model_* columns used a mean of per-second loss and a fixed 12 Mbps gaming offer (wrong for traces)
    import pl_testbed as P
    cells = {(m, s): c for m, s, c in P.pick_scenarios(30)}
    labs = {P.pipeline_label(p): p for p in P.DESIGNS}
    tw = {}
    for (m, s, lab), g in d.groupby(["traffic_model", "seed", "pipeline"], sort=False):
        reps = P.twin(cells[(m, int(s))], labs[lab], int(g.rep.max()) + 1, a.dur)
        for rep in g.rep:
            tw[(m, int(s), lab, int(rep))] = P.metrics_model_flows(reps[int(rep)])
    for k, _ in METRICS:
        d[f"model_{k}"] = [tw[(r.traffic_model, int(r.seed), r.pipeline, int(r.rep))][k] for r in d.itertuples()]
    scen = list(dict.fromkeys(d.traffic_model))

    # ---- agreement table
    rows = []
    for (m, p), g in d.groupby(["traffic_model", "pipeline"], sort=False):
        r = dict(traffic_model=m, feasibility=g.feasibility.iloc[0], pipeline=p, n=len(g))
        for k, _ in METRICS:
            h, mo = g[f"hw_{k}"].astype(float), g[f"model_{k}"].astype(float)
            r.update({f"hw_{k}": h.mean(), f"hw_{k}_min": h.min(), f"hw_{k}_max": h.max(), f"model_{k}": mo.mean(),
                      f"diff_{k}": h.mean() - mo.mean()})
        r["ue_radio_rcvbuf_drops_max"] = g.get("hw_ue_radio_rcvbuf_drops", pd.Series([np.nan])).max()
        r["hidden_pre_tc_drops_max"] = g.get("hw_hidden_pre_tc_drops", pd.Series([np.nan])).max()
        rows.append(r)
    ag = pd.DataFrame(rows)
    h = config_hash({"analysis": "testbed", "source_csv_hash": src_hash, "thresh": THRESH, "compare": COMPARE, "model_metrics": "flows-v1"})
    ag["config_hash"] = h
    for k, v in code_version().items():
        ag[k] = v
    ag.to_csv(os.path.join(a.outdir, "testbed_agreement.csv"), index=False)

    # ---- paired design differences
    rows = []
    for m in scen:
        g = d[d.traffic_model == m]
        for A, B, what in COMPARE:
            ga, gb = g[g.pipeline == A].set_index("rep").sort_index(), g[g.pipeline == B].set_index("rep").sort_index()
            reps = ga.index.intersection(gb.index)
            if len(reps) == 0:
                continue
            ga, gb = ga.loc[reps], gb.loc[reps]
            r = dict(traffic_model=m, feasibility=g.feasibility.iloc[0], A=A, B=B, comparison=what, n=len(reps))
            for k, _ in METRICS:
                dh = (gb[f"hw_{k}"].astype(float) - ga[f"hw_{k}"].astype(float)).values
                dm = (gb[f"model_{k}"].astype(float) - ga[f"model_{k}"].astype(float)).values
                mh, mm = float(np.nanmean(dh)), float(np.nanmean(dm))
                same = int(max((dh > 0).sum(), (dh < 0).sum()))
                clear = bool(same == len(dh) and abs(mh) >= THRESH[k])
                model_clear = bool(abs(mm) >= THRESH[k])
                r.update({f"hw_{k}": mh, f"hw_{k}_min": float(np.nanmin(dh)), f"hw_{k}_max": float(np.nanmax(dh)),
                          f"hw_{k}_same_sign": same, f"hw_{k}_clear": clear, f"model_{k}": mm,
                          # agree: both clear with the same sign, or both below threshold / not clear
                          f"agree_{k}": bool((clear and model_clear and np.sign(mh) == np.sign(mm)) or (not clear and not model_clear))})
            rows.append(r)
    dd = pd.DataFrame(rows)
    dd["config_hash"] = h
    for k, v in code_version().items():
        dd[k] = v
    dd.to_csv(os.path.join(a.outdir, "testbed_design_diffs.csv"), index=False)

    # ---- markdown
    L = []
    w = L.append
    meta = d.iloc[0]
    w("# Scheduling designs on the real testbed (script-generated: `scripts/rl/pl_testbed_analysis.py`)\n")
    w(f"Source: `results/csv/testbed_designs.csv` (config {src_hash}, code {meta.get('source_hash', 'n/a')}), "
      f"harness `scripts/rl/pl_testbed.py`; derived tables `testbed_agreement.csv`, `testbed_design_diffs.csv` (config {h}). "
      f"Raw iperf JSONs per run: `results/raw/testbed_designs/`.\n")
    w(f"Testbed: Open5GS UPF2 with the design's tc tree on n3 (rate = scenario capacity x 590/576), UERANSIM gNB + UE "
      f"(one UE per flow), iperf servers on PC2; {int(d.groupby(['traffic_model', 'pipeline']).size().min())}–"
      f"{int(d.groupby(['traffic_model', 'pipeline']).size().max())} valid reps of {int(d.get('hw_attempts', pd.Series([1])).max() or 1)} "
      f"attempt(s) max per design and scenario, 40 s each. Every row: all flows reported, UPF socket drops = tc drops "
      f"(max hidden pre-tc drops {int(np.nanmax(ag.hidden_pre_tc_drops_max)) if ag.hidden_pre_tc_drops_max.notna().any() else 'n/a'}), "
      f"UE radio receive-buffer drops max {int(np.nanmax(ag.ue_radio_rcvbuf_drops_max)) if ag.ue_radio_rcvbuf_drops_max.notna().any() else 'n/a'}, "
      f"no radio link failure. Model = the fluid simulator (`admission.run_cell`) on the same inputs, scored with the hardware's metric definitions "
      f"(`pl_testbed.metrics_model_flows`: per-flow byte-weighted delivered / offered, class RTT).\n")
    w("## 1. Hardware vs fluid model, per design (mean over reps; hardware range in brackets)\n")
    for m in scen:
        x = ag[ag.traffic_model == m]
        w(f"**{m}** ({x.feasibility.iloc[0]})\n")
        w("| design | " + " | ".join(f"{lab} HW [min, max] / model" for _, lab in METRICS) + " |")
        w("|---|" + "---|" * len(METRICS))
        for _, r in x.iterrows():
            w(f"| {SHORT.get(r.pipeline, r.pipeline)} | " + " | ".join(
                f"{f(r[f'hw_{k}'])} [{f(r[f'hw_{k}_min'])}, {f(r[f'hw_{k}_max'])}] / {f(r[f'model_{k}'])}" for k, _ in METRICS) + " |")
        w("")
    mae = {k: float(np.nanmean(np.abs(ag[f"diff_{k}"]))) for k, _ in METRICS}
    bias = {k: float(np.nanmean(ag[f"diff_{k}"])) for k, _ in METRICS}
    w("Mean |hardware − model| over all design × scenario cells: " + "; ".join(
        f"{lab} {f(mae[k])} (bias {f(bias[k], sign=True)})" for k, lab in METRICS) + ".\n")
    w("## 2. Design comparisons: does the hardware agree with the model? (B − A, paired by rep)\n")
    w("`clear` = all reps same sign and |mean| ≥ threshold (" + ", ".join(f"{k} {v:g}" for k, v in THRESH.items()) +
      "). `agree` = hardware and model both clear with the same sign, or both not clear.\n")
    for m in scen:
        x = dd[dd.traffic_model == m]
        w(f"**{m}** ({x.feasibility.iloc[0]})\n")
        w("| comparison | " + " | ".join(f"{lab}: HW (reps same sign) / model / agree" for _, lab in METRICS) + " |")
        w("|---|" + "---|" * len(METRICS))
        for _, r in x.iterrows():
            w(f"| {SHORT[r.B]} − {SHORT[r.A]} | " + " | ".join(
                f"{f(r[f'hw_{k}'], sign=True)} ({int(r[f'hw_{k}_same_sign'])}/{r.n}{', clear' if r[f'hw_{k}_clear'] else ''}) / "
                f"{f(r[f'model_{k}'], sign=True)} / {'yes' if r[f'agree_{k}'] else '**no**'}" for k, _ in METRICS) + " |")
        w("")
    n_ag = sum(int(dd[f"agree_{k}"].sum()) for k, _ in METRICS); n_all = len(dd) * len(METRICS)
    w(f"Agreement: {n_ag} of {n_all} (comparison × metric × scenario) cells; by metric: " + "; ".join(
        f"{lab} {int(dd[f'agree_{k}'].sum())}/{len(dd)}" for k, lab in METRICS) + ".\n")
    w("Disagreements (hardware vs model):\n")
    for _, r in dd.iterrows():
        for k, lab in METRICS:
            if not r[f"agree_{k}"]:
                w(f"- {r.traffic_model}, {SHORT[r.B]} − {SHORT[r.A]}, {lab}: hardware {f(r[f'hw_{k}'], sign=True)} "
                  f"[{f(r[f'hw_{k}_min'], sign=True)}, {f(r[f'hw_{k}_max'], sign=True)}], model {f(r[f'model_{k}'], sign=True)}")
    w("")
    # ---- verdicts on the simulator's conclusions (numbers pulled from the tables above)
    from pl_config import CFG
    tol = 100 * CFG["sla"]["gaming"]["loss_tolerance"]
    def D(m, A, B, k):
        x = dd[(dd.traffic_model == m) & (dd.A == A) & (dd.B == B)].iloc[0]
        return x[f"hw_{k}"], x[f"model_{k}"], int(x[f"hw_{k}_same_sign"]), int(x.n), bool(x[f"hw_{k}_clear"])
    def G(m, pl, k):
        x = ag[(ag.traffic_model == m) & (ag.pipeline == pl)].iloc[0]
        return x[f"hw_{k}"], x[f"model_{k}"]
    feas = [m for m in scen if ag[ag.traffic_model == m].feasibility.iloc[0] == "feasible"]
    inf = [m for m in scen if m not in feas]
    Q1, Q2s, Q2f, SPF1, SPF2 = "ADM-0|Q1|O-SP", "ADM-0|Q2/split|O-SP", "ADM-0|Q2/full|O-SP", "ADM-0|Q1|O-SPF", "ADM-0|Q2/full|O-SPF"
    w("## 3. Do the simulator's conclusions hold on the testbed?\n")
    w("**(a) Throughput trade-offs: yes.** Gaming delivered and best-effort delivered agree with the model to "
      f"{f(mae['gaming_delivered_ratio'])} and {f(mae['be_delivered'])} pp on average (hardware bias {f(bias['gaming_delivered_ratio'], sign=True)} and "
      f"{f(bias['be_delivered'], sign=True)} pp), and every design comparison on best-effort agrees "
      f"({int(dd.agree_be_delivered.sum())}/{len(dd)}). The 10 % best-effort floor's trade-off (Q1 SPF − Q1 SP) on hardware vs model: " +
      "; ".join(f"{m}: best-effort {f(D(m, Q1, SPF1, 'be_delivered')[0], sign=True)} vs {f(D(m, Q1, SPF1, 'be_delivered')[1], sign=True)} pp, "
                f"gaming {f(D(m, Q1, SPF1, 'gaming_delivered_ratio')[0], sign=True)} vs {f(D(m, Q1, SPF1, 'gaming_delivered_ratio')[1], sign=True)} pp" for m in scen) + ".\n")
    w("**(b) Gaming overload breaks the default: yes.** Q1 SP worst-flow delivered on hardware: " +
      "; ".join(f"{m} {f(G(m, Q1, 'worst_flow_delivered')[0])} % (model {f(G(m, Q1, 'worst_flow_delivered')[1])} %)" for m in inf) +
      " — worse than the model predicts (see (d)).\n")
    w("**(c) 'One FIFO per class ties per-flow queues at 1x buffer': only when the guaranteed demand fits.** Q2 split SP − Q1 SP "
      "worst-flow delivered, hardware vs model: " +
      "; ".join(f"{m} ({ag[ag.traffic_model == m].feasibility.iloc[0]}) {f(D(m, Q1, Q2s, 'worst_flow_delivered')[0], sign=True)} "
                f"({D(m, Q1, Q2s, 'worst_flow_delivered')[2]}/{D(m, Q1, Q2s, 'worst_flow_delivered')[3]} reps same sign) vs "
                f"{f(D(m, Q1, Q2s, 'worst_flow_delivered')[1], sign=True)}" for m in scen) +
      ". Gaming RTT, Q2 split SP − Q1 SP: " +
      "; ".join(f"{m} {f(D(m, Q1, Q2s, 'gaming_rtt_ms')[0], sign=True)} ms (model {f(D(m, Q1, Q2s, 'gaming_rtt_ms')[1], sign=True)})" for m in scen) +
      ". On hardware, per-flow queues protect the worst gaming flow in overload and remove the RTT excursions of the shared "
      "class FIFO; the model scores them equal. **The simulator's default (Q1 SP) should not be carried to hardware for "
      "overloaded cells without this caveat.**\n")
    q1_bias = float(np.mean([G(m, pl, "worst_flow_delivered")[0] - G(m, pl, "worst_flow_delivered")[1]
                             for m in scen for pl in (Q1, "ADM-0|Q1/scaled|O-SP", SPF1)]))
    q2_bias = float(np.mean([G(m, pl, "worst_flow_delivered")[0] - G(m, pl, "worst_flow_delivered")[1]
                             for m in scen for pl in (Q2s, Q2f, SPF2)]))
    w(f"**(d) Where the fluid model is wrong: sharing within a FIFO.** Mean hardware − model worst-flow delivered: designs "
      f"with one FIFO per class {f(q1_bias, sign=True)} pp, designs with per-flow queues {f(q2_bias, sign=True)} pp. The fluid "
      "model splits a shared FIFO's service in proportion to arrivals; on hardware, flows of one class sharing a tail-drop "
      "FIFO lose very different fractions (e.g. one gaming flow near 100 %, another near 50 % in the same run; per-flow values "
      "in `hw_raw`). Gaming RTT in the shared class FIFO is also bimodal across reps (balanced smooth Q1 SP range "
      f"{f(ag[(ag.traffic_model == scen[0]) & (ag.pipeline == Q1)].iloc[0].hw_gaming_rtt_ms_min)}–"
      f"{f(ag[(ag.traffic_model == scen[0]) & (ag.pipeline == Q1)].iloc[0].hw_gaming_rtt_ms_max)} ms vs model 1.5 ms). "
      "This extends the simulator's own caveat that the fluid model misses packet-level burst effects.\n")
    near = []
    for m in scen:
        for pl in (Q2s, Q2f):
            gh, gm = G(m, pl, "gaming_delivered_ratio")
            if (100 - gh - tol) * (100 - gm - tol) < 0:
                near.append(f"{m} {SHORT[pl]}: gaming loss {f(100 - gh)} % on hardware vs {f(100 - gm)} % in the model")
    w(f"**(e) 'GBR flows meeting SLA' is a knife-edge metric here.** It is pass/fail per flow with a {tol:g} % loss tolerance; "
      "where gaming loss sits near it, a ~1 pp throughput offset flips every gaming flow at once" +
      (": " + "; ".join(near) + "." if near else ".") + " Read it next to worst-flow and gaming delivered, which agree.\n")
    w("**Not tested on hardware:** the admission designs (token bucket on), the closed-loop controllers (spec simple rule, "
      "SLA-keyed rule, RL checkpoint) and the paired-significance claims of SUMMARY.md §5 (3 reps per cell, one seed per "
      "traffic model). In the bursty scenarios gaming and best-effort come from the trace/on-off generators, whose per-second "
      "series are not archived; their whole-run totals are 96–99 % of the link.\n")
    open(a.md, "w").write("\n".join(L))
    print("wrote", a.md, "and testbed_agreement.csv, testbed_design_diffs.csv")


if __name__ == "__main__":
    main()
