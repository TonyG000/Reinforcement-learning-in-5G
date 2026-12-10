#!/usr/bin/env python3
"""
measure_gaming_excess.py — item 2's diagnostic: what does gaming's CIR/PIR split actually cost, at a few
fixed settings, replaying the REAL cloud-gaming traces (not synthetic on/off)? Measurement only, no reward
change, no training -- exactly what was asked for.

For each (CIR, CIR-bucket depth) setting x each real trace (PSNow, Stadia), replays the trace deterministically
(same seed -> same trace session and start offset across every setting, so only CIR/depth differ) inside a full
cell (gaming competing with best-effort and voice, class_buckets on), and reports, matching every 10 ms
simulation tick to the trace's own 10 ms frames:

  excess_frac          fraction of gaming's OFFERED bytes that exceeded CIR this run (delivered + dropped)
  excess_delivered_pct fraction of the excess that was actually delivered (rest is red-dropped or PIR-shy)
  excess_delay_p50/p95 the yellow tier's own delay (ms), byte-weighted, for gaming's excess only
  reorder_frac         fraction of 10 ms frames where BOTH the green AND the yellow tier carried a nonzero
                       amount of THIS SAME flow's bytes -- a necessary condition for the two paths to deliver
                       one frame out of order (a frame split between tiers can never arrive as generated,
                       because green is ~1.5 ms and yellow is the excess_delay above). Reported for best-effort
                       too, on the same run, using the same "same-frame-both-tiers" definition.
  frame_ok_50ms        of the frames that had ANY excess, the fraction whose excess-tier delay stayed <= 50 ms
                       (assumption stated once, not re-argued per number: the 50 ms PDB is spent on network
                       transit after the frame is ready to send, so the yellow-tier delay estimate is compared
                       to 50 ms directly, not 50 ms minus the frame's own 10 ms)

    python3 scripts/rl/measure_gaming_excess.py
Writes sla_compare_rr3/gaming_excess/gaming_excess.json and prints a table.
"""
import json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

from admission import (Cell, AdmissionConfig, Admission, Source, FluidRR, ENCAP, YELLOW_CLASS,
                       multi_yellow_flows, class_admission, DEFAULT_GAMING_CIR_MBPS, GAMING_YELLOW_S,
                       trace_library)
from rr_queue import RrConfig

OUT = os.path.join(ROOT, "sla_compare_rr3", "gaming_excess")
DT = 0.01
SECONDS = 60.0
WARMUP_S = 5.0
SETTINGS = [(DEFAULT_GAMING_CIR_MBPS, 0.2), (DEFAULT_GAMING_CIR_MBPS, 0.05),
            (15.0, 0.2), (15.0, 0.05), (20.0, 0.2), (20.0, 0.05)]
TRACE_NAMES = {0: "PSNow", 1: "Stadia"}


def run_one(cir, depth_s, trace_idx, seed=7):
    c = Cell(mix=(1, 2, 2), rho=1.2, be_source="onoff", gaming_source="trace", class_buckets=True)
    rng = np.random.default_rng(seed)
    v, g, b = c.sources()
    # force a specific trace session so every (cir, depth) setting replays IDENTICAL gaming demand
    lib = trace_library()["gaming"]
    series, series_dt = lib[trace_idx]
    from admission import SourceSpec
    k = g.rate_mbps / max(1e-9, np.mean(series))
    scaled = np.minimum(np.array(series) * k, g.peak_cap_mbps)
    for _ in range(12):
        m = scaled.mean()
        if m <= 1e-9 or abs(m - g.rate_mbps) < 1e-3 * g.rate_mbps:
            break
        scaled = np.minimum(scaled * (g.rate_mbps / m), g.peak_cap_mbps)
    C = c.capacity_mbps()
    rr = RrConfig(link_mbps=C)
    nv, ng, nn = c.mix
    flows = [(("voice", i), "voice") for i in range(nv)] + [(("gaming", i), "gaming") for i in range(ng)] + \
            [(("nongbr", i), "be") for i in range(nn)]
    srcs = {("voice", i): Source(v, rng) for i in range(nv)}
    # both gaming UEs replay the SAME fixed trace window (deterministic, comparable across settings)
    gaming_series = {i: scaled for i in range(ng)}
    gaming_pos = {i: 0 for i in range(ng)}
    srcs.update({("nongbr", i): Source(b, rng) for i in range(nn)})

    be_adm = AdmissionConfig(rate_mbps=c.residual_mbps() / nn * 0.5, depth_s=0.05, gate="lowprio", excess="shape", shaper_s=1.0)
    gaming_adm = AdmissionConfig(cir, depth_s=depth_s, gate="lowprio")
    c.gaming_admission = gaming_adm
    cls_cfg = {"nongbr": be_adm, **class_admission(c)}
    counts = {"voice": nv, "gaming": ng, "nongbr": nn}
    class_adms = {cls: {(cls, i): Admission(cfg) for i in range(counts[cls])} for cls, cfg in cls_cfg.items() if cfg.rate_mbps is not None}
    flows, ybuf = multi_yellow_flows(cls_cfg, counts, base_flows=flows)
    q = FluidRR(rr, flows, yellow_buf_mbit=ybuf)

    n_sub = int(round(SECONDS / DT))
    warm_sub = int(round(WARMUP_S / DT))
    n_frames = int(round((SECONDS - WARMUP_S) / DT))
    g_excess_w, g_frame_green, g_frame_yellow = [], np.zeros(n_frames), np.zeros(n_frames)
    b_frame_green, b_frame_yellow = np.zeros(n_frames), np.zeros(n_frames)
    g_frame_excess_offered = np.zeros(n_frames)   # per-frame: how much gaming excess was OFFERED to yellow this tick
    g_frame_excess_delivered_ok = np.zeros(n_frames, dtype=bool)   # delivered AND delay<=50ms, this tick
    g_offered_total = g_excess_total = g_excess_delivered = 0.0
    for i in range(n_sub):
        arr = {}
        frame = i - warm_sub
        for k_, cls in flows:
            if cls == YELLOW_CLASS:
                base = k_[0][:-2]
                arr[k_] = class_adms[base][(base, k_[1])].yellow / ENCAP
                continue
            if k_[0] == "gaming":
                idx = gaming_pos[k_[1]] % len(gaming_series[k_[1]])
                r_app = float(gaming_series[k_[1]][idx])
                gaming_pos[k_[1]] += 1
            else:
                r_app = srcs[k_].rate(DT)
            a_mbit = r_app * DT
            if k_[0] in class_adms and k_ in class_adms[k_[0]]:
                a_obj = class_adms[k_[0]][k_]
                before_dropped = a_obj.stats["dropped"]
                admitted = a_obj.step(r_app, DT, False)
                if k_[0] == "gaming" and frame >= 0:
                    g_offered_total += a_mbit
                    if 0 <= frame < n_frames and a_obj.yellow > 1e-12:
                        g_frame_excess_offered[frame] += a_obj.yellow
                    if 0 <= frame < n_frames and (a_obj.stats["dropped"] - before_dropped) > 1e-12:
                        g_frame_excess_delivered_ok[frame] = False   # admission-stage (red) drop this tick -> not ok
            else:
                admitted = a_mbit
            arr[k_] = admitted / ENCAP
        res = q.substep(arr, DT)
        for k_, (srv_w, drop_w, delay, active) in res.items():
            if frame < 0 or frame >= n_frames:
                continue
            served_mbit = srv_w * DT * ENCAP
            if k_[0] == "gaming":
                g_frame_green[frame] += served_mbit
            elif k_[0] == "gaming_y":
                g_frame_yellow[frame] += served_mbit
                if served_mbit > 1e-12:
                    g_excess_w.append((delay, served_mbit))
                    g_excess_delivered += served_mbit
                if g_frame_excess_offered[frame] > 1e-12 and drop_w < 1e-12 and delay <= 50.0:
                    g_frame_excess_delivered_ok[frame] = True
                elif g_frame_excess_offered[frame] > 1e-12:
                    g_frame_excess_delivered_ok[frame] = False
            elif k_[0] == "nongbr":
                b_frame_green[frame] += served_mbit
            elif k_[0] == "nongbr_y":
                b_frame_yellow[frame] += served_mbit
    g_excess_total = sum(class_adms["gaming"][k].stats["admitted_yellow"] + class_adms["gaming"][k].stats["dropped"]
                         for k in class_adms["gaming"])
    g_admitted_total = sum(class_adms["gaming"][k].stats["admitted_green"] for k in class_adms["gaming"])

    def wpercentile(samples, p):
        if not samples:
            return float("nan")
        d = np.array([s[0] for s in samples]); w = np.array([s[1] for s in samples])
        order = np.argsort(d); d, w = d[order], w[order]
        cw = np.cumsum(w); cw /= cw[-1]
        return float(d[np.searchsorted(cw, p / 100.0)])

    g_reorder = float(np.mean((g_frame_green > 1e-9) & (g_frame_yellow > 1e-9)))
    b_reorder = float(np.mean((b_frame_green > 1e-9) & (b_frame_yellow > 1e-9)))
    excess_frames = g_frame_excess_offered > 1e-9
    # per-tick (10 ms, matching the trace's own resolution), UNCONDITIONAL on delivery: this tick's excess counts
    # as "ok" only if nothing was dropped (admission-stage red, or queue-stage) AND the queue's own delay estimate
    # for it stayed <= 50 ms; a dropped tick is "not ok" by construction, not excluded from the denominator.
    frame_ok = float(np.mean(g_frame_excess_delivered_ok[excess_frames])) if excess_frames.any() else float("nan")
    return dict(cir=cir, depth_s=depth_s, trace=TRACE_NAMES[trace_idx],
               excess_frac=(g_excess_total / (g_admitted_total + g_excess_total)) if (g_admitted_total + g_excess_total) > 1e-9 else 0.0,
               excess_delivered_pct=(g_excess_delivered / g_excess_total) if g_excess_total > 1e-9 else 1.0,
               excess_delay_p50=wpercentile(g_excess_w, 50), excess_delay_p95=wpercentile(g_excess_w, 95),
               gaming_reorder_frac=g_reorder, be_reorder_frac=b_reorder,
               frame_ok_50ms=frame_ok, n_excess_frames=int(excess_frames.sum()), n_frames=n_frames)


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = []
    print(f"{'trace':8s} {'CIR':>5s} {'depth':>6s}  {'excess%':>8s} {'delivrd%':>8s} {'p50 ms':>7s} {'p95 ms':>7s} "
          f"{'g-reorder':>9s} {'be-reorder':>10s} {'frame<=50ms':>11s}")
    for trace_idx in (0, 1):
        for cir, depth_s in SETTINGS:
            r = run_one(cir, depth_s, trace_idx)
            rows.append(r)
            print(f"{r['trace']:8s} {r['cir']:5.0f} {r['depth_s']:6.2f}  {100*r['excess_frac']:7.1f}% "
                  f"{100*r['excess_delivered_pct']:7.1f}% {r['excess_delay_p50']:7.1f} {r['excess_delay_p95']:7.1f} "
                  f"{100*r['gaming_reorder_frac']:8.1f}% {100*r['be_reorder_frac']:9.1f}% "
                  f"{100*r['frame_ok_50ms'] if r['frame_ok_50ms']==r['frame_ok_50ms'] else float('nan'):10.1f}%")
    with open(os.path.join(OUT, "gaming_excess.json"), "w") as f:
        json.dump(rows, f, indent=1, default=float)
    print("\nsaved", os.path.relpath(os.path.join(OUT, "gaming_excess.json"), ROOT))


if __name__ == "__main__":
    main()
