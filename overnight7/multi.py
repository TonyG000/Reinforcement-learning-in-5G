#!/usr/bin/env python3
"""Multi-SLA study (21 Oct 2026): eight scheduler classes, one per 5QI of the 20-flow table, in the simulator.

Classes (index = strict-priority order by 3GPP TS 23.501 Table 5.7.4-1 priority level): 5QI 65 mission-critical
push-to-talk voice, 5QI 1 voice, 5QI 3 gaming, 5QI 2 conversational video, 5QI 4 buffered video (GBR), 5QI 6 TCP buffered
(non-GBR), 5QI 7 interactive gaming (non-GBR), 5QI 9 best effort. UPF delay budget per class = 20 % of the 3GPP packet
delay budget, never below 20 ms, except mission-critical voice (15 ms); gaming keeps the frozen 20 ms (core20).

Objective (score7, no best-effort floor): minus the sum over the five non-voice QoS classes (gaming, conversational
video, buffered video, TCP buffered, interactive gaming) of their late-or-lost percentages against their own budgets,
minus 100 for every voice class (push-to-talk, voice) above 1 % late-or-lost. Best effort is unscored (residual). One
gaming flow may run above its guaranteed rate (the heavy flow); it is scored apart, as before.

Mixes: the flow counts of the table (1 + 4 + 4 + 2 + 2 + 2 + 2 + 3 = 20 flows, 24 tunnels available); a distribution D
gives the shares of the elastic QoS load (everything but voice and push-to-talk) per class; the intensity rho scales
the elastic rates (rho = QoS offered load / link). Guaranteed rates are the per-flow rates at rho = 1 (so above rho = 1
flows exceed their guarantees, as in the gaming sweep). Best effort fills to 1.1 of the link, never below 0.1.

Usage: python3 overnight7/multi.py sweep [reps]     -> results/v7/sweep.jsonl (528 setups x distributions x rho)
       python3 overnight7/multi.py report           -> results/v7/multi_sweep.md
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p_ in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p_))
sys.path.insert(0, ROOT)
import ps_testbed as P                                             # noqa: E402
import ps_study3 as S                                              # noqa: E402
from pktsched.config import SimConfig, ClassConfig                 # noqa: E402
from pktsched.sim import simulate                                  # noqa: E402

C = 20e6
OUT = os.path.join(ROOT, "results", "v7")
T0 = 1.0
# name, 5QI, priority level, 3GPP PDB ms, UPF budget ms, GBR, payload B, traffic model
CT = [dict(name="ptt", qci=65, prio=7, pdb3=75, budget=15, gbr=True, pay=200, model="voice"),
      dict(name="voice", qci=1, prio=20, pdb3=100, budget=20, gbr=True, pay=200, model="voice"),
      dict(name="gaming", qci=3, prio=30, pdb3=50, budget=20, gbr=True, pay=1300, model="frames60"),
      dict(name="cvideo", qci=2, prio=40, pdb3=150, budget=30, gbr=True, pay=1300, model="frames30"),
      dict(name="bvideo", qci=4, prio=50, pdb3=300, budget=60, gbr=True, pay=1300, model="frames25"),
      dict(name="tcp", qci=6, prio=60, pdb3=300, budget=60, gbr=False, pay=1300, model="poisson"),
      dict(name="igame", qci=7, prio=70, pdb3=100, budget=20, gbr=False, pay=1300, model="frames60"),
      dict(name="be", qci=9, prio=90, pdb3=300, budget=300, gbr=False, pay=1300, model="poisson")]
NAMES = [c["name"] for c in CT]
IDX = {c["name"]: i for i, c in enumerate(CT)}
BY = {c["name"]: c for c in CT}
GBR = tuple(i for i, c in enumerate(CT) if c["gbr"])
LATENCY = tuple(i for i, c in enumerate(CT) if c["name"] != "be")
SCORED = ("gaming", "cvideo", "bvideo", "tcp", "igame")
HARD = ("ptt", "voice")
VOICE_WIRE = P.VOICE_PPS * P.wire(P.VOICE_PAY) * 8                # 114.4 kbit/s per call
VOICE_GFBR = 128_000
COUNTS = dict(ptt=1, voice=4, gaming=4, cvideo=2, bvideo=2, tcp=2, igame=2, be=3)
DISTS = {"gaming-heavy": dict(gaming=0.50, cvideo=0.20, bvideo=0.15, tcp=0.05, igame=0.10),
         "video-heavy": dict(gaming=0.20, cvideo=0.35, bvideo=0.30, tcp=0.10, igame=0.05),
         "balanced": dict(gaming=0.30, cvideo=0.25, bvideo=0.20, tcp=0.10, igame=0.15)}
HEAVY = {"gaming-heavy": None, "video-heavy": None, "balanced": 2.0}   # the balanced mix has one gaming flow at 2x its rate
RHOS = [0.6, 0.8, 1.0, 1.2, 1.4]
# extra named distributions (21 Oct 07:20, after Tony asked why the counts of the eight classes were not varied on the testbed):
# shares AND flow counts differ from the table; not part of the three pre-registered distributions
EXTRA = {"voice-video": dict(shares=dict(gaming=0.15, cvideo=0.35, bvideo=0.25, tcp=0.10, igame=0.15),
                             counts=dict(ptt=2, voice=6, gaming=2, cvideo=3, bvideo=3, tcp=2, igame=2, be=3), heavy=None),
         # 2 Dec 2026 stress cells (static-sweep diagnostics only, declared as such): where should queue layout matter?
         "balanced-heavy3": dict(shares=DISTS["balanced"], counts=COUNTS, heavy=3.0),                 # one gaming flow at 3x (top of the training range)
         "manyflows": dict(shares=DISTS["balanced"], counts=dict(ptt=2, voice=6, gaming=5, cvideo=3, bvideo=3, tcp=3, igame=3, be=3), heavy=2.0)}  # flow counts at the top of the training range


def mix_named(name, rho):
    if name in EXTRA:
        e = EXTRA[name]
        return mix(e["shares"], rho, e["counts"], e["heavy"], label=f"{name}-r{rho:.1f}") | {"dist": name}
    return mix(name, rho, COUNTS, HEAVY[name])
BE_MIN, TOTAL = 0.10, 1.10
PRE, WARM, DUR, MEAS = P.PRE_S, P.WARM_S, P.DUR_S, P.MEAS_S
FPS = {"frames60": 60, "frames30": 30, "frames25": 25}
SIGMA = {"frames30": 0.35, "frames25": 0.50}


def budget_ms(name):
    return BY[name]["budget"]


# ------------------------------------------------------------------------------------------------ mixes
def mix(dist, rho, counts=COUNTS, heavy_k=None, label=None):
    """-> dict(flows=[{fid, cls, j, rate, gfbr, heavy}], rho, rho_ach, dist, ...). rate = offered wire bit/s."""
    D = DISTS[dist] if isinstance(dist, str) else dist
    fixed = (counts["ptt"] + counts["voice"]) * VOICE_WIRE
    qos, qos_nom = rho * C - fixed, 1.0 * C - fixed
    flows, fid = [], 1
    for ct in CT:
        name, n = ct["name"], counts[ct["name"]]
        for j in range(n):
            if name in ("ptt", "voice"):
                r, g = VOICE_WIRE, VOICE_GFBR
            elif name == "be":
                r, g = None, 0
            else:
                r, g = D[name] * qos / n, (D[name] * qos_nom / n if ct["gbr"] else 0)
                if name == "gaming" and heavy_k and j == 0:
                    r = heavy_k * D[name] * qos_nom / n
            flows.append(dict(fid=fid, cls=name, j=j, rate=r, gfbr=g, heavy=bool(name == "gaming" and heavy_k and j == 0)))
            fid += 1
    offered = sum(f["rate"] for f in flows if f["rate"])
    be = max(BE_MIN * C, TOTAL * C - offered)
    for f in flows:
        if f["cls"] == "be":
            f["rate"] = be / counts["be"]
    return dict(label=label or f"{dist}-r{rho:.1f}", dist=dist if isinstance(dist, str) else "custom", shares=dict(D), rho=rho,
                rho_ach=offered / C, heavy_k=heavy_k, counts=dict(counts), be=be, flows=flows)


def regime(rho_ach):
    return "light" if rho_ach < 0.65 else ("near capacity" if rho_ach <= 1.0 else "overload")


# ------------------------------------------------------------------------------------------------ traffic
def _frag(t, nbytes, pay, carry):
    """one frame of nbytes payload at time t into fragments of <= pay bytes; tails too small for the header join the next"""
    out, nb = [], int(nbytes + carry)
    carry = nbytes + carry - nb
    while nb > 0:
        p = min(pay, nb)
        if p < P.HDR + 48:
            carry += p
            break
        out.append((t, p))
        nb -= p
    return out, carry


def _frames_synth(rng, fps, sigma, mean_payload_bps, pay):
    """frames at fps with lognormal sizes (sigma, mean 1), fragmented; payload bit/s target"""
    phase = rng.uniform(0, 1.0 / fps)
    per_frame = mean_payload_bps / fps / 8
    out, carry, k = [], 0.0, 0
    while True:
        a = PRE + phase + k / fps
        if a >= DUR:
            break
        L = rng.lognormal(-sigma ** 2 / 2, sigma)
        fr, carry = _frag(a, per_frame * L, pay, carry)
        out += fr
        k += 1
    return out


def _in_meas(pk):
    return sum(P.wire(p) for tt, p in pk if PRE + WARM <= tt < DUR) * 8 / MEAS


def flow_schedule(f, rep):
    """[(send time s, payload B)] of one flow; each flow has its own seeded RNG (paired across setups and mixes)"""
    ct = BY[f["cls"]]
    rng = np.random.default_rng([rep, IDX[f["cls"]], f["j"], 77])
    ph = rng.uniform(0, 0.020)
    pk = [(ph + 0.020 * i, ct["pay"]) for i in range(int((PRE - ph) / 0.020))]        # near-idle pre-phase
    target = f["rate"]
    if ct["model"] == "voice":
        ph = rng.uniform(0, 1.0 / P.VOICE_PPS)
        n = int((DUR - PRE - ph) * P.VOICE_PPS)
        pk += [(PRE + ph + i / P.VOICE_PPS, P.VOICE_PAY) for i in range(n)]
    elif ct["model"] == "frames60":                                 # the cloud-gaming trace (as the gaming sweep)
        m = target / 1e6 * P.FRAG_PAY / P.wire(P.FRAG_PAY)
        for _ in range(6):
            g = P.gaming_frames(rep, 10 * IDX[f["cls"]] + f["j"], np.random.default_rng([rep, IDX[f["cls"]], f["j"], 5]), m)
            got = _in_meas(g)
            if got <= 0 or target <= 0 or abs(got / target - 1) < 0.003:   # 5 Nov 07:50 guard: a flow with no packets in the window cannot be rescaled
                break
            m *= target / got
        pk += g
    elif ct["model"] in ("frames30", "frames25"):
        m = target * P.FRAG_PAY / P.wire(P.FRAG_PAY)
        for _ in range(6):
            g = _frames_synth(np.random.default_rng([rep, IDX[f["cls"]], f["j"], 9]), FPS[ct["model"]], SIGMA[ct["model"]], m, ct["pay"])
            got = _in_meas(g)
            if got <= 0 or target <= 0 or abs(got / target - 1) < 0.003:   # 5 Nov 07:50 guard: a flow with no packets in the window cannot be rescaled
                break
            m *= target / got
        pk += g
    else:                                                           # poisson
        lam = target / (P.wire(ct["pay"]) * 8)
        tt = PRE + rng.exponential(1.0 / lam)
        while tt < DUR:
            pk.append((tt, ct["pay"]))
            tt += rng.exponential(1.0 / lam)
    pk.sort()
    return pk


def schedule(mx, rep):
    return [flow_schedule(f, rep) for f in mx["flows"]]


# ------------------------------------------------------------------------------------------------ setups
def buffers():
    out = {}
    for ct in CT:
        ms = ct["budget"] if os.environ.get("BUF_MODE") == "budget" else ct["pdb3"]   # 2 Dec 2026 (TODO l.378 sensitivity): BUF_MODE=budget sizes buffers by the local UPF deadline instead of the 3GPP PDB
        b = int(ms / 1000 * C / 8 / P.wire(ct["pay"]))
        mult = 24 if ct["name"] == "be" else 8
        out[ct["name"]] = max(mult, b // mult * mult)
    return out


def nqueues(setup, nflow):
    if setup in ("1pc", "1q"):
        return {n: 1 for n in NAMES}
    if setup == "1pf":
        return {n: min(8, max(1, nflow[n])) for n in NAMES}
    return {n: 4 for n in NAMES}


def _need(arr, rate):
    """fluid backlog of arrivals (t, wire bytes) served at rate -> zero-loss depth (bytes)"""
    b, t0, worst = 0.0, None, 0.0
    for t, L in sorted(arr):
        if t0 is not None:
            b = max(0.0, b - rate / 8 * (t - t0))
        b += L
        worst = max(worst, b)
        t0 = t
    return worst


_DEPTH = {}


def depths(mx, rep):
    """zero-loss bucket depths (wire bytes, +20 %, never below the largest frame) for the compliant flows of this mix at
    rho = 1 (the guaranteed rates): per class for flow buckets and for class buckets"""
    key = (mx["dist"], json.dumps(mx["shares"], sort_keys=True), json.dumps(mx["counts"], sort_keys=True), rep)
    if key in _DEPTH:
        return _DEPTH[key]
    nom = mix(mx["shares"], 1.0, mx["counts"], None)
    for f in nom["flows"]:                                          # reference traffic = compliant flows at 0.8 of their guarantee
        if f["gfbr"] and f["cls"] not in ("ptt", "voice"):          # (as the gaming sweep fitted its depths on the 0.8 x GFBR flows);
            f["rate"] = 0.8 * f["gfbr"]                             # a bursty flow at exactly its guarantee needs an unbounded depth
    sc = schedule(nom, rep)
    res = {}
    for ct in CT:
        if not ct["gbr"]:
            continue
        fl = [(f, s) for f, s in zip(nom["flows"], sc) if f["cls"] == ct["name"]]
        per, agg, frame = 0.0, [], 0.0
        for f, s in fl:
            a = [(t, P.wire(p)) for t, p in s]
            per = max(per, _need(a, f["gfbr"]))
            agg += a
            t = np.array([x[0] for x in a])
            _, cnt = np.unique(t, return_counts=True)
            frame = max(frame, float(cnt.max() * P.wire(ct["pay"])))
        res["flow_" + ct["name"]] = int(max(per * 1.2, frame))
        res["class_" + ct["name"]] = int(max(_need(agg, sum(f["gfbr"] for f, _ in fl)) * 1.2, frame))
    _DEPTH[key] = res
    return res


def max_frame_pkts(sched, mx):
    out = {}
    for f, s in zip(mx["flows"], sched):
        t = np.array([x[0] for x in s])
        _, cnt = np.unique(t, return_counts=True)
        out[f["cls"]] = max(out.get(f["cls"], 0), int(cnt.max()) if len(cnt) else 0)   # a flow with no packets in the segment (4 Nov guard)
    return out


def settings(cid, mx, sched, rep):
    """-> (SimConfig, extra) of setup cid for mix mx"""
    d = S.parse_cid(cid)
    nflow = {n: sum(1 for f in mx["flows"] if f["cls"] == n) for n in NAMES}
    nq = nqueues(d["setup"], nflow)
    buf = buffers()
    qlim = {n: max(1, buf[n] // nq[n]) for n in NAMES}
    mf = max_frame_pkts(sched, mx)
    climit = {n: (buf[n] if (nq[n] > 1 and mf.get(n, 0) > qlim[n]) else 0) for n in NAMES}
    if d["setup"] in ("1pc", "1q"):
        disp, gran, inner = "RR", "pkt", "RR"
    elif d["setup"] == "1pf":
        disp, gran, inner = "JSQP", "flow", d["inner"]
    else:
        disp, gran = d["setup"].split(".")[1].split("-")
        inner = d["inner"]
    aqm = {"tail": None, "late": "edf_drop"}[d["drop"]]
    classes = {}
    for i, ct in enumerate(CT):
        n = ct["name"]
        classes[i] = ClassConfig(n_queues=nq[n], buffer_pkts=buf[n], ordering="fifo", aqm=(aqm if i in LATENCY else None),
                                 dispatch={"RR": "rr", "JSQP": "jsq_p", "JSQB": "jsq_b"}[disp], granularity={"pkt": "packet", "flow": "flow"}[gran],
                                 inner={"RR": "rr", "LQF": "lqf", "OHOL": "ohol"}[inner])
    pl = {"none": None, "flow": "flow", "class": "class", "flow3": "flow", "class3": "class"}[d["tb"]]
    three = d["tb"].endswith("3")                                  # 25 Nov 2026: trTCM, PIR = TB3_PIR x CIR, PBS = TB3_PBS x CBS, yellow admitted below TB3_YF of the backlog limit
    ext = (lambda cir, cbs: (cir, cbs, TB3_PIR * cir, TB3_PBS * cbs)) if three else (lambda cir, cbs: (cir, cbs))
    bk = {}
    if pl:
        D = depths(mx, rep)
        if pl == "flow":
            for f in mx["flows"]:
                if f["gfbr"]:
                    bk[f["fid"]] = ext(float(f["gfbr"]), float(D["flow_" + f["cls"]]))
        else:
            for i in GBR:
                n = NAMES[i]
                tot = sum(f["gfbr"] for f in mx["flows"] if f["cls"] == n)
                if tot:
                    bk[i] = ext(float(tot), float(D["class_" + n]))
    wk = {"gbr": "gbr", "prio": "prio", "pdb": "pdb"}.get(d["wfq"], "gbr")
    cfg = SimConfig(C_bps=C, l_max_bytes=1514, classes=classes, outer={"SP": "sp", "WFQ": "wfq"}[d["outer"]], wfq_weights=wk,
                    deadline_mode="pdb", pdb_s={i: ct["budget"] / 1000 for i, ct in enumerate(CT)},
                    gfbr_bps={i: float(np.mean([f["gfbr"] for f in mx["flows"] if f["cls"] == NAMES[i]] or [0])) for i in GBR},
                    gfbr_flow_bps={f["fid"]: float(f["gfbr"]) for f in mx["flows"] if f["gfbr"]},
                    prio_level={i: float(ct["prio"]) for i, ct in enumerate(CT)}, latency_classes=LATENCY, gbr_classes=GBR,
                    bucket_placement=pl, buckets=bk, yellow_frac=TB3_YF, seed=rep, class_limit={i: climit[ct["name"]] for i, ct in enumerate(CT) if climit[ct["name"]]})
    return cfg, dict(nq=nq, qlim=qlim, climit=climit, buf=buf, bk=bk)


# ------------------------------------------------------------------------------------------------ one simulation
def sim_one(mx, rep, cid, sched=None):
    sched = sched or schedule(mx, rep)
    cfg, ex = settings(cid, mx, sched, rep)
    rows = []
    for f, s in zip(mx["flows"], sched):
        ci = IDX[f["cls"]]
        for k, (tt, pay) in enumerate(s):
            rows.append((T0 + tt, f["fid"], ci, P.wire(pay), k))
    rows.sort(key=lambda r: (r[0], r[1], r[4]))
    res = simulate(rows, cfg)
    t_lo, t_hi = T0 + PRE + WARM, T0 + DUR
    qd = (res.dequeue - res.arrival) * 1e3
    per = {}
    for f in mx["flows"]:
        m = (res.flow == f["fid"]) & (res.arrival >= t_lo) & (res.arrival < t_hi)
        dl = m & res.delivered
        dl[dl] = qd[dl] <= P.LOSS_TIMEOUT_MS
        late = int((qd[dl] > budget_ms(f["cls"])).sum())
        per[f["fid"]] = dict(sent=int(m.sum()), recv=int(dl.sum()), late=late, recv_b=int((res.size[dl] - P.OVH).sum()),
                             sent_b=int((res.size[m] - P.OVH).sum()), d=qd[dl])
    groups = {n: [f["fid"] for f in mx["flows"] if f["cls"] == n and not f["heavy"]] for n in NAMES}
    if any(f["heavy"] for f in mx["flows"]):
        groups["gaming_heavy"] = [f["fid"] for f in mx["flows"] if f["heavy"]]
    g = {}
    for gname, fids in groups.items():
        fs = [per[x] for x in fids]
        sent = sum(x["sent"] for x in fs)
        if not sent:
            continue
        recv, late = sum(x["recv"] for x in fs), sum(x["late"] for x in fs)
        d = np.concatenate([x["d"] for x in fs]) if fs else np.array([])
        g[gname] = dict(sent=sent, lost_pct=100.0 * (sent - recv) / sent, late_pct=100.0 * late / sent, lol_pct=100.0 * (sent - recv + late) / sent,
                        thr_mbps=sum(x["recv_b"] for x in fs) * 8 / MEAS / 1e6, offered_mbps=sum(x["sent_b"] for x in fs) * 8 / MEAS / 1e6,
                        d_p95=float(np.percentile(d, 95)) if len(d) else float("nan"), d_mean=float(d.mean()) if len(d) else float("nan"),
                        flow_lol_worst=max(100.0 * (x["sent"] - x["recv"] + x["late"]) / max(1, x["sent"]) for x in fs))
    return g


def score7(g):
    """score7 of one run's group metrics (higher is better, at most 0)"""
    s = -sum(g[n]["lol_pct"] for n in SCORED if n in g)
    for n in HARD:
        if n in g and g[n]["lol_pct"] > 1.0:
            s -= 100.0
    return s


def voice_violation(g):
    return any(n in g and g[n]["lol_pct"] > 1.0 for n in HARD)


# threshold SLAs (21 Oct 00:15, chosen on the simulator tables before any testbed run, see DECISIONS7 11): a class pays its
# penalty when its late-or-lost % exceeds its threshold; 0.2 x the equal-weight sum breaks ties
SLA = {"ptt": (1.0, 100.0), "voice": (1.0, 100.0), "gaming": (2.0, 50.0), "cvideo": (3.0, 30.0), "bvideo": (5.0, 20.0), "igame": (5.0, 10.0), "tcp": (10.0, 5.0)}
OBJ = os.environ.get("OBJ7", "sla")


TB3_PIR = float(os.environ.get("TB3_PIR", "1.5"))                # 25 Nov 2026: trTCM peak rate as a multiple of the guaranteed rate
TB3_PBS = float(os.environ.get("TB3_PBS", "1.0"))                # trTCM peak burst as a multiple of the committed depth
TB3_YF = float(os.environ.get("TB3_YF", "0.5"))                  # yellow admitted while the class backlog is below this fraction of its limit
BETA = float(os.environ.get("BETA7", "0.2"))                     # 5 Nov 17:05: weight of the linear term (revision task 1b retrains at 0 and 0.5)


def score_sla(g):
    return -sum(pen for n, (thr, pen) in SLA.items() if n in g and g[n]["lol_pct"] > thr) - BETA * sum(g[n]["lol_pct"] for n in SCORED if n in g)


def objective(g, kind=None):
    kind = kind or OBJ
    return score_sla(g) if kind == "sla" else score7(g)


def obj_of(r, kind=None):
    """the objective of a stored sweep row (recomputed from its per-class results)"""
    return objective(r["groups"], kind)


# ------------------------------------------------------------------------------------------------ sweep
def all_setups():
    import overnight.sla as sla
    return sla.all_setups()


_G = {}


def _job(a):
    rep, cid = a
    mx, sched = _G["mx"], _G["sched"]
    t = time.time()
    try:
        g = sim_one(mx, rep, cid, sched)
        return dict(mix=mx["label"], dist=mx["dist"], rho=mx["rho"], rho_ach=mx["rho_ach"], rep=rep, cid=cid, s7=score7(g), sla=score_sla(g), viol=voice_violation(g),
                    groups={k: {kk: (vv if not isinstance(vv, np.ndarray) else None) for kk, vv in v.items()} for k, v in g.items()}, secs=time.time() - t)
    except Exception as e:                                          # noqa: BLE001
        return dict(mix=mx["label"], rho=mx["rho"], rep=rep, cid=cid, error=repr(e))


def points(dists=None, rhos=None):
    out = []
    for dn in (dists or DISTS):
        for rho in (rhos or RHOS):
            out.append(mix(dn, rho, COUNTS, HEAVY[dn]))
    return out


def sweep(reps=(1,), procs=16, cids=None, pts=None, path=None):
    from multiprocessing import Pool
    os.makedirs(OUT, exist_ok=True)
    path = path or os.path.join(OUT, "sweep.jsonl")
    cids = cids or all_setups()
    done = set()
    if os.path.exists(path):
        for ln in open(path):
            r = json.loads(ln)
            done.add((r["mix"], r["rep"], r["cid"]))
    for mx in (pts or points()):
        for rep in reps:
            todo = [(rep, c) for c in cids if (mx["label"], rep, c) not in done]
            if not todo:
                continue
            _G["mx"], _G["sched"] = mx, schedule(mx, rep)
            depths(mx, rep)
            t = time.time()
            with Pool(procs) as pool, open(path, "a") as fh:
                for r in pool.imap_unordered(_job, todo, chunksize=4):
                    fh.write(json.dumps(r) + "\n")
            print(f"{mx['label']} rep {rep}: {len(todo)} setups in {time.time() - t:.0f} s (rho_ach {mx['rho_ach']:.2f})", flush=True)


def load(path=None):
    path = path or os.path.join(OUT, "sweep.jsonl")
    R = [json.loads(ln) for ln in open(path)]
    return [r for r in R if "error" not in r], [r for r in R if "error" in r]


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "sweep"
    if cmd == "sweep":
        reps = tuple(int(x) for x in sys.argv[2].split(",")) if len(sys.argv) > 2 else (1,)
        sweep(reps)
    elif cmd == "time":
        mx = points(["balanced"], [1.2])[0]
        sc = schedule(mx, 1)
        for cid in ("1pc|-|SP|FIFO|tail|none", "1pf|OHOL|WFQ-prio|FIFO|late|flow", "4pc.JSQB-flow|OHOL|WFQ-gbr|FIFO|late|class"):
            t = time.time()
            g = sim_one(mx, 1, cid, sc)
            print(cid, f"{time.time() - t:.1f} s", f"score7 {score7(g):.2f}", {k: round(v["lol_pct"], 1) for k, v in g.items()})
    elif cmd == "mixes":
        for mx in points():
            print(mx["label"], f"rho_ach {mx['rho_ach']:.2f}", regime(mx["rho_ach"]), [(f["cls"], round(f["rate"] / 1e6, 2), round(f["gfbr"] / 1e6, 2)) for f in mx["flows"] if f["j"] == 0])
