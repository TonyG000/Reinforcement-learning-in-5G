#!/usr/bin/env python3
"""ps_testbed.py — the packet scheduler study on the testbed (results/pktsched/SPEC.md, §11 amendments included).

The whole pipeline (classify -> token bucket -> dispatch -> within-queue ordering -> inner rule -> outer rule, paced link)
runs as the BPF qdisc `pktsched` (scripts/rl/bpfsched/) at the root of UPF2's N3 interface. Flow ids reach it in skb->mark
from a stock clsact egress u32 filter on the inner destination IP (offset 60 from the outer IP header).

Traffic: per (regime, rep) one schedule of every packet (send time, payload size) per flow, generated here from the seed,
replayed identically for every configuration by a sender per flow on PC2. Every packet carries (flow, sequence number,
actual send time); the UE-side meter records every packet's kernel receive timestamp. So per packet: delivered or lost,
one-way delay, arrival order. Queueing delay = one-way delay - the flow's minimum one-way delay in the run (the minimum
is reached in the near-idle pre-phase: propagation + clock offset).

  ps_testbed.py install                 copy loader / psctl / pktsched.bpf.o into the UPF pod and register the qdisc type
  ps_testbed.py qfi                     which UEs have their voice (QFI 2) and gaming (QFI 3) flows on N3
  ps_testbed.py verify                  controlled-traffic checks (pacing, bucket, SP, WFQ shares, EDF-FIFO identity)
  ps_testbed.py audit                   short audit-mode runs, decision log replayed by ps_audit_check.py
  ps_testbed.py campaign [--reps 5]     the experiment grid (Tasks 2, 3, 4, 6, 7), both regimes
  ps_testbed.py restore                 N3 back to its clean state (no root qdisc, no clsact)
"""
import argparse
import base64
import csv
import hashlib
import json
import os
import random
import struct
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np

import testbed_eval as t

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
BPF = os.path.join(HERE, "bpfsched")
RAW = os.path.join(ROOT, "results", "raw", "pktsched")
PIN = "/sys/fs/bpf/pktsched"
NS = t.NS
PC2 = t.SRV_IP

# ------------------------------------------------------------------------------------------------ scenario (SPEC §11)
C_BPS = 20_000_000                         # link rate, wire bits/s
OVH = 86                                   # N3 frame = payload + 86 B (Ethernet 14, outer IP 20, UDP 8, GTP-U 16, inner IP/UDP 28)
HDR = 16                                   # our payload header: flow (I), seq (I), send time ns (Q)
PRE_S, WARM_S, MEAS_S, TAIL_S = 3.0, 2.0, 30.0, 5.5
LOSS_TIMEOUT_MS = 5000.0                    # a packet not delivered within 5 s of being sent counts as lost (testbed and simulator)
DUR_S = PRE_S + WARM_S + MEAS_S
CLS = ("voice", "gaming", "be")
N_FLOWS = {"voice": 4, "gaming": 4, "be": 6}
VOICE_PPS, VOICE_PAY = 50, 200
GAMING_FPS, GAMING_MEAN_MBPS, FRAG_PAY = 60, 2.5, 1300
BE_PAY = 1300
BE_WEIGHTS = (3, 1, 1, 1, 1, 1)
GFBR = {"voice": 128_000, "gaming": 3_200_000}
PDB_MS = {"voice": 100, "gaming": 50, "be": 300}               # 3GPP TS 23.501 Table 5.7.4-1 (5QI 1, 3, 9)
BUF = {"voice": 128, "gaming": 128, "be": 1500}
RHO = {"light": 0.70, "overload": 1.25, "gbr-overload": 1.25}
GAMING_MEAN = {"light": 2.5, "overload": 2.5, "gbr-overload": 4.0}   # Mbit/s payload per gaming flow
PORT0 = {"voice": 17000, "gaming": 27800, "be": 7000}          # UE-side port selects the QoS flow (SDF ranges)
CBS_S = 0.050
WFQ_W = {"gbr": None, "prio": (9, 6, 2), "pdb": (3, 6, 1)}      # W-GBR computed from GFBR (per 10 000)
CREDIT_NS = 2 * (1514 * 8 * 1_000_000_000 // C_BPS)             # catch-up credit: 2 maximum-size packet times


def wire(pay):
    return pay + OVH


def voice_wire_bps():
    return VOICE_PPS * wire(VOICE_PAY) * 8


def gaming_wire_bps():
    return GAMING_MEAN_MBPS * 1e6 * wire(FRAG_PAY) / FRAG_PAY      # fragments are full except each frame's last


def be_wire_total(regime):
    gbr = N_FLOWS["voice"] * voice_wire_bps() + N_FLOWS["gaming"] * gaming_wire_bps()
    return RHO[regime] * C_BPS - gbr


def wgbr_weights():
    v = N_FLOWS["voice"] * GFBR["voice"] / C_BPS
    g = N_FLOWS["gaming"] * GFBR["gaming"] / C_BPS
    return (round(10000 * v), round(10000 * g), 10000 - round(10000 * v) - round(10000 * g))


def bucket_rates():
    """SPEC §11: per flow r_f = GFBR (voice, gaming), (C - sum GFBR) / n_BE (best-effort); class = sum; link = C."""
    gsum = N_FLOWS["voice"] * GFBR["voice"] + N_FLOWS["gaming"] * GFBR["gaming"]
    r = {"voice": GFBR["voice"], "gaming": GFBR["gaming"], "be": (C_BPS - gsum) / N_FLOWS["be"]}
    return r, {c: r[c] * N_FLOWS[c] for c in CLS}, C_BPS


# ------------------------------------------------------------------------------------------------ schedules
def gaming_frames(rep, j, rng, mean_mbps=GAMING_MEAN_MBPS):
    """60 fps frames whose sizes integrate the cloud-gaming trace (10 ms bins, test_admission_police.gaming_schedule:
    a window of one PSNow / Stadia session rescaled to the mean) over each frame interval; fragmented into <= 1300 B."""
    from test_admission_police import gaming_schedule
    ser, dt = gaming_schedule("trace", mean_mbps=mean_mbps, seconds=int(MEAS_S + WARM_S + 6), seed=1000 * rep + j)
    ser = np.asarray(ser)
    cum = np.concatenate([[0.0], np.cumsum(ser * 1e6 / 8 * dt)])          # bytes up to the end of each bin
    phase = rng.uniform(0, 1.0 / GAMING_FPS)
    out = []
    k = 0
    carry = 0.0
    while True:
        a = PRE_S + phase + k / GAMING_FPS
        if a >= DUR_S:
            break
        x0, x1 = (a - PRE_S) / dt, (a - PRE_S + 1.0 / GAMING_FPS) / dt
        b = float(np.interp(x1, np.arange(len(cum)), cum) - np.interp(x0, np.arange(len(cum)), cum)) + carry
        nb = int(b)
        carry = b - nb
        while nb > 0:                                                    # back-to-back fragments of one frame
            p = min(FRAG_PAY, nb)
            if p < HDR + 48:                                             # a tail too small for our header joins the next frame
                carry += p
                break
            out.append((a, p))
            nb -= p
        k += 1
    return out


SWEEP_BE_FRAC = 0.5                         # gaming-load sweep: best-effort offered at 0.5 C (wire) at every gaming load
SWEEP_LOADS = (0.60, 0.80, 0.90, 1.00, 1.10, 1.25)


def sweep_schedule(frac, rep):
    """gaming-load sweep: gaming offered at frac * C (wire, measured window), voice as always, best-effort at
    SWEEP_BE_FRAC * C. Within a rep only the gaming load changes: same trace windows, frame phases, voice phases and
    best-effort arrival times at every load (the RNG does not depend on frac)."""
    from test_admission_police import gaming_schedule  # noqa: F401  (gaming_frames imports it)
    in_meas = lambda pk: sum(wire(p) for tt, p in pk if PRE_S + WARM_S <= tt < DUR_S) * 8 / MEAS_S
    target = frac * C_BPS
    m = target / N_FLOWS["gaming"] / 1e6 * FRAG_PAY / wire(FRAG_PAY)
    for _ in range(4):                                                    # rescale the mean until the wire load is on target
        g_rng = np.random.default_rng(7_000_003 * rep + 11)
        gam = {j: gaming_frames(rep, j, g_rng, m) for j in range(N_FLOWS["gaming"])}
        got = sum(in_meas(v) for v in gam.values())
        if abs(got / target - 1) < 0.005:
            break
        m *= target / got
    rng = np.random.default_rng(7_000_003 * rep)
    be_tot = SWEEP_BE_FRAC * C_BPS
    flows = []
    for c in CLS:
        for j in range(N_FLOWS[c]):
            pk = []
            pre_pay = VOICE_PAY if c == "voice" else FRAG_PAY if c == "gaming" else BE_PAY
            ph = rng.uniform(0, 0.020)
            pk += [(ph + 0.020 * i, pre_pay) for i in range(int((PRE_S - ph) / 0.020))]
            if c == "voice":
                ph = rng.uniform(0, 1.0 / VOICE_PPS)
                n = int((DUR_S - PRE_S - ph) * VOICE_PPS)
                pk += [(PRE_S + ph + i / VOICE_PPS, VOICE_PAY) for i in range(n)]
            elif c == "gaming":
                pk += gam[j]
            else:
                lam = be_tot * BE_WEIGHTS[j] / sum(BE_WEIGHTS) / (wire(BE_PAY) * 8)
                tt = PRE_S + rng.exponential(1.0 / lam)
                while tt < DUR_S:
                    pk.append((tt, BE_PAY))
                    tt += rng.exponential(1.0 / lam)
            flows.append(dict(cls=c, j=j, pkts=pk))
    return flows


def schedule(regime, rep):
    """-> list of flows: dict(cls, j, pkts=[(t_s, payload)]) for one (regime, rep); deterministic. Regimes "gX.XX" are the
    gaming-load sweep (sweep_schedule)."""
    if regime.startswith("g") and regime[1:2].isdigit():
        return sweep_schedule(float(regime[1:]), rep)
    rng = np.random.default_rng(1_000_003 * rep + {"light": 0, "overload": 1, "gbr-overload": 2}[regime])
    flows = []
    gam = {j: gaming_frames(rep, j, rng, GAMING_MEAN[regime]) for j in range(N_FLOWS["gaming"])}
    in_meas = lambda pk: sum(wire(p) for tt, p in pk if PRE_S + WARM_S <= tt < DUR_S) * 8 / MEAS_S
    be_tot = RHO[regime] * C_BPS - N_FLOWS["voice"] * voice_wire_bps() - sum(in_meas(v) for v in gam.values())
    for c in CLS:
        for j in range(N_FLOWS[c]):
            pk = []
            pre_pay = VOICE_PAY if c == "voice" else FRAG_PAY if c == "gaming" else BE_PAY
            ph = rng.uniform(0, 0.020)
            pk += [(ph + 0.020 * i, pre_pay) for i in range(int((PRE_S - ph) / 0.020))]   # near-idle pre-phase
            if c == "voice":
                ph = rng.uniform(0, 1.0 / VOICE_PPS)
                n = int((DUR_S - PRE_S - ph) * VOICE_PPS)
                pk += [(PRE_S + ph + i / VOICE_PPS, VOICE_PAY) for i in range(n)]
            elif c == "gaming":
                pk += gam[j]
            else:
                r_wire = be_tot * BE_WEIGHTS[j] / sum(BE_WEIGHTS)
                lam = r_wire / (wire(BE_PAY) * 8)                       # packets/s
                tt = PRE_S + rng.exponential(1.0 / lam)
                while tt < DUR_S:
                    pk.append((tt, BE_PAY))
                    tt += rng.exponential(1.0 / lam)
            flows.append(dict(cls=c, j=j, pkts=pk))
    return flows


# ------------------------------------------------------------------------------------------------ configurations
BASE = dict(nq=(1, 1, 1), dispatch="RR", gran="pkt", order="FIFO", addons=(), inner="RR", outer="SP", wfq=None, tb="none",
            wrr=None)


def C_(**kw):
    d = dict(BASE)
    d.update(kw)
    return d


def configs():
    """-> {name: config}: Tasks 2, 3, 4, 6, 7 (SPEC §3-§7, §11). The baseline (N = 1, FIFO, SP, no bucket) is shared."""
    out = {}
    N4 = (1, 4, 4)
    for d in ("RR", "JSQP", "JSQB", "LEW"):                              # Task 2: dispatch, inner RR
        for g in ("pkt", "flow"):
            out[f"T2_{d}_{g}"] = C_(nq=N4, dispatch=d, gran=g)
    for d in ("RR", "JSQB", "LEW"):                                      # Task 2: LEW under unequal service (inner WRR 1:2:3:4)
        out[f"T2w_{d}"] = C_(nq=N4, dispatch=d, inner="WRR", wrr=(1, 2, 3, 4))
    out["BASE"] = C_()                                                   # = T3 FIFO = T6 none = T7 SP
    for o in ("EDF", "EDFVC", "SPF"):                                    # Task 3: ordering
        out[f"T3_{o}"] = C_(order=o)
    for a in ("EDFDROP", "RED", "CODEL"):
        out[f"T3_FIFO+{a}"] = C_(addons=(a,))
    for i in ("RR", "LQF", "OHOL"):                                      # Task 4: inner x dispatch
        for d in ("RR", "JSQB", "LEW"):
            if (i, d) == ("RR", "RR") or (i, d) == ("RR", "JSQB") or (i, d) == ("RR", "LEW"):
                continue                                                 # = T2_<d>_pkt
            out[f"T4_{i}_{d}"] = C_(nq=N4, dispatch=d, inner=i)
    for b in ("flow", "class", "link"):                                  # Task 6: bucket placement at equal total rate
        out[f"T6_{b}"] = C_(tb=b)
    for w in ("gbr", "prio", "pdb"):                                     # Task 7: outer rule
        out[f"T7_WFQ-{w}"] = C_(outer="WFQ", wfq=w)
    out["T7_EDF"] = C_(outer="EDF")
    return out


def sweep_configs(outer="SP"):
    """gaming-load sweep grid (2026-10-05 request): N = 1 FIFO / EDF-VC / FIFO+EDF-drop / FIFO+RED / FIFO+CoDel, and N = 4
    (gaming and best-effort) with per-packet dispatch RR / JSQ-b / LEW x inner OHOL / RR; outer SP or WFQ (W-PDB)"""
    pre, ok = ("S", dict(outer="SP")) if outer == "SP" else ("W", dict(outer="WFQ", wfq="pdb"))
    out = {f"{pre}_FIFO": C_(**ok), f"{pre}_EDFVC": C_(order="EDFVC", **ok), f"{pre}_EDFDROP": C_(addons=("EDFDROP",), **ok),
           f"{pre}_RED": C_(addons=("RED",), **ok), f"{pre}_CODEL": C_(addons=("CODEL",), **ok)}
    for d in ("RR", "JSQB", "LEW"):
        for i in ("OHOL", "RR"):
            out[f"{pre}_N4_{d}_{i}"] = C_(nq=(1, 4, 4), dispatch=d, inner=i, **ok)
    return out


def grid(name):
    return {"main": configs, "sp": lambda: sweep_configs("SP"), "wfq": lambda: sweep_configs("WFQ")}[name]()


ENUM = dict(dispatch={"RR": 0, "JSQP": 1, "JSQB": 2, "LEW": 3}, gran={"pkt": 0, "flow": 1},
            order={"FIFO": 0, "EDF": 1, "SPF": 2, "EDFVC": 3}, addons={"EDFDROP": 1, "RED": 2, "CODEL": 4},
            inner={"RR": 0, "LQF": 1, "OHOL": 2, "WRR": 3}, outer={"SP": 0, "WFQ": 1, "EDF": 2, "EDFV": 3},
            tb={"none": 0, "flow": 1, "class": 2, "link": 3})


def cfg_kv(cfg, audit=False):
    """the ps_cfg field values (psctl cfg key=value) of a configuration"""
    nq = cfg["nq"]
    qlim = [max(1, BUF[c] // n) for c, n in zip(CLS, nq)]
    w = wgbr_weights() if cfg["wfq"] == "gbr" else (WFQ_W[cfg["wfq"]] if cfg["wfq"] else (1, 1, 1))
    wrr = [0] * 24
    if cfg["wrr"]:
        for c in range(3):
            for q in range(nq[c]):
                wrr[c * 8 + q] = 1514 * cfg["wrr"][q % len(cfg["wrr"])]
    else:
        wrr = [1514] * 24
    kv = dict(rate_bps=C_BPS, credit_ns=CREDIT_NS, pdb_ns=",".join(str(PDB_MS[c] * 1_000_000) for c in CLS),
              wfq_w=",".join(map(str, w)), codel_target_ns=5_000_000, codel_interval_ns=100_000_000, lew_tau_ns=100_000_000,
              lew_floor_Bps=C_BPS // 8 // 100, nq=",".join(map(str, nq)), qlimit=",".join(map(str, qlim)), sp_order="0,1,2",
              wrr_quantum=",".join(map(str, wrr)), dispatch=ENUM["dispatch"][cfg["dispatch"]], gran=ENUM["gran"][cfg["gran"]],
              order=ENUM["order"][cfg["order"]], addons=sum(ENUM["addons"][a] for a in cfg["addons"]),
              inner=ENUM["inner"][cfg["inner"]], outer=ENUM["outer"][cfg["outer"]], tb=ENUM["tb"][cfg["tb"]],
              latency_mask=0b011, red_minth_pct=25, red_maxth_pct=75, red_maxp_milli=100, red_wq_shift=9,
              audit=1 if audit else 0)
    return kv


def psctl_lines(cfg, flows, audit=False):
    """psctl commands that set the whole configuration (after a reset)."""
    kv = cfg_kv(cfg, audit)
    L = [f"/tmp/psctl {PIN} reset", f"/tmp/psctl {PIN} cfg " + " ".join(f"{k}={v}" for k, v in kv.items())]
    L.append(f"/tmp/psctl {PIN} flow 0 2 0")                            # unmatched traffic = best-effort flow 0
    for f in flows:
        ci = CLS.index(f["cls"])
        L.append(f"/tmp/psctl {PIN} flow {f['fid']} {ci} {GFBR.get(f['cls'], 0)}")
    rf, rc, rl = bucket_rates()
    if cfg["tb"] == "flow":
        for f in flows:
            r = rf[f["cls"]]
            L.append(f"/tmp/psctl {PIN} bucket {f['fid']} {int(r)} {int(r * CBS_S / 8)}")
    elif cfg["tb"] == "class":
        for ci, c in enumerate(CLS):
            L.append(f"/tmp/psctl {PIN} bucket {64 + ci} {int(rc[c])} {int(rc[c] * CBS_S / 8)}")
    elif cfg["tb"] == "link":
        L.append(f"/tmp/psctl {PIN} bucket 67 {int(rl)} {int(rl * CBS_S / 8)}")
    return L


def set_bucket(upf, placement, target_id, cir_bps, cbs_bytes):
    """PCF interface (SPEC §6): update one bucket in place; takes effect for the next packet. placement: flow (target =
    flow id), class (target = 0 voice / 1 gaming / 2 best-effort) or link (target ignored)."""
    idx = {"flow": lambda i: int(i), "class": lambda i: 64 + int(i), "link": lambda i: 67}[placement](target_id)
    return upf_sh(upf, f"/tmp/psctl {PIN} bucket {idx} {int(cir_bps)} {int(cbs_bytes)}")


# ------------------------------------------------------------------------------------------------ cluster plumbing
def pod(prefix):
    o = subprocess.run(["kubectl", "get", "pods", "-n", NS, "--no-headers"], capture_output=True, text=True).stdout
    for ln in o.splitlines():
        x = ln.split()
        if x and x[0].startswith(prefix) and x[2] == "Running":
            return x[0]
    raise RuntimeError(f"no Running pod {prefix}*")


def upf_sh(upf, script, timeout=120):
    p = subprocess.run(["kubectl", "exec", "-i", "-n", NS, upf, "-c", "upf", "--", "sh", "-s"], input=script,
                       capture_output=True, text=True, timeout=timeout)
    return p.stdout + p.stderr


def put_file(podname, container, path, data, mode="0755"):
    subprocess.run(["kubectl", "exec", "-i", "-n", NS, podname, "-c", container, "--", "sh", "-c",
                    f"base64 -d > {path}.tmp && chmod {mode} {path}.tmp && mv {path}.tmp {path}"],
                   input=base64.b64encode(data).decode(), text=True, check=True, timeout=120)


def obj_sha():
    """one hash over the qdisc object and both tools: any rebuild triggers a re-install"""
    h = hashlib.sha256()
    for n in ("pktsched.bpf.o", "psctl", "loader"):
        h.update(open(os.path.join(BPF, n), "rb").read())
    return h.hexdigest()[:16]


def install(upf):
    """Copy the tools and register the qdisc type, re-registering if the object changed. Detaches pktsched first (an
    attached qdisc keeps its old programs)."""
    sha = obj_sha()
    have = upf_sh(upf, f"cat /tmp/pktsched.sha 2>/dev/null; ls {PIN}/link 2>/dev/null").split()
    if sha in have and f"{PIN}/link" in have:
        return f"pktsched {sha} already registered"
    for n in ("loader", "psctl", "pktsched.bpf.o"):
        put_file(upf, "upf", f"/tmp/{n}", open(os.path.join(BPF, n), "rb").read())
    out = upf_sh(upf, f"""tc qdisc del dev n3 root 2>/dev/null
/tmp/loader unload {PIN} >/dev/null 2>&1
/tmp/loader load /tmp/pktsched.bpf.o pktsched {PIN} && echo {sha} > /tmp/pktsched.sha
""", timeout=180)
    if "registered" not in out:
        raise RuntimeError("pktsched did not load:\n" + out[-6000:])
    return out.strip().splitlines()[-1]


def tc_attach_script(cfg, flows, audit=False):
    L = ["tc qdisc del dev n3 root 2>/dev/null", "tc qdisc del dev n3 clsact 2>/dev/null"]
    L += psctl_lines(cfg, flows, audit)
    L.append("tc qdisc add dev n3 clsact")
    for f in flows:
        L.append(f"tc filter add dev n3 egress prio 1 protocol ip u32 match u32 {t._ip_hex(f['ip'])} 0xffffffff at 60 "
                 f"action skbedit mark {f['fid']}")
    L.append("tc qdisc add dev n3 root handle 1: pktsched")
    L.append("tc qdisc show dev n3; tc filter show dev n3 egress | grep -c skbedit")
    return "\n".join(L) + "\n"


def restore(upf):
    return upf_sh(upf, "tc qdisc del dev n3 root 2>/dev/null; tc qdisc del dev n3 clsact 2>/dev/null; tc qdisc show dev n3\n")


def psstats(upf):
    o = upf_sh(upf, f"/tmp/psctl {PIN} stats\n")
    return json.loads(o.strip().splitlines()[-1])


def upf_snmp(upf):
    """UDP SndbufErrors in the UPF netns (GTP-U socket drops before tc, memory b7a)."""
    o = upf_sh(upf, "grep '^Udp:' /proc/net/snmp | sed -n 2p\n").split()
    return int(o[6]) if len(o) > 6 else -1


# ------------------------------------------------------------------------------------------------ traffic: sender + meter
SENDER = r'''
# replays one flow's schedule (binary "<dH": send time s since t_start, payload bytes) after the UE's NAT punch; every
# packet's payload starts with (flow id, sequence number, actual send time ns since t_start). Prints DONE <n> <late_max_us>.
import socket, struct, sys, time
fid, port, t_start, fn = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
sched = list(struct.iter_unpack("<dH", open(fn, "rb").read()))
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("0.0.0.0", port))
s.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 8 << 20)
s.settimeout(max(5.0, t_start - time.time() + 5))
data, addr = s.recvfrom(64)
pad = bytes(1400)
off = time.time() - time.perf_counter()               # perf_counter -> wall clock
late = 0.0; n = 0
for seq, (ts, pay) in enumerate(sched):
    due = t_start + ts - off
    while True:
        d = due - time.perf_counter()
        if d <= 0: break
        if d > 0.002: time.sleep(d - 0.0015)
    now = time.perf_counter()
    late = max(late, now - due)
    ns = int((now + off - t_start) * 1e9)
    try:
        s.sendto(struct.pack("!IIQ", fid, seq, ns) + pad[:pay - 16], addr); n += 1
    except Exception:
        pass
print("DONE", n, len(sched), int(late * 1e6), flush=True)
'''

METER = r'''
# UE side: one receiver process per flow on its tunnel IP/port (NAT punch to PC2); records every packet's
# (seq, send ns, kernel receive ns since t_start, length) with SO_TIMESTAMPNS; writes /tmp/psm_<fid>.bin ("<qqqI").
import json, socket, struct, sys, time, threading
from multiprocessing import Process
cfg = json.loads(sys.argv[1]); t_start = cfg["t_start"]; end = t_start + cfg["dur"] + cfg["tail"]
def recv(f):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 16 << 20)
    s.setsockopt(socket.SOL_SOCKET, 35, 1)                          # SO_TIMESTAMPNS
    s.bind((f["ip"], f["port"])); s.settimeout(0.2)
    got = [False]
    def hello():
        while not got[0] and time.time() < t_start + 3:
            try: s.sendto(b"hello", (cfg["srv"], f["port"]))
            except Exception: pass
            time.sleep(0.2)
    threading.Thread(target=hello, daemon=True).start()
    out = bytearray(); t0 = int(t_start * 1e9)
    while time.time() < end:
        try: d, anc, _, _ = s.recvmsg(2048, 64)
        except socket.timeout: continue
        except Exception: continue
        if len(d) < 16: continue
        got[0] = True
        rx = None
        for lvl, typ, val in anc:
            if lvl == socket.SOL_SOCKET and typ == 35:
                sec, nsec = struct.unpack("qq", val[:16]); rx = sec * 1_000_000_000 + nsec
        if rx is None: rx = time.time_ns()
        fid, seq, ns = struct.unpack_from("!IIQ", d)
        out += struct.pack("<qqqI", seq, ns, rx - t0, len(d))
    open(f"/tmp/psm_{f['fid']}.bin", "wb").write(out)
ps = [Process(target=recv, args=(f,)) for f in cfg["flows"]]
for p in ps: p.start()
for p in ps: p.join()
print("METER_DONE", flush=True)
'''


SSH = ["ssh", "-o", "BatchMode=yes", "-o", "ControlMaster=auto", "-o", "ControlPath=/tmp/ps_ssh_%r@%h", "-o", "ControlPersist=900",
       f"g6@{PC2}"]


def ssh(cmd, cp=None, **kw):
    """cp: use a separate master connection (sshd allows ~10 sessions per connection; many senders need several)"""
    args = SSH if cp is None else [a.replace("/tmp/ps_ssh_", f"/tmp/ps_ssh{cp}_") for a in SSH]
    return subprocess.run(args + [cmd], capture_output=True, text=True, **kw)


def run_once(upf, ue, flows, cfg, sched, run_id, audit_s=0.0, dur=DUR_S, hooks=None, monitor=None, pre_start=None):
    """hooks: [(schedule time s, fn())] called during the run (e.g. a PCF set_bucket); monitor: (from s, to s, period s)
    samples the qdisc counters in the UPF with the host clock. Both are logged in meta.json."""
    """One run: attach the configuration, replay the schedule, collect per-packet records + qdisc counters."""
    d = os.path.join(RAW, run_id)
    os.makedirs(d, exist_ok=True)
    ssh("pkill -f \"[p]s_send.py\"; true")
    subprocess.run(["kubectl", "exec", "-n", NS, ue, "-c", "ue", "--", "sh", "-c", "pkill -f \"[p]s_meter\"; rm -f /tmp/psm_*.bin; true"],
                   capture_output=True)
    att = upf_sh(upf, tc_attach_script(cfg, flows, audit=audit_s > 0))
    if "pktsched" not in att:
        raise RuntimeError("attach failed:\n" + att[-3000:])
    snmp0, rs0 = upf_snmp(upf), upf_restarts(upf)
    from pl_testbed import ue_radio_stats
    rcv0 = ue_radio_stats(ue)
    st0 = psstats(upf)
    l0 = time.time()
    pc2_now = float(ssh("date +%s.%N").stdout)
    l1 = time.time()
    t_start = pc2_now + 7.0
    clock_off = (l0 + l1) / 2 - pc2_now                                   # local (PC1 = UPF host) clock - PC2 clock
    if pre_start:                                                         # e.g. the qdisc's send-time origin (ps_study3)
        pre_start(upf, t_start, clock_off)
    hook_log, mon_lines = [], []
    ssh("cat > /tmp/ps_send.py", input=SENDER, check=True)
    subprocess.run(["kubectl", "exec", "-i", "-n", NS, ue, "-c", "ue", "--", "sh", "-c", "cat > /tmp/ps_meter.py"], input=METER,
                   text=True, check=True)
    blobs = {str(f["fid"]): base64.b64encode(b"".join(struct.pack("<dH", ts, p) for ts, p in s["pkts"])).decode()
             for f, s in zip(flows, sched)}                                 # every schedule in one transfer
    ssh("python3 -c 'import json,sys,base64\nfor k,v in json.load(sys.stdin).items(): open(\"/tmp/ps_sched_%s.bin\" % k,\"wb\").write(base64.b64decode(v))'",
        input=json.dumps(blobs), check=True)
    mcfg = dict(t_start=t_start, dur=dur, tail=TAIL_S, srv=PC2, flows=[dict(fid=f["fid"], ip=f["ip"], port=f["port"]) for f in flows])
    res = {}
    def meter():
        res["meter"] = subprocess.run(["kubectl", "exec", "-n", NS, ue, "-c", "ue", "--", "python3", "/tmp/ps_meter.py", json.dumps(mcfg)],
                                      capture_output=True, text=True, timeout=dur + 60).stdout
    def sender(f):
        res[f["fid"]] = ssh(f"python3 /tmp/ps_send.py {f['fid']} {f['port']} {t_start} /tmp/ps_sched_{f['fid']}.bin",
                            cp=f["fid"] // 8, timeout=dur + 60).stdout
    th = [threading.Thread(target=meter)] + [threading.Thread(target=sender, args=(f,)) for f in flows]
    for tau, fn in (hooks or []):
        def hook(tau=tau, fn=fn):
            time.sleep(max(0.0, t_start + clock_off + tau - time.time()))
            a = time.time()
            out = fn()
            b = time.time()
            hook_log.append(dict(tau=tau, local_before=a, local_after=b, sched_before=a - clock_off - t_start,
                                 sched_after=b - clock_off - t_start, out=str(out)[-300:]))
        th.insert(1, threading.Thread(target=hook))
    if monitor:
        m0, m1, per = monitor
        def mon():
            time.sleep(max(0.0, t_start + clock_off + m0 - time.time()))
            n = int((m1 - m0) / per)
            script = (f"i=0; while [ $i -lt {n} ]; do echo T $(date +%s.%N) $(/tmp/psctl {PIN} stats | tr -d '\\n'); "
                      f"sleep {per}; i=$((i+1)); done\n")
            mon_lines.extend(upf_sh(upf, script, timeout=(m1 - m0) + 60).splitlines())
        th.insert(1, threading.Thread(target=mon))
    if audit_s > 0:
        # the qdisc logs from its attach (state = the reset state, known to the checker); the consumer starts now and the
        # logging is switched off after PRE_S + audit_s seconds of traffic, so the log is one complete prefix of the run
        span = t_start - time.time() + 2.0 + PRE_S + audit_s
        def consume():
            res["audit"] = upf_sh(upf, f"/tmp/psctl {PIN} audit /tmp/ps_audit.bin {span + 3:.1f}\n", timeout=span + 60)
        th.insert(1, threading.Thread(target=consume))
        def stop_log():
            time.sleep(max(0.0, span))
            upf_sh(upf, f"/tmp/psctl {PIN} cfg audit=0\n")
        th.insert(2, threading.Thread(target=stop_log))
    for x in th[:len(th) - len(flows)]:
        x.start()
    time.sleep(0.5)
    for x in th[len(th) - len(flows):]:
        x.start()
    for x in th:
        x.join()
    aud = res.get("audit")
    time.sleep(1.0)
    st1 = psstats(upf)
    snmp1, rs1 = upf_snmp(upf), upf_restarts(upf)
    rcv1 = ue_radio_stats(ue)
    recs = {}
    o = subprocess.run(["kubectl", "exec", "-n", NS, ue, "-c", "ue", "--", "python3", "-c",
                        "import json,glob,base64,os\nprint(json.dumps({os.path.basename(p)[4:-4]: base64.b64encode(open(p,'rb').read()).decode() "
                        "for p in glob.glob('/tmp/psm_*.bin')}))"], capture_output=True, text=True).stdout
    got = json.loads(o.strip().splitlines()[-1]) if o.strip() else {}       # every meter file in one transfer
    for f in flows:
        recs[f["fid"]] = base64.b64decode(got.get(str(f["fid"]), ""))
    save_meter(d, recs)
    if audit_s > 0:
        o = subprocess.run(["kubectl", "exec", "-n", NS, upf, "-c", "upf", "--", "sh", "-c", "base64 /tmp/ps_audit.bin; rm -f /tmp/ps_audit.bin"],
                           capture_output=True, text=True).stdout
        open(os.path.join(d, "audit.bin"), "wb").write(base64.b64decode(o))
    detach = restore(upf)
    sent = {}
    for f in flows:
        ln = [x for x in res.get(f["fid"], "").splitlines() if x.startswith("DONE")]
        sent[f["fid"]] = [int(v) for v in ln[0].split()[1:]] if ln else None
    info = dict(run=run_id, cfg=cfg, flows=[{k: v for k, v in f.items()} for f in flows], t_start=t_start, sent=sent,
                stats_before=st0, stats_after=st1, upf_sndbuf_errors=snmp1 - snmp0 if min(snmp0, snmp1) >= 0 else None,
                upf_restarts=(rs0, rs1), ue_rcvbuf_errors=rcv1 - rcv0 if min(rcv0, rcv1) >= 0 else None,
                meter_done="METER_DONE" in res.get("meter", ""), attach=att[-2000:], audit=aud, detach=detach[-500:],
                clock_offset_local_minus_pc2=clock_off, hooks=hook_log, host_loadavg=os.getloadavg(),
                monitor=[ln for ln in mon_lines if ln.startswith("T ")],
                obj_sha=obj_sha())
    json.dump(info, open(os.path.join(d, "meta.json"), "w"), indent=1, default=str)
    return info, recs


def save_meter(d, recs):
    """every packet record of the run, delta-encoded and compressed (~3 B / packet instead of 28: the node runs close to
    its 5 % disk-eviction threshold); load_meter() restores the exact bytes"""
    out = {}
    for fid, blob in recs.items():
        a = parse_meter(blob)
        for k in ("seq", "ns", "rx"):
            x = a[k].astype(np.int64)
            out[f"{fid}_{k}"] = np.diff(x, prepend=0)
        out[f"{fid}_len"] = a["len"].astype(np.uint16)
    np.savez_compressed(os.path.join(d, "meter.npz"), **out)


def load_meter(d):
    z = np.load(os.path.join(d, "meter.npz"))
    fids = sorted({int(k.split("_")[0]) for k in z.files})
    recs = {}
    for fid in fids:
        a = np.zeros(len(z[f"{fid}_len"]), dtype=np.dtype([("seq", "<i8"), ("ns", "<i8"), ("rx", "<i8"), ("len", "<u4")]))
        for k in ("seq", "ns", "rx"):
            a[k] = np.cumsum(z[f"{fid}_{k}"])
        a["len"] = z[f"{fid}_len"]
        recs[fid] = a.tobytes()
    return recs


def upf_restarts(upf):
    p = subprocess.run(["kubectl", "get", "pod", "-n", NS, upf, "-o", "jsonpath={.status.containerStatuses[0].restartCount}"],
                       capture_output=True, text=True)
    try:
        return int(p.stdout.strip())
    except ValueError:
        return -1


# ------------------------------------------------------------------------------------------------ analysis of one run
def parse_meter(blob, n_sched=None):
    """per-packet meter records; with n_sched, records whose sequence number is outside the flow's schedule (a stray
    datagram on the flow's port, e.g. the QFI probe's 'pppp' replies) are dropped"""
    a = np.frombuffer(blob, dtype=np.dtype([("seq", "<i8"), ("ns", "<i8"), ("rx", "<i8"), ("len", "<u4")]))
    if n_sched is not None:
        a = a[(a["seq"] >= 0) & (a["seq"] < n_sched)]
    return a


def analyse(info, recs, sched):
    """Per-class metrics over the measured window (packets SENT in [PRE+WARM, DUR)), SPEC §9, plus validity checks."""
    flows = info["flows"]
    t_lo, t_hi = PRE_S + WARM_S, DUR_S
    per = {c: dict(sent=0, recv=0, sent_b=0, recv_b=0, late=0, d=[], w=[], reo=[], reo3=[]) for c in CLS}
    checks = {}
    allrx = []
    for f, s in zip(flows, sched):
        a = parse_meter(recs[f["fid"]], len(s["pkts"]))
        st = np.array([x[0] for x in s["pkts"]])
        pay = np.array([x[1] for x in s["pkts"]])
        if len(a) == 0:
            continue
        uniq, first = np.unique(a["seq"], return_index=True)
        a_u = a[first]
        dup = len(a) - len(uniq)
        owd = (a_u["rx"] - a_u["ns"]) / 1e6                              # ms, includes the constant clock offset
        floor = float(owd.min())
        qd = owd - floor
        sched_t = st[a_u["seq"]]
        meas = (sched_t >= t_lo) & (sched_t < t_hi) & (qd <= LOSS_TIMEOUT_MS)
        sent_meas = (st >= t_lo) & (st < t_hi)
        c = f["cls"]
        P = per[c]
        P["sent"] += int(sent_meas.sum()); P["sent_b"] += int(pay[sent_meas].sum())
        P["recv"] += int(meas.sum()); P["recv_b"] += int(pay[a_u["seq"][meas]].sum())
        P["d"].append(qd[meas]); P["w"].append(pay[a_u["seq"][meas]])
        P["late"] += int((qd[meas] > PDB_MS[c]).sum())
        # RFC 4737 in arrival order (kernel receive timestamp order), measured-window packets only
        order = np.argsort(a["rx"], kind="stable")
        keep = ((a["rx"] - a["ns"]) / 1e6 - floor) <= LOSS_TIMEOUT_MS      # same loss timeout as everywhere else
        sq = a["seq"][order][keep[order]]
        sq = sq[(st[sq] >= t_lo) & (st[sq] < t_hi)]
        mx = np.maximum.accumulate(sq)
        behind = np.concatenate([[False], sq[1:] < mx[:-1]])
        ext = np.concatenate([[0], mx[:-1] - sq[1:]])
        P["reo"].append((int(behind.sum()), len(sq), int((behind & (ext >= 3)).sum()), f["fid"]))
        P.setdefault("flow", []).append(dict(fid=f["fid"], p95=float(np.percentile(qd[meas], 95)) if meas.any() else float("nan"),
                                             ratio=float(pay[a_u["seq"][meas]].sum()) / max(1, float(pay[sent_meas].sum()))))
        checks.setdefault("dup_packets", 0)
        checks["dup_packets"] += dup
        allrx.append(np.stack([a_u["rx"], a_u["len"] + (OVH - 28 + 28)]))          # rx time, wire bytes (len = UDP payload)
    out = {}
    for c in CLS:
        P = per[c]
        d = np.concatenate(P["d"]) if P["d"] else np.array([])
        w = np.concatenate(P["w"]) if P["w"] else np.array([])
        lost = P["sent"] - P["recv"]
        r = dict(sent=P["sent"], recv=P["recv"], lost=lost, loss_pct=100.0 * lost / P["sent"] if P["sent"] else float("nan"),
                 thr_mbps=P["recv_b"] * 8 / MEAS_S / 1e6, offered_mbps=P["sent_b"] * 8 / MEAS_S / 1e6)
        if len(d):
            r.update(d_mean=float(d.mean()), d_p50=float(np.percentile(d, 50)), d_p95=float(np.percentile(d, 95)),
                     d_p99=float(np.percentile(d, 99)), d_max=float(d.max()),
                     d_bw_mean=float((d * w).sum() / w.sum()), d_bw_p95=wq(d, w, 0.95), d_bw_p99=wq(d, w, 0.99))
        r["late"] = P["late"]
        r["miss_pct"] = 100.0 * (P["late"] + lost) / P["sent"] if P["sent"] else float("nan")
        r["late_pct"] = 100.0 * P["late"] / P["sent"] if P["sent"] else float("nan")
        reo = P["reo"]
        r["reorder_pct_mean"] = float(np.mean([100.0 * x[0] / max(1, x[1]) for x in reo])) if reo else 0.0
        r["reorder_pct_worst"] = float(max([100.0 * x[0] / max(1, x[1]) for x in reo])) if reo else 0.0
        r["reorder3_pct_worst"] = float(max([100.0 * x[2] / max(1, x[1]) for x in reo])) if reo else 0.0
        fl = P.get("flow", [])
        r["flow_p95_worst"] = float(np.nanmax([x["p95"] for x in fl])) if fl else float("nan")
        r["flow_ratio_min"] = float(min(x["ratio"] for x in fl)) if fl else float("nan")    # delivered / offered bytes
        sq = sum(x["ratio"] ** 2 for x in fl)
        r["flow_ratio_jain"] = (sum(x["ratio"] for x in fl) ** 2 / (len(fl) * sq)) if fl and sq > 0 else float("nan")   # all starved: undefined
        out[c] = r
    # ---- validity (SPEC §10)
    st0, st1 = info["stats_before"], info["stats_after"]
    enq = sum(x["enq_p"] for x in st1["class"]); deq = sum(x["deq_p"] for x in st1["class"])
    drops = sum(x[k] for x in st1["class"] for k in ("drop_tb", "drop_buf", "drop_red", "drop_codel", "drop_dl"))
    backlog = sum(st1["qlen_p"])
    checks["conservation"] = enq - deq - drops - backlog                   # must be 0
    checks["n_nostat"] = st1["n_nostat"]
    # every packet our senders sent must have been enqueued at n3 (per flow, whole run): enq - sent (path loss before tc)
    sent_tot, path = 0, []
    for f in flows:
        s = info["sent"].get(f["fid"]) or info["sent"].get(str(f["fid"]))
        fc = st1["flow"].get(str(f["fid"]), {})
        if s:
            sent_tot += s[0]
            qd_drop = sum(fc.get(k, 0) for k in ("drop_tb", "drop_buf", "drop_red", "drop_codel", "drop_dl"))
            got = len(np.unique(parse_meter(recs[f["fid"]], s[1])["seq"]))
            path.append(dict(fid=f["fid"], sent=s[0], scheduled=s[1], late_us=s[2], enq=fc.get("enq_p", 0), qdisc_drops=qd_drop,
                             deq=fc.get("deq_p", 0), recv=got, lost_after_qdisc=fc.get("deq_p", 0) - got,
                             lost_before_qdisc=s[0] - fc.get("enq_p", 0)))
    checks["senders_complete"] = all((info["sent"].get(f["fid"]) or info["sent"].get(str(f["fid"])) or [0, 1])[0] ==
                                     (info["sent"].get(f["fid"]) or info["sent"].get(str(f["fid"])) or [0, 1])[1] for f in flows)
    checks["sender_late_max_us"] = max((p["late_us"] for p in path), default=None)
    checks["lost_before_qdisc"] = sum(p["lost_before_qdisc"] for p in path)
    checks["lost_after_qdisc"] = sum(p["lost_after_qdisc"] for p in path)
    # loss outside the scheduler: after the qdisc (radio emulator, UE) for every class, and before it for voice and
    # best-effort; gaming's loss before the qdisc is the UPF's own per-flow MBR policer (QER), reported separately
    pre_ok = sum(p_["lost_before_qdisc"] for p_ in path if next(f["cls"] for f in flows if f["fid"] == p_["fid"]) != "gaming")
    checks["path_loss_pct"] = 100.0 * (pre_ok + checks["lost_after_qdisc"]) / max(1, sent_tot)
    checks["per_flow"] = path
    # link rate: wire bytes delivered per 1 s window (receive time), maximum over the run vs C
    if allrx:
        rx = np.concatenate([x[0] for x in allrx]); wb = np.concatenate([x[1] for x in allrx])
        o = np.argsort(rx); rx, wb = rx[o], wb[o]
        cs = np.concatenate([[0], np.cumsum(wb)])
        j = np.searchsorted(rx, rx + 5_000_000_000)                       # 5 s windows: radio jitter moves < 0.2 % across an edge
        ok = rx + 5_000_000_000 <= rx[-1]
        checks["max_5s_wire_mbps"] = float(((cs[j] - cs[np.arange(len(rx))])[ok] * 8 / 1e6 / 5).max()) if ok.any() else 0.0
    checks["upf_sndbuf_errors"] = info["upf_sndbuf_errors"]
    # the kernel counts every qdisc drop also as a UDP SndbufError of the UPF's GTP-U socket (memory b7a): drops that
    # happened in the socket BEFORE the qdisc = SndbufErrors - qdisc drops (run deltas)
    qd_drops = drops - sum(x[k] for x in st0["class"] for k in ("drop_tb", "drop_buf", "drop_red", "drop_codel", "drop_dl"))
    checks["hidden_socket_drops"] = (info["upf_sndbuf_errors"] - qd_drops) if info["upf_sndbuf_errors"] is not None else None
    cls_of = {f["fid"]: f["cls"] for f in flows}
    checks["lost_before_qdisc_by_class"] = {c: sum(p_["lost_before_qdisc"] for p_ in path if cls_of[p_["fid"]] == c) for c in CLS}
    checks["ue_rcvbuf_errors"] = info["ue_rcvbuf_errors"]
    checks["upf_restarted"] = info["upf_restarts"][0] != info["upf_restarts"][1]
    checks["meter_done"] = info["meter_done"]
    checks["qdisc_late_vs_meter"] = {CLS[i]: st1["class"][i]["late_p"] for i in range(3)}
    bad = []
    if checks["conservation"] != 0: bad.append(f"qdisc conservation off by {checks['conservation']}")
    if checks["n_nostat"]: bad.append(f"{checks['n_nostat']} uncounted qdisc drops")
    if not checks["senders_complete"]: bad.append("a sender did not complete its schedule")
    if checks["path_loss_pct"] > 0.5: bad.append(f"path loss outside the qdisc {checks['path_loss_pct']:.2f} %")
    if checks.get("max_5s_wire_mbps", 0) > C_BPS / 1e6 * 1.01: bad.append(f"link rate {checks['max_5s_wire_mbps']:.2f} > C + 1 %")
    # a data-path stall (seen 2026-10-04/05: 0.3-4 s, all flows at once, before the qdisc) must invalidate the run even when
    # it is diluted below the path-loss threshold by gaming's volume: voice (below its MBR) loses nothing before the qdisc
    lb = checks["lost_before_qdisc_by_class"]
    be_sent = sum(p_["sent"] for p_ in path if cls_of[p_["fid"]] == "be")
    if lb["voice"] >= 3 or lb["be"] > 0.001 * max(1, be_sent):
        bad.append(f"data-path stall: {lb['voice']} voice / {lb['be']} best-effort packets lost before the qdisc")
    if checks["upf_restarted"]: bad.append("UPF restarted")
    if not checks["meter_done"]: bad.append("meter did not finish")
    if checks["hidden_socket_drops"] and checks["hidden_socket_drops"] > 0.005 * max(1, sent_tot):
        bad.append(f"{checks['hidden_socket_drops']} drops in the UPF socket before the qdisc")
    if checks["dup_packets"]: bad.append(f"{checks['dup_packets']} duplicate packets")
    checks["invalid"] = bad
    return out, checks


def wq(x, w, q):
    o = np.argsort(x)
    cw = np.cumsum(w[o]) / w.sum()
    return float(x[o][np.searchsorted(cw, q)])


# ------------------------------------------------------------------------------------------------ roles + QFI check
def qfi_map(ue, gnb, ips):
    """For every UE: the QFI its voice-port and gaming-port downlink packets carry on N3 (captured at the gNB with a
    fresh ephemeral tcpdump container), from 3 probes of 600 B each per port."""
    name = f"qfi{int(time.time()) % 100000}"
    subprocess.run(["kubectl", "debug", "-n", NS, gnb, "--image=ghcr.io/fatemeshafiee/ueransim:v3.2.6", f"--container={name}",
                    "--target=gnb", "--", "timeout", "60", "tcpdump", "-i", "n3", "-nn", "-x", "-c", str(len(ips) * 6 + 50),
                    "udp port 2152 and greater 600"], capture_output=True, text=True)
    time.sleep(6)
    # NAT punch (the UPF masquerades UE addresses on N6, so PC2 cannot open a downlink flow by itself): every UE sends a
    # hello from (its IP, the voice / gaming port) to PC2; PC2 answers each hello with 3 packets of 600 B
    srv = ("import socket,select,time\nss=[]\n"
           "for p in (%d,%d):\n  s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.bind(('0.0.0.0',p)); ss.append(s)\n"
           "end=time.time()+25\n"
           "while time.time()<end:\n  r,_,_=select.select(ss,[],[],0.5)\n  for s in r:\n    d,a=s.recvfrom(64)\n"
           "    for k in range(3): s.sendto(b'p'*600,a)\n" % (PORT0["voice"], PORT0["gaming"]))
    ssh("pkill -f '[p]s_qfi_srv'; true")
    ssh("cat > /tmp/ps_qfi_srv.py", input=srv, check=True)
    th = threading.Thread(target=lambda: ssh("timeout 30 python3 /tmp/ps_qfi_srv.py"))
    th.start()
    time.sleep(2)
    cli = ("import socket,sys,time\nips=sys.argv[1].split(',')\n"
           "for ip in ips:\n  for p in (%d,%d):\n    try:\n      s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.bind((ip,p)); s.sendto(b'hello',('%s',p)); s.close()\n"
           "    except Exception as e: print(ip,p,e)\n  time.sleep(0.05)\n" % (PORT0["voice"], PORT0["gaming"], PC2))
    subprocess.run(["kubectl", "exec", "-i", "-n", NS, ue, "-c", "ue", "--", "python3", "-", ",".join(ips)], input=cli, text=True,
                   capture_output=True, timeout=60)
    time.sleep(4)
    ssh("pkill -f '[p]s_qfi_srv'; true")                               # it would answer the next run's NAT-punch hellos
    th.join(timeout=30)
    log = subprocess.run(["kubectl", "logs", "-n", NS, gnb, "-c", name], capture_output=True, text=True).stdout
    res = {}
    pkt = []
    def flush():
        if len(pkt) < 70:
            return
        b = bytes(pkt)
        qfi = b[42] & 0x3F
        dst = ".".join(str(x) for x in b[60:64])
        dport = int.from_bytes(b[66:68], "big")                           # inner UDP dst port: 44 + 20 + 2
        res.setdefault(dst, {})[dport] = qfi
    for ln in log.splitlines():
        if not ln.startswith("\t0x"):
            flush(); pkt = []
            continue
        for h in ln.split(":", 1)[1].split():
            pkt += [int(h[i:i + 2], 16) for i in range(0, len(h), 2)]
    flush()
    return res


def roles(ue, gnb):
    ips = t.ue_ips(ue, list(range(30)))
    qm = qfi_map(ue, gnb, ips)
    ok = [i for i, ip in enumerate(ips) if qm.get(ip, {}).get(PORT0["voice"]) == 2 and qm.get(ip, {}).get(PORT0["gaming"]) == 3]
    rest = [i for i in range(len(ips)) if i not in ok]
    nv, ng, nb = N_FLOWS["voice"], N_FLOWS["gaming"], N_FLOWS["be"]
    if len(ok) < nv + ng:
        raise RuntimeError(f"only {len(ok)} UEs have both dedicated flows; need {nv + ng}: {qm}")
    pick = {"voice": ok[:nv], "gaming": ok[nv:nv + ng]}
    pick["be"] = (ok[nv + ng:] + rest)[:nb]
    flows, fid = [], 1
    for c in CLS:
        for j, ti in enumerate(pick[c]):
            flows.append(dict(fid=fid, cls=c, j=j, tunnel=ti, ip=ips[ti], port=PORT0[c] + j))
            fid += 1
    return flows, qm


# ------------------------------------------------------------------------------------------------ campaign
def recent_evictions(window_s=120):
    """pod evictions on the node in the last window_s seconds: an eviction storm (disk at the kubelet threshold) stalls
    the data path for ~0.8 s at a time (measured 2026-10-04: one simultaneous gap in every flow of every run)"""
    o = subprocess.run(["kubectl", "get", "events", "-A", "--field-selector", "reason=Evicted", "-o",
                        "jsonpath={range .items[*]}{.lastTimestamp}{\"\\n\"}{end}"], capture_output=True, text=True).stdout
    import datetime
    now = datetime.datetime.now(datetime.timezone.utc)
    n = 0
    for ln in o.split():
        try:
            t_ = datetime.datetime.strptime(ln, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
        except ValueError:
            continue
        n += (now - t_).total_seconds() <= window_s
    return n


def node_ok():
    """free disk >= 21.0 GB (the kubelet evicts below 5 % of the filesystem = 20.53e9 bytes on this node; pl_testbed_live
    reports decimal GB), no disk-pressure taint, load < 0.35 / core, and no pod evictions in the last 2 minutes"""
    from pl_testbed_live import node_ok as nk
    ok, msg = nk(min_free_gb=21.0, max_load_per_core=0.6)            # 0.6 x 32 cores = 19.2 (SPEC §11, 2026-10-05)
    ev = recent_evictions()
    return ok and ev == 0, msg + f", evictions in the last 120 s: {ev}"


def campaign(args):
    upf, ue, gnb = pod("open5gs-upf2"), pod("ueransim-ue1"), pod("ueransim-gnb")
    upf0 = upf
    print(install(upf), flush=True)
    flows, qm = roles(ue, gnb)
    os.makedirs(RAW, exist_ok=True)
    json.dump(dict(flows=flows, qfi=qm), open(os.path.join(RAW, "roles.json"), "w"), indent=1)
    cf = grid(args.grid)
    names = [n for n in cf if not args.only or any(n.startswith(p) for p in args.only)]
    out_csv = os.path.join(ROOT, "results", "pktsched", args.out)
    done = set()
    if os.path.exists(out_csv):
        for r in csv.DictReader(open(out_csv)):
            if r.get("valid") == "1":                                    # only valid runs count as done
                done.add((r["config"], r["regime"], int(r["rep"])))
    new = not os.path.exists(out_csv)
    fcsv = open(out_csv, "a", newline="")
    w = csv.writer(fcsv)
    cols = ["run", "config", "regime", "rep", "cls", "sent", "recv", "lost", "loss_pct", "thr_mbps", "offered_mbps", "d_mean", "d_p50",
            "d_p95", "d_p99", "d_max", "d_bw_mean", "d_bw_p95", "d_bw_p99", "late", "late_pct", "miss_pct", "reorder_pct_mean",
            "reorder_pct_worst", "reorder3_pct_worst", "flow_p95_worst", "flow_ratio_min", "flow_ratio_jain", "drop_tb", "drop_buf", "drop_red", "drop_codel", "drop_dl", "lost_pre_qdisc", "valid", "invalid"]
    if new:
        w.writerow(cols)
    for rep in range(args.rep0, args.rep0 + args.reps):
        for regime in args.regimes:
            sched = schedule(regime, rep)
            order = list(names)
            random.Random(rep * 7919 + sum(map(ord, regime))).shuffle(order)       # interleaved, seeded order
            for n in order:
                if (n, regime, rep) in done:
                    continue
                for attempt in range(3):                                     # a transient ~0.3-0.8 s data-path stall invalidates a run
                    ok, msg = node_ok()
                    while not ok:
                        print("node busy:", msg, flush=True)
                        time.sleep(30)
                        ok, msg = node_ok()
                    upf = pod("open5gs-upf2")
                    if upf != upf0:                                          # UPF replaced (e.g. evicted): sessions are gone
                        print(f"UPF pod changed ({upf0} -> {upf}): stopping; restore sessions (SMF2, clean bounce) and resume",
                              flush=True)
                        fcsv.close()
                        return
                    if attempt or upf_restarts(upf) < 0:
                        print(install(upf), flush=True)
                    run_id = f"{n}__{regime}__r{rep}__{time.strftime('%Y%m%d_%H%M%S')}"
                    try:
                        info, recs = run_once(upf, ue, flows, cf[n], sched, run_id)
                        res, chk = analyse(info, recs, sched)
                    except Exception as e:
                        print("run error", run_id, repr(e)[:400], flush=True)
                        try:
                            restore(upf)
                        except Exception:
                            pass
                        continue
                    json.dump(dict(results=res, checks=chk), open(os.path.join(RAW, run_id, "analysis.json"), "w"), indent=1,
                              default=float)
                    if chk["invalid"] and attempt < 2:
                        print("invalid, retrying:", run_id, chk["invalid"], flush=True)
                        continue
                    st = info["stats_after"]["class"]
                    for ci, c in enumerate(CLS):
                        r = res[c]
                        w.writerow([run_id, n, regime, rep, c] + [r.get(k, "") for k in cols[5:28]] +
                                   [st[ci][k] for k in ("drop_tb", "drop_buf", "drop_red", "drop_codel", "drop_dl")] +
                                   [chk["lost_before_qdisc_by_class"][c], int(not chk["invalid"]), "; ".join(chk["invalid"])])
                    fcsv.flush()
                    print(f"{run_id} valid={not chk['invalid']} " + " ".join(
                        f"{c}: d95 {res[c].get('d_p95', float('nan')):.1f} miss {res[c]['miss_pct']:.2f}% thr {res[c]['thr_mbps']:.2f}"
                        for c in CLS), flush=True)
                    break
    fcsv.close()
    restore(pod("open5gs-upf2"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["install", "qfi", "verify", "audit", "campaign", "restore", "schedule"])
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--rep0", type=int, default=1)
    ap.add_argument("--regimes", nargs="+", default=["light", "overload", "gbr-overload"])
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--grid", default="main", choices=["main", "sp", "wfq"])
    ap.add_argument("--out", default="testbed_runs.csv")
    a = ap.parse_args()
    if a.cmd == "install":
        print(install(pod("open5gs-upf2")))
    elif a.cmd == "restore":
        print(restore(pod("open5gs-upf2")))
    elif a.cmd == "qfi":
        fl, qm = roles(pod("ueransim-ue1"), pod("ueransim-gnb"))
        print(json.dumps(dict(flows=fl, qfi=qm), indent=1))
    elif a.cmd == "schedule":
        for rg in RHO:
            s = schedule(rg, 1)
            for c in CLS:
                pk = [p for f in s if f["cls"] == c for p in f["pkts"] if PRE_S + WARM_S <= p[0] < DUR_S]
                print(rg, c, f"{sum(wire(p[1]) for p in pk) * 8 / MEAS_S / 1e6:.3f} Mbit/s wire, {len(pk) / MEAS_S:.0f} pkt/s")
            tot = sum(wire(p[1]) for f in s for p in f["pkts"] if PRE_S + WARM_S <= p[0] < DUR_S) * 8 / MEAS_S
            print(rg, f"rho = {tot / C_BPS:.3f}")
    elif a.cmd == "campaign":
        campaign(a)
    elif a.cmd == "verify":
        import ps_verify
        ps_verify.main()
    elif a.cmd == "audit":
        import ps_verify
        ps_verify.audit_runs()


if __name__ == "__main__":
    main()
