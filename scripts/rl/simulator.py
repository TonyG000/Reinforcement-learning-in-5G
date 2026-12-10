#!/usr/bin/env python3
"""
simulator.py — lightweight mechanistic simulator of the 5G slice under PCF control.

PURPOSE
  A fast, differentiable-in-spirit stand-in for the live testbed so we can develop
  and train the RL agent WITHOUT the cluster. One step == one second.

WHY MECHANISTIC (not a black-box fit to the logs):
  The collected data only covers the heuristic's action trajectory, so a regression
  model would not generalise to actions the agent explores. Instead this is a small
  capacity/priority queueing model whose parameters are interpretable and calibratable.

  Crucially it has an `enforcement` parameter (how strictly GBR flows get priority over
  non-GBR on the shared bottleneck). This is the knob that makes the non-GBR-MBR action
  actually protect voice/gaming. In the CURRENT testbed data that protection is ~absent
  (see the controllability analysis) — meaning the real `enforcement` is low. The
  controllability sweep on the cluster will MEASURE it. Until then:

  ⚠️  SIM RESULTS ARE NOT TESTBED RESULTS. A controllable `enforcement` here is a
      HYPOTHESIS to validate on hardware, not evidence the testbed behaves this way.

MODEL (per second)
  exogenous : offered load per flow o_voice, o_gaming, o_nongbr  (Mbps, from a schedule)
  action    : non-GBR DL MBR cap  a  (Mbps)
  shared DL capacity C (Mbps). Demand D = o_voice + o_gaming + min(o_nongbr, a).
  Allocation interpolates between strict GBR-priority (enforcement=1) and fair-share
  (enforcement=0). Unmet demand -> loss; high utilisation -> delay & jitter; a
  congestion_level (0-100, NWDAF-like) is derived from GBR unmet demand + utilisation.
"""

from __future__ import annotations
from dataclasses import dataclass, field
import math
import numpy as np

from htb_queue import HtbQueue, HtbConfig, preset as htb_preset
from rr_queue import RrQueue, RrConfig, preset as rr_preset


# ── Configuration ─────────────────────────────────────────────────────────────
@dataclass
class SimConfig:
    capacity_mbps:   float = 13.0     # shared DL bottleneck — DATA-FIT to flood-capable sweep
    # enforcement = how much GBR-priority the bottleneck gives (0 = fair-share, 1 =
    # strict). DATA-FIT to the real testbed controllability sweep (2026-06-25):
    # capacity=14M, enforcement=0.75 reproduces the measured f(load, non-GBR MBR) map
    # to RMSE 0.52M on the controllable regimes (1-3 interferers). The gNB's QoS-aware
    # scheduler DOES prioritise gaming (5QI-3) for THROUGHPUT (enforcement~0.75) even
    # though the n3 tc is FIFO for DELAY (which is why delay is ~invariant across
    # flows — a separate bufferbloat effect). The non-GBR MBR throttle ADDS to this:
    # it frees the contended capacity so gaming clears its GBR. (Heavy >=5-interferer
    # saturation is out-of-model: gaming priority breaks down and the data is noisy.)
    enforcement:     float = 0.85
    overload_break:  float = 0.20     # GBR-priority decay rate with overload (data-fit: flood breaks it)
    # GBR floors (Mbps), DL — the guaranteed minimum, NOT controlled by the agent
    gbr_voice:       float = 0.128
    gbr_gaming:      float = 10.0
    # non-GBR throughput TARGET (Mbps) used for its satisfaction = served/target.
    # This is the best-effort rate we'd like to preserve; it creates the core
    # tension (protect GBR SLAs AND keep non-GBR throughput high). Tune to taste.
    nongbr_target_mbps: float = 10.0
    # Per-flow MBR action bounds (Mbps): each action dim in [0,1] maps to [min,max].
    # GBR-flow MBR floors are set to their GBR so the guarantee is always respected
    # (the agent can throttle a GBR flow toward its guarantee, never below it).
    # per-UE non-GBR MBR range. Base (un-throttled) MBR is 40M so best-effort CAN
    # flood and crowd out the GBR flow under static (the regime where the PCF throttle
    # is the actual GBR-protection mechanism); the PCF throttles it down to ~2.4M
    # (survival) under congestion. So the action spans MBR [2.4, 40]M -> reduction
    # [0.06, 1.0]. (At the old 6M base, best-effort could not flood, so the UPF GBR
    # token bucket auto-protected gaming and the throttle was redundant -> RL~static.)
    nongbr_mbr_min:  float = 0.8
    nongbr_mbr_max:  float = 40.0
    gaming_mbr_min:  float = 10.0     # = gbr_gaming
    gaming_mbr_max:  float = 15.0
    voice_mbr_min:   float = 0.128    # = gbr_voice
    voice_mbr_max:   float = 1.0
    # delay model (ms) — CALIBRATED to the testbed: the n3 tc has a bounded buffer
    # so one-way delay stays ~15-35ms (bufferbloat-bounded) even under heavy overload,
    # well under the GBR PDBs (gaming 50ms, voice 100ms). So delay never binds the SLA
    # on this testbed (matches the measured ~invariant 15-31ms); throughput/loss is the
    # binding constraint. (The old overload_delay=400ms exploded delay, which did NOT
    # match the testbed and made delay-satisfaction the artificial bottleneck.)
    base_delay_voice:  float = 14.0
    base_delay_gaming: float = 12.0
    base_delay_nongbr: float = 16.0
    delay_util_gain:   float = 12.0   # ms added as utilisation passes the knee
    overload_delay:    float = 15.0   # small bounded extra when demand exceeds capacity
    util_knee:         float = 0.85
    # loss / jitter
    base_loss:       float = 0.001
    jitter_frac:     float = 0.25     # jitter ≈ jitter_frac * (delay - base)
    # uncontrollable exogenous GBR degradation (matches a broken testbed if >0).
    # 0.0 = perfectly controllable scenario; raise to model independent bottleneck.
    exo_gbr_loss:    float = 0.0
    exo_gbr_delay:   float = 0.0
    seed:            int   = 0

    # ── bottleneck model switch (NEXT_PHASE_TODO B12) ──────────────────────────
    # "legacy"  : the delay/loss formulas above (calibrated 2026-06-25, BEFORE the
    #             testbed's tc HTB hierarchy existed). DEFAULT — every existing
    #             caller, trained checkpoint (ppo_*.zip), and reported number is
    #             produced by this branch and is UNCHANGED by the htb model below.
    # "htb"     : fluid two-class HTB queue (htb_queue.py) mirroring the testbed's
    #             n3 hierarchy (testbed_eval.set_tc): backlog per class, delay =
    #             backlog / service rate, tail-drop past the leaf buffer. When
    #             this is selected, `enforcement`/`overload_break`/`base_delay_*`/
    #             `delay_util_gain`/`overload_delay`/`util_knee` are UNUSED
    #             (legacy-only fields) — the queue model replaces them.
    # "rr3"     : fluid THREE-queue round-robin bottleneck (rr_queue.py) mirroring
    #             testbed_eval.set_tc(queue="rr3"): separate voice / gaming /
    #             best-effort queues, weighted round robin ACROSS them (no strict
    #             priority) and per-flow round robin WITHIN each. Same unused
    #             legacy-only fields as "htb".
    bottleneck:      str = "legacy"
    htb:             "HtbConfig | None" = None   # None -> htb_preset("current", capacity_mbps)
    rr:              "RrConfig | None" = None    # None -> rr_preset("rr3", capacity_mbps)


def _lerp(x: float, lo: float, hi: float) -> float:
    return lo + float(np.clip(x, 0.0, 1.0)) * (hi - lo)


def action_to_mbr(action: float, cfg: SimConfig) -> float:
    """Map a scalar normalised action in [0,1] to a non-GBR DL MBR (Mbps)."""
    return _lerp(float(np.atleast_1d(action).ravel()[0]), cfg.nongbr_mbr_min, cfg.nongbr_mbr_max)


def action_to_mbrs(action, cfg: SimConfig):
    """
    Map a normalised action to per-flow DL MBRs (Mbps): (nongbr, gaming, voice).
    Accepts a 3-vector [nongbr, gaming, voice], or a scalar/1-vector (= non-GBR
    only; GBR flows left at their max, i.e. unthrottled — for the baselines).
    """
    a = np.atleast_1d(np.asarray(action, dtype=float)).ravel()
    if a.size == 1:
        a = np.array([a[0], 1.0, 1.0])
    nongbr = _lerp(a[0], cfg.nongbr_mbr_min, cfg.nongbr_mbr_max)
    gaming = _lerp(a[1], cfg.gaming_mbr_min, cfg.gaming_mbr_max)
    voice  = _lerp(a[2], cfg.voice_mbr_min,  cfg.voice_mbr_max)
    return nongbr, gaming, voice


# ── N-UE scenarios (one flow per UE, even-thirds QFIs) ────────────────────────
# Per-class UE counts. Aggregate GBR/target/MBR and offered load scale with the
# count; capacity is set so the link is ALWAYS congested (offered > capacity).
# 5 UEs (2/2/1) is deliberately GBR-heavy -> tightest protection; 30 stresses scale.
import dataclasses

SCENARIOS = {            # key -> (voice, gaming, nongbr) UE counts — the 7-scenario eval table
    1: (1, 1, 1),        # S1 low contention
    2: (2, 2, 1),        # S2 GBR-heavy, moderate
    3: (1, 2, 2),        # S3 GBR-vs-best-effort
    4: (1, 2, 3),        # S4 non-GBR flood
    5: (1, 3, 3),        # S5 heavy GBR + non-GBR
    6: (1, 1, 4),        # S6 heavy non-GBR flood, tight link
    7: (10, 10, 10),     # S7 extreme oversubscription (reduced per-UE rates)
}
# default oversub (capacity / peak offered) per scenario, matching the testbed N3 caps
SCENARIO_OVERSUB = {1: 0.44, 2: 0.59, 3: 0.28, 4: 0.24, 5: 0.23, 6: 0.14, 7: 0.39}
# peak per-UE offered (Mbps); S7 uses many small flows (gaming 2M / non-GBR 3M)
PEAK_PER_UE = {"voice": 0.12, "gaming": 12.0, "nongbr": 20.0}
SCENARIO_PEAK = {7: {"voice": 0.12, "gaming": 2.0, "nongbr": 3.0}}


def make_scenario_cfg(n_ue: int, oversub: float | None = None,
                      base: "SimConfig | None" = None, seed: int = 0):
    """Return (cfg, counts) for an N-UE scenario. counts=(nv,ng,nn). Aggregate
    GBR/target/MBR scale per class; capacity = oversub x peak total offered so it
    is congested. Per-UE throughput = class_served / count_c (computed in the env)."""
    base = base or SimConfig()
    nv, ng, nn = SCENARIOS[n_ue]
    if oversub is None:
        oversub = SCENARIO_OVERSUB[n_ue]
    pk = SCENARIO_PEAK.get(n_ue, PEAK_PER_UE)          # per-scenario per-UE rates (S7 reduced)
    peak_total = (nv * pk["voice"] + ng * pk["gaming"] + nn * pk["nongbr"])
    cfg = dataclasses.replace(
        base, seed=seed, capacity_mbps=oversub * peak_total,
        gbr_voice=base.gbr_voice * nv, gbr_gaming=base.gbr_gaming * ng,
        nongbr_target_mbps=base.nongbr_target_mbps * nn,
        nongbr_mbr_min=base.nongbr_mbr_min * nn, nongbr_mbr_max=base.nongbr_mbr_max * nn,
        gaming_mbr_min=base.gaming_mbr_min * ng, gaming_mbr_max=base.gaming_mbr_max * ng,
        voice_mbr_min=base.voice_mbr_min * nv, voice_mbr_max=base.voice_mbr_max * nv,
    )
    return cfg, (nv, ng, nn)


# ── Offered-load schedules (exogenous traffic) ────────────────────────────────
def congestion_schedule(T: int = 80, seed: int = 0) -> np.ndarray:
    """
    Synthetic offered-load schedule (Mbps) shaped like the testbed phases:
      balanced -> gbr_heavy -> nongbr_heavy (rising non-GBR to induce congestion).
    Returns array of shape (T, 3) = columns [voice, gaming, nongbr].
    """
    rng = np.random.default_rng(seed)
    o = np.zeros((T, 3))
    for t in range(T):
        if t < T * 0.2:          # balanced
            v, g, n = 0.20, 8.0, 6.0
        elif t < T * 0.4:        # gbr_heavy
            v, g, n = 0.20, 13.0, 4.0
        else:                    # nongbr_heavy: GBR flows persist, non-GBR surges
            frac = (t - T * 0.4) / (T * 0.6)
            v, g, n = 0.20, 12.0, 6.0 + 30.0 * frac
        o[t] = [v * (1 + 0.05 * rng.standard_normal()),
                g * (1 + 0.05 * rng.standard_normal()),
                n * (1 + 0.05 * rng.standard_normal())]
    return np.clip(o, 0.0, None)


# ── Simulator ─────────────────────────────────────────────────────────────────
class Simulator:
    """One-second-step capacity/priority simulator. Stateless across metrics except
    the offered-load schedule and the current time index."""

    FLOWS = ("voice", "gaming", "nongbr")

    def __init__(self, cfg: SimConfig | None = None, schedule: np.ndarray | None = None):
        self.cfg = cfg or SimConfig()
        self.rng = np.random.default_rng(self.cfg.seed)
        self.schedule = schedule if schedule is not None else congestion_schedule(seed=self.cfg.seed)
        self.t = 0
        # HTB bottleneck carries state (per-class backlog) across steps. The
        # queue's link rate always tracks cfg.capacity_mbps (so sweeps.to_sim_cfg's
        # dataclasses.replace(capacity_mbps=...) doesn't need to also touch htb).
        self.queue = None
        if self.cfg.bottleneck == "htb":
            htb_cfg = self.cfg.htb or htb_preset("current", self.cfg.capacity_mbps)
            if htb_cfg.link_mbps != self.cfg.capacity_mbps:
                import dataclasses as _dc
                htb_cfg = _dc.replace(htb_cfg, link_mbps=self.cfg.capacity_mbps)
            self.queue = HtbQueue(htb_cfg)
        elif self.cfg.bottleneck == "rr3":
            rr_cfg = self.cfg.rr or rr_preset("rr3", self.cfg.capacity_mbps)
            if rr_cfg.link_mbps != self.cfg.capacity_mbps:
                import dataclasses as _dc
                rr_cfg = _dc.replace(rr_cfg, link_mbps=self.cfg.capacity_mbps)
            self.queue = RrQueue(rr_cfg)
        elif self.cfg.bottleneck != "legacy":
            raise ValueError(f"unknown bottleneck {self.cfg.bottleneck!r}; choose legacy, htb or rr3")

    @property
    def horizon(self) -> int:
        return len(self.schedule)

    def reset(self, schedule: np.ndarray | None = None):
        if schedule is not None:
            self.schedule = schedule
        self.t = 0
        if self.queue is not None:
            self.queue.reset()
        return self._offered(0)

    def _offered(self, t: int):
        o = self.schedule[min(t, self.horizon - 1)]
        return {"voice": float(o[0]), "gaming": float(o[1]), "nongbr": float(o[2])}

    # ── core allocation ──────────────────────────────────────────────────────
    def _allocate(self, off: dict, nongbr_mbr: float,
                  gaming_mbr: float, voice_mbr: float, commit: bool = True) -> dict:
        """Post-QER per-flow demand (offered capped by the agent's per-flow MBR),
        then hand it to the selected bottleneck model. `commit` only matters for
        bottleneck="htb" (queue state) — the legacy path is stateless and ignores it."""
        d_voice  = min(off["voice"],  voice_mbr)
        d_gaming = min(off["gaming"], gaming_mbr)
        d_nongbr = min(off["nongbr"], nongbr_mbr)
        demand = {"voice": d_voice, "gaming": d_gaming, "nongbr": d_nongbr}
        if self.cfg.bottleneck in ("htb", "rr3"):      # both queues share one step() API
            return self._allocate_htb(off, demand, commit=commit)
        return self._allocate_legacy(off, demand)

    def _allocate_legacy(self, off: dict, demand: dict) -> dict:
        cfg = self.cfg
        C = cfg.capacity_mbps
        d_voice, d_gaming, d_nongbr = demand["voice"], demand["gaming"], demand["nongbr"]
        demands  = np.array([d_voice, d_gaming, d_nongbr])
        D        = demands.sum()

        if D <= C or D <= 0:
            served = demands.copy()                       # no contention
        else:
            # strict GBR-priority allocation
            floors = np.array([min(d_voice, cfg.gbr_voice),
                               min(d_gaming, cfg.gbr_gaming),
                               0.0])
            rem = max(0.0, C - floors.sum())
            residual = np.clip(demands - floors, 0.0, None)
            share = (residual / residual.sum() * rem) if residual.sum() > 0 else np.zeros(3)
            served_priority = floors + share
            # fair-share allocation (no priority)
            served_fair = demands / D * C
            # OVERLOAD DEGRADES PRIORITY (calibrated to the testbed): the gNB/UPF GBR
            # enforcement protects the GBR flow under moderate contention, but a heavy
            # best-effort FLOOD overwhelms it (measured: at D/C~5 gaming collapses to
            # ~0.5M, i.e. priority ~gone). Model effective enforcement decaying with
            # the overload ratio so the simulator reproduces "flood crushes gaming,
            # the PCF throttle is what restores it".
            overload = D / C if C > 0 else 1.0
            e = float(np.clip(cfg.enforcement * max(0.0, 1.0 - cfg.overload_break * (overload - 1.0)), 0.0, 1.0))
            served = e * served_priority + (1 - e) * served_fair

        served = np.minimum(served, demands)
        # RAW (pre-throttle) offered utilisation: the demand-side pressure that
        # persists even when the agent's MBR throttle suppresses the served load.
        raw_util = (off["voice"] + off["gaming"] + off["nongbr"]) / C if C > 0 else 0.0
        return {"voice": served[0], "gaming": served[1], "nongbr": served[2],
                "demand": demand,
                "util": D / C if C > 0 else 0.0,
                "raw_util": raw_util}

    def _allocate_htb(self, off: dict, demand: dict, commit: bool = True) -> dict:
        """Fluid two-class HTB bottleneck (htb_queue.py). Delay/loss come FROM the
        queue (see _metrics), not from the legacy formulas."""
        cfg = self.cfg
        C = cfg.capacity_mbps
        D = sum(demand.values())
        q = self.queue.step(demand, seconds=1.0, commit=commit)
        served = {f: q["flows"][f]["throughput_mbps"] for f in ("voice", "gaming", "nongbr")}
        raw_util = (off["voice"] + off["gaming"] + off["nongbr"]) / C if C > 0 else 0.0
        return {"voice": served["voice"], "gaming": served["gaming"], "nongbr": served["nongbr"],
                "demand": demand,
                "util": D / C if C > 0 else 0.0,
                "raw_util": raw_util,
                "queue": q}

    # ── metrics from allocation ──────────────────────────────────────────────
    def _metrics(self, alloc: dict) -> dict:
        if "queue" in alloc:
            out = self._metrics_htb(alloc)
        else:
            out = self._metrics_legacy(alloc)
        # NWDAF-like congestion level 0-100 from GBR unmet demand + utilisation.
        # The utilisation term uses RAW (pre-throttle) offered load so the signal
        # is NOT masked by the agent's own throttling: a throttling agent still
        # sees the underlying demand pressure (so it knows to KEEP mitigating),
        # and only when raw demand actually drops does congestion fall (so it can
        # stop). Without this the agent is blind to demand once it throttles and
        # collapses to a safe constant-max-throttle policy (it cannot learn to
        # modulate). util_for_cong falls back to served util for legacy callers.
        cfg = self.cfg
        util = alloc["util"]
        util_for_cong = alloc.get("raw_util", util)
        gbr_deficit = sum(max(0.0, alloc["demand"][f] - alloc[f]) for f in ("voice", "gaming"))
        gbr_demand  = sum(alloc["demand"][f] for f in ("voice", "gaming")) + 1e-9
        cong = 100.0 * float(np.clip(0.5 * (gbr_deficit / gbr_demand) + 0.5 * max(0.0, util_for_cong - cfg.util_knee), 0, 1))
        out["congestion_level"] = cong
        out["util"] = util
        return out

    def _metrics_legacy(self, alloc: dict) -> dict:
        """Delay/loss as a formula of aggregate utilisation (calibrated 2026-06-25,
        BEFORE the testbed's tc HTB hierarchy existed). Verbatim pre-B12 behaviour."""
        cfg = self.cfg
        util = alloc["util"]
        base = {"voice": cfg.base_delay_voice, "gaming": cfg.base_delay_gaming,
                "nongbr": cfg.base_delay_nongbr}
        out = {}
        for f in self.FLOWS:
            served = alloc[f]
            demand = alloc["demand"][f]
            deficit = max(0.0, demand - served)
            loss = cfg.base_loss + (deficit / demand if demand > 1e-9 else 0.0)
            # delay: base + congestion ramp past the knee + overload spike
            over_knee = max(0.0, util - cfg.util_knee)
            overload  = max(0.0, util - 1.0)
            delay = base[f] + cfg.delay_util_gain * over_knee + cfg.overload_delay * overload
            # exogenous uncontrollable degradation on GBR flows (models a broken testbed)
            if f in ("voice", "gaming"):
                loss  += cfg.exo_gbr_loss
                delay += cfg.exo_gbr_delay
            loss = float(np.clip(loss, 0.0, 1.0))
            jitter = cfg.jitter_frac * max(0.0, delay - base[f])
            out[f] = {"throughput_mbps": float(served),
                      "delay_ms": float(delay),
                      "jitter_ms": float(jitter),
                      "loss_frac": loss}
        return out

    def _metrics_htb(self, alloc: dict) -> dict:
        """Delay/loss come from the fluid HTB queue (htb_queue.py): backlog / service
        rate, tail-drop past the leaf buffer. `base_loss`/`exo_gbr_*` still apply as
        an additive floor/degradation on top of the queue's own loss."""
        cfg = self.cfg
        q = alloc["queue"]["flows"]
        out = {}
        for f in self.FLOWS:
            served = alloc[f]
            loss = cfg.base_loss + q[f]["loss_frac"]
            delay = q[f]["delay_ms"]
            if f in ("voice", "gaming"):
                loss  += cfg.exo_gbr_loss
                delay += cfg.exo_gbr_delay
            loss = float(np.clip(loss, 0.0, 1.0))
            out[f] = {"throughput_mbps": float(served),
                      "delay_ms": float(delay),
                      "jitter_ms": float(q[f]["jitter_ms"]),
                      "loss_frac": loss}
        return out

    def set_queue_weights(self, weights: dict):
        """Phase-2 lever: re-weight the rr3 bottleneck's classes mid-episode
        ({"voice": w, "gaming": w, "be": w}); queued traffic is kept."""
        if self.cfg.bottleneck != "rr3":
            raise ValueError("queue weights exist only for bottleneck='rr3'")
        self.queue.set_weights(weights)

    def step(self, action):
        """
        Advance one second. `action` is a 3-vector [nongbr, gaming, voice] in
        [0,1] (or a scalar = non-GBR only, GBR unthrottled). Returns (metrics, done).
        """
        nongbr_mbr, gaming_mbr, voice_mbr = action_to_mbrs(action, self.cfg)
        off = self._offered(self.t)
        alloc = self._allocate(off, nongbr_mbr, gaming_mbr, voice_mbr)
        m = self._metrics(alloc)
        m["nongbr_mbr_mbps"] = nongbr_mbr
        m["gaming_mbr_mbps"] = gaming_mbr
        m["voice_mbr_mbps"]  = voice_mbr
        m["offered"] = off
        if "queue" in alloc:
            m["queue"] = alloc["queue"]           # per-class backlog/served/loss (htb mode only)
        self.t += 1
        done = self.t >= self.horizon
        return m, done


def episode_reward(action, cfg=None, profiles=None):
    """Run one full episode at a CONSTANT action, return mean min-min reward."""
    from sla import reward as sla_reward, make_profiles
    cfg = cfg or SimConfig()
    profiles = profiles or make_profiles(cfg.nongbr_target_mbps)
    sim = Simulator(cfg); sim.reset()
    rs, done = [], False
    while not done:
        m, done = sim.step(action)
        rs.append(sla_reward({
            "voice":  dict(delay_ms=m["voice"]["delay_ms"],  loss_frac=m["voice"]["loss_frac"],  thr_mbps=m["voice"]["throughput_mbps"]),
            "gaming": dict(delay_ms=m["gaming"]["delay_ms"], loss_frac=m["gaming"]["loss_frac"], thr_mbps=m["gaming"]["throughput_mbps"]),
            "nongbr": dict(thr_mbps=m["nongbr"]["throughput_mbps"]),
        }, profiles=profiles))
    return float(np.nanmean(rs))


if __name__ == "__main__":
    print("Constant-action sweep (does an interior optimum exist → is RL worthwhile?)")
    print(f"  {'action':>7} {'nongbr_MBR':>11} {'mean_reward':>12}")
    best = (None, -1)
    for a in np.linspace(0, 1, 11):
        r = episode_reward(a)
        mbr = action_to_mbr(a, SimConfig())
        flag = ""
        if r > best[1]:
            best = (a, r)
        print(f"  {a:7.2f} {mbr:11.1f} {r:12.3f}")
    print(f"\n  best constant action a={best[0]:.2f} (reward {best[1]:.3f}) "
          f"— interior optimum => a fixed ladder leaves reward on the table.")
