#!/usr/bin/env python3
"""
pl_live_analysis.py — tables from the RAW per-second, per-flow testbed data of pl_testbed_live.py, next to the fluid
model run on the SAME inputs (same scenario, same per-rep schedules and phases, same controller code).

Inputs : results/csv/testbed_live_{controllers,colour}.csv (one row per valid run, with raw_dir), and for every run
         results/raw/testbed_live/<run>/{persecond_flows.csv, persecond_tc.csv, decisions.csv, meta.json}
Outputs: results/csv/testbed_live_runs.csv      one row per run: every metric recomputed from persecond_flows.csv
         results/csv/testbed_live_twin.csv      the same metrics from the fluid model on the same inputs
         results/csv/testbed_live_perflow.csv   one row per flow per run (seconds, SLA-ok seconds, starved seconds, loss, delay)
         results/csv/testbed_live_decisions.csv every 5 s decision of every controller run (hardware), with its window stats
         results/TESTBED_LIVE.md                the tables

    python3 pl_live_analysis.py
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import pandas as pd

import pl_colour
import pl_gaps
import pl_sim
from admission import Cell
from admission_env import Pipeline
from pl_config import CFG, ROOT, config_hash, code_version
from pl_metrics import compute, flow_second_ok, weighted_percentile
from test_scheduler_hw import schedules_for, VOICE_MBPS

R = os.path.join(ROOT, "results")
C = os.path.join(R, "csv")
RUN_S = CFG["run_seconds"]
W = CFG["warmup_seconds"]


def records_from_raw(d):
    """persecond_flows.csv -> records in pl_sim.second_record format (the SAME input pl_metrics.compute takes)."""
    f = pd.read_csv(os.path.join(d, "persecond_flows.csv"))
    recs = []
    for tt, g in f.groupby("t"):
        fl, gs, bs = {}, [], []
        for _, r in g.iterrows():
            tx, srv = float(r.offered_mbps), float(r.delivered_mbps)
            red = float(r.red_dropped_mbps) if r.red_dropped_mbps == r.red_dropped_mbps else 0.0
            dl = float(r.delay_mean_ms) if r.delay_mean_ms == r.delay_mean_ms else float("nan")
            fl[r.flow] = dict(tx=tx, srv=srv, drop_a=min(red, tx), drop_q=max(0.0, tx - srv - min(red, tx)), delay=dl,
                              delay_p95=float(r.delay_p95_ms) if r.delay_p95_ms == r.delay_p95_ms else dl)
            if r["class"] == "gaming" and dl == dl and srv > 0:
                gs += [(dl, srv / 2), (float(r.delay_p95_ms), srv / 20)]
            if r["class"] == "be" and dl == dl and srv > 0:
                bs += [(dl, srv / 2), (float(r.delay_p95_ms), srv / 20)]
        be = [x for k, x in fl.items() if k.startswith("nongbr:")]
        recs.append(dict(t=int(tt), pipeline=g.pipeline.iloc[0], flows=fl, be_tx=sum(x["tx"] for x in be), be_srv=sum(x["srv"] for x in be),
                         gaming_delay_samples=gs, be_delay_samples=bs))
    return recs, f


def hw_cell(meta, cell0):
    """the fluid twin's cell: the scenario with the testbed's exact sources (voice 100 kbps, the rep's schedules, on/off
    in phase from t = 0, the generators' duty cycles)."""
    rep = meta["rep"]
    return Cell(**{**cell0.__dict__, "tx": dict(cell0.tx, voice=VOICE_MBPS),
                   "gaming_phases": (0.0,) * cell0.mix[1] if cell0.gaming_source == "onoff" else None,
                   "be_phases": (0.0,) * cell0.mix[2] if cell0.be_source == "onoff" else None,
                   "schedules": schedules_for(cell0, rep, RUN_S + 2) or None,
                   "gaming_onoff_duty": 0.5, "gaming_onoff_period_s": 1.0, "be_onoff_duty": 0.5, "be_onoff_period_s": 2.0})


def twin(meta, ctrl):
    """the controller in closed loop in the fluid model on the hardware run's inputs (pl_sim.run's loop)."""
    cell0 = base_cell(meta)
    cell = cell0 if meta["scenario"].startswith("colour contention") else hw_cell(meta, cell0)
    build = twin_build
    ctrl.reset(cell) if hasattr(ctrl, "reset") else None
    p = ctrl.act(cell, [])
    adm, sc = build(cell, p)
    pipe = Pipeline(cell, adm, seed=meta["rep"], sched=sc)
    lab = plab(p)
    recs, window, used, sw = [], [], [lab], 0
    for tt in range(RUN_S):
        row = pipe.advance(1.0)
        rec = pl_sim.second_record(tt, row, lab)
        recs.append(rec); window.append(rec)
        if (tt + 1) % CFG["decision_period_s"] == 0 and tt + 1 < RUN_S:
            np_ = ctrl.act(cell, window); window = []
            nl = plab(np_)
            if nl != lab:
                adm, sc = build(cell, np_); pipe.set_sched(sc); pipe.set_admission(adm); lab = nl; sw += 1; used.append(nl)
    return recs, sw, used, cell


def base_cell(meta):
    if meta["scenario"].startswith("colour contention"):
        import pl_colour2
        return pl_colour2.contention_cell(0.92 if "tight" in meta["scenario"] else 0.80,
                                          "trace" if "trace" in meta["scenario"] else "constant", meta.get("seed", 0))[0]
    return pl_sim.scenario(meta["scenario"], meta["seed"], "seen")


def twin_build(cell, p):
    if p.get("adm2698"):
        import pl_colour2
        a = p["adm2698"]
        return pl_colour2.bucket(a["kind"], a["cir"], a["pir"]), pl_gaps.build_ext(cell, p)[1]
    return pl_colour.build_colour(cell, p)


def plab(p):
    if p.get("label"):
        return p["label"]
    return pl_colour.label(p) if p.get("adm3") else pl_gaps.label(p)


def summarize(recs, cell, switches):
    met = compute(dict(records=recs, switches=switches, cell=cell))
    pf = pl_gaps.per_flow(recs, {})
    return met, pl_gaps.counts(pf), pf


def mk_ctrl(what, unit, cell=None):
    import pl_testbed_live as L
    import pl_s6
    if what == "controllers":
        return pl_s6.make_ctrl(L.controllers()[unit])
    if what == "colour2698":
        return L.Fixed(L.arm2698(cell, unit, 0.5, 1.0))
    if what in ("contention", "floortrace"):
        k, q, o = unit.split("|")
        return L.Fixed(L.contention_arm(cell, k, q, o))
    if what == "final":
        import set_final_pipeline as F
        return L.Fixed(F.frozen_pipeline(cell))
    arms = {pl_colour.label(p): p for p in [pl_colour.arm_cfg("T0", 1.0)] + [pl_colour.arm_cfg(x, 0.5) for x in
                                                                            ("T1", "T2", "T2-Q2", "T3", "T4", "T4-Q1")]}
    return L.Fixed(arms[unit])


def colour_stats(d, f):
    """best-effort colour shares from the raw per-second data + the excess queue's drops from the tc samples."""
    be = f[(f["class"] == "be") & (f.t >= W)]
    off = be.offered_mbps.sum()
    tc = pd.read_csv(os.path.join(d, "persecond_tc.csv"))
    xq = tc[(tc.kind == "qdisc") & (tc.id == "pfifo 24:")]
    def delta(field):
        s = xq[xq.field == field].sort_values("wall").value.astype(float)
        return float(s.iloc[-1] - s.iloc[0]) if len(s) > 1 else float("nan")
    return dict(hw_excess_share=100.0 * be.excess_mbps.sum() / off if off else float("nan"),
                hw_red_share=100.0 * be.red_dropped_mbps.sum() / off if off else float("nan"),
                hw_excess_queue_sent_pkts=delta("sent_p"), hw_excess_queue_dropped_pkts=delta("drop_p"))


def main():
    runs, twins, pfr, dec = [], [], [], []
    for what in ("controllers", "colour", "colour2698", "contention", "floortrace", "final"):
        path = os.path.join(C, f"testbed_live_{what}.csv")
        if not os.path.exists(path):
            continue
        idx = pd.read_csv(path)
        idx = idx[idx.hw_error.isna()] if "hw_error" in idx else idx
        for _, r in idx.iterrows():
            d = os.path.join(ROOT, r.raw_dir)
            meta = json.load(open(os.path.join(d, "meta.json")))
            recs, f = records_from_raw(d)
            cell0 = base_cell(meta)
            met, cn, pf = summarize(recs, cell0, int(r.n_switches))
            base = dict(campaign=what, traffic_model=meta["scenario"], seed=meta["seed"], feasibility=r.feasibility, unit=r.unit,
                        rep=int(r.rep), raw_dir=r.raw_dir, pipelines_used=r.pipelines_used, n_switches=int(r.n_switches))
            row = dict(base, **met, **cn)
            if what in ("colour", "colour2698", "contention", "floortrace"):
                row.update(colour_stats(d, f))
                import pl_colour2 as _c2
                be = [x for x in pf if x["cls"] == "be" and x["delivered_pct"] is not None]
                if be:
                    import numpy as _np
                    off_ = _np.array([x["offered_mbps"] for x in be]); dl = _np.array([x["delivered_mbps"] for x in be])
                    mm = _c2.water_fill(off_, dl.sum()); att = [a_ / b_ for a_, b_ in zip(dl, mm) if b_ > 1e-9]
                    hv = int(_np.argmax(off_)); mod = [x["delivered_pct"] for j, x in enumerate(be) if j != hv]
                    row.update(be_maxmin_attainment_min=100.0 * min(att) if att else float("nan"),
                               be_worst_modest_flow_delivered=min(mod) if mod else float("nan"))
            runs.append(row)
            for x in pf:
                pfr.append(dict(base, source="hardware", **x))
            dd = pd.read_csv(os.path.join(d, "decisions.csv")) if os.path.exists(os.path.join(d, "decisions.csv")) else pd.DataFrame()
            for _, x in dd.iterrows():
                dec.append(dict(base, source="hardware", **x.to_dict()))
            trecs, tsw, tused, tcell = twin(meta, mk_ctrl(what, r.unit, cell0))
            tmet, tcn, tpf = summarize(trecs, tcell, tsw)
            twins.append(dict(base, n_switches=tsw, pipelines_used=" > ".join(tused), **tmet, **tcn))
            for x in tpf:
                pfr.append(dict(base, source="model", **x))
            print("analysed", r.raw_dir, flush=True)
    if not runs:
        print("no runs yet"); return
    h = config_hash({"analysis": "testbed_live", "n": len(runs)})
    cv = code_version()
    for name, rows in (("testbed_live_runs.csv", runs), ("testbed_live_twin.csv", twins), ("testbed_live_perflow.csv", pfr),
                       ("testbed_live_decisions.csv", dec)):
        df = pd.DataFrame(rows); df["config_hash"] = h
        for k, v in cv.items():
            df[k] = v
        df.to_csv(os.path.join(C, name), index=False)
    report(pd.DataFrame(runs), pd.DataFrame(twins), pd.DataFrame(dec), h)


def N(x, nd=1):
    return "–" if x is None or x != x else f"{x:.{nd}f}"


def report(hw, tw, dec, h):
    L = []
    w = L.append
    w("# Controllers and the colour ablation on the real testbed (script-generated: `scripts/rl/pl_live_analysis.py`)\n")
    w(f"Every number below is recomputed from the raw per-second files `results/raw/testbed_live/<run>/persecond_flows.csv` "
      f"(one row per flow per SENDER second: packets sent / received / lost, offered and delivered Mbps, one-way queueing "
      f"delay mean / p50 / p95 / p99 / max, red and excess Mbps, SLA ok, starved) with the same metric code as the simulator "
      f"(`pl_metrics.compute`). 'model' = the fluid simulator running the same controller on the same inputs (same "
      f"schedules and phases per rep). Derived CSVs: `testbed_live_runs.csv`, `testbed_live_twin.csv`, "
      f"`testbed_live_perflow.csv`, `testbed_live_decisions.csv` (config {h}).\n")
    w("**How it is measured.** Every flow is a sequenced UDP stream from PC2 (packet header = sender second, sequence number, "
      "send time). The UE-side receiver counts packets per sender second, so loss is exact (a packet delayed across a second "
      "boundary still counts for the second it was sent in), and records every packet's one-way delay; the constant clock "
      "offset is removed with the run's minimum one-way delay over all flows, and the model's 1.5 ms floor added (the "
      "model's RTT basis). tc counters (offered packets at N3 per UE, policer colours, qdisc drops and backlog) are sampled "
      "once a second in `persecond_tc.csv` as an independent check.\n")
    cols = [("sla_worst_flow", "worst-flow SLA %"), ("sla_mean_voice", "voice SLA %"), ("sla_mean_gaming", "gaming SLA %"),
            ("be_delivered", "best-effort %"), ("starvation_rate", "starved s %"), ("gaming_delay_p95", "gaming p95 delay ms")]
    for camp, title in (("controllers", "Controllers in closed loop"), ("colour", "Two-colour vs three-colour ablation, earlier chained variant (superseded by RFC 2698 below)"),
                        ("colour2698", "Two-colour vs three-colour ablation (spec A7), RFC 2698 trTCM, O-SP"),
                        ("contention", "Colour-contention scenario (DECISIONS.md D3)"),
                        ("floortrace", "Best-effort floor with bursty (trace) gaming, tight load (DECISIONS.md D11)"), ("final", "The frozen design (≥ 5 reps)")):
        H = hw[hw.campaign == camp]
        if H.empty:
            continue
        T = tw[tw.campaign == camp]
        w(f"## {title}\n")
        w("Each cell: **hardware mean [min, max over reps] / model mean**. Counts are summed over the reps.\n")
        for m in dict.fromkeys(H.traffic_model):
            hm, tm = H[H.traffic_model == m], T[T.traffic_model == m]
            w(f"**{m}** ({hm.feasibility.iloc[0]}, {hm.rep.nunique()} reps)\n")
            head = ["controller / arm"] + [c[1] for c in cols] + ["GBR flows meeting SLA (hw)", "GBR flow-seconds meeting SLA (hw)",
                                                                   "BE flow-seconds starved (hw)", "switches hw / model"]
            if camp in ("colour", "colour2698", "contention", "floortrace"):
                head += ["BE marked excess % (hw)", "BE red % (hw)", "excess-queue drops (hw pkts)"]
            w("| " + " | ".join(head) + " |"); w("|" + "---|" * len(head))
            for u in dict.fromkeys(hm.unit):
                a, b = hm[hm.unit == u], tm[tm.unit == u]
                cells = [u.replace("|", "&#124;")]
                for k, _ in cols:
                    cells.append(f"{N(a[k].mean())} [{N(a[k].min())}, {N(a[k].max())}] / {N(b[k].mean())}")
                cells += [f"{int(a.n_gbr_flows_sla95.sum())} / {int(a.n_gbr_flows.sum())}",
                          f"{int(a.n_gbr_flow_seconds_ok.sum())} / {int(a.n_gbr_flow_seconds.sum())}",
                          f"{int(a.n_be_flow_seconds_starved.sum())} / {int(a.n_be_flow_seconds.sum())}",
                          f"{N(a.n_switches.mean())} / {N(b.n_switches.mean())}"]
                if camp in ("colour", "colour2698", "contention", "floortrace"):
                    cells += [N(a.hw_excess_share.mean()), N(a.hw_red_share.mean()), N(a.hw_excess_queue_dropped_pkts.sum(), 0)]
                w("| " + " | ".join(cells) + " |")
            w("")
        if camp == "controllers" and not dec.empty:
            w("**What the controllers chose on hardware** (share of 5 s decisions per pipeline, all reps; `testbed_live_decisions.csv`):\n")
            D = dec[dec.campaign == "controllers"]
            w("| scenario | controller | pipelines chosen (share of decisions) |"); w("|---|---|---|")
            for (m, u), g in D.groupby(["traffic_model", "unit"], sort=False):
                vc = g.chosen.value_counts(normalize=True)
                w(f"| {m} | {u.replace('|', '&#124;')} | " + "; ".join(f"{k.replace('|', '&#124;')} {100 * v:.0f} %" for k, v in vc.items()) + " |")
            w("")
    w("## Paired differences, rep by rep (same scenario, same rep = same traffic schedule)\n")
    w("B − A per rep on hardware (the three values) and the model's mean B − A. With 3 reps a difference is only called "
      "consistent (bold) when all three reps have the same sign and each is at least 0.5 points.\n")
    pairs = [("colour", "T2@0.5", "T4@0.5", "excess queue vs two-colour at the same admitted volume (spec key comparison)"),
             ("colour", "T2-Q2@0.5", "T4@0.5", "excess queue only (both per-flow green queues)"),
             ("colour", "T3@0.5", "T4-Q1@0.5", "separate excess queue vs excess in the green queue"),
             ("colour", "T1@0.5", "T2@0.5", "admit CIR + PIR vs CIR"),
             ("colour", "T0", "T2@0.5", "two-colour bucket at CIR + PIR vs no bucket"),
             ("floortrace", "none|Q2|O-SP", "none|Q2|O-SPF", "fixed 10 % best-effort floor vs none, bursty gaming (D11)"),
             ("contention", "none|Q2|O-SP", "none|Q2|O-SPF", "fixed 10 % best-effort floor vs none, constant gaming, per-flow queues"),
             ("contention", "none|Q1|O-SP", "none|Q1|O-SPF", "fixed 10 % best-effort floor vs none, constant gaming, one queue per class"),
             ("controllers", "spec simple rule (th=0.2, fl=0.1)", "RL, model-selected", "RL vs the spec simple rule"),
             ("controllers", "SLA-keyed rule (th=0.5, fl=0.1)", "RL, model-selected", "RL vs the SLA-keyed rule"),
             ("controllers", "tuned simple rule (th=0.4, fl=0.05)", "RL, model-selected", "RL vs the tuned simple rule")]
    for camp, A, B, what in pairs:
        H = hw[hw.campaign == camp]; T = tw[tw.campaign == camp]
        if H.empty:
            continue
        w(f"**{what}: {B.replace('|', '&#124;')} − {A.replace('|', '&#124;')}**\n")
        head = ["scenario"] + [f"{lab}: hw reps / model" for k, lab in cols[:1] + cols[3:5]]
        w("| " + " | ".join(head) + " |"); w("|" + "---|" * len(head))
        for m in dict.fromkeys(H.traffic_model):
            cells = [m]
            for k, lab in cols[:1] + cols[3:5]:
                a = H[(H.traffic_model == m) & (H.unit == A)].set_index("rep")[k]; b = H[(H.traffic_model == m) & (H.unit == B)].set_index("rep")[k]
                ta = T[(T.traffic_model == m) & (T.unit == A)][k].mean(); tb = T[(T.traffic_model == m) & (T.unit == B)][k].mean()
                reps = a.index.intersection(b.index)
                dd = [b[r] - a[r] for r in reps]
                same = len(dd) == 3 and (all(x >= 0.5 for x in dd) or all(x <= -0.5 for x in dd))   # same sign AND >= 0.5 pp in every rep
                txt = ", ".join(f"{x:+.1f}" for x in dd)
                cells.append(f"{'**' if same else ''}{txt}{'**' if same else ''} / {tb - ta:+.1f}")
            w("| " + " | ".join(cells) + " |")
        w("")
    w("## Raw files: what each column means\n")
    w("`persecond_flows.csv`: `t` sender second (0-64; the first 5 are warm-up and not scored), `pipeline` active tc tree, "
      "`flow` (voice:i / gaming:i / nongbr:i), `packets_sent` / `packets_received` / `packets_lost` (exact, by sequence number), "
      "`offered_mbps` / `delivered_mbps` (512-byte payloads), `loss_pct`, `delay_*_ms` one-way queueing delay of that "
      "second's packets (clock offset removed, +1.5 ms floor), `n3_offered_pkts` packets of that UE counted at the N3 root "
      "(independent check), `red_dropped_mbps` / `excess_mbps` from the policers, `sla_ok` (voice/gaming: rate, delay and "
      "loss test of `pl_metrics.flow_second_ok`), `starved` (best-effort: < 10 % delivered). `persecond_tc.csv`: every tc "
      "counter once a second (long format). `decisions.csv`: every 5 s decision with the window statistics the controller "
      "saw. `meta.json`: scenario, flows (tunnel, IP, port), source schedules, tc rebuild times, clock offset, validity "
      "checks.\n")
    open(os.path.join(R, "TESTBED_LIVE.md"), "w").write("\n".join(L))
    print("wrote results/TESTBED_LIVE.md")


if __name__ == "__main__":
    main()
