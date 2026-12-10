#!/usr/bin/env python3
"""ps_study3.py — plan v3 of the packet scheduler study (2026-10-07; results/pktsched/SPEC.md §11 has every change).

Scenarios (traffic offered, as fractions of the link rate C), configurations named in full, the simulator bridge, the
testbed runner (reuses ps_testbed's plumbing: attach, senders, meter, validity checks) and per-flow analysis.

  ps_study3.py sizes                     buffer sizes, largest frames, token-bucket depths (held-out seeds 6-15)
  ps_study3.py sim   --stage grid1 ...   simulator runs -> results/pktsched/v3/sim_<stage>.csv
  ps_study3.py tb    --stage pilot ...   testbed runs   -> results/pktsched/v3/tb_<stage>.csv
"""
import argparse
import csv
import json
import os
import random
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np

import ps_testbed as P

OUT = os.path.join(P.ROOT, "results", "pktsched", "v3")
CLS = P.CLS
PDB_MS = P.PDB_MS
# Scoring offset for the SIMULATOR only (14 Oct 2026, sensitivity check, opt-in; default 0 = unchanged). The simulator
# scores delay at the start of transmission; the testbed scores it at the phone, which adds the packet's own transmission
# and path jitter (measured 0.60-0.73 ms, results/pktsched/live_cont/gap_investigation.md). With PS_SCORE_OFFSET_MS set,
# a simulated packet counts as late if its delay + offset exceeds its budget. The scheduler's own rules are unchanged.
SCORE_OFFSET_MS = float(os.environ.get("PS_SCORE_OFFSET_MS", "0"))
GFBR = {"voice": 128_000, "gaming": 2_200_000}                 # per flow (plan v3: 8 x 2.2 + 4 x 0.128 = 18.1 < 20 Mbit/s)
PAY = {"voice": P.VOICE_PAY, "gaming": P.FRAG_PAY, "be": P.BE_PAY}
BUF_TIME = {"voice": 0.100, "gaming": 0.050, "be": 0.300}       # class buffer = its delay budget at the full link rate
BUF_MULT = {"voice": 8, "gaming": 8, "be": 24}                  # rounded down so it splits evenly over 1, 4, 6, 8 queues
VOICE_WIRE = P.VOICE_PPS * P.wire(P.VOICE_PAY) * 8             # 114.4 kbit/s per call
BE_MIN = 0.10                                                   # best-effort never offered below 0.1 C (always some backlog)
TOTAL = 1.10                                                    # grid scenarios: total offered 1.1 C (best-effort fills)
MON = (P.PRE_S + P.WARM_S, P.DUR_S, 0.5)                        # qdisc counters sampled every 0.5 s in the measured window


def buffers(C):
    return {c: int(BUF_TIME[c] * C / 8 / P.wire(PAY[c])) // BUF_MULT[c] * BUF_MULT[c] for c in CLS}


# ------------------------------------------------------------------------------------------------ scenarios
def _scn(C=20e6, nv=4, gaming=(), nb=6, be=None, heavy=None):
    vfrac = nv * VOICE_WIRE / C
    gsum = sum(gaming) / C
    if be is None:
        be = max(BE_MIN, TOTAL - vfrac - gsum) if nb else 0.0
    return dict(C=C, nv=nv, gaming=list(gaming), nb=nb, be=be * C, heavy=heavy)


def scenarios():
    S = {}
    for g in (0.60, 0.70, 0.80, 0.85, 0.90, 0.95, 1.00, 1.10):   # gaming load sweep, 8 equal flows
        S[f"g{g:.2f}"] = _scn(gaming=[g * 20e6 / 8] * 8)
    for k in (2, 4):                                          # one misbehaving gaming flow at k x GFBR, 7 at 0.8 x GFBR
        S[f"m{k}x"] = _scn(gaming=[k * GFBR["gaming"]] + [0.8 * GFBR["gaming"]] * 7, heavy=0)
    for T in (0.9, 1.1):                                      # traffic mixes (Grid 3)
        t = f"{T:.1f}"
        C = 20e6
        S[f"mix-gaming-heavy-{t}"] = _scn(nv=4, gaming=[0.75 * C / 8] * 8, nb=6, be=T - 4 * VOICE_WIRE / C - 0.75)
        S[f"mix-be-heavy-{t}"] = _scn(nv=4, gaming=[0.20 * C / 4] * 4, nb=6, be=T - 4 * VOICE_WIRE / C - 0.20)
        S[f"mix-balanced-{t}"] = _scn(nv=12, gaming=[0.45 * C / 8] * 8, nb=6, be=T - 12 * VOICE_WIRE / C - 0.45)
        S[f"mix-gaming-only-{t}"] = _scn(nv=0, gaming=[T * C / 8] * 8, nb=0, be=0.0)
        C6 = 6e6
        S[f"mix-voice-heavy-{t}"] = _scn(C=C6, nv=24, gaming=[0.25 * C6], nb=4, be=T - 24 * VOICE_WIRE / C6 - 0.25)
    S["mix-voice-only"] = _scn(C=6e6, nv=24, gaming=[], nb=0, be=0.0)
    return S


SCN = scenarios()
GRID_POINTS = ["g0.60", "g0.70", "g0.80", "g0.85", "g0.90", "g0.95", "g1.00", "g1.10", "m2x", "m4x"]
OPEN_POINTS = ["g0.60", "g0.70", "g0.80", "m2x"]              # ranked; g1.10 and m4x are the overload references


def flows_of(scn):
    """abstract flow list (fid, cls, j) of a scenario, fids 1.. in class order"""
    S = SCN[scn]
    n = {"voice": S["nv"], "gaming": len(S["gaming"]), "be": S["nb"]}
    out, fid = [], 1
    for c in CLS:
        for j in range(n[c]):
            out.append(dict(fid=fid, cls=c, j=j, heavy=(c == "gaming" and S["heavy"] == j)))
            fid += 1
    return out


def schedule(scn, rep):
    """per flow [(send time s, payload B)] for one (scenario, rep). Each flow has its own seeded RNG, so a flow's
    pattern does not depend on the other flows: voice phases, best-effort arrivals and gaming trace windows are the same
    in every scenario of a rep (paired comparisons across scenarios as well as across configurations)."""
    S = SCN[scn]
    C = S["C"]
    in_meas = lambda pk: sum(P.wire(p) for tt, p in pk if P.PRE_S + P.WARM_S <= tt < P.DUR_S) * 8 / P.MEAS_S
    out = []
    be_w = [3] + [1] * (S["nb"] - 1) if S["nb"] else []
    for f in flows_of(scn):
        c, j = f["cls"], f["j"]
        rng = np.random.default_rng([rep, CLS.index(c), j, 77])
        ph = rng.uniform(0, 0.020)
        pk = [(ph + 0.020 * i, PAY[c]) for i in range(int((P.PRE_S - ph) / 0.020))]     # near-idle pre-phase
        if c == "voice":
            ph = rng.uniform(0, 1.0 / P.VOICE_PPS)
            n = int((P.DUR_S - P.PRE_S - ph) * P.VOICE_PPS)
            pk += [(P.PRE_S + ph + i / P.VOICE_PPS, P.VOICE_PAY) for i in range(n)]
        elif c == "gaming":
            target = S["gaming"][j]
            m = target / 1e6 * P.FRAG_PAY / P.wire(P.FRAG_PAY)
            for _ in range(6):                                   # rescale the trace until the measured-window rate is on target
                g = P.gaming_frames(rep, j, np.random.default_rng([rep, j, 5]), m)
                got = in_meas(g)
                if abs(got / target - 1) < 0.003:
                    break
                m *= target / got
            pk += g
        else:
            lam = S["be"] * be_w[j] / sum(be_w) / (P.wire(P.BE_PAY) * 8)
            tt = P.PRE_S + rng.exponential(1.0 / lam)
            while tt < P.DUR_S:
                pk.append((tt, P.BE_PAY))
                tt += rng.exponential(1.0 / lam)
        pk.sort()
        out.append(dict(cls=c, j=j, pkts=pk))
    return out


def max_frame_pkts(scn, reps):
    """largest number of packets one well-behaved gaming flow sends at one instant (one frame), over the given reps. The
    misbehaving flow is left out: its frames not fitting its own queue is the policing we want, not a buffer artefact."""
    mx = 0
    for r in reps:
        for f, ff in zip(schedule(scn, r), flows_of(scn)):
            if f["cls"] != "gaming" or ff["heavy"]:
                continue
            t = np.array([x[0] for x in f["pkts"] if x[0] >= P.PRE_S])
            if len(t):
                _, cnt = np.unique(t, return_counts=True)
                mx = max(mx, int(cnt.max()))
    return mx


# ------------------------------------------------------------------------------------------------ configurations
SETUPS = ["1pc", "1pf"] + [f"4pc.{d}-{g}" for d in ("RR", "JSQP", "JSQB") for g in ("pkt", "flow")]
INNERS = ("RR", "LQF", "OHOL")
OUTERS = [("SP", None), ("WFQ", "gbr"), ("WFQ", "prio"), ("WFQ", "pdb"), ("EDF", None)]


def cid(setup="1pc", inner="-", outer="SP", wfq=None, order="FIFO", drop="tail", tb="none"):
    o = outer + (f"-{wfq}" if wfq else "")
    return f"{setup}|{inner if setup != '1pc' else '-'}|{o}|{order}|{drop}|{tb}"


def parse_cid(s):
    setup, inner, o, order, drop, tb = s.split("|")
    outer, _, wfq = o.partition("-")
    return dict(setup=setup, inner=inner, outer=outer, wfq=wfq or None, order=order, drop=drop, tb=tb)


BASELINE = cid()                                               # strict priority, 1 queue per class, arrival order, tail drop


def grid1_ids():
    out = []
    for setup in SETUPS:
        for inner in (("-",) if setup == "1pc" else INNERS):
            for outer, w in OUTERS:
                out.append(cid(setup, inner, outer, w))
    return out


ORDERS = ("FIFO", "EDFSEND", "EDFVC")
DROPS = ("tail", "late", "RED", "CODEL")


def full_name(c):
    """the configuration in plain words, every stage named (buffer sizes are not reported, by request)"""
    d = parse_cid(c) if isinstance(c, str) else c
    outer = {"SP": "strict priority (voice before gaming before best-effort)",
             "EDF": "earliest deadline first across classes (deadline = arrival + delay budget)",
             "EDFV": "voice first, then earliest deadline first between gaming and best-effort"}.get(d["outer"])
    if d["outer"] == "WFQ":
        outer = "weighted fair queueing, weights " + {"gbr": "from guaranteed rates", "prio": "from 3GPP priority levels",
                                                      "pdb": "from delay budgets"}[d["wfq"]]
    st = d["setup"]
    if st == "1q":
        return ("one shared queue for all traffic (no classes, no priority, as the stock Open5GS UPF); arrival order; "
                "drop when the buffer is full; no token bucket")
    if st == "1pc":
        q = "1 queue per class, no dispatch rule, no inner rule"
    else:
        inner = {"RR": "round robin", "LQF": "largest queue first", "OHOL": "oldest head of line"}[d["inner"]]
        if st == "1pf":
            q = f"1 queue per flow, inner rule {inner}"
        else:
            disp, gran = st.split(".")[1].split("-")
            dn = {"RR": "round robin", "JSQP": "join the shortest queue (packets)", "JSQB": "join the shortest queue (bytes)"}[disp]
            q = f"4 queues per class, dispatch {dn} {'per packet' if gran == 'pkt' else 'per flow'}, inner rule {inner}"
    order = {"FIFO": "arrival order", "EDFSEND": "earliest deadline first (deadline = send time + delay budget)",
             "EDFVC": "virtual clock at the guaranteed rate"}[d["order"]]
    drop = {"tail": "drop when the buffer is full", "late": "drop packets already past their deadline",
            "RED": "random early detection", "CODEL": "controlled delay (CoDel)"}[d["drop"]]
    tb = {"none": "no token bucket", "flow": "token bucket per flow at its guaranteed rate",
          "class": "token bucket per class at the sum of its guaranteed rates", "link": "one token bucket for the whole link"}[d["tb"]]
    return f"{outer}; {q}; {order}; {drop}; {tb}"


def nqueues(setup, nflow):
    if setup in ("1pc", "1q"):
        return {c: 1 for c in CLS}
    if setup == "1pf":
        return {c: min(P.PS_MAXQ if hasattr(P, "PS_MAXQ") else 8, max(1, nflow[c])) for c in CLS}
    return {c: 4 for c in CLS}


def wfq_weights(kind, scn):
    if kind == "prio":
        return (9, 6, 2)
    if kind == "pdb":
        return (3, 6, 1)
    S = SCN[scn]
    v = S["nv"] * GFBR["voice"] / S["C"]
    g = len(S["gaming"]) * GFBR["gaming"] / S["C"]
    v, g = max(round(10000 * v), 1), max(round(10000 * g), 1)
    return (v, g, max(10000 - v - g, 500))


def wfq_share(kind, scn, c):
    w = wfq_weights(kind, scn) if kind else (1, 1, 1)
    return w[CLS.index(c)] / sum(w)


_DEPTH = None


def bucket_depths():
    """zero-loss depths (wire bytes) for the normal traffic of each bucket, fitted on held-out seeds 6-15 of the m2x / m4x
    scenarios (council decision, decisions/council-transcript-20261007-token-bucket.md), +20 % margin, never below the
    largest frame. Cached in OUT/bucket_depths.json."""
    global _DEPTH
    if _DEPTH is not None:
        return _DEPTH
    path = os.path.join(OUT, "bucket_depths.json")
    if os.path.exists(path):
        _DEPTH = json.load(open(path))
        return _DEPTH

    def need(arr, rate):                                    # fluid backlog of the arrivals served at rate -> zero-loss depth
        arr = sorted(arr)
        b, t0, worst = 0.0, None, 0.0
        for t, L in arr:
            if t0 is not None:
                b = max(0.0, b - rate / 8 * (t - t0))
            b += L
            worst = max(worst, b)
            t0 = t
        return worst

    res = dict(flow_voice=0.0, flow_gaming=0.0, class_voice=0.0, class_gaming=0.0, link=0.0, frame=0.0, per_seed=[])
    for scn in ("m2x", "m4x"):
        S = SCN[scn]
        for rep in range(6, 16):
            sc = schedule(scn, rep)
            fl = flows_of(scn)
            pv, pg, allnorm = [], [], []
            for f, s in zip(fl, sc):
                a = [(t, P.wire(p)) for t, p in s["pkts"]]
                if f["cls"] == "voice":
                    res["flow_voice"] = max(res["flow_voice"], need(a, GFBR["voice"]))
                    pv += a; allnorm += a
                elif f["cls"] == "gaming" and not f["heavy"]:
                    res["flow_gaming"] = max(res["flow_gaming"], need(a, GFBR["gaming"]))
                    pg += a; allnorm += a
                    t = np.array([x[0] for x in a])
                    _, cnt = np.unique(t, return_counts=True)
                    res["frame"] = max(res["frame"], float(cnt.max() * P.wire(P.FRAG_PAY)))
            res["class_voice"] = max(res["class_voice"], need(pv, S["nv"] * GFBR["voice"]))
            res["class_gaming"] = max(res["class_gaming"], need(pg, len(S["gaming"]) * GFBR["gaming"]))
            res["link"] = max(res["link"], need(allnorm, S["C"]))
            res["per_seed"].append(dict(scn=scn, rep=rep, flow_gaming=res["flow_gaming"]))
    for k in ("flow_voice", "flow_gaming", "class_voice", "class_gaming", "link"):
        res[k] = int(max(res[k] * 1.2, res["frame"]))
    os.makedirs(OUT, exist_ok=True)
    json.dump(res, open(path, "w"), indent=1)
    _DEPTH = res
    return res


def settings(c, scn, flows):
    """-> (kv for psctl cfg, {bucket index: (cir, cbs)}, {fid: gfbr}, extra) of configuration c in scenario scn"""
    d = parse_cid(c)
    S = SCN[scn]
    C = int(S["C"])
    nflow = {k: sum(1 for f in flows if f["cls"] == k) for k in CLS}
    nq = nqueues(d["setup"], nflow)
    buf = buffers(C)
    qlim = {k: max(1, buf[k] // nq[k]) for k in CLS}
    if d["setup"] == "1q":                                          # one shared queue: all classes in class slot 0,
        qlim = {k: (sum(buf.values()) if k == CLS[0] else 1) for k in CLS}   # buffer = the three class buffers together
    mf = MAXFRAME.get(scn)
    if mf is None:
        mf = MAXFRAME[scn] = max_frame_pkts(scn, range(1, 11))
    climit = {k: (buf[k] if (k == "gaming" and nq[k] > 1 and mf > qlim[k]) else 0) for k in CLS}
    w = wfq_weights(d["wfq"], scn) if d["outer"] == "WFQ" else (1, 1, 1)
    if d["setup"] in ("1pc", "1q"):
        disp, gran, inner = "RR", "pkt", "RR"
    elif d["setup"] == "1pf":
        disp, gran, inner = "JSQP", "flow", d["inner"]              # each flow's first packet -> the queue with fewest flows
    else:
        disp, gran = d["setup"].split(".")[1].split("-")
        inner = d["inner"]
    addons = {"tail": 0, "late": 1, "RED": 2, "CODEL": 4}[d["drop"]]
    credit = 2 * (1514 * 8 * 1_000_000_000 // C)
    kv = dict(rate_bps=C, credit_ns=credit, pdb_ns=",".join(str(PDB_MS[k] * 1_000_000) for k in CLS),
              wfq_w=",".join(map(str, w)), codel_target_ns=5_000_000, codel_interval_ns=100_000_000, lew_tau_ns=100_000_000,
              lew_floor_Bps=C // 8 // 100, send_base_ns=0, nq=",".join(str(nq[k]) for k in CLS),
              qlimit=",".join(str(qlim[k]) for k in CLS), climit=",".join(str(climit[k]) for k in CLS), sp_order="0,1,2",
              wrr_quantum=",".join(["1514"] * 24), dispatch=P.ENUM["dispatch"][disp], gran=P.ENUM["gran"][gran],
              order={"FIFO": 0, "EDF": 1, "SPF": 2, "EDFVC": 3, "EDFSEND": 4}[d["order"]], addons=addons,
              inner=P.ENUM["inner"][inner], outer=P.ENUM["outer"]["SP" if d["setup"] == "1q" else d["outer"]], tb=P.ENUM["tb"][d["tb"]], latency_mask=0b011,
              red_minth_pct=25, red_maxth_pct=75, red_maxp_milli=100, red_wq_shift=9, audit=0)
    gf = {f["fid"]: GFBR.get(f["cls"], 0) for f in flows}
    bk = {}
    if d["tb"] != "none":
        D = bucket_depths()
        if d["tb"] == "flow":                                         # guaranteed flows only; best-effort is not policed
            for f in flows:
                if f["cls"] in GFBR:
                    bk[f["fid"]] = (GFBR[f["cls"]], D["flow_" + f["cls"]])
        elif d["tb"] == "class":
            for ci, k in enumerate(CLS[:2]):
                if nflow[k]:
                    bk[64 + ci] = (nflow[k] * GFBR[k], D["class_" + k])
        else:
            bk[67] = (C, D["link"])
    return kv, bk, gf, dict(nq=nq, climit=climit, disp=disp, gran=gran, inner=inner, w=w)


MAXFRAME = {}


# ------------------------------------------------------------------------------------------------ per-flow metrics
def group_metrics(per_flow, flows, scn):
    """per_flow: fid -> dict(sent, recv, late, recv_b, d (array of delays ms), reo, n_reo). Groups: the three classes,
    and in m-scenarios gaming_normal (the 7 flows at 0.8 GFBR) and gaming_heavy."""
    groups = {c: [f["fid"] for f in flows if f["cls"] == c] for c in CLS}
    if SCN[scn]["heavy"] is not None:
        groups["gaming_normal"] = [f["fid"] for f in flows if f["cls"] == "gaming" and not f["heavy"]]
        groups["gaming_heavy"] = [f["fid"] for f in flows if f["heavy"]]
    out = {}
    for gname, fids in groups.items():
        fs = [per_flow[x] for x in fids if x in per_flow]
        sent = sum(x["sent"] for x in fs)
        if not sent:
            continue
        recv = sum(x["recv"] for x in fs)
        late = sum(x["late"] for x in fs)
        d = np.concatenate([x["d"] for x in fs]) if fs else np.array([])
        reo = [100.0 * x["n_reo"] / max(1, x["n_ord"]) for x in fs]
        out[gname] = dict(sent=sent, lost_pct=100.0 * (sent - recv) / sent, late_pct=100.0 * late / sent,
                          miss_pct=100.0 * (sent - recv + late) / sent, thr_mbps=sum(x["recv_b"] for x in fs) * 8 / P.MEAS_S / 1e6,
                          offered_mbps=sum(x["sent_b"] for x in fs) * 8 / P.MEAS_S / 1e6,
                          d_mean=float(d.mean()) if len(d) else float("nan"),
                          d_p95=float(np.percentile(d, 95)) if len(d) else float("nan"),
                          d_p99=float(np.percentile(d, 99)) if len(d) else float("nan"),
                          d_max=float(d.max()) if len(d) else float("nan"),
                          reorder_mean=float(np.mean(reo)) if reo else 0.0, reorder_worst=float(max(reo)) if reo else 0.0,
                          flow_miss_worst=max(100.0 * (x["sent"] - x["recv"] + x["late"]) / max(1, x["sent"]) for x in fs))
    return out


def _reorder(seq_in_rx_order):
    sq = np.asarray(seq_in_rx_order)
    if len(sq) < 2:
        return 0, len(sq)
    mx = np.maximum.accumulate(sq)
    return int((sq[1:] < mx[:-1]).sum()), len(sq)


def per_flow_tb(info, recs, sched, flows):
    t_lo, t_hi = P.PRE_S + P.WARM_S, P.DUR_S
    out = {}
    for f, s in zip(flows, sched):
        a = P.parse_meter(recs[f["fid"]], len(s["pkts"]))
        st = np.array([x[0] for x in s["pkts"]])
        pay = np.array([x[1] for x in s["pkts"]])
        sent_m = (st >= t_lo) & (st < t_hi)
        r = dict(sent=int(sent_m.sum()), sent_b=int(pay[sent_m].sum()), recv=0, recv_b=0, late=0, d=np.array([]), n_reo=0, n_ord=0)
        if len(a):
            uniq, first = np.unique(a["seq"], return_index=True)
            u = a[first]
            owd = (u["rx"] - u["ns"]) / 1e6
            qd = owd - owd.min()
            m = (st[u["seq"]] >= t_lo) & (st[u["seq"]] < t_hi) & (qd <= P.LOSS_TIMEOUT_MS)
            r.update(recv=int(m.sum()), recv_b=int(pay[u["seq"][m]].sum()), late=int((qd[m] > PDB_MS[f["cls"]]).sum()), d=qd[m])
            order = np.argsort(a["rx"], kind="stable")
            keep = ((a["rx"] - a["ns"]) / 1e6 - owd.min()) <= P.LOSS_TIMEOUT_MS
            sq = a["seq"][order][keep[order]]
            sq = sq[(st[sq] >= t_lo) & (st[sq] < t_hi)]
            r["n_reo"], r["n_ord"] = _reorder(sq)
        out[f["fid"]] = r
    return out


def link_fill_tb(info, C, cfg):
    """from the qdisc counters sampled every 0.5 s: per interval with packets waiting at both ends, the delivered rate of
    every class (dequeued bytes / time, as the link carries them) and its sum vs C; and best-effort's share in intervals
    where it was waiting. -> dict"""
    rows = []
    for ln in info.get("monitor", []):
        try:
            _, ts, js = ln.split(" ", 2)
            rows.append((float(ts), json.loads(js)))
        except Exception:
            continue
    fill, be_sh, cls_rate = [], [], []
    for (t0, a), (t1, b) in zip(rows, rows[1:]):
        dt = t1 - t0
        if dt <= 0.2:
            continue
        q0, q1 = sum(a["qlen_p"]), sum(b["qlen_p"])
        rates = [(b["class"][i]["deq_b"] - a["class"][i]["deq_b"]) * 8 / dt for i in range(3)]
        if q0 > 0 and q1 > 0:
            fill.append(sum(rates) / C)
            cls_rate.append(rates)
        be0, be1 = sum(a["qlen_p"][16:24]), sum(b["qlen_p"][16:24])
        if be0 > 0 and be1 > 0:
            be_sh.append(rates[2] / C)
    return dict(n_backlogged=len(fill), fill_median=float(np.median(fill)) if fill else float("nan"),
                fill_min=float(np.min(fill)) if fill else float("nan"),
                fill_p10=float(np.percentile(fill, 10)) if fill else float("nan"),
                be_share_median=float(np.median(be_sh)) if be_sh else float("nan"),
                be_share_min=float(np.min(be_sh)) if be_sh else float("nan"), n_be_backlogged=len(be_sh),
                class_rate_mean=[float(x) for x in np.mean(cls_rate, axis=0)] if cls_rate else None)


# ------------------------------------------------------------------------------------------------ simulator bridge
T0 = 1.0


def sim_one(scn, rep, c, sched=None):
    from pktsched.config import SimConfig, ClassConfig
    from pktsched.sim import simulate
    flows = flows_of(scn)
    sched = sched or schedule(scn, rep)
    kv, bk, gf, ex = settings(c, scn, flows)
    d = parse_cid(c)
    S = SCN[scn]
    buf = buffers(int(S["C"]))
    rows = []
    oneq = d["setup"] == "1q"                                      # one shared queue: every packet in class slot 0
    for f, s in zip(flows, sched):
        ci = 0 if oneq else CLS.index(f["cls"])
        for k, (tt, pay) in enumerate(s["pkts"]):
            rows.append((T0 + tt, f["fid"], ci, P.wire(pay), k))
    rows.sort(key=lambda r: (r[0], r[1], r[4]))
    aqm = {"tail": None, "late": "edf_drop", "RED": "red", "CODEL": "codel"}[d["drop"]]
    classes = {}
    for ci, k in enumerate(CLS):
        classes[ci] = ClassConfig(n_queues=ex["nq"][k], buffer_pkts=(sum(buf.values()) if oneq and ci == 0 else buf[k]),
                                  ordering={"FIFO": "fifo", "EDFSEND": "edf", "EDFVC": "edf"}[d["order"]],
                                  aqm=(aqm if not (aqm == "edf_drop" and ci == 2) else None),
                                  dispatch={"RR": "rr", "JSQP": "jsq_p", "JSQB": "jsq_b"}[ex["disp"]],
                                  granularity={"pkt": "packet", "flow": "flow"}[ex["gran"]],
                                  inner={"RR": "rr", "LQF": "lqf", "OHOL": "ohol"}[ex["inner"]])
    pl = {"none": None, "flow": "flow", "class": "class", "link": "link"}[d["tb"]]
    sbk = {}
    for idx, (cir, cbs) in bk.items():
        if pl == "flow":
            sbk[idx] = (cir, cbs)
        elif pl == "class":
            sbk[idx - 64] = (cir, cbs)
        else:
            sbk["link"] = (cir, cbs)
    cfg = SimConfig(C_bps=float(S["C"]), l_max_bytes=1514, classes=classes,
                    outer="sp" if oneq else {"SP": "sp", "WFQ": "wfq", "EDF": "edf", "EDFV": "edfv"}[d["outer"]],
                    wfq_weights={i: float(x) for i, x in enumerate(ex["w"])}, deadline_mode="vc" if d["order"] == "EDFVC" else "pdb",
                    pdb_s={i: PDB_MS[k] / 1000 for i, k in enumerate(CLS)},
                    gfbr_bps={0: float(GFBR["voice"]), 1: float(GFBR["gaming"])},
                    gfbr_flow_bps={f["fid"]: float(gf[f["fid"]]) for f in flows if gf[f["fid"]]},
                    bucket_placement=pl, buckets=sbk, seed=rep,
                    class_limit={i: ex["climit"][k] for i, k in enumerate(CLS) if ex["climit"][k]},
                    )
    res = simulate(rows, cfg)
    if oneq:                                                        # report per real class (link fill, best-effort share)
        cmap = {f["fid"]: CLS.index(f["cls"]) for f in flows}
        res.cls = np.array([cmap[int(x)] for x in res.flow], dtype=res.cls.dtype)
    t_lo, t_hi = T0 + P.PRE_S + P.WARM_S, T0 + P.DUR_S
    per = {}
    for f in flows:
        ci = CLS.index(f["cls"])
        m = (res.flow == f["fid"]) & (res.arrival >= t_lo) & (res.arrival < t_hi)
        qd = (res.dequeue - res.arrival) * 1e3
        dl = m & res.delivered
        dl[dl] = qd[dl] <= P.LOSS_TIMEOUT_MS
        pay = res.size - P.OVH
        o = np.argsort(res.dequeue[dl], kind="stable")
        n_reo, n_ord = _reorder(res.seq[dl][o])
        per[f["fid"]] = dict(sent=int(m.sum()), sent_b=int(pay[m].sum()), recv=int(dl.sum()), recv_b=int(pay[dl].sum()),
                             late=int((qd[dl] + SCORE_OFFSET_MS > PDB_MS[f["cls"]]).sum()), d=qd[dl], n_reo=n_reo, n_ord=n_ord)
    g = group_metrics(per, flows, scn)
    # link fill and best-effort share, exact: per 0.5 s window of the measured period, from transmission times
    tx = res.delivered
    win = np.arange(t_lo, t_hi + 1e-9, 0.5)
    fill, besh = [], []
    for a, b in zip(win, win[1:]):
        inwin = tx & (res.dequeue >= a) & (res.dequeue < b)
        back_a = ((res.arrival < a) & ((~res.delivered & ~res.dropped) | (res.dequeue >= a)) & ~(res.dropped & (res.drop_time < a))).sum()
        back_b = ((res.arrival < b) & ((~res.delivered & ~res.dropped) | (res.dequeue >= b)) & ~(res.dropped & (res.drop_time < b))).sum()
        rate = [float(res.size[inwin & (res.cls == i)].sum()) * 8 / 0.5 for i in range(3)]
        if back_a > 0 and back_b > 0:
            fill.append(sum(rate) / S["C"])
        bea = ((res.cls == 2) & (res.arrival < a) & ((~res.delivered & ~res.dropped) | (res.dequeue >= a)) & ~(res.dropped & (res.drop_time < a))).sum()
        beb = ((res.cls == 2) & (res.arrival < b) & ((~res.delivered & ~res.dropped) | (res.dequeue >= b)) & ~(res.dropped & (res.drop_time < b))).sum()
        if bea > 0 and beb > 0:
            besh.append(rate[2] / S["C"])
    lf = dict(fill_median=float(np.median(fill)) if fill else float("nan"), fill_min=float(np.min(fill)) if fill else float("nan"),
              be_share_median=float(np.median(besh)) if besh else float("nan"))
    return g, lf


SIM_COLS = ["stage", "scn", "cfg", "rep", "group", "sent", "lost_pct", "late_pct", "miss_pct", "thr_mbps", "offered_mbps",
            "d_mean", "d_p95", "d_p99", "reorder_mean", "reorder_worst", "flow_miss_worst", "fill_median", "fill_min",
            "be_share_median"]


def _sim_job(a):
    stage, scn, rep, cfgs = a
    sched = schedule(scn, rep)
    out = []
    for c in cfgs:
        g, lf = sim_one(scn, rep, c, sched)
        for gn, r in g.items():
            out.append([stage, scn, c, rep, gn] + [r.get(k, "") for k in SIM_COLS[5:17]] +
                       [lf["fill_median"], lf["fill_min"], lf["be_share_median"]])
    return out


def sim_run(stage, scns, cfgs, reps, procs=16):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, f"sim_{stage}.csv")
    bucket_depths()
    for s in scns:                                       # warm the frame cache in the parent (workers inherit it)
        MAXFRAME.setdefault(s, max_frame_pkts(s, range(1, 11)))
    jobs = [(stage, s, r, cfgs) for s in scns for r in reps]
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(SIM_COLS)
        with Pool(procs) as pool:
            for k, rows in enumerate(pool.imap_unordered(_sim_job, jobs)):
                w.writerows(rows)
                fh.flush()
                if k % 10 == 0:
                    print(f"sim {stage}: {k + 1}/{len(jobs)}", flush=True)
    return path


# ------------------------------------------------------------------------------------------------ testbed
TB_COLS = ["run", "stage", "scn", "cfg", "rep", "group", "sent", "lost_pct", "late_pct", "miss_pct", "thr_mbps", "offered_mbps",
           "d_mean", "d_p95", "d_p99", "reorder_mean", "reorder_worst", "flow_miss_worst", "ooo_pct", "drop_tb", "drop_buf",
           "drop_red", "drop_codel", "drop_dl", "fill_median", "fill_min", "fill_p10", "be_share_median", "n_backlogged",
           "send_miss", "host_load", "valid", "invalid"]


def assign_roles(ue, gnb):
    """UEs with both dedicated QoS flows (voice QFI 2, gaming QFI 3) on N3, measured now; the rest carry only the default
    flow. The scheduler classifies by UE address, not by QFI, so a call on a default-flow UE is still voice to it."""
    import testbed_eval as t
    ips = t.ue_ips(ue, list(range(30)))
    qm = P.qfi_map(ue, gnb, ips)
    ok = [i for i, ip in enumerate(ips) if qm.get(ip, {}).get(P.PORT0["voice"]) == 2 and qm.get(ip, {}).get(P.PORT0["gaming"]) == 3]
    rest = [i for i in range(len(ips)) if i not in ok and ips[i]]
    return ips, ok, rest, qm


def bind(scn, ips, ok, rest):
    """abstract flows of scn -> testbed flows: gaming first on QoS UEs, then voice (QoS UEs first), best-effort on the rest"""
    fl = flows_of(scn)
    pool_q, pool_r = list(ok), list(rest)
    take = {}
    for c in ("gaming", "voice", "be"):
        for f in [x for x in fl if x["cls"] == c]:
            src = (pool_q or pool_r) if c != "be" else (pool_r or pool_q)
            if not src:
                raise RuntimeError(f"{scn}: not enough UEs")
            take[f["fid"]] = src.pop(0)
    out = []
    for f in fl:
        ti = take[f["fid"]]
        out.append(dict(f, tunnel=ti, ip=ips[ti], port=P.PORT0[f["cls"]] + f["j"], qos_flow=ti in ok))
    return out


def psctl_lines_v3(cfg, flows, audit=False):
    kv = dict(cfg["_kv"], audit=1 if audit else 0)
    L = [f"/tmp/psctl {P.PIN} reset", f"/tmp/psctl {P.PIN} cfg " + " ".join(f"{k}={v}" for k, v in kv.items())]
    for f in flows:
        L.append(f"/tmp/psctl {P.PIN} flow {f['fid']} {0 if cfg.get('setup') == '1q' else CLS.index(f['cls'])} {cfg['_gfbr'][str(f['fid'])]}")
    for idx, (cir, cbs) in cfg["_bk"].items():
        L.append(f"/tmp/psctl {P.PIN} bucket {idx} {int(cir)} {int(cbs)}")
    return L


P.psctl_lines = psctl_lines_v3


def send_base_hook(upf, t_start, clock_off):
    """the qdisc's CLOCK_MONOTONIC at the senders' time origin (PC2 time t_start = local time t_start + clock_off). The
    UPF container shares this host's kernel, so its monotonic clock is ours."""
    base = time.monotonic_ns() + int((t_start + clock_off - time.time()) * 1e9)
    P.upf_sh(upf, f"/tmp/psctl {P.PIN} cfg send_base_ns={base}\n")


def tb_run(jobs, stage, procs_note=""):
    """jobs: [(scn, cfg id, rep)] -> appends to OUT/tb_<stage>.csv; resumes (valid runs only count as done)"""
    os.makedirs(OUT, exist_ok=True)
    out_csv = os.path.join(OUT, f"tb_{stage}.csv")
    done = set()
    if os.path.exists(out_csv):
        for r in csv.DictReader(open(out_csv)):
            if r["valid"] == "1":
                done.add((r["scn"], r["cfg"], int(r["rep"])))
    todo = [j for j in jobs if (j[0], j[1], j[2]) not in done]
    print(f"{stage}: {len(jobs)} jobs, {len(todo)} to run", flush=True)
    if not todo:
        return out_csv
    upf, ue, gnb = P.pod("open5gs-upf2"), P.pod("ueransim-ue1"), P.pod("ueransim-gnb")
    upf0 = upf
    print(P.install(upf), flush=True)
    rp = os.path.join(OUT, "roles.json")
    if os.path.exists(rp) and time.time() - os.path.getmtime(rp) < 6 * 3600:
        R = json.load(open(rp))
        ips, ok, rest = R["ips"], R["ok"], R["rest"]
    else:
        ips, ok, rest, qm = assign_roles(ue, gnb)
        json.dump(dict(ips=ips, ok=ok, rest=rest, qfi=qm, t=time.time()), open(rp, "w"), indent=1)
    print(f"UEs with both dedicated QoS flows: {len(ok)}; others: {len(rest)}", flush=True)
    new = not os.path.exists(out_csv)
    fh = open(out_csv, "a", newline="")
    w = csv.writer(fh)
    if new:
        w.writerow(TB_COLS)
    by = {}
    for j in todo:
        by.setdefault((j[2], j[0]), []).append(j[1])
    keys = sorted(by)
    for rep, scn in keys:
        cfgs = by[(rep, scn)]
        random.Random(rep * 7919 + sum(map(ord, scn))).shuffle(cfgs)
        flows = bind(scn, ips, ok, rest)
        sched = schedule(scn, rep)
        S = SCN[scn]
        for c in cfgs:
            kv, bk, gf, ex = settings(c, scn, flows)
            cfg = dict(parse_cid(c), _id=c, _scn=scn, _kv=kv, _bk={str(k): v for k, v in bk.items()},
                       _gfbr={str(k): v for k, v in gf.items()}, _nq=ex["nq"], _climit=ex["climit"])
            for attempt in range(3):
                ok_, msg = P.node_ok()
                while not ok_:
                    print("node busy:", msg, flush=True)
                    time.sleep(30)
                    ok_, msg = P.node_ok()
                upf = P.pod("open5gs-upf2")
                if upf != upf0:
                    print(f"BLOCKED: UPF pod changed ({upf0} -> {upf}); sessions must be restored before resuming", flush=True)
                    fh.close()
                    return out_csv
                if attempt:
                    print(P.install(upf), flush=True)
                run_id = f"v3_{stage}__{scn}__{c.replace('|', '_')}__r{rep}__{time.strftime('%Y%m%d_%H%M%S')}"
                P.C_BPS = int(S["C"])                                   # analyse()'s link-rate check uses the scenario's C
                try:
                    info, recs = P.run_once(upf, ue, flows, cfg, sched, run_id, monitor=MON,
                                            pre_start=send_base_hook if parse_cid(c)["order"] == "EDFSEND" else None)
                    res, chk = P.analyse(info, recs, sched)
                    pf = per_flow_tb(info, recs, sched, flows)
                    g = group_metrics(pf, flows, scn)
                    lf = link_fill_tb(info, S["C"], cfg)
                except Exception as e:
                    print("run error", run_id, repr(e)[:400], flush=True)
                    try:
                        P.restore(upf)
                    except Exception:
                        pass
                    continue
                st = info["stats_after"]
                json.dump(dict(groups=g, checks=chk, link=lf), open(os.path.join(P.RAW, run_id, "analysis.json"), "w"),
                          indent=1, default=float)
                if chk["invalid"] and attempt < 2:
                    print("invalid, retrying:", run_id, chk["invalid"], flush=True)
                    continue
                cls_idx = {"voice": 0, "gaming": 1, "be": 2, "gaming_normal": 1, "gaming_heavy": 1}
                for gn, r in g.items():
                    sc = st["class"][cls_idx[gn]]
                    if gn.startswith("gaming_"):
                        fids = [f["fid"] for f in flows if f["cls"] == "gaming" and f["heavy"] == (gn == "gaming_heavy")]
                        fc = [st["flow"].get(str(x), {}) for x in fids]
                        sc = {k: sum(x.get(k, 0) for x in fc) for k in ("enq_p", "ooo_p", "drop_tb", "drop_buf", "drop_red", "drop_codel", "drop_dl")}
                    ooo = 100.0 * sc.get("ooo_p", 0) / max(1, sc.get("enq_p", 0))
                    w.writerow([run_id, stage, scn, c, rep, gn] + [r.get(k, "") for k in TB_COLS[6:18]] + [ooo] +
                               [sc.get(k, 0) for k in ("drop_tb", "drop_buf", "drop_red", "drop_codel", "drop_dl")] +
                               [lf["fill_median"], lf["fill_min"], lf["fill_p10"], lf["be_share_median"], lf["n_backlogged"],
                                st.get("n_sendmiss", 0), info["host_loadavg"][0], int(not chk["invalid"]), "; ".join(chk["invalid"])])
                fh.flush()
                print(f"{run_id} valid={not chk['invalid']} fill={lf['fill_median']:.3f} " +
                      " ".join(f"{k}: miss {v['miss_pct']:.2f}% thr {v['thr_mbps']:.2f}" for k, v in g.items()), flush=True)
                break
    fh.close()
    P.restore(P.pod("open5gs-upf2"))
    return out_csv


def audit(pairs, audit_s=8.0):
    """short audit-mode runs (every enqueue / dequeue / drop logged) replayed by ps_audit_check (0 mismatches required)"""
    import ps_audit_check as A
    upf, ue, gnb = P.pod("open5gs-upf2"), P.pod("ueransim-ue1"), P.pod("ueransim-gnb")
    print(P.install(upf), flush=True)
    R = json.load(open(os.path.join(OUT, "roles.json")))
    rows = []
    for scn, c in pairs:
        flows = bind(scn, R["ips"], R["ok"], R["rest"])
        lim = P.PRE_S + audit_s + 3
        sched = [dict(x, pkts=[p for p in x["pkts"] if p[0] < lim]) for x in schedule(scn, 99)]   # rep 99: not a study rep
        kv, bk, gf, ex = settings(c, scn, flows)
        cfg = dict(parse_cid(c), _id=c, _scn=scn, _kv=kv, _bk={str(k): v for k, v in bk.items()},
                   _gfbr={str(k): v for k, v in gf.items()}, _nq=ex["nq"], _climit=ex["climit"])
        rid = f"v3_audit__{scn}__{c.replace('|', '_')}__{time.strftime('%Y%m%d_%H%M%S')}"
        P.C_BPS = int(SCN[scn]["C"])
        info, recs = P.run_once(upf, ue, flows, cfg, sched, rid, audit_s=audit_s, dur=lim,
                                pre_start=send_base_hook if parse_cid(c)["order"] == "EDFSEND" else None)
        d = os.path.join(P.RAW, rid)
        rep = A.check(d, verbose=False)
        st = info["stats_after"]
        rows.append(dict(scn=scn, cfg=c, events=rep["events"], arrivals=rep["counts"].get("arrivals", 0),
                         delivered=rep["counts"].get("delivered", 0), mismatches=rep["n_errors"], ev_lost=st["ev_lost"],
                         send_miss=st.get("n_sendmiss", 0), ooo=[x.get("ooo_p", 0) for x in st["class"]],
                         errors=json.dumps(rep["errors"])[:800]))
        print(rows[-1], flush=True)
        try:
            os.remove(os.path.join(d, "audit.bin"))
        except OSError:
            pass
    with open(os.path.join(OUT, "audit_v3.csv"), "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        if f.tell() == 0:
            w.writeheader()
        w.writerows(rows)
    P.restore(P.pod("open5gs-upf2"))


# ------------------------------------------------------------------------------------------------ CLI
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["sizes", "sim", "tb", "names", "audit"])
    ap.add_argument("--stage", default="grid1")
    ap.add_argument("--scns", nargs="*")
    ap.add_argument("--cfgs", nargs="*")
    ap.add_argument("--cfgfile")
    ap.add_argument("--reps", type=int, nargs="*", default=[1, 2, 3])
    ap.add_argument("--procs", type=int, default=16)
    a = ap.parse_args()
    cfgs = a.cfgs or (json.load(open(a.cfgfile)) if a.cfgfile else grid1_ids())
    if a.cmd == "sizes":
        for C in (20e6, 6e6):
            print(f"C = {C / 1e6:.0f} Mbit/s: buffers {buffers(C)}")
        for s in SCN:
            S = SCN[s]
            print(f"{s:24s} C {S['C'] / 1e6:.0f}  voice {S['nv']:2d} ({S['nv'] * VOICE_WIRE / S['C']:.3f})  gaming {len(S['gaming'])} "
                  f"({sum(S['gaming']) / S['C']:.3f})  be {S['nb']} ({S['be'] / S['C']:.3f})  max frame {max_frame_pkts(s, [1, 2, 3])} pkts")
        print(json.dumps({k: v for k, v in bucket_depths().items() if k != "per_seed"}, indent=1))
    elif a.cmd == "names":
        for c in cfgs:
            print(c, "=>", full_name(c))
    elif a.cmd == "audit":
        audit([(s, c) for s in (a.scns or ["g1.10"]) for c in cfgs])
    elif a.cmd == "sim":
        print(sim_run(a.stage, a.scns or GRID_POINTS, cfgs, a.reps, a.procs))
    else:
        jobs = [(s, c, r) for s in (a.scns or GRID_POINTS) for c in cfgs for r in a.reps]
        print(tb_run(jobs, a.stage))


if __name__ == "__main__":
    main()
