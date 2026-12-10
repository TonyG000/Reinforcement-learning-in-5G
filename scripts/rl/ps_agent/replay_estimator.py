#!/usr/bin/env python3
"""Offline replay of the agent's live decisions with a different traffic estimator (14 Oct 2026).
The live run records every UPF counter sample (monitor.txt.gz). This script re-runs the agent's decision loop on those
samples: the same decision times, the same policy and shield, the same confirmation rule (CONFIRM equal picks in a row),
only the observation window changes:
  live    : the run's own rule (last OBS_S s; heavy test on the last HEAVY_S s)
  session : everything since the last session change (the PCF knows when QoS flows are set up or released), at least
            DECIDE_S s of data; the heavy test on the same window.
Output: <out dir>/meta.json + decisions.jsonl (live_sim.py can replay them in the simulator) and a summary.
Usage: replay_estimator.py <run dir> <mode> <out dir> [policy zip]"""
import gzip
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import live_cont as L                                              # noqa: E402
import ps_study3 as S                                              # noqa: E402


def main(d, mode, out, policy=None):
    meta = json.load(open(os.path.join(d, "meta.json")))
    spec = "agent:" + policy if policy else meta["policy"]
    pol = L.Policy(spec)
    samples = []
    with gzip.open(os.path.join(d, "monitor.txt.gz"), "rt") as fh:
        for ln in fh:
            if ln.startswith("T "):
                try:
                    _, ts, js = ln.split(" ", 2)
                    samples.append((float(ts), json.loads(js)))
                except Exception:
                    pass
    t0l = meta["t_start"] + meta["clock_offset_local_minus_pc2"]
    plan = meta["periods"]
    dec = [json.loads(x) for x in open(os.path.join(d, "decisions.jsonl"))]
    taus = [e["tau"] for e in dec if e["kind"] == "decide"]
    cur, pending, rows = meta["initial_cfg"], [None, 0], []
    reset = os.environ.get("LIVE_SESSION_RESET") == "1"              # same rule as live_cont: bucket dropped at a session
    last_period, first, n_reset = None, False, 0                     # change, first pick applied without confirmation
    for tau in taus:
        p = max((q for q in plan if q["t0"] <= tau), key=lambda q: q["t0"])
        if p["period"] != last_period:
            last_period, first = p["period"], reset
            if reset and S.parse_cid(cur)["tb"] != "none":
                cur, n_reset = S.cid(**dict(S.parse_cid(cur), tb="none")), n_reset + 1
                rows.append(dict(kind="session", tau=p["t0"], period=p["period"], running=cur, action="bucket dropped"))
            if os.environ.get("LIVE_SESSION_PICK") == "1":
                ss0 = {int(f): c for f, c in p["classes"].items()}
                nom = {f: (S.VOICE_WIRE if c == "voice" else L.GFBR.get(c, 0.0)) for f, c in ss0.items()}
                rest = max(0.0, L.C - sum(nom.values()))
                nb_ = sum(1 for c in ss0.values() if c == "be")
                for f, c in ss0.items():
                    if c == "be":
                        nom[f] = rest / max(1, nb_)
                est_n = L.estimate(nom, ss0, nom, sessions=True)
                _, exe_n, _, _ = pol.pick(est_n)
                if exe_n != cur:
                    cur = exe_n
                    rows.append(dict(kind="session", tau=p["t0"], period=p["period"], running=cur, action="nominal pick", obs=est_n["obs"]))
        ss = {int(f): c for f, c in p["classes"].items()}
        now = t0l + tau
        if mode == "live":
            lo, lo_h = now - meta["obs_s"] - 0.25, now - meta["heavy_s"] - 0.25
        else:
            lo = lo_h = max(t0l + p["t0"], now - 1e9) - 0.25
        smp = [x for x in samples if min(lo, lo_h) < x[0] <= now]
        rates, T = L.window_rates(smp, lo, now)
        rates_l, _ = L.window_rates(smp, lo_h, now)
        if T < L.DECIDE_S / 2:
            rows.append(dict(kind="skip", tau=tau, running=cur))
            continue
        est = L.estimate(rates, ss, rates_l, sessions=True)
        raw, exe, status, key = pol.pick(est)
        action = "keep"
        first_now, first = first, False
        if exe != cur:
            pending = [exe, pending[1] + 1] if pending[0] == exe else [exe, 1]
            if pending[1] >= L.CONFIRM or first_now:
                cur, pending, action = exe, [None, 0], "switch"
            else:
                action = "pending"
        else:
            pending = [None, 0]
        rows.append(dict(kind="decide", tau=tau, period=p["period"], obs=est["obs"], raw=raw, cfg=exe, shield=status, action=action, running=cur))
    os.makedirs(out, exist_ok=True)
    m2 = dict(meta, policy=spec, run=f"replay-{mode}-{os.path.basename(d)}", replay_of=d, estimator=mode)
    json.dump(m2, open(os.path.join(out, "meta.json"), "w"), indent=1)
    with open(os.path.join(out, "decisions.jsonl"), "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    sw = sum(r.get("action") == "switch" for r in rows)
    print(f"{mode}: {sw} switches" + (f", buckets dropped at session changes: {n_reset}" if reset else ""))
    for p in plan:
        cs = sorted({r["running"] for r in rows if r["kind"] == "decide" and r["period"] == p["period"]})
        heavy = [r["obs"][7] for r in rows if r["kind"] == "decide" and r["period"] == p["period"]]
        print(p["period"] + 1, p["mix"], f"heavy flag {sum(heavy):.0f}/{len(heavy)}", cs)
    return rows


if __name__ == "__main__":
    main(*sys.argv[1:])
