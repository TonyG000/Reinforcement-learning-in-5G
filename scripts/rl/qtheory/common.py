#!/usr/bin/env python3
"""Shared helpers for the queueing-theory-vs-simulator experiments E1-E7 (results/pktsched/qtheory/).

Read-only use of the v3 study driver (ps_study3) and the simulator (pktsched): nothing in either is edited. Two hooks
are installed IN THIS PROCESS ONLY, never in the source files:
  * pktsched.sim.simulate is wrapped so that ps_study3.sim_one's per-packet Result can be kept (sim_one imports
    simulate at call time), which gives per-packet wire sizes, arrival / dequeue / departure times;
  * ps_study3.wfq_weights is wrapped so that one experiment (E2) can set the best-effort weight of a registered
    scenario key; every other key gets the unchanged function.

All rates here are WIRE rates (payload + 86 B N3 overhead), in Mbit/s, unless a name says payload.
"""
import hashlib
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RL = os.path.dirname(HERE)
sys.path.insert(0, RL)

import ps_study3 as S                       # noqa: E402
import pktsched.sim as _SIM                 # noqa: E402

P = S.P
ROOT = P.ROOT
OUT = os.path.join(ROOT, "results", "pktsched", "qtheory")
os.makedirs(OUT, exist_ok=True)
PRED = os.path.join(OUT, "predictions.json")
LOG = os.path.join(OUT, "run_log.txt")

C = 20e6
T0 = S.T0                                   # sim_one shifts every send time by T0 = 1 s
T_LO, T_HI = P.PRE_S + P.WARM_S, P.DUR_S     # measured window 5-35 s of send time
MEAS = P.MEAS_S
PDB = {"voice": 0.100, "gaming": 0.050, "be": 0.300}
W_GBR = (256, 8800, 944)                    # the simulator's integer WFQ weights from guaranteed rates (per 10 000)

SP_1PC = "1pc|-|SP|FIFO|tail|none"
WFQ_1PC = "1pc|-|WFQ-gbr|FIFO|tail|none"
REC_SP = "4pc.RR-flow|OHOL|SP|FIFO|tail|flow"
REC_WFQ = "4pc.RR-flow|OHOL|WFQ-gbr|FIFO|tail|flow"


# ------------------------------------------------------------------------------------------------ logging, predictions
def log(msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {msg}"
    print(line, flush=True)
    with open(LOG, "a") as fh:
        fh.write(line + "\n")


def save_prediction(exp, pred):
    """append one experiment's predictions (never edits earlier entries); logs the entry's sha256"""
    entries = json.load(open(PRED)) if os.path.exists(PRED) else []
    body = json.dumps(pred, sort_keys=True, default=float)
    e = dict(experiment=exp, saved_at=time.strftime("%Y-%m-%d %H:%M:%S"), unix=time.time(),
             sha256=hashlib.sha256(body.encode()).hexdigest(), predictions=json.loads(body))
    entries.append(e)
    tmp = PRED + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(entries, fh, indent=1)
    os.replace(tmp, PRED)
    log(f"PREDICTION SAVED {exp} sha256={e['sha256'][:16]} (before any simulation of {exp})")
    return e


def load_prediction(exp):
    entries = json.load(open(PRED))
    es = [e for e in entries if e["experiment"] == exp]
    return es[-1]


# ------------------------------------------------------------------------------------------------ scenarios
def register(key, gaming_rates_bps, heavy=None, nb=6):
    """register a scenario dict in ps_study3.SCN (gaming per-flow WIRE rates, best effort by the study's rule:
    fills the total to 1.1 C, never below 0.1 C) and compute its largest frame once"""
    if key not in S.SCN:
        S.SCN[key] = S._scn(gaming=list(gaming_rates_bps), heavy=heavy, nb=nb)
    if key not in S.MAXFRAME:
        S.MAXFRAME[key] = S.max_frame_pkts(key, range(1, 11))
    return S.SCN[key]


def gkey(total_mbps):
    return f"q_g{total_mbps:.2f}"


def register_total(total_mbps):
    k = gkey(total_mbps)
    register(k, [total_mbps * 1e6 / 8] * 8)
    return k


_WFQ_OVERRIDE = {}
_orig_wfq = S.wfq_weights


def _wfq_hook(kind, scn):
    if kind == "gbr" and scn in _WFQ_OVERRIDE:
        return _WFQ_OVERRIDE[scn]
    return _orig_wfq(kind, scn)


S.wfq_weights = _wfq_hook


def set_wfq_override(scn, w):
    _WFQ_OVERRIDE[scn] = tuple(int(x) for x in w)


# ------------------------------------------------------------------------------------------------ simulation
_CAP = {}
_orig_sim = _SIM.simulate


def _capture(*a, **k):
    r = _orig_sim(*a, **k)
    _CAP["res"] = r
    return r


_SIM.simulate = _capture


def offered(sched, scn):
    """-> per class offered WIRE rate (Mbit/s) in the measured window, and per-call voice rate"""
    fl = S.flows_of(scn)
    out = {c: 0.0 for c in S.CLS}
    per_flow = []
    for f, s in zip(fl, sched):
        b = sum(P.wire(p) for t, p in s["pkts"] if T_LO <= t < T_HI)
        out[f["cls"]] += b * 8 / MEAS / 1e6
        per_flow.append(b * 8 / MEAS / 1e6)
    return out, per_flow


def run_sim(scn, rep, cfg, sched=None, keep_res=False):
    """one simulator run via ps_study3.sim_one; -> dict of metrics (wire rates), plus the Result if keep_res"""
    sched = sched if sched is not None else S.schedule(scn, rep)
    g, lf = S.sim_one(scn, rep, cfg, sched)
    res = _CAP.pop("res")
    fl = S.flows_of(scn)
    off, off_flow = offered(sched, scn)
    lo, hi = T0 + T_LO, T0 + T_HI
    win = (res.arrival >= lo) & (res.arrival < hi)
    dl = res.delivered
    out = dict(scn=scn, rep=rep, cfg=cfg)
    for ci, c in enumerate(S.CLS):
        m = res.cls == ci
        txw = dl & m & (res.dequeue >= lo) & (res.dequeue < hi)
        wait = (res.dequeue - res.arrival)
        soj = (res.departure - res.arrival)
        mw = win & m & dl
        ma = m & dl
        out[f"{c}_off"] = off[c]
        out[f"{c}_tx"] = float(res.size[txw].sum()) * 8 / MEAS / 1e6          # transmitted in the window (link view)
        out[f"{c}_dlv"] = float(res.size[mw].sum()) * 8 / MEAS / 1e6          # arrived in the window and delivered
        out[f"{c}_wait_mean_ms"] = float(wait[mw].mean() * 1e3) if mw.any() else float("nan")
        out[f"{c}_soj_mean_ms"] = float(soj[mw].mean() * 1e3) if mw.any() else float("nan")
        out[f"{c}_wait_max_ms"] = float(wait[mw].max() * 1e3) if mw.any() else float("nan")
        out[f"{c}_soj_max_ms"] = float(soj[mw].max() * 1e3) if mw.any() else float("nan")
        out[f"{c}_soj_max_all_ms"] = float(soj[ma].max() * 1e3) if ma.any() else float("nan")
        out[f"{c}_drop_pct_all"] = 100.0 * float((m & res.dropped).sum()) / max(1, int(m.sum()))
        gg = g.get(c, {})
        for k in ("miss_pct", "lost_pct", "late_pct", "d_p95", "d_max"):
            out[f"{c}_{k}"] = gg.get(k, float("nan"))
    out["L_max_bytes_seen"] = int(res.size.max())
    out["l_max_bytes_cfg"] = int(res.cfg.l_max_bytes)
    out["fill_median"] = lf["fill_median"]
    out["be_share_median"] = lf["be_share_median"]
    if "gaming_normal" in g:
        out["gaming_normal_miss_pct"] = g["gaming_normal"]["miss_pct"]
        out["gaming_heavy_miss_pct"] = g["gaming_heavy"]["miss_pct"]
    # per gaming flow loss (measured window): for the isolation lemma
    pf = []
    for f in fl:
        if f["cls"] != "gaming":
            continue
        m = (res.flow == f["fid"]) & win
        n = int(m.sum())
        lost = int((m & ~dl).sum())
        late = int((m & dl & ((res.dequeue - res.arrival) * 1e3 > P.PDB_MS["gaming"])).sum())
        pf.append(dict(fid=f["fid"], heavy=bool(f["heavy"]), sent=n, lost_pct=100.0 * lost / max(1, n),
                       miss_pct=100.0 * (lost + late) / max(1, n)))
    out["gaming_flows"] = pf
    if keep_res:
        return out, res
    return out


# ------------------------------------------------------------------------------------------------ traffic analysis
def class_arrivals(sched, scn, cls, t_lo=-1.0, t_hi=1e9):
    """-> (times s, wire bits) sorted, over the given send-time range (default: the whole run)"""
    tt, bb = [], []
    for f, s in zip(S.flows_of(scn), sched):
        if f["cls"] != cls:
            continue
        for t, p in s["pkts"]:
            if t_lo <= t < t_hi:
                tt.append(t)
                bb.append(P.wire(p) * 8)
    o = np.argsort(tt, kind="stable")
    return np.asarray(tt, float)[o], np.asarray(bb, float)[o]


def b_of_R(times, bits, R):
    """b(R) = max over s <= t of [A(s, t) - R (t - s)], A including both endpoints' instantaneous arrivals: the largest
    backlog (bits) of a fluid queue fed by these arrivals and drained at constant rate R (Lindley, one pass)"""
    if len(times) == 0:
        return 0.0
    cum = np.cumsum(bits)
    x = cum - R * times                                         # just after packet k
    y = np.concatenate([[0.0], cum[:-1]]) - R * times           # just before packet k
    return float(np.max(x - np.minimum.accumulate(y)))


def max_backlog_pkts(times, bits, R):
    """largest number of packets waiting or in service in a FIFO that serves these packets one by one at rate R
    (non-preemptive, work conserving): the packet count a buffer would need for zero tail drops at rate R"""
    if len(times) == 0:
        return 0
    s = bits / R
    st = np.empty(len(times))
    free = -1e18
    for i in range(len(times)):
        st[i] = times[i] if times[i] > free else free
        free = st[i] + s[i]
    # waiting just after all arrivals at t_i (the simulator enqueues same-instant arrivals before it dequeues):
    # arrivals <= t_i minus transmissions started strictly before t_i
    last_same = np.searchsorted(times, times, side="right")
    started = np.searchsorted(st, times, side="left")
    return int(np.max(last_same - started))


def frames_of(pkts, t_min):
    """group a gaming flow's packets (t >= t_min) into frames by identical send time -> list of (t, [payloads])"""
    fr = []
    for t, p in pkts:
        if t < t_min:
            continue
        if fr and fr[-1][0] == t:
            fr[-1][1].append(p)
        else:
            fr.append((t, [p]))
    return fr


def refragment(nbytes_list, times):
    """frame byte totals -> packets, with gaming_frames' rule: back-to-back fragments of <= FRAG_PAY payload bytes; a tail
    too small for the 16 B header + 48 B joins the next frame"""
    out, carry = [], 0.0
    for t, b in zip(times, nbytes_list):
        b = b + carry
        nb = int(b)
        carry = b - nb
        while nb > 0:
            p = min(P.FRAG_PAY, nb)
            if p < P.HDR + 48:
                carry += p
                break
            out.append((t, p))
            nb -= p
    return out


def transform_gaming(sched, scn, k=1.0, align=False):
    """burst scaling at a fixed mean (E4): per gaming flow, every frame's payload total F_i (frames after the pre-phase)
    -> max(0, mean + k (F_i - mean)), then rescaled so the flow's total is unchanged, then re-fragmented. align=True also
    shifts each flow's frame times by its own phase so all 8 flows send their frames at the same instants."""
    out = []
    for f, s in zip(S.flows_of(scn), sched):
        if f["cls"] != "gaming":
            out.append(s)
            continue
        pre = [x for x in s["pkts"] if x[0] < P.PRE_S]
        fr = frames_of(s["pkts"], P.PRE_S)
        t = np.array([x[0] for x in fr])
        F = np.array([float(sum(x[1])) for x in fr])
        tot = F.sum()
        G = np.maximum(0.0, F.mean() + k * (F - F.mean()))
        G = G * (tot / G.sum())
        if align:
            ph = (t[0] - P.PRE_S) % (1.0 / P.GAMING_FPS)
            t = t - ph
        pk = pre + refragment(G.tolist(), t.tolist())
        pk.sort()
        out.append(dict(s, pkts=pk))
    return out


def gaming_sched_stats(sched, scn):
    """per-packet and per-frame statistics of the gaming class used by the stochastic models (measured window)"""
    t, b = class_arrivals(sched, scn, "gaming", T_LO, T_HI)
    return t, b


def mean_ci(x):
    x = np.asarray([v for v in x if v == v], float)
    if len(x) == 0:
        return float("nan"), float("nan")
    if len(x) == 1:
        return float(x[0]), 0.0
    tq = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228,
          11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131, 19: 2.093, 20: 2.086, 29: 2.045}
    df = len(x) - 1
    t = tq.get(df, 1.96 if df > 29 else tq[min(k for k in tq if k >= df)])
    h = t * x.std(ddof=1) / math.sqrt(len(x))
    return float(x.mean()), float(h)


# ------------------------------------------------------------------------------------------------ parallel runner
def pool_run(fn, jobs, procs=None):
    """run fn(job) over jobs in a forked pool (workers inherit registered scenarios), nice 19 applied by the caller"""
    from multiprocessing import get_context
    if procs is None:
        la = os.getloadavg()[0]
        procs = 3 if la < 14 else 2
        procs = min(procs, 6)
    log(f"pool: {len(jobs)} jobs on {procs} workers (1-min load {os.getloadavg()[0]:.1f})")
    out = []
    with get_context("fork").Pool(procs) as pool:
        for k, r in enumerate(pool.imap_unordered(fn, jobs, chunksize=1)):
            out.append(r)
            if (k + 1) % 25 == 0:
                log(f"  {k + 1}/{len(jobs)} done")
    return out


def voice_rate():
    return S.VOICE_WIRE / 1e6                                     # per call, Mbit/s wire


def L_max_bits():
    """largest packet the simulator sees in these scenarios (wire bytes) x 8; the simulator's own l_max_bytes (1514)
    only sets its link catch-up credit"""
    return (P.FRAG_PAY + P.OVH) * 8


def read_csv(path):
    """CSV rows back to dicts with numbers converted"""
    import csv as _csv
    out = []
    for r in _csv.DictReader(open(path)):
        d = {}
        for k, v in r.items():
            try:
                d[k] = int(v)
            except ValueError:
                try:
                    d[k] = float(v)
                except ValueError:
                    d[k] = v
        out.append(d)
    return out
