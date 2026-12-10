#!/usr/bin/env python3
"""
pl_verdicts.py — the paired tests and the pre-registered verdicts of Sections A and D, computed from the CSVs (nothing
hand-typed). Effect-size rule (user): simulator — a difference counts only if |mean| >= 2 pp AND its 95 % paired
bootstrap CI excludes 0; hardware — only if every rep has the same sign and |value| >= 0.5 pp. Both objectives (SLA,
best-effort) are always reported separately; every comparison is split by regime (light / near-capacity / overload)
or load level.

Outputs (results/csv/): colour_rfc2698_tests.csv, colour_contention_tests.csv, colour_hw_tests.csv, admission_tests.csv,
freeze_decision.json (the D4 rule applied), plus a printed summary.

    python3 pl_verdicts.py
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import pandas as pd

from pl_config import ROOT
from pl_stats import paired

C = os.path.join(ROOT, "results", "csv")
EFF_SIM, EFF_HW = 2.0, 0.5
REORDER_X = 1.0                                   # DECISIONS.md D2: % of a BE flow's packets reordered with extent >= 3
METRICS = [("sla_worst_flow", "worst-flow SLA"), ("sla_mean_gaming", "gaming SLA"), ("be_delivered", "best-effort delivered"),
           ("starvation_rate", "starved seconds"), ("be_maxmin_attainment_min", "BE max-min attainment"),
           ("be_worst_modest_flow_delivered", "worst modest BE flow")]


def rd(name):
    p = os.path.join(C, name)
    return pd.read_csv(p, float_precision="round_trip") if os.path.exists(p) else None


def sim_test(a, b, k):
    """paired B - A; -> dict(mean, lo, hi, passes)."""
    ok = a[k].notna().values & b[k].notna().values
    if ok.sum() < 3:
        return dict(mean=np.nan, lo=np.nan, hi=np.nan, passes=False)
    m, lo, hi, _ = paired(a[k].values[ok], b[k].values[ok])
    return dict(mean=m, lo=lo, hi=hi, passes=bool(abs(m) >= EFF_SIM and (lo > 0 or hi < 0)))


def mbps(g, col):
    x = g[col].dropna()
    return f"{x.median():.2f} [{x.min():.2f}, {x.max():.2f}]" if len(x) else "–"


def colour_rfc2698():
    d = rd("colour_rfc2698.csv")
    if d is None:
        return None
    key = ["traffic_model", "seed", "seen_or_unseen"]
    rows = []
    for (cf, pf) in sorted({(r.cir_frac, r.pir_frac) for r in d[d.arm != "T0"].itertuples()}):
        lab = lambda a: "T0" if a == "T0" else f"{a}@{cf:g}/{pf:g}"
        for sp in ("seen", "unseen"):
            for rg in ("light", "near-capacity", "overload", "ALL"):
                sub = d[(d.seen_or_unseen == sp) & ((d.regime == rg) if rg != "ALL" else True)]
                for A, B, what in (("T1", "T2", "admit up to PIR instead of CIR (both two-colour)"), ("T2", "T4", "excess queue vs two-colour at the same admitted volume (spec key)"),
                                   ("T2-Q2", "T4", "excess queue only (both per-flow queues)"), ("T3", "T4-Q1", "separate excess queue vs marking only"),
                                   ("T0", "T2", "two-colour at PIR vs no bucket")):
                    a = sub[sub.pipeline == lab(A)].set_index(key).sort_index(); b = sub[sub.pipeline == lab(B)].set_index(key).sort_index()
                    idx = a.index.intersection(b.index); a, b = a.loc[idx], b.loc[idx]
                    if not len(a):
                        continue
                    r = dict(set=sp, regime=rg, comparison=f"{B} − {A}", what=what, n=len(a),
                             cir_mbps_B=mbps(b, "cir_mbps"), pir_mbps_B=mbps(b, "pir_mbps"), cir_mbps_A=mbps(a, "cir_mbps"), pir_mbps_A=mbps(a, "pir_mbps"),
                             cbs_bytes_B=mbps(b, "cbs_bytes"), pbs_bytes_B=mbps(b, "pbs_bytes"))
                    for k, _ in METRICS[:5]:
                        t = sim_test(a, b, k)
                        r.update({f"{k}_diff": t["mean"], f"{k}_lo": t["lo"], f"{k}_hi": t["hi"], f"{k}_passes": t["passes"]})
                    r["reorder_proxy_B_max"] = float(b.reorder_proxy_max.max())
                    rows.append(r)
    t = pd.DataFrame(rows)
    t.to_csv(os.path.join(C, "colour_rfc2698_tests.csv"), index=False)
    return t


def contention():
    d = rd("colour_contention.csv")
    if d is None:
        return None
    rows = []
    for ld in sorted(d.load.unique()):
        for gs in ("constant", "trace"):
            for q in ("Q1", "Q2"):
                for o in ("O-SP", "O-SPF"):
                    sub = d[(d.load == ld) & (d.gaming_shape == gs) & (d.queue == q) & (d.outer == o)]
                    for A, B in (("two", "rfc-queue"), ("two", "rfc-shared"), ("none", "two")):
                        a = sub[sub.bucket == A].set_index("seed").sort_index(); b = sub[sub.bucket == B].set_index("seed").sort_index()
                        r = dict(load=ld, gaming_shape=gs, queue=q, outer=o, comparison=f"{B} − {A}", n=len(a),
                                 cir_mbps_B=mbps(b, "cir_mbps"), pir_mbps_B=mbps(b, "pir_mbps"))
                        for k, _ in METRICS:
                            t = sim_test(a, b, k)
                            r.update({f"{k}_diff": t["mean"], f"{k}_lo": t["lo"], f"{k}_hi": t["hi"], f"{k}_passes": t["passes"]})
                        r["reorder_proxy_B_max"] = float(b.reorder_proxy_max.max())
                        rows.append(r)
    t = pd.DataFrame(rows)
    t.to_csv(os.path.join(C, "colour_contention_tests.csv"), index=False)
    return t


def hw_reorder_and_tests():
    """hardware: exact reordering per best-effort flow for every excess-queue run, and rep-by-rep T4 − T2 differences."""
    runs = rd("testbed_live_contention.csv"); runs2 = rd("testbed_live_colour2698.csv")
    out, reo = [], []
    for camp, R in (("contention", runs), ("colour2698", runs2)):
        if R is None:
            continue
        R = R[R.hw_error.isna()] if "hw_error" in R else R
        for _, r in R.iterrows():
            f = os.path.join(ROOT, r.raw_dir, "persecond_flows.csv")
            if not os.path.exists(f):
                continue
            x = pd.read_csv(f)
            x = x[(x.t >= 5) & (x["class"] == "be")]
            if "packets_reordered_ext3" not in x:
                continue
            g = x.groupby("flow").agg(rx=("packets_received", "sum"), r3=("packets_reordered_ext3", "sum"), r1=("packets_reordered", "sum"))
            g = g[g.rx > 0]
            reo.append(dict(campaign=camp, scenario=r.traffic_model, unit=r.unit, rep=int(r.rep),
                            reordered_ext3_max_pct=float(100 * (g.r3 / g.rx).max()) if len(g) else 0.0,
                            reordered_any_max_pct=float(100 * (g.r1 / g.rx).max()) if len(g) else 0.0))
    reo = pd.DataFrame(reo)
    if len(reo):
        reo.to_csv(os.path.join(C, "colour_hw_reordering.csv"), index=False)
    lr = rd("testbed_live_runs.csv")
    if lr is not None:
        for camp, pairs in (("contention", [(f"two|{q}|{o}", f"rfc-queue|{q}|{o}") for q in ("Q1", "Q2") for o in ("O-SP", "O-SPF")]
                             + [(f"none|{q}|O-SP", f"none|{q}|O-SPF") for q in ("Q1", "Q2")]),
                            ("floortrace", [("none|Q2|O-SP", "none|Q2|O-SPF")]),
                            ("colour2698", [("T2", "T4"), ("T2-Q2", "T4"), ("T3", "T4-Q1"), ("T1", "T2"), ("T0", "T2")])):
            H = lr[lr.campaign == camp]
            for m in dict.fromkeys(H.traffic_model):
                for A, B in pairs:
                    a = H[(H.traffic_model == m) & (H.unit == A)].set_index("rep"); b = H[(H.traffic_model == m) & (H.unit == B)].set_index("rep")
                    reps = a.index.intersection(b.index)
                    if not len(reps):
                        continue
                    r = dict(campaign=camp, scenario=m, comparison=f"{B} − {A}", reps=len(reps))
                    for k, _ in METRICS:
                        if k not in H:
                            continue
                        dd = [float(b.loc[x, k] - a.loc[x, k]) for x in reps]
                        r[f"{k}_reps"] = ", ".join(f"{v:+.1f}" for v in dd)
                        r[f"{k}_passes"] = bool(len(dd) >= 3 and (all(v >= EFF_HW for v in dd) or all(v <= -EFF_HW for v in dd)))
                    out.append(r)
    t = pd.DataFrame(out)
    if len(t):
        t.to_csv(os.path.join(C, "colour_hw_tests.csv"), index=False)
    return t, reo


def freeze(ab, ct, hwt, reo):
    """D4: the excess queue enters the frozen design only if (1) BE gain vs two-colour at the same admitted volume passes the
    rule, (2) in the contention scenario no SLA loss AND a gain in SLA or fairness passes, (3) reordering <= X."""
    c1 = bool(ab is not None and (ab[(ab.comparison == "T4 − T2") | (ab.comparison == "T4 − T2-Q2")]
                                  .pipe(lambda x: ((x.be_delivered_passes) & (x.be_delivered_diff > 0)).any())))
    if ct is not None:
        k = ct[ct.comparison == "rfc-queue − two"]
        sla_loss = bool(((k.sla_worst_flow_passes) & (k.sla_worst_flow_diff < 0)).any())
        gain = bool((((k.sla_worst_flow_passes) & (k.sla_worst_flow_diff > 0)) | ((k.be_maxmin_attainment_min_passes) & (k.be_maxmin_attainment_min_diff > 0))).any())
        fair_loss = bool(((k.be_maxmin_attainment_min_passes) & (k.be_maxmin_attainment_min_diff < 0)).any())
    else:
        sla_loss, gain, fair_loss = False, False, False
    c2 = gain and not sla_loss
    if reo is not None and len(reo):
        xq = reo[reo.unit.str.contains("rfc-queue|T4", regex=True)]
        r_max = float(xq.reordered_ext3_max_pct.max()) if len(xq) else float("nan")
        c3 = bool(r_max <= REORDER_X)
        src = "hardware (exact, sequence numbers)"
    else:
        r_max = float(ct[ct.comparison == "rfc-queue − two"].reorder_proxy_B_max.max()) if ct is not None else float("nan")
        c3 = bool(r_max <= REORDER_X)
        src = "simulator upper-bound proxy (hardware not available) -> provisional"
    dec = dict(test1_best_effort_gain=c1, test2_contention_gain_without_sla_loss=c2, test2_detail=dict(sla_loss=sla_loss, sla_or_fairness_gain=gain,
               fairness_loss_somewhere=fair_loss), test3_reordering_ok=c3, reordering_max_pct_ext3=r_max, reordering_source=src,
               threshold_pct=REORDER_X, excess_queue_in_frozen_design=bool(c1 and c2 and c3))
    json.dump(dec, open(os.path.join(C, "freeze_decision.json"), "w"), indent=1)
    return dec


def pressure_map(d):
    """Aly's definition (report/admission_conclusions.md): gaming is PRESSURED when its share of the link under the
    scheduler is below its mean demand. RR3: max-min water-fill of the app-layer link over the three class demands (equal
    weights). SP: gaming is served right after voice, so it is pressured iff voice + gaming mean demand > link."""
    from pl_sim import scenario
    from pl_colour2 import water_fill
    from admission import ENCAP
    out = {}
    for (m, s, sp) in d[["traffic_model", "seed", "seen_or_unseen"]].drop_duplicates().itertuples(index=False):
        c = scenario(m, int(s), sp)
        off = c.average_offered(); C = c.capacity_mbps() * ENCAP
        dem = [off["voice"], off["gaming"], off["nongbr"]]
        share = water_fill(dem, C)
        out[(m, int(s), sp)] = dict(RR3=bool(share[1] < 0.99 * dem[1]), SP=bool(dem[0] + dem[1] > C))
    return out


def admission():
    d = rd("admission_check.csv")
    if d is None:
        return None
    key = ["traffic_model", "seed", "seen_or_unseen"]
    pm = pressure_map(d)
    rows = []
    for sn in ("RR3", "SP"):
        D = d[d.scheduler == sn].copy()
        D["pressured"] = [pm[(m, int(s), sp)][sn] for m, s, sp in zip(D.traffic_model, D.seed, D.seen_or_unseen)]
        strata = {
            "(a) gaming not pressured (its scheduler share >= its demand)": ~D.pressured,
            "(b) gaming pressured + best-effort bursty": D.pressured & D.be_bursty,
            "(c) gaming pressured + gaming bursty": D.pressured & D.gaming_bursty,
            "(d) gaming-heavy + bursty gaming (model 'gaming-heavy, bursty')": D.traffic_model == "gaming-heavy, bursty",
            "light regime": D.regime == "light", "near-capacity regime": D.regime == "near-capacity", "overload regime": D.regime == "overload",
            "feasible": D.feasibility == "feasible", "infeasible": D.feasibility == "infeasible"}
        for sname, mask in strata.items():
            S = D[mask]
            if not len(S):
                continue
            base = S[S.admission == "none"].set_index(key).sort_index()
            for kind in ("police", "shape"):
                for f in sorted(S[S.admission == kind].cir_frac.dropna().unique()):
                    b = S[(S.admission == kind) & (S.cir_frac == f)].set_index(key).sort_index().loc[base.index]
                    r = dict(scheduler=sn, stratum=sname, arm=f"{kind} CIR={f:g}×residual", n=len(b), cir_mbps=mbps(b, "cir_mbps"),
                             cbs_bytes=mbps(b, "cbs_bytes"), comparison="arm − no bucket")
                    for k, _ in METRICS[:4]:
                        t = sim_test(base, b, k)
                        r.update({f"{k}_diff": t["mean"], f"{k}_lo": t["lo"], f"{k}_hi": t["hi"], f"{k}_passes": t["passes"]})
                    for k in ("sla_worst_flow", "be_delivered", "starvation_rate"):
                        r[f"{k}_level"] = float(b[k].mean())
                    rows.append(r)
            for f in sorted(S[S.admission == "shape"].cir_frac.dropna().unique()):      # (b) shape vs police at the same CIR
                a = S[(S.admission == "police") & (S.cir_frac == f)].set_index(key).sort_index()
                b = S[(S.admission == "shape") & (S.cir_frac == f)].set_index(key).sort_index().loc[a.index]
                r = dict(scheduler=sn, stratum=sname, arm=f"shape − police at CIR={f:g}×residual", n=len(b), cir_mbps=mbps(b, "cir_mbps"),
                         comparison="shape − police")
                for k, _ in METRICS[:4]:
                    t = sim_test(a, b, k)
                    r.update({f"{k}_diff": t["mean"], f"{k}_lo": t["lo"], f"{k}_hi": t["hi"], f"{k}_passes": t["passes"]})
                rows.append(r)
            r = dict(scheduler=sn, stratum=sname, arm="no bucket", n=len(base), comparison="level")
            for k in ("sla_worst_flow", "be_delivered", "starvation_rate"):
                r[f"{k}_level"] = float(base[k].mean())
            rows.append(r)
            # Aly's oracle rule, on stratum means: arms within 2 pp of the best worst-flow SLA, then the most best-effort
            arms = S.assign(arm=S.admission + S.cir_frac.fillna(0).map(lambda f: "" if f == 0 else f" CIR={f:g}×residual"))
            mean = arms.groupby("arm")[["sla_worst_flow", "be_delivered", "starvation_rate", "cir_mbps"]].agg(
                {"sla_worst_flow": "mean", "be_delivered": "mean", "starvation_rate": "mean", "cir_mbps": "median"})
            best = mean.sla_worst_flow.max()
            pick = mean[mean.sla_worst_flow >= best - 2.0].sort_values("be_delivered", ascending=False).index[0]
            rows.append(dict(scheduler=sn, stratum=sname, arm=f"ORACLE PICK: {pick}", n=len(base), comparison="oracle",
                             cir_mbps=f"{mean.loc[pick, 'cir_mbps']:.2f}" if mean.loc[pick, 'cir_mbps'] == mean.loc[pick, 'cir_mbps'] else "–",
                             sla_worst_flow_level=float(mean.loc[pick, "sla_worst_flow"]), be_delivered_level=float(mean.loc[pick, "be_delivered"]),
                             starvation_rate_level=float(mean.loc[pick, "starvation_rate"]), best_worst_flow=float(best)))
    t = pd.DataFrame(rows)
    t.to_csv(os.path.join(C, "admission_tests.csv"), index=False)
    return t


def main():
    ab = colour_rfc2698(); ct = contention(); hwt, reo = hw_reorder_and_tests(); ad = admission()
    dec = freeze(ab, ct, hwt, reo if len(reo) else None)
    print(json.dumps(dec, indent=1))


if __name__ == "__main__":
    main()
