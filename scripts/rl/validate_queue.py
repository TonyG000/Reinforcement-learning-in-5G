#!/usr/bin/env python3
"""
validate_queue.py — validates the fluid HTB queue model (htb_queue.py) against
measured testbed delay/throughput/loss (NEXT_PHASE_TODO item B12: "validated
against the testbed's measured delays before any Phase 2 training. That
validation is reported as its own figure.").

Two modes:

  (default) Replay every (scenario, policy) record of a testbed_results.json
  tree through the queue model with the SAME offered load / link rate / applied
  best-effort MBR the testbed used, and compare modelled vs measured per-class
  delay, throughput and loss. Writes figures/fig_queue_validation.png and
  figures/queue_validation.json (RMSE table + per-record detail).

  --sweep A   Runs the queue model over sweeps.sweep_points("A") under three
  constant best-effort actions (static=1.0, heuristic=0.70, rl=0.10) so the
  figure/console output shows the queue model's own prediction: static breaks
  the gaming guarantee (and its 50 ms PDB) once rho > 1, which the pre-HTB
  legacy calibration did not predict (NEXT_PHASE_TODO finding 2). No testbed
  data needed for this mode.

⚠️  TC PROFILE IS AN ASSUMPTION. sla_compare_testbed/testbed_results.json (30
    Jun 2026) was collected on the testbed's n3 HTB hierarchy, but which exact
    rate/limit values were live at that time has NOT been confirmed against a
    run log. `--tc-profile june` (GBR rate 1mbit / pfifo 16) is the profile the
    73 ms starved-GBR anchor in that file is consistent with; `current` (4mbit
    / 128) is what testbed_eval.set_tc configures today. Every figure and JSON
    output states which profile was assumed. The DEFINITIVE validation is the
    upcoming controllability re-measurement (NEXT_PHASE_TODO B7a) on the
    CURRENT testbed, using the per-class tc counters testbed_eval.tc_stats now
    records (gbr_/be_ prefixed fields).

⚠️  CONFOUNDERS (plan §1.3, §2). The model treats N3 as the only bottleneck and
    scores delay over ALL arrivals; the testbed also loses packets before N3
    (UPF QER shaping) and after N3 (the emulated radio), and its reported delay
    is over DELIVERED packets only (survivorship bias — a heavily-dropped flow
    can show an artificially LOW delay). Expect the model to over-predict
    best-effort delay in particular, since most of a BE flood is shaped or
    dropped before it ever reaches the n3 queue. Read delay next to loss and
    throughput, never alone, per plan §2.
"""
from __future__ import annotations
import argparse, glob, json, math, os, sys

sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from htb_queue import HtbQueue, HtbConfig, preset as htb_preset
from rr_queue import RrQueue, RrConfig
import sweeps

CLASSES = ("voice", "gaming", "nongbr")
PDB_MS = {"voice": 100.0, "gaming": 50.0}
# GTP-U encapsulation: the testbed sends 512 B of application payload inside a
# 576 B packet on n3, and the tc rate limits the ENCAPSULATED (wire) bytes. The
# measured throughputs are application-layer (iperf3 goodput), so arrivals are
# converted app -> wire before the queue sees them, and served rates are
# converted wire -> app before comparison. Same constant testbed_eval.py uses.
ENCAP = 512.0 / 576.0
COLORS = {"measured": "#9e9e9e", "modelled": "#8e44ad"}

plt.rcParams.update({"font.size": 11, "axes.titlesize": 12, "axes.labelsize": 10,
                     "xtick.labelsize": 8, "ytick.labelsize": 9, "legend.fontsize": 9,
                     "figure.dpi": 150})


def _profile_cfg(args, link_mbps: float) -> HtbConfig:
    cfg = htb_preset(args.tc_profile, link_mbps=link_mbps)
    if args.gbr_rate is not None:
        cfg.rate_mbps["gbr"] = args.gbr_rate
    if args.be_rate is not None:
        cfg.rate_mbps["be"] = args.be_rate
    if args.gbr_limit is not None:
        cfg.limit_pkts["gbr"] = args.gbr_limit
    if args.be_limit is not None:
        cfg.limit_pkts["be"] = args.be_limit
    if args.pkt_bytes is not None:
        cfg.pkt_bytes = args.pkt_bytes
    return cfg


def load_results(base: str) -> dict:
    paths = set(glob.glob(os.path.join(base, "**", "testbed_results.json"), recursive=True))
    if os.path.exists(os.path.join(base, "testbed_results.json")):
        paths.add(os.path.join(base, "testbed_results.json"))
    if not paths:
        sys.exit(f"no testbed_results.json under {base}")
    merged = {}
    for p in sorted(paths):
        for sc, byp in json.load(open(p)).items():
            merged.setdefault(sc, {}).update(byp)
    def _sort_key(sc):
        # numeric scenario labels ("1".."7", the old 7-scenario campaigns) sort
        # numerically; sweep labels ("A_1", "A_1.2", "A_1.4", ...) sort as strings.
        try:
            return (0, int(sc))
        except ValueError:
            return (1, sc)
    return dict(sorted(merged.items(), key=lambda kv: _sort_key(kv[0])))


def _steady_state(cfg, demand: dict, seconds: int) -> dict:
    """Run the queue model matching `cfg` (HtbConfig -> strict2, RrConfig -> rr3/rr3fifo)."""
    q = RrQueue(cfg) if isinstance(cfg, RrConfig) else HtbQueue(cfg)
    r = None
    for _ in range(max(1, seconds)):
        r = q.step(demand)
    return r["flows"]


def _design_of(rec: dict, args) -> str:
    if args.queue != "auto":
        return args.queue
    return ((rec.get("manifest") or {}).get("queue") or {}).get("design") or "strict2"


def _rr_cfg(rec: dict, design: str, link_mbps: float, args) -> RrConfig:
    q = (rec.get("manifest") or {}).get("queue") or {}
    w = q.get("weights") or {"voice": 1.0, "gaming": 1.0, "be": 1.0}
    lim = q.get("limits_total_pkts") or {"voice": 128, "gaming": 128, "be": 1500}
    cfg = RrConfig(link_mbps=link_mbps, weight={k: float(w[k]) for k in ("voice", "gaming", "be")},
                   limit_pkts={k: int(lim[k]) for k in ("voice", "gaming", "be")},
                   within="fifo" if design == "rr3fifo" else "rr")
    if args.pkt_bytes is not None:
        cfg.pkt_bytes = args.pkt_bytes
    return cfg


def _measured_per_flow(rec: dict, cls: str) -> list:
    """Per-flow (per-UE) measured throughput/loss averaged over reps, index order."""
    acc = {}
    for ex in rec.get("per_rep_extras") or []:
        for row in (ex.get("per_ue") or {}).get(cls, []):
            a = acc.setdefault(int(row["idx"]), {"thr": [], "loss": []})
            a["thr"].append(row["thr_mbps"]); a["loss"].append(row["loss_frac"])
    return [dict(idx=i, thr_mbps=float(np.mean(v["thr"])), loss_frac=float(np.mean(v["loss"])))
            for i, v in sorted(acc.items())]


def run_validation(args) -> dict:
    data = load_results(args.results)
    rows = []           # one per (scenario, policy, class)
    flow_rows = []      # one per individual flow, only where a class's flows send different rates
    skipped = []
    designs = set()
    for sc, byp in data.items():
        for pol, rec in byp.items():
            off = rec.get("offered", {})
            tc = rec.get("tc", {})
            link_mbps = tc.get("rate_bps", 0) / 1e6
            red = rec.get("applied_reduction")
            if link_mbps <= 0:
                skipped.append((sc, pol, "no tc.rate_bps")); continue
            if red is None or (isinstance(red, float) and red != red):
                if pol == "static":
                    red = 1.0   # static never throttles: the policy server always answers 1.0,
                                # a missing log line does not change what was enforced
                else:
                    skipped.append((sc, pol, "applied_reduction is NaN/missing")); continue
            design = _design_of(rec, args)
            designs.add(design)
            # UE count per class: `offered` is AGGREGATE across UEs, but the MBR
            # ceilings below are PER-UE, so they must be scaled up to match.
            counts = {c: max(1, int(off.get(c, {}).get("n", 1) or 1)) for c in CLASSES}
            offered = {c: off.get(c, {}).get("total_mbps", 0.0) for c in CLASSES}
            per_ue = {c: list(off.get(c, {}).get("per_ue_list_mbps") or [offered[c] / counts[c]] * counts[c])
                      for c in CLASSES}
            # BE MBR actually enforced at measurement time. `--be-mbr` overrides
            # everything else (use it when the live subscriber DB was provisioned
            # by hand and diverges from the sweep generator's theoretical value,
            # e.g. after a headroom correction). Otherwise prefer the run's own
            # manifest.be_mbr_mbps (what sweeps.py computed for that point) over
            # the old scenario-campaign convention (applied_reduction * 40).
            manifest_be_mbr = rec.get("manifest", {}).get("be_mbr_mbps")
            if args.be_mbr is not None:
                be_mbr = red * args.be_mbr        # override is the CEILING; red still applies
            elif manifest_be_mbr is not None:
                be_mbr = red * manifest_be_mbr
            else:
                be_mbr = red * sweeps.B_TOTAL_BE_MBPS
            cap_per_ue = {"voice": sweeps.MBR_FIXED["voice"], "gaming": sweeps.MBR_FIXED["gaming"], "nongbr": be_mbr}
            # app-layer demand per UE (what each source sends, after its own MBR shaping)
            demand_app = {c: [min(r_, cap_per_ue[c]) for r_ in per_ue[c]] for c in CLASSES}
            if design == "strict2":
                # the queue works in wire bytes: the tc rate limits encapsulated traffic.
                # strict2 has one shared queue per class, so flows enter as their sum.
                cfg = _profile_cfg(args, link_mbps)
                modelled = _steady_state(cfg, {c: sum(demand_app[c]) / ENCAP for c in CLASSES}, args.seconds)
            else:
                cfg = _rr_cfg(rec, design, link_mbps, args)
                modelled = _steady_state(cfg, {c: [d / ENCAP for d in demand_app[c]] for c in CLASSES},
                                         args.seconds)
            agg = rec.get("agg", {})
            for c in CLASSES:
                meas = agg.get(c, {})
                if design == "strict2":
                    mod_delay = modelled[c]["delay_ms"]
                else:
                    # the harness's RTT probe for a class rides that class's FIRST flow
                    # (same UE IP -> same per-flow sub-queue), so compare that flow's delay
                    mod_delay = modelled[c]["subflows"][0]["delay_ms"]
                rows.append(dict(
                    scenario=sc, policy=pol, cls=c, design=design,
                    link_mbps=link_mbps, applied_reduction=red,
                    offered_mbps=offered[c], demand_mbps=sum(demand_app[c]),
                    ue_count=counts[c],
                    # The harness reports one-way delay as RTT/2. The tc queue is on the
                    # DOWNLINK only, so a round trip accumulates the queueing delay once,
                    # not twice, and halving it understates true downlink queueing by ~2x.
                    # --delay-basis rtt undoes the halving so the measurement is compared
                    # like-for-like against the model's one-way queueing delay.
                    measured_delay_ms=(meas.get("delay_ms", float("nan"))
                                       * (2.0 if args.delay_basis == "rtt" else 1.0)),
                    measured_thr_mbps=meas.get("thr_mbps", float("nan")),
                    measured_loss_frac=meas.get("loss_frac", float("nan")),
                    modelled_delay_ms=mod_delay,
                    # wire -> app-layer, then aggregate -> per-UE, so the modelled
                    # value is directly comparable with the measured per-UE mean
                    modelled_thr_mbps=modelled[c]["throughput_mbps"] * ENCAP / counts[c],
                    modelled_loss_frac=modelled[c]["loss_frac"],
                ))
                if len(set(per_ue[c])) > 1:
                    meas_flows = _measured_per_flow(rec, c)
                    for k, sent in enumerate(per_ue[c]):
                        mf = next((m_ for m_ in meas_flows if m_["idx"] == k), None)
                        if design == "strict2":
                            share = demand_app[c][k] / max(sum(demand_app[c]), 1e-12)
                            mod_thr = modelled[c]["throughput_mbps"] * ENCAP * share
                            mod_loss = modelled[c]["loss_frac"]
                        else:
                            sf = modelled[c]["subflows"][k]
                            mod_thr, mod_loss = sf["throughput_mbps"] * ENCAP, sf["loss_frac"]
                        # a flow also loses what its own MBR shaper cut before the queue
                        qer_loss = 1.0 - demand_app[c][k] / sent if sent > 0 else 0.0
                        flow_rows.append(dict(
                            scenario=sc, policy=pol, design=design, cls=c, flow=k, sent_mbps=sent,
                            measured_thr_mbps=mf["thr_mbps"] if mf else float("nan"),
                            measured_loss_frac=mf["loss_frac"] if mf else float("nan"),
                            modelled_thr_mbps=mod_thr,
                            modelled_loss_frac=1.0 - (1.0 - qer_loss) * (1.0 - mod_loss)))
    rmse = {}
    for c in CLASSES:
        for metric in ("delay_ms", "thr_mbps", "loss_frac"):
            vals = [(r[f"measured_{metric}"], r[f"modelled_{metric}"]) for r in rows if r["cls"] == c]
            vals = [(m, p) for m, p in vals if m == m]     # drop NaN measured
            if not vals:
                rmse[f"{c}_{metric}"] = None; continue
            err = np.array([m - p for m, p in vals])
            rmse[f"{c}_{metric}"] = float(np.sqrt(np.mean(err ** 2)))
    return dict(tc_profile=args.tc_profile, delay_basis=args.delay_basis,
                designs=sorted(designs), flow_rows=flow_rows,
                profile_assumed=not args.profile_confirmed,
                profile_confirmed=bool(args.profile_confirmed), seconds=args.seconds,
                rows=rows, rmse=rmse, skipped=skipped)


def fig_validation(result: dict, out_path: str):
    rows = result["rows"]
    if not rows:
        print("no rows to plot"); return
    def _pt_key(sp):
        try:
            return (0, int(sp[0]), sp[1])
        except ValueError:
            return (1, sp[0], sp[1])
    points = sorted({(r["scenario"], r["policy"]) for r in rows}, key=_pt_key)
    labels = [f"S{s}-{p}" for s, p in points]
    fig, axes = plt.subplots(3, 3, figsize=(16, 11))
    metrics = [("delay_ms", "Delay (ms)"), ("thr_mbps", "Throughput (Mbps)"), ("loss_frac", "Loss (frac)")]
    x = np.arange(len(points))
    for i, cls in enumerate(CLASSES):
        by_point = {(r["scenario"], r["policy"]): r for r in rows if r["cls"] == cls}
        for j, (metric, ylabel) in enumerate(metrics):
            ax = axes[j, i]
            meas = [by_point[sp][f"measured_{metric}"] for sp in points]
            mod = [by_point[sp][f"modelled_{metric}"] for sp in points]
            w = 0.35
            ax.bar(x - w / 2, meas, w, label="measured (testbed)", color=COLORS["measured"], edgecolor="black", linewidth=0.4)
            ax.bar(x + w / 2, mod, w, label="modelled (sim queue)", color=COLORS["modelled"], edgecolor="black", linewidth=0.4)
            if j == 0 and result.get("delay_basis") == "rtt":
                ax.set_xlabel("measured delay = RTT (downlink-only queue)", fontsize=7)
            if metric == "delay_ms" and cls in PDB_MS:
                ax.axhline(PDB_MS[cls], ls="--", lw=1.2, color="#b00020")
                ax.text(len(points) - 0.5, PDB_MS[cls], f" PDB={PDB_MS[cls]:g}ms", color="#b00020",
                        va="bottom", ha="right", fontsize=7.5)
            ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=7, rotation=60, ha="right")
            if j == 0:
                ax.set_title(cls)
            if i == 0:
                ax.set_ylabel(ylabel)
            ax.spines[["top", "right"]].set_visible(False)
            ax.grid(axis="y", ls=":", alpha=0.4)
            if i == 0 and j == 0:
                ax.legend(frameon=False, fontsize=7.5, loc="upper left")
    prov = ("CONFIRMED live for this campaign" if result.get("profile_confirmed")
            else "ASSUMED, not confirmed against a run log")
    designs = result.get("designs") or ["strict2"]
    what = (f"tc profile: {result['tc_profile']} ({prov})" if designs == ["strict2"]
            else f"queue design: {', '.join(designs)} (built and verified live)")
    fig.suptitle(f"Simulator (fluid queue model) vs testbed (queueing delay) — {what}", fontsize=11)
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    print("wrote", out_path)


def print_table(result: dict):
    prov = "CONFIRMED live" if result.get("profile_confirmed") else "ASSUMED"
    print(f"\n### Queue-model validation (tc profile: {result['tc_profile']}, {prov})\n")
    hdr = ["scenario", "policy", "class", "meas_delay", "mod_delay", "meas_thr", "mod_thr", "meas_loss", "mod_loss"]
    print("| " + " | ".join(hdr) + " |")
    print("| " + " | ".join(["---"] * len(hdr)) + " |")
    for r in result["rows"]:
        print("| " + " | ".join([
            r["scenario"], r["policy"], r["cls"],
            f"{r['measured_delay_ms']:.1f}", f"{r['modelled_delay_ms']:.1f}",
            f"{r['measured_thr_mbps']:.2f}", f"{r['modelled_thr_mbps']:.2f}",
            f"{r['measured_loss_frac']:.2f}", f"{r['modelled_loss_frac']:.2f}",
        ]) + " |")
    if result.get("flow_rows"):
        print("\nPer-flow (classes whose flows send different rates):")
        print("| scenario | policy | design | class | flow | sent | meas_thr | mod_thr | meas_loss | mod_loss |")
        print("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
        for r in result["flow_rows"]:
            print(f"| {r['scenario']} | {r['policy']} | {r['design']} | {r['cls']} | {r['flow']} | "
                  f"{r['sent_mbps']:g} | {r['measured_thr_mbps']:.2f} | {r['modelled_thr_mbps']:.2f} | "
                  f"{r['measured_loss_frac']:.2f} | {r['modelled_loss_frac']:.2f} |")
    print("\nRMSE (measured vs modelled), NaN-measured rows excluded:")
    for k, v in result["rmse"].items():
        print(f"  {k:20s} {'n/a' if v is None else f'{v:.3f}'}")
    if result["skipped"]:
        print("\nSkipped records (no applied_reduction / tc rate):")
        for sc, pol, why in result["skipped"]:
            label = sc if sc[:1].isalpha() else f"S{sc}"
            print(f"  {label} {pol}: {why}")


# ── Sweep-A smoke run (no testbed data needed) ──────────────────────────────
CONST_ACTIONS = {"static": 1.0, "heuristic": 0.70, "rl": 0.10}


def run_sweep_a(args):
    print(f"\n### Sweep A queue-model smoke run (tc profile: {args.tc_profile})\n")
    print(f"{'rho':>5} {'cap':>7} {'policy':>10} | {'gaming thr':>10} {'gaming dly':>10} "
          f"{'gaming loss':>11} | {'be thr':>8} {'be dly':>8}")
    rows = []
    for p in sweeps.sweep_points("A"):
        nv, ng, nn = p.mix
        offered = {"voice": p.tx["voice"] * nv, "gaming": p.tx["gaming"] * ng, "nongbr": p.tx["nongbr"] * nn}
        cfg = _profile_cfg(args, p.capacity_mbps)
        for pol, red in CONST_ACTIONS.items():
            mbr = {"voice": sweeps.MBR_FIXED["voice"] * nv, "gaming": sweeps.MBR_FIXED["gaming"] * ng,
                   "nongbr": red * p.be_mbr_mbps * nn}
            demand = {c: min(offered[c], mbr[c]) for c in CLASSES}
            modelled = _steady_state(cfg, demand, args.seconds)
            print(f"{p.rho:5.1f} {p.capacity_mbps:7.1f} {pol:>10} | "
                  f"{modelled['gaming']['throughput_mbps']:10.2f} {modelled['gaming']['delay_ms']:10.1f} "
                  f"{modelled['gaming']['loss_frac']:11.2f} | "
                  f"{modelled['nongbr']['throughput_mbps']:8.2f} {modelled['nongbr']['delay_ms']:8.1f}")
            rows.append(dict(rho=p.rho, capacity_mbps=p.capacity_mbps, policy=pol,
                              gaming=modelled["gaming"], nongbr=modelled["nongbr"], voice=modelled["voice"]))
    # figure: gaming delay & throughput vs rho, one line per policy
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5))
    for pol in CONST_ACTIONS:
        pts = [r for r in rows if r["policy"] == pol]
        pts.sort(key=lambda r: r["rho"])
        ax1.plot([r["rho"] for r in pts], [r["gaming"]["delay_ms"] for r in pts], marker="o", label=pol)
        ax2.plot([r["rho"] for r in pts], [r["gaming"]["throughput_mbps"] for r in pts], marker="o", label=pol)
    ax1.axhline(PDB_MS["gaming"], ls="--", color="#b00020", label="PDB=50ms")
    ax1.set_xlabel("rho"); ax1.set_ylabel("gaming delay (ms)"); ax1.legend(frameon=False, fontsize=8)
    ax2.axhline(sweeps.GBR_MBPS["gaming"] * 2, ls="--", color="#b00020", label="GBR (per 2 UEs)")
    ax2.set_xlabel("rho"); ax2.set_ylabel("gaming throughput (Mbps)"); ax2.legend(frameon=False, fontsize=8)
    for ax in (ax1, ax2):
        ax.spines[["top", "right"]].set_visible(False); ax.grid(ls=":", alpha=0.4)
    fig.suptitle(f"simulator (fluid HTB queue model) — Sweep A, tc profile: {args.tc_profile}")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out_path = os.path.join(args.out, "fig_queue_sweepA_sim.png")
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    print("\nwrote", out_path)
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", default="sla_compare_testbed")
    ap.add_argument("--tc-profile", choices=["current", "june"], default="current")
    ap.add_argument("--gbr-rate", type=float, default=None)
    ap.add_argument("--be-rate", type=float, default=None)
    ap.add_argument("--gbr-limit", type=int, default=None)
    ap.add_argument("--be-limit", type=int, default=None)
    ap.add_argument("--pkt-bytes", type=float, default=None)
    ap.add_argument("--out", default="figures")
    ap.add_argument("--seconds", type=int, default=5, help="steps to steady state before reporting")
    ap.add_argument("--queue", choices=["auto", "strict2", "rr3", "rr3fifo"], default="auto",
                    help="queue model to compare against. auto (default) reads each run's manifest.queue.design; "
                         "runs recorded before rr3 existed are strict2")
    ap.add_argument("--delay-basis", choices=["owd", "rtt"], default="owd",
                    help="how to read the measured delay. 'owd' (default) takes the harness's "
                         "reported RTT/2 as-is. 'rtt' undoes that halving, which is the "
                         "like-for-like comparison because the tc queue is downlink-only, so "
                         "the round trip accumulates its delay once rather than twice.")
    ap.add_argument("--profile-confirmed", action="store_true",
                    help="the tc profile was verified live for this campaign (set_tc applied and "
                         "echoed in the run log), so label it confirmed rather than assumed")
    ap.add_argument("--be-mbr", type=float, default=None,
                    help="override the best-effort MBR ceiling (Mbps) used for every record, "
                         "for when the live subscriber DB was provisioned by hand and diverges "
                         "from the run's manifest/sweep-generator value")
    ap.add_argument("--sweep", choices=["A"], default=None)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    if args.sweep:
        run_sweep_a(args)
        return

    result = run_validation(args)
    print_table(result)
    fig_validation(result, os.path.join(args.out, "fig_queue_validation.png"))
    json_path = os.path.join(args.out, "queue_validation.json")
    with open(json_path, "w") as f:
        json.dump(result, f, indent=1)
    print("wrote", json_path)


if __name__ == "__main__":
    main()
