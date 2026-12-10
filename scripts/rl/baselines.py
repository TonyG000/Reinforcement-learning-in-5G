#!/usr/bin/env python3
"""
baselines.py — non-RL controllers to compare the RL agent against.

Controller API:  act(obs, info, cfg) -> action in [0,1]   (action maps to non-GBR MBR)

  StaticNoPCF      never throttles (reduction = 1.0). The "no intelligent PCF" floor.
  HeuristicLadder  the PCF's ladder, mirrored exactly (0.90/0.80/0.70 at congestion &
                   confidence > 40/60/80, memoryless per ~5 s NWDAF cycle). This is the
                   baseline RL must beat. LegacyLadder = the old sim-only ladder.
  BestConstant     the single best fixed action (found by sweep) — a strong static
                   reference that already beats a naive ladder; RL should beat THIS too.
"""

from __future__ import annotations
import numpy as np
from simulator import SimConfig, action_to_mbr


def _congestion_from(obs, info):
    """Congestion level 0-100, however the env exposes it (heuristic is the
    NWDAF-based baseline, so it always uses the sim's congestion via info)."""
    if info and "metrics" in info:
        return info["metrics"]["congestion_level"]
    o = np.asarray(obs).ravel()
    if len(o) == 5:           # realistic: obs[0] = cong/100
        return float(o[0] * 100)
    if len(o) == 9:           # full: obs[7] = cong/100
        return float(o[7] * 100)
    return 0.0                # upf obs carries no congestion; info supplies it after step 1


class StaticNoPCF:
    name = "static_no_pcf"
    def reset(self): pass
    def act(self, obs, info, cfg: SimConfig):
        return 1.0                       # MBR = max, no throttling


# ── The PCF's controllers, mirrored EXACTLY (plan rev-2 §2: one definition of "heuristic") ──
# Source: open5gs-pcf-main/src/pcf/context.c (pcf_npcf_handel_congestion_qos) and
# congestion-type.h. The PCF receives (congLevel, confidence) from NWDAF every ~5 s.
PCF_CYCLE_S = 5                       # NWDAF -> PCF notification period (seconds)
MITIGATION_TABLE = [(0, 30, 1.0), (30, 40, 0.90), (40, 50, 0.80), (50, 60, 0.70),
                    (60, 70, 0.55), (70, 110, 0.40)]          # congestion -> mitigation rate
CONFIDENCE_TABLE = [(0, 15, 0.0), (15, 40, 0.40), (40, 75, 0.75), (75, 101, 1.0)]


def _table(t, x, default):
    for lo, hi, r in t:
        if lo <= x < hi:
            return r
    return default


def pcf_ladder_range(cong: float, conf: float) -> float:
    """The 3-step ladder the 25 Jun study evaluated as 'heuristic' (context.c ladder_range;
    the policy server's 'heuristic' mode echoes it): memoryless per notification."""
    if cong > 40 and conf > 40:
        if conf > 80 and cong > 80:
            return 0.70
        if conf > 60 and cong > 60:
            return 0.80
        return 0.90
    return 1.0


def pcf_mitigation_rate(cong: float, conf: float, prev_cong: float, prev_rate: float,
                        improvement_count: int, recovery_enabled: bool = False) -> float:
    """context.c handel_congestion_mitigation_rate(): the PCF's stand-alone (RL_MODE=off)
    ratcheting table. NOT the controller the study calls 'heuristic' (kept for reference)."""
    m = _table(MITIGATION_TABLE, cong, 1.0 if cong < 0 else 0.40)
    c = _table(CONFIDENCE_TABLE, conf, 0.0)
    r = 1.0 - (1.0 - m) * c
    if prev_cong >= 0 and prev_rate > 0.0 and (cong >= prev_cong or (prev_cong - cong) < 10):
        if r >= prev_rate - 1e-9:
            r = max(0.4, prev_rate - 0.1)
    elif prev_cong >= 0 and prev_rate > 0.0 and (prev_cong - cong) >= 10:
        if not recovery_enabled:
            r = prev_rate
        elif improvement_count >= 3:
            r = min(r, prev_rate + 0.1); r = max(r, prev_rate)
        else:
            r = prev_rate
    if not recovery_enabled and prev_rate > 0.0 and r > prev_rate:
        r = prev_rate
    return float(min(1.0, max(0.4, r)))


class HeuristicLadder:
    """
    The PCF heuristic, mirrored exactly (plan rev-2 §2): every PCF_CYCLE_S seconds the
    controller reads the NWDAF congestion level (0-100) and sets the best-effort reduction
    with `pcf_ladder_range` (0.90 / 0.80 / 0.70 at congestion & confidence > 40 / 60 / 80,
    else 1.0), holding the value between notifications. Confidence is not modelled by the
    simulator, so it is a fixed parameter (default 100 = saturated = the ladder's MOST
    responsive form, so RL is compared against the heuristic at its strongest). NOTE: the
    real NWDAF confidence is NOT saturated in general — earlier PCF logs show conf<=40 at
    cong 41-80 — so the testbed harness records the real (cong, conf) per run instead.
      variant="ladder"      -> the evaluated heuristic (default)
      variant="mitigation"  -> the PCF's stand-alone ratcheting table (reference only)
    """
    name = "heuristic_pcf_ladder"

    def __init__(self, confidence: float = 100.0, cycle_s: int = PCF_CYCLE_S,
                 variant: str = "ladder", recovery_enabled: bool = False):
        self.confidence, self.cycle_s, self.variant = confidence, cycle_s, variant
        self.recovery_enabled = recovery_enabled
        self.reset()

    def reset(self):
        self.reduction = 1.0
        self._t = 0
        self._prev_cong = -1.0
        self._prev_rate = 0.0
        self._improve = 0

    def _cycle(self, cong: float):
        if self.variant == "ladder":
            self.reduction = pcf_ladder_range(cong, self.confidence)
            return
        # mitigation variant: improvement counter as in pcf_npcf_handel_congestion_qos
        if self._prev_cong >= 0 and cong <= self._prev_cong - 10:
            if self._improve < 3 and self.confidence >= 50:
                self._improve += 1
        else:
            self._improve = 0
        self.reduction = pcf_mitigation_rate(cong, self.confidence, self._prev_cong, self._prev_rate,
                                             self._improve, self.recovery_enabled)
        self._prev_cong, self._prev_rate = cong, self.reduction

    def act(self, obs, info, cfg: SimConfig):
        if self._t % self.cycle_s == 0:
            self._cycle(_congestion_from(obs, info))
        self._t += 1
        target_mbr = self.reduction * cfg.nongbr_mbr_max
        a = (target_mbr - cfg.nongbr_mbr_min) / (cfg.nongbr_mbr_max - cfg.nongbr_mbr_min)
        return float(np.clip(a, 0.0, 1.0))


class LegacyLadder:
    """The OLD simulator ladder (hi=20 / lo=8 / x0.85, floor 0.4, with recovery). It did NOT
    match the PCF; kept only so earlier simulator numbers can be reproduced on request."""
    name = "heuristic_legacy_ladder"
    def __init__(self, hi=20.0, lo=8.0, step=0.85, r_min=0.4, recover_after=2):
        self.hi, self.lo, self.step, self.r_min, self.recover_after = hi, lo, step, r_min, recover_after
        self.reset()
    def reset(self):
        self.reduction = 1.0; self._clear = 0
    def act(self, obs, info, cfg: SimConfig):
        c = _congestion_from(obs, info)
        if c > self.hi:
            self.reduction = max(self.r_min, self.reduction * self.step)
            self._clear = 0
        elif c < self.lo:
            self._clear += 1
            if self._clear >= self.recover_after:
                self.reduction = min(1.0, self.reduction / self.step)
                self._clear = 0
        else:
            self._clear = 0
        target_mbr = self.reduction * cfg.nongbr_mbr_max
        a = (target_mbr - cfg.nongbr_mbr_min) / (cfg.nongbr_mbr_max - cfg.nongbr_mbr_min)
        return float(np.clip(a, 0.0, 1.0))


class BestConstant:
    name = "best_constant"
    def __init__(self, action=0.5):
        self.action = action
    def reset(self): pass
    def act(self, obs, info, cfg: SimConfig):
        return self.action


def fit_best_constant(cfg: SimConfig | None = None, horizon=80, episodes=20):
    """Grid-search the single best fixed action on the simulator."""
    from env import SliceEnv
    cfg = cfg or SimConfig()
    best_a, best_r = 0.5, -1.0
    for a in np.linspace(0, 1, 21):
        rs = []
        for ep in range(episodes):
            env = SliceEnv(cfg, obs_mode="full", horizon=horizon, seed=ep)
            out = env.reset(seed=ep); _ = out[0] if isinstance(out, tuple) else out
            tot, done = 0.0, False
            while not done:
                so = env.step([a]); tot += so[1]; done = so[2]
            rs.append(tot / horizon)
        if np.mean(rs) > best_r:
            best_r, best_a = float(np.mean(rs)), float(a)
    return best_a, best_r


if __name__ == "__main__":
    a, r = fit_best_constant()
    print(f"best constant action = {a:.2f}  (mean reward {r:.3f})")
