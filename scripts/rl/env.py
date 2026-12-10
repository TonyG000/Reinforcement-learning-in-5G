#!/usr/bin/env python3
"""
env.py — Gymnasium environment wrapping the slice simulator for RL training.

Action  : Box([0,1]) scalar -> non-GBR DL MBR (downlink only, per agreed scope).
Reward  : worst-flow worst-metric min-min from sla.py.
Episode : one offered-load schedule, 1 step == 1 second.

Observation modes (set obs_mode):
  "full"      — rich per-flow state (headline agent): per-flow throughput/loss/
                delay + congestion + current MBR. Not all of this is visible to a
                real PCF; that's the point of the ablation below.
  "realistic" — only what a live PCF gets from NWDAF (congestion + own action
                history). Per-flow metrics stay reward-only (no leakage).
  "upf"       — the live UPF per-flow stream: per-class delivered throughput + delay
                + congestion + current MBR (8 dims; the deployed agent).
  "upf_tx"    — "upf" PLUS per-class transmission (offered/ingress) rate (11 dims).
                Required by plan Section 3.3: delivered throughput alone cannot tell
                a throttled flow from one that went quiet. Trained agents on this
                mode read the UPF's dlIngressThroughput field (image >= v16).

Falls back to a tiny spaces shim if `gymnasium` isn't installed, so the env and
baselines are runnable now; install gymnasium+stable-baselines3 to train.
"""

from __future__ import annotations
import numpy as np

try:
    import gymnasium as gym
    from gymnasium import spaces
    _HAVE_GYM = True
except Exception:                      # minimal shim so this is importable now
    _HAVE_GYM = False
    class _Box:
        def __init__(self, low, high, shape, dtype=np.float32):
            self.low = np.full(shape, low, dtype=dtype) if np.isscalar(low) else np.asarray(low, dtype)
            self.high = np.full(shape, high, dtype=dtype) if np.isscalar(high) else np.asarray(high, dtype)
            self.shape = shape; self.dtype = dtype
        def sample(self):
            return np.random.uniform(self.low, self.high).astype(self.dtype)
    class spaces:          # type: ignore
        Box = _Box
    class gym:             # type: ignore
        class Env:  # noqa
            pass

from simulator import Simulator, SimConfig, congestion_schedule, action_to_mbr, make_scenario_cfg, PEAK_PER_UE
from sla import (reward as sla_reward, reward_shaped, flow_satisfaction, sla_ok,
                 sla_satisfaction_rate, make_profiles)


class SliceEnv(gym.Env):
    metadata = {"render_modes": []}

    def __init__(self, cfg: SimConfig | None = None, obs_mode: str = "full",
                 horizon: int = 80, randomize_load: bool = True, seed: int = 0,
                 n_ue: int | None = None, reward_shape: str = "concave",
                 reward_agg: str = "mean", best_effort_beta: float = 0.0,
                 oversub_range: tuple | None = None,
                 reward_mode: str | None = None, nongbr_reward_target: float = 3.0):
        super().__init__() if _HAVE_GYM else None
        base = cfg or SimConfig()
        self.reward_shape = reward_shape
        self.reward_agg = reward_agg
        # reward_mode (the experiment variable): None=legacy (reward_shaped+beta);
        # "minmin" = max-min fairness over per-flow satisfaction (TL-DIRP); "concave"
        # = mean of sqrt(sat); "convex" = mean of sat^2. All built from the same
        # per-flow satisfaction sat=min(goodput/target, PDB/delay, 1), so they differ
        # ONLY in how flows are aggregated. min-min INCLUDES non-GBR (with a modest
        # survival target) so it self-modulates: throttling non-GBR below its target
        # makes non-GBR the worst flow -> reward drops -> the agent throttles only as
        # much as needed to protect GBR, instead of always max-throttling.
        self.reward_mode = reward_mode
        self.nongbr_reward_target = nongbr_reward_target   # per-UE best-effort survival target (Mbps)
        self._PDB = {"voice": 100.0, "gaming": 50.0}   # 3GPP 5QI-1 = 100 ms (plan Table 2)
        # Best-effort utility weight. The pure SLA reward is INDIFFERENT to
        # throttling non-GBR when there is spare capacity (non-GBR stays above its
        # 1 Mbps floor even at the 3 Mbps MBR min), so PPO collapses to always-max-
        # throttle. Adding beta * (non-GBR throughput utility) gives a downside to
        # unnecessary throttling, so the agent only throttles to protect GBR ->
        # it MODULATES with congestion. Kept out of sla.py so the eval metric is
        # pure SLA. 0.0 == legacy behaviour.
        self.best_effort_beta = best_effort_beta
        # N-UE scenario: scale the AGGREGATE cfg (capacity/GBR/MBR) by UE counts,
        # but keep the PER-UE non-GBR target for scoring (thresholds are per-UE).
        self.per_ue_nongbr_target = base.nongbr_target_mbps
        # CURRICULUM: per-episode oversubscription range (capacity / peak offered).
        # The fixed scenarios are all oversub<1 (always congested), where max-throttle
        # is optimal -> the agent never has a reason to NOT throttle. Sampling oversub
        # across light (oversub>1.2: load fits, throttling is pure waste -> DON'T
        # throttle) and heavy (oversub<0.8: congested -> throttle) makes a constant
        # policy lose on one half, so the agent must MODULATE on the (demand-based)
        # congestion signal. None == fixed legacy capacity.
        self.oversub_range = oversub_range
        self._base_cfg = base
        self._n_ue_arg = n_ue
        if n_ue is not None:
            self.cfg, self.counts = make_scenario_cfg(n_ue, base=base, seed=seed)
        else:
            self.cfg, self.counts = base, (1, 1, 1)
        self.n_ue = n_ue if n_ue is not None else sum(self.counts)
        self.obs_mode = obs_mode
        self.horizon = horizon
        self.randomize_load = randomize_load
        self.profiles = make_profiles(self.per_ue_nongbr_target)  # PER-UE thresholds
        self._rng = np.random.default_rng(seed)
        self.sim = Simulator(self.cfg)

        # 3 continuous knobs in [0,1]: [non-GBR MBR, gaming MBR, voice MBR] (DL)
        self.action_space = spaces.Box(low=0.0, high=1.0, shape=(3,), dtype=np.float32)
        obs_dim = self._obs_dim()
        self.observation_space = spaces.Box(low=-5.0, high=5.0, shape=(obs_dim,), dtype=np.float32)

        self._reset_state()

    # ── observation plumbing ─────────────────────────────────────────────────
    def _obs_dim(self) -> int:
        return {"full": 9, "upf": 8, "upf_tx": 11, "realistic": 5}[self.obs_mode]

    def _make_obs(self, m: dict) -> np.ndarray:
        cap = self.cfg.capacity_mbps
        cong = m["congestion_level"] / 100.0
        mbr_norm = (m.get("nongbr_mbr_mbps", self.cfg.nongbr_mbr_max) - self.cfg.nongbr_mbr_min) \
                   / (self.cfg.nongbr_mbr_max - self.cfg.nongbr_mbr_min)
        if self.obs_mode == "full":
            v, g, n = m["voice"], m["gaming"], m["nongbr"]
            obs = [
                v["throughput_mbps"] / cap, v["loss_frac"], v["delay_ms"] / 200.0,
                g["throughput_mbps"] / cap, g["loss_frac"], g["delay_ms"] / 200.0,
                n["throughput_mbps"] / cap,
                cong, mbr_norm,
            ]
        elif self.obs_mode in ("upf", "upf_tx"):
            # The live PCF/UPF signals: the NWDAF congestion level (DEMAND-based, so it
            # stays high while the flood persists even when the agent's throttle has
            # restored the SERVED gaming rate — this is what lets the agent HOLD the
            # throttle instead of oscillating) + the per-flow UPF throughput & delay
            # (dlAveThroughput / dlPacketDelay) + the agent's own current MBR (so it can
            # infer the suppressed offered load). Throughput normalized by a FIXED
            # reference identical in training and deployment.
            NORM = self._base_cfg.capacity_mbps                  # == policy server CFG.capacity_mbps
            v, g, n = m["voice"], m["gaming"], m["nongbr"]
            obs = [
                cong,                                            # NWDAF congestion (persistent demand signal)
                v["throughput_mbps"] / NORM, g["throughput_mbps"] / NORM, n["throughput_mbps"] / NORM,
                v["delay_ms"] / 200.0, g["delay_ms"] / 200.0, n["delay_ms"] / 200.0,
                mbr_norm,                                        # current throttle: lets the agent infer offered load
            ]
            if self.obs_mode == "upf_tx":
                # per-class TRANSMISSION rate (what the sources offered, pre-throttle),
                # same normalisation as delivered throughput. In deployment this is the
                # UPF's per-flow ingress rate (dlIngressThroughput, image >= v16).
                off = m.get("offered", {})
                obs += [off.get("voice", 0.0) / NORM, off.get("gaming", 0.0) / NORM,
                        off.get("nongbr", 0.0) / NORM]
        else:  # realistic: NWDAF congestion + PCF action history only
            obs = [cong, self._prev_cong / 100.0, mbr_norm,
                   min(self._secs_since_action, 30) / 30.0,
                   min(self._improve, 5) / 5.0]
        return np.asarray(obs, dtype=np.float32)

    def _reward_inputs(self, m: dict) -> dict:
        # per-UE throughput = class served / UE-count; delay & loss are per-UE already.
        # tx_mbps = per-UE TRANSMISSION rate (offered), so sla.py scores delivered
        # against min(tx, target) — plan Section 3.3 (no phantom violation when idle).
        nv, ng, nn = self.counts
        off = m.get("offered", {})
        return {
            "voice":  dict(delay_ms=m["voice"]["delay_ms"],  loss_frac=m["voice"]["loss_frac"],  thr_mbps=m["voice"]["throughput_mbps"]/nv,  tx_mbps=off.get("voice", float("nan"))/nv),
            "gaming": dict(delay_ms=m["gaming"]["delay_ms"], loss_frac=m["gaming"]["loss_frac"], thr_mbps=m["gaming"]["throughput_mbps"]/ng, tx_mbps=off.get("gaming", float("nan"))/ng),
            "nongbr": dict(thr_mbps=m["nongbr"]["throughput_mbps"]/nn, tx_mbps=off.get("nongbr", float("nan"))/nn),
        }

    # ── gym API ──────────────────────────────────────────────────────────────
    def _reset_state(self):
        self._prev_cong = 0.0
        self._secs_since_action = 0
        self._improve = 0
        self._last_mbr = self.cfg.nongbr_mbr_max

    def reset(self, *, seed=None, options=None):
        if seed is not None:
            self._rng = np.random.default_rng(seed)
        # curriculum: resample capacity (oversub) per episode so the agent sees
        # both light (don't-throttle-optimal) and heavy (throttle-optimal) regimes.
        if self.oversub_range is not None and self._n_ue_arg is not None:
            lo, hi = self.oversub_range
            ov = float(self._rng.uniform(lo, hi))
            self.cfg, self.counts = make_scenario_cfg(
                self._n_ue_arg, oversub=ov, base=self._base_cfg,
                seed=int(self._rng.integers(1 << 30)))
            self.sim = Simulator(self.cfg)
        sched = congestion_schedule(self.horizon,
                                    seed=int(self._rng.integers(1 << 30)) if self.randomize_load else self.cfg.seed)
        sched = sched * np.asarray(self.counts, dtype=float)   # aggregate offered = per-UE x UE-count
        self.sim.reset(sched)
        self._reset_state()
        m, _ = self.sim.step(1.0)          # prime with no-throttle to get first metrics
        self.sim.t -= 1                     # don't consume the first step
        obs = self._make_obs(m)
        return (obs, {}) if _HAVE_GYM else obs

    def _flow_sat_vec(self, m):
        """Per-flow satisfaction sat=min(goodput/target, PDB/delay, 1) in [0,1]
        for [voice, gaming, nongbr] (per-UE). goodput already discounts loss."""
        nv, ng, nn = (max(c, 1) for c in self.counts)
        tgt_v = self.cfg.gbr_voice / nv; tgt_g = self.cfg.gbr_gaming / ng
        off = m.get("offered", {})
        def sat(cls, served, count, target, has_delay):
            thr = served / count
            # Section 3.3: judge against min(transmission rate, target) so an idle
            # source that gets everything it asked for scores 1.0, not a violation.
            tx = off.get(cls, float("nan")) / count
            if tx == tx:
                target = min(tx, target)
            s = min(thr / target, 1.0) if target > 0 else 1.0
            if has_delay:
                d = m[cls]["delay_ms"]
                if d and d == d:
                    s = min(s, min(self._PDB[cls] / d, 1.0))
            return max(0.0, s)
        return [sat("voice", m["voice"]["throughput_mbps"], nv, tgt_v, True),
                sat("gaming", m["gaming"]["throughput_mbps"], ng, tgt_g, True),
                sat("nongbr", m["nongbr"]["throughput_mbps"], nn, self.nongbr_reward_target, False)]

    def _reward_moded(self, m):
        """The experiment reward: minmin / concave / convex over per-flow satisfaction."""
        sats = self._flow_sat_vec(m)
        if self.reward_mode == "minmin":
            return float(min(sats))                         # max-min fairness (worst flow)
        if self.reward_mode == "concave":
            return float(np.mean([s ** 0.5 for s in sats]))  # generous (diminishing returns)
        if self.reward_mode == "convex":
            return float(np.mean([s ** 2 for s in sats]))    # strict (rewards near-complete)
        raise ValueError(self.reward_mode)

    def step(self, action):
        a = np.asarray(action, dtype=float).reshape(-1)   # 3-vector (or scalar)
        m, done = self.sim.step(a)
        if self.reward_mode:
            r = self._reward_moded(m)
        else:
            r = reward_shaped(self._reward_inputs(m), profiles=self.profiles,
                              shape=self.reward_shape, agg=self.reward_agg)

        # GBR-GATED best-effort utility: reward delivered non-GBR throughput, but
        # ONLY to the extent the GBR flows (voice+gaming) are satisfied. A UNIFORM
        # non-GBR bonus cannot induce modulation (small beta -> always throttle,
        # huge beta -> never throttle); gating it by GBR satisfaction makes the
        # objective lexicographic: protect GBR first, THEN maximise non-GBR. At low
        # load GBR is satisfied so not-throttling (more non-GBR) wins; at high load
        # not-throttling starves GBR -> the gate closes -> throttling wins. So the
        # learned policy MODULATES with congestion instead of pinning to the floor.
        if self.best_effort_beta and r == r and not self.reward_mode:
            nv_, ng_, nn_ = (max(c, 1) for c in self.counts)
            v_sat = flow_satisfaction("voice", delay_ms=m["voice"]["delay_ms"],
                                      loss_frac=m["voice"]["loss_frac"],
                                      thr_mbps=m["voice"]["throughput_mbps"] / nv_, profiles=self.profiles)
            g_sat = flow_satisfaction("gaming", delay_ms=m["gaming"]["delay_ms"],
                                      loss_frac=m["gaming"]["loss_frac"],
                                      thr_mbps=m["gaming"]["throughput_mbps"] / ng_, profiles=self.profiles)
            gbr_sat = min([s for s in (v_sat, g_sat) if s == s] or [0.0])   # NaN-safe min
            be = min((m["nongbr"]["throughput_mbps"] / nn_) / self.cfg.nongbr_mbr_max, 1.0)
            r = r + self.best_effort_beta * be * gbr_sat

        # PCF-style bookkeeping for the realistic observation
        mbr = m["nongbr_mbr_mbps"]
        if abs(mbr - self._last_mbr) > 0.02 * (self.cfg.nongbr_mbr_max - self.cfg.nongbr_mbr_min):
            self._secs_since_action = 0
        else:
            self._secs_since_action += 1
        self._improve = self._improve + 1 if m["congestion_level"] < self._prev_cong else 0
        self._prev_cong = m["congestion_level"]
        self._last_mbr = mbr

        nv, ng, nn = self.counts
        per_flow_ok = {
            "voice":  sla_ok("voice",  delay_ms=m["voice"]["delay_ms"],  loss_frac=m["voice"]["loss_frac"],  thr_mbps=m["voice"]["throughput_mbps"]/nv,  profiles=self.profiles),
            "gaming": sla_ok("gaming", delay_ms=m["gaming"]["delay_ms"], loss_frac=m["gaming"]["loss_frac"], thr_mbps=m["gaming"]["throughput_mbps"]/ng, profiles=self.profiles),
            "nongbr": sla_ok("nongbr", thr_mbps=m["nongbr"]["throughput_mbps"]/nn, profiles=self.profiles),
        }
        info = {"metrics": m, "reward": r, "per_flow_ok": per_flow_ok,
                "sla_rate": sla_satisfaction_rate(per_flow_ok),
                "nongbr_mbr_mbps": mbr}
        obs = self._make_obs(m)
        reward = float(r) if r == r else 0.0   # NaN-safe
        if _HAVE_GYM:
            return obs, reward, bool(done), False, info
        return obs, reward, bool(done), info


if __name__ == "__main__":
    env = SliceEnv(obs_mode="full")
    print("gymnasium available:", _HAVE_GYM)
    print("obs_dim full:", env._obs_dim(), " | realistic:", SliceEnv(obs_mode='realistic')._obs_dim())
    out = env.reset()
    obs = out[0] if isinstance(out, tuple) else out
    print("first obs:", np.round(obs, 3))
    total = 0.0
    for _ in range(env.horizon):
        step_out = env.step([0.5])
        r = step_out[1]; done = step_out[2]
        total += r
        if done: break
    print(f"const a=0.5 episode return={total:.2f} mean={total/env.horizon:.3f}")
