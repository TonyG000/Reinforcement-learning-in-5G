#!/usr/bin/env python3
"""ps_pcf_live.py — Task 3 (2026-10-05): the PCF interface set_bucket changing a CIR in the middle of a run, on the testbed.

Scenario (chosen so the change matters; flagged as an assumption in the report):
  outer WFQ with W-GBR weights (voice 2.56 %, gaming 64 %, best-effort 33.44 %), N = 1, FIFO; gaming at 0.6 C (12 Mbit/s),
  best-effort at 0.5 C (always backlogged), voice as always. Under W-GBR gaming's share (~12.8 Mbit/s once voice's unused
  share is redistributed) is barely above its mean load, so its bursts miss the PDB while best-effort holds its share.
  (0.8 C was the first choice; the simulator showed gaming then misses its PDB even with the whole link, so the change
  could not show anything. The gaming trace's own bursts still cause misses at 0.6 C; compare change vs control.)
  A best-effort CLASS bucket starts at CIR 1 Gbit/s (never binds). At schedule time T_CHANGE the PCF calls
  set_bucket("class", 2, 2 Mbit/s, 50 ms) -> best-effort is policed to 2 Mbit/s and its WFQ share goes to gaming.
  5 reps with the change, 5 control reps without it (same traffic), paired.

Measured: per 100 ms bin of SEND time: gaming queueing delay (p95), gaming deadline misses (late or lost), best-effort
delivered rate, voice delay; the qdisc's bucket-drop counter sampled every 100 ms (host clock) shows when the new CIR
started to act; the time the call took; how long until gaming's p95 delay stays below its PDB.

    ps_pcf_live.py run [--reps 5]      -> results/raw/pktsched/pcf_live_*/
    ps_pcf_live.py analyse             -> results/pktsched/PCF_LIVE.md + figures/pcf_live.png
"""
import csv
import glob
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np

import ps_testbed as P

R = os.path.join(P.ROOT, "results", "pktsched")
T_CHANGE = 20.0                    # schedule time of the set_bucket call (measured window is 5 .. 35 s)
CIR0, CIR1 = 1_000_000_000, 2_000_000
CBS_S = 0.050
GAMING_FRAC, BE_FRAC = 0.60, 0.50


def cfg():
    return P.C_(outer="WFQ", wfq="gbr", tb="class")


def schedule(rep):
    keep = P.SWEEP_BE_FRAC
    P.SWEEP_BE_FRAC = BE_FRAC
    try:
        return P.sweep_schedule(GAMING_FRAC, rep)
    finally:
        P.SWEEP_BE_FRAC = keep


def run(reps):
    upf, ue = P.pod("open5gs-upf2"), P.pod("ueransim-ue1")
    print(P.install(upf), flush=True)
    flows = json.load(open(os.path.join(P.RAW, "roles.json")))["flows"]
    # bucket rates: only the best-effort class bucket exists (voice / gaming class buckets CIR 0 = no bucket)
    keep = P.bucket_rates
    P.bucket_rates = lambda: ({}, {"voice": 0, "gaming": 0, "be": CIR0}, 0)
    try:
        for rep in range(1, reps + 1):
            sched = schedule(rep)
            for change in (True, False) if rep % 2 else (False, True):     # alternate the order
                for attempt in range(3):
                    ok, msg = P.node_ok()
                    while not ok:
                        print("node busy:", msg, flush=True)
                        time.sleep(30)
                        ok, msg = P.node_ok()
                    rid = f"pcf_live_{'change' if change else 'control'}__r{rep}__{time.strftime('%Y%m%d_%H%M%S')}"
                    hooks = [(T_CHANGE, lambda: P.set_bucket(upf, "class", 2, CIR1, int(CIR1 * CBS_S / 8)))] if change else []
                    info, recs = P.run_once(upf, ue, flows, cfg(), sched, rid, hooks=hooks, monitor=(T_CHANGE - 2, T_CHANGE + 4, 0.1))
                    res, chk = P.analyse(info, recs, sched)
                    json.dump(dict(results=res, checks=chk), open(os.path.join(P.RAW, rid, "analysis.json"), "w"), indent=1,
                              default=float)
                    print(rid, "valid" if not chk["invalid"] else chk["invalid"], info.get("hooks"), flush=True)
                    if not chk["invalid"]:
                        break
    finally:
        P.bucket_rates = keep
        P.restore(P.pod("open5gs-upf2"))


def bins(d, rid_meta, sched, width=0.1):
    """per bin of send time: gaming p95 queueing delay, gaming miss %, best-effort delivered Mbit/s, voice p95 delay"""
    recs = P.load_meter(d)
    edges = np.arange(P.PRE_S + P.WARM_S, P.DUR_S + 1e-9, width)
    out = {}
    for c in P.CLS:
        sent_t, d_t, ok_t, by = [], [], [], []
        for f, s in zip(rid_meta["flows"], sched):
            if f["cls"] != c:
                continue
            a = P.parse_meter(recs[f["fid"]])
            st = np.array([x[0] for x in s["pkts"]])
            pay = np.array([x[1] for x in s["pkts"]])
            u, first = np.unique(a["seq"], return_index=True)
            owd = (a["rx"][first] - a["ns"][first]) / 1e6
            qd = owd - owd.min()
            dl = np.full(len(st), np.nan)
            dl[u] = qd
            sent_t.append(st); d_t.append(dl); by.append(pay)
        st = np.concatenate(sent_t); dl = np.concatenate(d_t); pay = np.concatenate(by)
        idx = np.digitize(st, edges) - 1
        nb = len(edges) - 1
        p95 = np.full(nb, np.nan); miss = np.full(nb, np.nan); thr = np.zeros(nb)
        pdb = P.PDB_MS[c]
        for b in range(nb):
            m = idx == b
            if not m.any():
                continue
            dd = dl[m]
            got = ~np.isnan(dd) & (dd <= P.LOSS_TIMEOUT_MS)
            if got.any():
                p95[b] = np.percentile(dd[got], 95)
            miss[b] = 100.0 * (m.sum() - (got & (dd <= pdb)).sum()) / m.sum()
            thr[b] = pay[m][got].sum() * 8 / width / 1e6
        out[c] = dict(t=edges[:-1] + width / 2, p95=p95, miss=miss, thr=thr)
    return out


def analyse():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    runs = sorted(glob.glob(os.path.join(P.RAW, "pcf_live_*")))
    rows, curves = [], {"change": [], "control": []}
    for d in runs:
        if not os.path.exists(os.path.join(d, "analysis.json")):
            continue
        an = json.load(open(os.path.join(d, "analysis.json")))
        if an["checks"]["invalid"]:
            continue
        meta = json.load(open(os.path.join(d, "meta.json")))
        kind = "change" if "_change__" in d else "control"
        rep = int(d.split("__r")[1].split("__")[0])
        sched = schedule(rep)
        b = bins(d, meta, sched)
        curves[kind].append(b)
        g = b["gaming"]
        pre = (g["t"] >= T_CHANGE - 10) & (g["t"] < T_CHANGE)
        post = (g["t"] >= T_CHANGE + 2) & (g["t"] < T_CHANGE + 12)
        bt = b["be"]
        # when did the bucket start acting: first monitor sample with best-effort class bucket drops increasing
        act = None
        prev = None
        for ln in meta.get("monitor", []):
            parts = ln.split(" ", 2)
            try:
                ts = float(parts[1]); js = json.loads(parts[2])
            except Exception:
                continue
            dtb = js["class"][2]["drop_tb"]
            if prev is not None and dtb > prev and act is None:
                act = ts - meta["clock_offset_local_minus_pc2"] - meta["t_start"]
            prev = dtb
        hk = meta.get("hooks") or [{}]
        # time to recovery: first bin after the change from which gaming p95 stays below the PDB for 1 s
        rec = None
        if kind == "change":
            ok = (g["p95"] <= P.PDB_MS["gaming"])
            for i in np.where(g["t"] >= T_CHANGE)[0]:
                j = i + 10
                if j <= len(ok) and ok[i:j].all():
                    rec = g["t"][i] - 0.05 - T_CHANGE
                    break
        rows.append(dict(kind=kind, rep=rep, call_start=hk[0].get("sched_before"), call_end=hk[0].get("sched_after"),
                         bucket_acts=act, recovery_s=rec,
                         g_miss_pre=float(np.nanmean(g["miss"][pre])), g_miss_post=float(np.nanmean(g["miss"][post])),
                         g_p95_pre=float(np.nanmedian(g["p95"][pre])), g_p95_post=float(np.nanmedian(g["p95"][post])),
                         be_pre=float(bt["thr"][pre].mean()), be_post=float(bt["thr"][post].mean()),
                         v_p95_pre=float(np.nanmedian(b["voice"]["p95"][pre])), v_p95_post=float(np.nanmedian(b["voice"]["p95"][post]))))
    with open(os.path.join(R, "pcf_live.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    fig, axs = plt.subplots(1, 3, figsize=(13, 3.6))
    for kind, col in (("control", "#888"), ("change", "#c0392b")):
        for b in curves[kind]:
            axs[0].plot(b["gaming"]["t"], b["gaming"]["p95"], color=col, lw=0.7, alpha=0.7)
            axs[1].plot(b["gaming"]["t"], b["gaming"]["miss"], color=col, lw=0.7, alpha=0.7)
            axs[2].plot(b["be"]["t"], b["be"]["thr"], color=col, lw=0.7, alpha=0.7)
    for ax, yl in zip(axs, ("gaming p95 queueing delay (ms)", "gaming late or lost (%)", "best-effort delivered (Mbit/s)")):
        ax.axvline(T_CHANGE, color="k", ls=":", lw=1)
        ax.set_xlabel("send time (s); dotted = set_bucket call")
        ax.set_ylabel(yl)
        ax.grid(alpha=0.3)
    axs[0].axhline(P.PDB_MS["gaming"], color="#2a7", ls="--", lw=1, label="gaming PDB 50 ms")
    for ax in axs:
        ax.plot([], [], color="#c0392b", label="CIR cut at 20 s (5 runs)")
        ax.plot([], [], color="#888", label="no change (5 runs)")
        ax.plot([], [], color="k", ls=":", label="set_bucket call")
        ax.legend(fontsize=6.5, loc="upper right")
    fig.tight_layout()
    fig.savefig(os.path.join(R, "figures", "pcf_live.png"), dpi=150)
    plt.close(fig)
    ch = [r for r in rows if r["kind"] == "change"]
    co = [r for r in rows if r["kind"] == "control"]
    f = lambda xs, k: f"{np.mean([x[k] for x in xs if x[k] is not None]):.2f}" if any(x[k] is not None for x in xs) else "—"
    md = ["# Task 3 — PCF set_bucket mid-run (testbed)", "",
          f"WFQ W-GBR, gaming {GAMING_FRAC} C, best-effort {BE_FRAC} C; best-effort class bucket CIR {CIR0 / 1e6:.0f} → {CIR1 / 1e6:.0f} Mbit/s at "
          f"t = {T_CHANGE:.0f} s; {len(ch)} change runs, {len(co)} control runs (same traffic). Windows: before = "
          f"{T_CHANGE - 10:.0f}–{T_CHANGE:.0f} s, after = {T_CHANGE + 2:.0f}–{T_CHANGE + 12:.0f} s (send time).", "",
          "| | change runs | control runs |", "|---|---|---|"]
    for k, lab in (("g_miss_pre", "gaming late or lost %, before"), ("g_miss_post", "gaming late or lost %, after"),
                   ("g_p95_pre", "gaming p95 delay ms, before"), ("g_p95_post", "gaming p95 delay ms, after"),
                   ("be_pre", "best-effort Mbit/s, before"), ("be_post", "best-effort Mbit/s, after"),
                   ("v_p95_pre", "voice p95 delay ms, before"), ("v_p95_post", "voice p95 delay ms, after")):
        md.append(f"| {lab} | {f(ch, k)} | {f(co, k)} |")
    pairs = {}
    for r in rows:
        pairs.setdefault(r["rep"], {})[r["kind"]] = r
    dd = [p["change"]["g_miss_post"] - p["control"]["g_miss_post"] for p in pairs.values() if len(p) == 2]
    if dd:
        md += ["", f"**Paired effect on gaming (after window, change − control, same traffic):** "
                   f"{np.mean(dd):+.1f} pp late-or-lost (per rep: " + ", ".join(f"{x:+.1f}" for x in dd) + ")."]
    md += ["", "| timing (s after the scheduled call time) | mean | per run |", "|---|---|---|",
           f"| call returned | {f(ch, 'call_end')} | " + ", ".join(f"{r['call_end'] - T_CHANGE:.3f}" for r in ch if r['call_end']) + " |",
           f"| first bucket drop (qdisc counter, 100 ms sampling) | " + (f"{np.mean([r['bucket_acts'] - T_CHANGE for r in ch if r['bucket_acts']]):.3f}" if any(r['bucket_acts'] for r in ch) else "—") +
           " | " + ", ".join(f"{r['bucket_acts'] - T_CHANGE:.3f}" for r in ch if r['bucket_acts']) + " |",
           f"| gaming p95 back below 50 ms and staying there ≥ 1 s | " + (f"{np.mean([r['recovery_s'] for r in ch if r['recovery_s'] is not None]):.2f}" if any(r['recovery_s'] is not None for r in ch) else "—") +
           " | " + ", ".join("—" if r['recovery_s'] is None else f"{r['recovery_s']:.2f}" for r in ch) + " |",
           "", "![pcf](figures/pcf_live.png)"]
    open(os.path.join(R, "PCF_LIVE.md"), "w").write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(int(sys.argv[3]) if len(sys.argv) > 3 else 5)
    else:
        analyse()
