#!/usr/bin/env python3
"""T1 — network-calculus delay bounds per outer rule, from each class's arrival envelope (burst sigma, rate rho).

Envelope of a traffic pattern at rate rho: sigma(rho) = max over intervals of (bytes sent − rho × length): the smallest burst
such that A(t) − A(s) ≤ sigma + rho (t − s) for all s ≤ t (computed in one pass from the cumulative arrivals).
Bounds (delay = time from arrival to the start of transmission, as the simulator measures it; L = largest packet, C = link rate):
  strict priority, class p with higher classes H:  D_p ≤ (sigma_p + Σ_H sigma_h + L) / (C − Σ_H rho_h),  needs rho_p + Σ_H rho_h < C
  start-time fair queueing, class c, share w_c (R_c = w_c C):  D_c ≤ sigma_c / R_c + L / R_c + (N−1) L / C,  needs rho_c ≤ R_c
  (latency-rate form of SFQ, Goyal–Vin–Cheng 1996; N = number of classes = 3)
Backlog bound (bytes) of a rate-latency server: sigma_c + rho_c × latency; if it exceeds the class buffer, packets are dropped
and the delay bound no longer describes the lost ones."""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import ps_study3 as S                                              # noqa: E402

P = S.P
CLS = S.CLS
L_MAX = 1514 * 8                                                   # bits
N_CLS = 3


def envelope(times, sizes, rho_bps):
    """smallest sigma (bits) with cum(t) − cum(s) ≤ sigma + rho (t − s); times s, sizes bits, sorted by time"""
    if len(times) == 0:
        return 0.0
    t = np.asarray(times, float)
    b = np.asarray(sizes, float)
    cum = np.cumsum(b)
    x = cum - rho_bps * t                                          # after packet k
    y = np.concatenate([[0.0], cum[:-1]]) - rho_bps * t            # before packet k (same instant)
    return float(np.max(x - np.minimum.accumulate(y)))


def class_arrivals(scn, rep, sched=None):
    """-> {class: (times, bits)} over the measured window, wire sizes"""
    sched = sched or S.schedule(scn, rep)
    flows = S.flows_of(scn)
    t_lo, t_hi = P.PRE_S + P.WARM_S, P.DUR_S
    out = {}
    for c in CLS:
        tt, bb = [], []
        for f, s in zip(flows, sched):
            if f["cls"] != c:
                continue
            for (t, pay) in s["pkts"]:
                if t_lo <= t < t_hi:
                    tt.append(t)
                    bb.append(P.wire(pay) * 8)
        o = np.argsort(tt, kind="stable")
        out[c] = (np.asarray(tt)[o], np.asarray(bb)[o])
    return out


def class_envelopes(scn, rep, rho=None, sched=None):
    """-> {class: dict(rho_bps, sigma_bits, mean_bps)}; rho defaults to the class's guaranteed rate (Σ GFBR), best-effort
    to its mean offered rate"""
    X = S.SCN[scn]
    arr = class_arrivals(scn, rep, sched)
    out = {}
    for c in CLS:
        t, b = arr[c]
        mean = float(b.sum() / P.MEAS_S) if len(b) else 0.0
        if rho and c in rho:
            r = rho[c]
        elif c == "voice":
            r = X["nv"] * S.GFBR["voice"]
        elif c == "gaming":
            r = len(X["gaming"]) * S.GFBR["gaming"]
        else:
            r = mean
        out[c] = dict(rho_bps=float(r), sigma_bits=envelope(t, b, r) if len(t) else 0.0, mean_bps=mean, n=len(t))
    return out


def bound_sp(env, C, order=("voice", "gaming", "be")):
    out = {}
    higher_s, higher_r = 0.0, 0.0
    for c in order:
        e = env[c]
        avail = C - higher_r
        if e["rho_bps"] + 0 >= avail or avail <= 0:
            out[c] = dict(delay_ms=float("inf"), valid=False, backlog_bits=float("inf"), rate_bps=max(avail, 0.0))
        else:
            lat = (higher_s + L_MAX) / avail
            d = (e["sigma_bits"] + higher_s + L_MAX) / avail
            out[c] = dict(delay_ms=1e3 * d, valid=e["rho_bps"] < avail, backlog_bits=e["sigma_bits"] + e["rho_bps"] * lat,
                          latency_ms=1e3 * lat, rate_bps=avail)
        higher_s += e["sigma_bits"]
        higher_r += e["rho_bps"]
    return out


def bound_wfq(env, C, shares):
    out = {}
    for c in CLS:
        e = env[c]
        R = shares[c] * C
        lat = L_MAX / R + (N_CLS - 1) * L_MAX / C
        d = e["sigma_bits"] / R + lat
        out[c] = dict(delay_ms=1e3 * d, valid=e["rho_bps"] <= R, backlog_bits=e["sigma_bits"] + e["rho_bps"] * lat,
                      latency_ms=1e3 * lat, rate_bps=R)
    return out


def bounds(scn, rep, sched=None, rho=None):
    X = S.SCN[scn]
    C = float(X["C"])
    env = class_envelopes(scn, rep, rho, sched)
    w = {c: S.wfq_share("gbr", scn, c) for c in CLS}
    return env, dict(SP=bound_sp(env, C), WFQ_gbr=bound_wfq(env, C, w)), w


if __name__ == "__main__":
    for scn in ["g0.70", "g0.90", "g1.10", "m2x"]:
        for rep in (1, 2):
            env, B, w = bounds(scn, rep)
            print(f"\n{scn} seed {rep}  shares {dict((k, round(v, 3)) for k, v in w.items())}")
            for c in CLS:
                e = env[c]
                print(f"  {c:7s} rho {e['rho_bps'] / 1e6:6.3f} Mbit/s  mean {e['mean_bps'] / 1e6:6.3f}  sigma {e['sigma_bits'] / 8 / 1e3:8.1f} kB"
                      f"  | SP bound {B['SP'][c]['delay_ms']:9.1f} ms valid={B['SP'][c]['valid']}"
                      f"  | WFQ-gbr bound {B['WFQ_gbr'][c]['delay_ms']:9.1f} ms valid={B['WFQ_gbr'][c]['valid']}")
