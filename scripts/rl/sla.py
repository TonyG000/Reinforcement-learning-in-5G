#!/usr/bin/env python3
"""
sla.py — single source of truth for per-flow QoS metrics and the RL reward.

This module defines, for each QoS Flow (QFI), three normalised satisfaction
sub-metrics in [0, 1] and combines them into the reward agreed for the RL agent:

    m_q^delay   how well the flow meets its packet-delay budget (PDB)
    m_q^drop    how well the flow meets its packet-error / loss tolerance
    m_q^thr     how well the flow meets its guaranteed bit rate (GBR) / floor

    per-flow satisfaction:  s_q = min(m_q^delay, m_q^drop, m_q^thr)
    REWARD (worst-flow, worst-metric):  r = min_q s_q          ∈ [0, 1]

Rationale for min-min (vs the weighted product used in process_round.py):
  - It is a strict worst-case objective: the agent is rewarded only for lifting
    the single most-violated (flow, metric) pair. This matches an SLA framing
    ("every flow must meet its target") and the primary evaluation metric
    (SLA-satisfaction rate). It is deliberately harsh/sparse — see notes below.

Thresholds are grounded in 3GPP TS 23.501 Table 5.7.4-1 (standardised 5QI
characteristics) and the testbed's configured GBR. They are kept here, in ONE
place, so the simulator, the env reward, and offline scoring all agree.

NOTE ON NON-GBR (5QI-7, QFI 1): best-effort traffic has no GBR and no hard
delay SLA, so by default only its throughput term is active (vs a configurable
floor). Set `delay_active=True` on its profile if you collect non-GBR latency
(NONGBR_RTT_PROBE=1) and want to hold it to a delay target too.

NOTE ON HARSHNESS: because reward = global min, a single starved flow pins the
reward near 0 and hides improvement elsewhere. If training is too sparse, use
`per_flow_satisfaction()` for a denser shaped signal (e.g. mean of s_q) during
warm-up, then switch to `reward()` for the reported objective. Keep the REPORTED
metric as the min-min so results stay honest.
"""

from __future__ import annotations
from dataclasses import dataclass, field
import math


# ── Flow QoS profiles ────────────────────────────────────────────────────────
# pdb_ms     : packet delay budget (3GPP 5QI). delay satisfaction = 1 at/below it.
# loss_tol   : tolerated loss FRACTION (not %). Looser than the raw 5QI PER, set
#              to what the UDP-probe measurement can actually resolve; tune after
#              the controllability sweep. (5QI PER is 1e-2 voice/gaming, 1e-3 nongbr.)
# gbr_mbps   : guaranteed bit rate floor for the throughput term (DL).
# delay_active / drop_active / thr_active : which sub-metrics count for this flow.
@dataclass(frozen=True)
class FlowProfile:
    name:        str
    qfi:         int
    pdb_ms:      float
    loss_tol:    float          # fraction, e.g. 0.01 == 1%
    gbr_mbps:    float
    delay_active: bool = True
    drop_active:  bool = True
    thr_active:   bool = True


# Defaults for this testbed. Voice/gaming are GBR; non-GBR is best-effort with a
# throughput FLOOR standing in for "GBR" so it is not starved to zero.
DEFAULT_PROFILES = {
    # voice PDB is 100 ms (TS 23.501 Tab 5.7.4-1, 5QI-1); the 150 ms used before was
    # wrong and is corrected per the Aug-2026 plan. GBR 64 kbps = toll-quality voice.
    "voice":  FlowProfile("voice",  qfi=2, pdb_ms=100.0, loss_tol=0.02, gbr_mbps=0.064),
    "gaming": FlowProfile("gaming", qfi=3, pdb_ms=50.0,  loss_tol=0.10, gbr_mbps=10.0),
    # non-GBR: best-effort. No delay or loss SLA (offered above capacity always
    # "loses" — that's shaping, not an SLA breach). Scored on throughput vs a
    # target only; default target 1 Mbps survival floor (raise it to trade GBR
    # protection against best-effort throughput — see make_profiles()).
    "nongbr": FlowProfile("nongbr", qfi=1, pdb_ms=100.0, loss_tol=0.10, gbr_mbps=1.0,
                          delay_active=False, drop_active=False),
}


def make_profiles(nongbr_target_mbps: float = 1.0, **overrides) -> dict:
    """DEFAULT_PROFILES with the non-GBR throughput target overridden (the knob
    that sets the GBR-protection vs best-effort-throughput tension)."""
    p = dict(DEFAULT_PROFILES)
    base = p["nongbr"]
    p["nongbr"] = FlowProfile(base.name, base.qfi, base.pdb_ms, base.loss_tol,
                              gbr_mbps=nongbr_target_mbps,
                              delay_active=base.delay_active, drop_active=base.drop_active)
    return p


def _isnan(x) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x))


def _clip01(x: float) -> float:
    return 0.0 if x < 0.0 else 1.0 if x > 1.0 else x


# ── Sub-metrics (each returns satisfaction in [0,1]; 1.0 == fully met) ─────────

def m_delay(delay_ms: float, pdb_ms: float) -> float:
    """1.0 while delay <= PDB, then decays linearly; 0 at 2x PDB."""
    if _isnan(delay_ms):
        return float("nan")
    return _clip01(1.0 - max(0.0, delay_ms - pdb_ms) / pdb_ms)


def m_drop(loss_frac: float, loss_tol: float) -> float:
    """1.0 while loss <= tolerance, then decays linearly; 0 at 2x tolerance."""
    if _isnan(loss_frac):
        return float("nan")
    if loss_tol <= 0:
        return 1.0 if loss_frac <= 0 else 0.0
    return _clip01(1.0 - max(0.0, loss_frac - loss_tol) / loss_tol)


def demand_target(gbr_mbps: float, tx_mbps: float = float("nan")) -> float:
    """The rate a flow is JUDGED against: min(transmission rate, guaranteed target).

    Plan Section 3.3 (grounded in the 2000 ms averaging window of TS 23.501 §5.7.3):
    a guarantee is conditional on the source actually sending. If the source only
    offers tx < target, delivering all of tx is full satisfaction, not a violation.
    With tx unknown (NaN) this degrades to the old target-only margin, so every
    result computed before the fix is reproduced exactly."""
    if _isnan(tx_mbps):
        return gbr_mbps
    return min(tx_mbps, gbr_mbps)


def m_thr(thr_mbps: float, gbr_mbps: float, tx_mbps: float = float("nan")) -> float:
    """Throughput margin = delivered / min(transmission rate, target), capped at 1.0.
    (Old margin delivered / target is the special case tx_mbps=NaN or tx>=target.)"""
    if _isnan(thr_mbps):
        return float("nan")
    target = demand_target(gbr_mbps, tx_mbps)
    if target <= 0:
        return 1.0
    return _clip01(thr_mbps / target)


def windowed_margin(delivered_mbps, tx_mbps, gbr_mbps: float,
                    window_s: float = 2.0, dt_s: float = 1.0) -> list:
    """Section 3.3 margin computed over the 3GPP averaging window (2000 ms default
    for GBR flows). `delivered_mbps` / `tx_mbps` are per-interval series (dt_s each);
    each window's margin = mean(delivered) / min(mean(tx), gbr). Returns one margin
    per full window (sliding by one interval). NaN-safe on empty input."""
    n = max(1, int(round(window_s / dt_s)))
    d = list(delivered_mbps); x = list(tx_mbps)
    out = []
    for i in range(0, len(d) - n + 1):
        dw = sum(d[i:i + n]) / n
        xw = sum(x[i:i + n]) / n
        out.append(m_thr(dw, gbr_mbps, xw))
    return out


# ── Per-flow satisfaction and global reward ───────────────────────────────────

def flow_submetrics(flow: str, *, delay_ms=float("nan"), loss_frac=float("nan"),
                    thr_mbps=float("nan"), tx_mbps=float("nan"), profiles=None) -> dict:
    """Return {'delay','drop','thr'} satisfaction for one flow (NaN if inactive/missing).
    `tx_mbps` = the flow's transmission (offered) rate; enables the demand-conditioned
    throughput margin of plan Section 3.3. Omit it to get the old target-only margin."""
    profiles = profiles or DEFAULT_PROFILES
    p = profiles[flow]
    return {
        "delay": m_delay(delay_ms, p.pdb_ms) if p.delay_active else float("nan"),
        "drop":  m_drop(loss_frac, p.loss_tol) if p.drop_active else float("nan"),
        "thr":   m_thr(thr_mbps, p.gbr_mbps, tx_mbps) if p.thr_active else float("nan"),
    }


def flow_satisfaction(flow: str, **kw) -> float:
    """s_q = min over this flow's ACTIVE, available sub-metrics. NaN if none available."""
    sm = flow_submetrics(flow, **kw)
    vals = [v for v in sm.values() if not _isnan(v)]
    return min(vals) if vals else float("nan")


def reward(flow_inputs: dict, profiles=None) -> float:
    """
    Worst-flow worst-metric reward.

    flow_inputs: {flow_name: {'delay_ms':.., 'loss_frac':.., 'thr_mbps':..}, ...}
    Returns r = min_q s_q over flows with at least one available sub-metric.
    """
    s = []
    for flow, kw in flow_inputs.items():
        sq = flow_satisfaction(flow, profiles=profiles, **kw)
        if not _isnan(sq):
            s.append(sq)
    return min(s) if s else float("nan")


def sla_ok(flow: str, *, threshold=0.999, **kw) -> bool:
    """Binary SLA flag for a flow (satisfaction ~ 1.0 == all active targets met)."""
    sq = flow_satisfaction(flow, **kw)
    return (not _isnan(sq)) and sq >= threshold


def sla_satisfaction_rate(per_flow_ok: dict) -> float:
    """PRIMARY metric: fraction of flows meeting their SLA this step. {flow: bool} -> [0,1]."""
    vals = list(per_flow_ok.values())
    return sum(1 for v in vals if v) / len(vals) if vals else float("nan")


# ── Violation-shaped reward (the agreed RL objective) ─────────────────────────
# Per metric, with threshold t and the value x:
#   satisfied  -> s = 1
#   violated   -> s = shape(r),  r = violation ratio >= 1
# Direction (the x/t-vs-t/x inversion the spec calls for):
#   delay, loss (LOWER is better): satisfied when x <= t;  r = x / t
#   throughput  (HIGHER is better): satisfied when x >= t; r = t / x
# Two shapes, both run from 0 at the threshold to `floor` (-1) as the miss grows:
#   "concave"  s = max(floor, -(r-1)^2)         quadratic; tolerant of small
#                                                misses, punishes big ones (f''<0)
#   "convex"   s = floor * (1 - exp(-k*(r-1)))   saturating; punishes ANY miss
#                                                immediately, then plateaus (f''>0)

def _viol_ratio(x: float, t: float, lower_is_better: bool) -> float:
    """Violation ratio r (>=1 == in violation, <=1 == satisfied). NaN-safe."""
    if _isnan(x):
        return float("nan")
    if t <= 0:
        return 0.0                       # no threshold -> always satisfied
    if lower_is_better:
        return x / t
    if x <= 0:
        return float("inf")              # zero throughput == worst violation
    return t / x


def _shape_score(r: float, shape: str = "concave",
                 k: float = 3.0, floor: float = -1.0) -> float:
    if _isnan(r):
        return float("nan")
    if r <= 1.0:
        return 1.0
    v = r - 1.0                          # amount of violation, >0
    if shape == "concave":               # quadratic, accelerating
        return max(floor, -(v * v))
    if shape == "convex":                # exponential-saturating
        return floor * (1.0 - math.exp(-k * v))
    if shape == "linear01":              # legacy bounded [0,1] decay (no penalty)
        return _clip01(1.0 - v)
    raise ValueError(f"unknown reward shape {shape!r}")


def flow_violation_score(flow: str, shape: str = "concave",
                         k: float = 3.0, floor: float = -1.0,
                         *, delay_ms=float("nan"), loss_frac=float("nan"),
                         thr_mbps=float("nan"), tx_mbps=float("nan"), profiles=None) -> float:
    """Per-flow score = WORST (min) over this flow's active metrics, shaped."""
    profiles = profiles or DEFAULT_PROFILES
    p = profiles[flow]
    scores = []
    if p.delay_active and not _isnan(delay_ms):
        scores.append(_shape_score(_viol_ratio(delay_ms, p.pdb_ms, True), shape, k, floor))
    if p.drop_active and not _isnan(loss_frac):
        scores.append(_shape_score(_viol_ratio(loss_frac, p.loss_tol, True), shape, k, floor))
    if p.thr_active and not _isnan(thr_mbps):
        scores.append(_shape_score(_viol_ratio(thr_mbps, demand_target(p.gbr_mbps, tx_mbps), False),
                                   shape, k, floor))
    return min(scores) if scores else float("nan")


def reward_shaped(flow_inputs: dict, profiles=None, shape: str = "concave",
                  agg: str = "mean", k: float = 3.0, floor: float = -1.0) -> float:
    """RL reward: per-flow worst-metric score, aggregated across flows.
    agg='mean' (mean of worst-per-flow, the agreed default) or 'min' (min-min)."""
    s = [flow_violation_score(f, shape=shape, k=k, floor=floor, profiles=profiles, **kw)
         for f, kw in flow_inputs.items()]
    s = [v for v in s if not _isnan(v)]
    if not s:
        return float("nan")
    return (sum(s) / len(s)) if agg == "mean" else min(s)


def check_table5() -> dict:
    """Reproduce Table 5 of the Aug-2026 plan. Returns the four margins; asserts them."""
    active_old = m_thr(9.0, 10.0)            # source sends 12 (>target 10), gets 9
    active_new = m_thr(9.0, 10.0, 12.0)
    idle_old   = m_thr(0.5, 10.0)            # source sends 0.5, gets all of it
    idle_new   = m_thr(0.5, 10.0, 0.5)
    out = dict(active_old=active_old, active_new=active_new, idle_old=idle_old, idle_new=idle_new)
    assert abs(active_old - 0.9) < 1e-9 and abs(active_new - 0.9) < 1e-9, out
    assert abs(idle_old - 0.05) < 1e-9 and abs(idle_new - 1.0) < 1e-9, out
    return out


if __name__ == "__main__":
    print("Table 5 check:", check_table5())
    # quick self-check / illustration
    demo = {
        "voice":  dict(delay_ms=20.0, loss_frac=0.30, thr_mbps=0.13),  # high loss -> low sat
        "gaming": dict(delay_ms=15.0, loss_frac=0.02, thr_mbps=12.0),  # all good
        "nongbr": dict(loss_frac=0.05, thr_mbps=8.0),                  # thr/drop only
    }
    for f, kw in demo.items():
        print(f"{f:7s} submetrics={flow_submetrics(f, **kw)}  s_q={flow_satisfaction(f, **kw):.3f}")
    print(f"\nREWARD (min-min) = {reward(demo):.3f}")
    ok = {f: sla_ok(f, **kw) for f, kw in demo.items()}
    print(f"SLA ok per flow  = {ok}")
    print(f"SLA satisfaction rate = {sla_satisfaction_rate(ok):.3f}")
