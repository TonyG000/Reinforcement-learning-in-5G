#!/usr/bin/env python3
"""
admission_env.py — the admission stage as a decision process.

Pipeline: the same sources -> token bucket / shaper -> FluidRR queue as admission.run_cell, but kept ALIVE across
decisions so a controller can change the best-effort admission every `period_s` (5 s, the PCF's cadence) while
queues, buckets and shapers keep their state.

AdmissionEnv (gymnasium): one episode = one traffic cell drawn from a continuous distribution (mix, load, source
type and its parameters); `steps_per_episode` decisions of `period_s` each.
  action  (Box 4): rate fraction of the residual in [0.25, 1.5]; police/shape (threshold 0); log-depth of the
                   GREEN bucket in [0.01, 1.2] s; gate none/lowprio (threshold 0) -- the structural lowest-
                   priority yellow tier (admission.YELLOW_CLASS), the same mechanism the hardware N3Colour stage
                   and the fixed 'yellow tier' baseline use. (An earlier version of this env fixed the gate at
                   2-colour on the grounds that a THRESHOLD-read yellow gate wasn't worth an action; the
                   structural lowest-priority version is architecturally different -- no state read, just a
                   scheduling weight -- and is worth giving the agent, so any 'RL vs. fixed yellow tier'
                   comparison is over the SAME action space rather than a strict subset of it.)
  obs     (Box 13): last window's gaming delivered/demanded, gaming loss, gaming RTT/PDB, gaming peak-to-mean,
                   best-effort offered/residual, delivered/offered, peak-to-mean, admission-drop share, queue-drop
                   share, gaming/best-effort/yellow-tier class backlog fractions, gaming demand vs guarantee,
                   plus the current action (4) -> 17 dims.
  reward  per step: J = gbr_score + LAMBDA * be_frac over the window (the grid's scalarised objective).

Baselines with the same interface: FixedPolicy (any AdmissionConfig knobs), FeedbackPolicy (EyeQ / ElasticSwitch
style: a rate limiter adapted by feedback from the protected class every `fb_period_s`: multiplicative decrease
when gaming shows loss or a queue, additive increase otherwise), OraclePolicy (looks up the grid's per-cell best).
"""
from __future__ import annotations
from dataclasses import dataclass, replace
import math

import numpy as np

from rr_queue import RrConfig, CLASSES, _EPS
from admission import (Cell, AdmissionConfig, Admission, Source, FluidRR, SourceSpec, ENCAP, YELLOW_CLASS,
                       yellow_flows, multi_yellow_flows, apply_loss_floor, make_queue, ue_sources, gbr_mbr_buckets,
                       class_admission, DEFAULT_GAMING_CIR_MBPS, GAMING_YELLOW_S, UE_MBR_MBPS)
import sla

LAMBDA = 0.25
RATE_LO, RATE_HI = 0.25, 1.5
DEPTH_LO, DEPTH_HI = 0.01, 1.2
# PIR = CIR + u * (link - CIR), u in [0, 1]: u=1 is line rate (the unbounded yellow tier). A CIR-multiple cap
# (PIR <= 3xCIR) red-dropped traffic the lowest-priority queue could carry for free, and PIR=0 whenever CIR=0.
PIR_FRAC_LO, PIR_FRAC_HI = 0.0, 1.0
GAMING_CIR_HEADROOM_LO, GAMING_CIR_HEADROOM_HI = 0.0, 40.0   # gaming CIR = guarantee + headroom (Mbps); 0 -> CIR=guarantee
GAMING_DEPTH_LO, GAMING_DEPTH_HI = 0.01, 0.6    # gaming's OWN CIR-bucket burst depth (not the yellow buffer, which
                                                # is fixed at GAMING_YELLOW_S regardless of any action) -- wide enough
                                                # for the simulated cloud-gaming trace's 10 ms/60 Mbps peaks at CIR=10
                                                # (needs >= 0.06 s) with headroom to spare


class Pipeline:
    """Stateful simulation of one cell. advance(seconds) runs the sources through the current admission into the
    queue and returns window statistics; set_admission() changes the best-effort admission in place."""

    def __init__(self, cell: Cell, adm: AdmissionConfig, seed: int = 0, dt: float = 0.01, rr: RrConfig | None = None,
                 profiles: dict | None = None, sched=None):
        self.cell, self.dt, self.sched = cell, dt, sched
        self.rng = np.random.default_rng(seed)
        nv, ng, nn = cell.mix
        self.counts = {"voice": nv, "gaming": ng, "nongbr": nn}
        v, g, b = cell.sources()
        C = cell.capacity_mbps()
        self.rr = rr or RrConfig(link_mbps=C)
        self.rr.link_mbps = C
        self.flows = [(("voice", i), "voice") for i in range(nv)] + [(("gaming", i), "gaming") for i in range(ng)] + \
                     [(("nongbr", i), "be") for i in range(nn)]
        self.srcs = ue_sources(cell, self.rng)
        self.adm_cfg = adm                                        # best-effort's own config (unchanged meaning)
        self.cls_cfg = dict(class_admission(cell))                # {} unless cell.class_buckets; voice + gaming
        self.cls_cfg["nongbr"] = adm
        self.class_adms = {cls: {(cls, i): Admission(cfg) for i in range(self.counts[cls])}
                           for cls, cfg in self.cls_cfg.items() if cfg.rate_mbps is not None}
        self.adms = self.class_adms.get("nongbr", {})             # back-compat alias, best-effort only
        self.mbr = gbr_mbr_buckets(cell)
        self.flows, ybuf = multi_yellow_flows(self.cls_cfg, self.counts, base_flows=self.flows)
        self.q = make_queue(self.rr, self.flows, ybuf, sched)
        self.prof = profiles or sla.DEFAULT_PROFILES
        self.t = 0.0
        self.gate_state = {"self": True, "protected": True}

    def set_admission(self, adm: AdmissionConfig, gaming_adm: AdmissionConfig | None = None):
        """Change best-effort's rate/depth/excess/gate/PIR live, and optionally gaming's CIR/depth (item 3's
        gaming action; ignored unless cell.class_buckets is on). Tokens are kept (clipped to the new depth),
        the shaper keeps what it holds (clipped to the new capacity), so nothing already admitted is lost."""
        new_cls_cfg = dict(self.cls_cfg)
        new_cls_cfg["nongbr"] = adm
        if gaming_adm is not None and self.cell.class_buckets:
            self.cell.gaming_admission = gaming_adm              # class_admission() reads this + re-derives the fixed fields
            new_cls_cfg["gaming"] = class_admission(self.cell)["gaming"]
        lowprio_changed = any(new_cls_cfg[c].lowprio != self.cls_cfg.get(c, AdmissionConfig(None)).lowprio
                              for c in new_cls_cfg)
        if lowprio_changed:                                       # the yellow queue's membership changes; other backlogs are kept
            old = dict(self.q.backlog)
            base = [(k, c) for k, c in self.flows if c != YELLOW_CLASS]
            self.flows, ybuf = multi_yellow_flows(new_cls_cfg, self.counts, base_flows=base)
            self.q = make_queue(self.rr, self.flows, ybuf, self.sched)
            for k in self.q.backlog:
                self.q.backlog[k] = min(old.get(k, 0.0), self.q.buf[k])
        for cls, cfg in new_cls_cfg.items():
            if cfg.rate_mbps is None:
                continue
            if cls not in self.class_adms:
                self.class_adms[cls] = {(cls, i): Admission(cfg) for i in range(self.counts[cls])}
                continue
            for a in self.class_adms[cls].values():
                held = a.held
                tokens = a.tb.tokens if a.tb is not None else None
                pir_tokens = a.pir_tb.tokens if getattr(a, "pir_tb", None) is not None else None
                new = Admission(cfg)
                if new.tb is not None and tokens is not None:
                    new.tb.tokens = min(tokens, new.tb.depth)
                if new.pir_tb is not None and pir_tokens is not None:
                    new.pir_tb.tokens = min(pir_tokens, new.pir_tb.depth)
                if new.shaper_cap > 0:
                    new.held = min(held, new.shaper_cap)
                a.__dict__.update(new.__dict__)
        self.cls_cfg = new_cls_cfg
        self.adm_cfg = adm
        self.adms = self.class_adms.get("nongbr", {})

    def set_sched(self, sched):
        """Change the scheduler live (scheduler.SchedConfig or None = rr3). Per-flow backlogs are kept, clipped to the
        new per-flow buffers (inner fifo pools a class's buffer, inner wrr/pq split it)."""
        if sched is self.sched:
            return
        old = dict(self.q.backlog)
        self.sched = sched
        ybuf = next((self.q.buf[k] for k, c in self.flows if c == YELLOW_CLASS), 0.0)
        self.q = make_queue(self.rr, self.flows, ybuf, sched)
        for k in self.q.backlog:
            self.q.backlog[k] = min(old.get(k, 0.0), self.q.buf[k])

    def advance(self, seconds: float) -> dict:
        """-> window stats per class + per-sub-window peak/mean (100 ms bins) + SLA score for the window."""
        n_sub = int(round(seconds / self.dt))
        nn = self.cell.mix[2]
        acc = {k: dict(tx=0.0, adm=0.0, srv=0.0, drop_q=0.0, drop_a=0.0, dsum=0.0, wsum=0.0) for k, _ in self.flows}
        bins = max(1, int(round(seconds / 0.1)))
        bin_tx = {"gaming": np.zeros(bins), "nongbr": np.zeros(bins)}
        n_sec = max(1, int(round(seconds)))
        be_sec_tx, be_sec_srv = np.zeros(n_sec), np.zeros(n_sec)
        gd = []                                         # gaming (delay_ms, served Mbit) per sub-step, for delay percentiles
        bd = []                                         # the same for best-effort (incl. its overflow queue)
        yd = []                                         # the excess (yellow) queue alone
        fds = {}                                        # per voice/gaming flow: (delay_ms, served Mbit) per sub-step
        adm = self.adm_cfg
        for i in range(n_sub):
            arr = {}
            acc_tx_step = {}
            b = min(bins - 1, int(i * self.dt / 0.1))
            for k, c in self.flows:
                if c == YELLOW_CLASS:                          # the excess of the same UE's own class bucket
                    base = k[0][:-2]                            # "nongbr_y" -> "nongbr", "gaming_y" -> "gaming"
                    yellow_mbit = self.class_adms[base][(base, k[1])].yellow
                    arr[k] = yellow_mbit / ENCAP
                    acc[k]["adm"] += yellow_mbit                # offered-to-yellow, not double counted with tx (see run_cell)
                    continue
                r_app = self.srcs[k].rate(self.dt)
                a_mbit = r_app * self.dt
                acc_tx_step[k] = a_mbit
                acc[k]["tx"] += a_mbit
                if k[0] == "nongbr":
                    be_sec_tx[min(n_sec - 1, int(i * self.dt))] += a_mbit
                if k[0] in bin_tx:
                    bin_tx[k[0]][b] += a_mbit
                if k[0] in self.class_adms and k in self.class_adms[k[0]]:
                    a = self.class_adms[k[0]][k]
                    before = a.stats["dropped"]
                    admitted = a.step(r_app, self.dt, self.gate_state.get(a.cfg.gate, False))
                    acc[k]["drop_a"] += a.stats["dropped"] - before
                elif k in self.mbr:
                    before = self.mbr[k].stats["dropped"]
                    admitted = self.mbr[k].step(r_app, self.dt, False)
                    acc[k]["drop_a"] += self.mbr[k].stats["dropped"] - before
                else:
                    admitted = a_mbit
                acc[k]["adm"] += admitted
                arr[k] = admitted / ENCAP
            if getattr(self, "trace", None) is not None:      # packet-level validation (pl_packet.py): per-flow offered (app Mbit) and admitted (wire Mbit)
                self.trace.append({k: (acc_tx_step.get(k, 0.0), arr.get(k, 0.0)) for k, _ in self.flows})
            res = self.q.substep(arr, self.dt)
            sec = min(n_sec - 1, int(i * self.dt))
            for k, (srv_w, drop_w, delay, active) in res.items():
                if k[0] in ("nongbr", "nongbr_y"):
                    be_sec_srv[sec] += srv_w * ENCAP
                acc[k]["srv"] += srv_w * ENCAP
                acc[k]["drop_q"] += drop_w * ENCAP
                if active:
                    acc[k]["dsum"] += delay * srv_w
                    acc[k]["wsum"] += srv_w
                    if srv_w > 0 and k[0] in ("voice", "gaming"):
                        fds.setdefault(k, []).append((delay, srv_w))    # per-flow samples for per-second p95 (SLA sensitivity)
                    if k[0] == "gaming" and srv_w > 0:
                        gd.append((delay, srv_w))
                    elif k[0] in ("nongbr", "nongbr_y") and srv_w > 0:
                        bd.append((delay, srv_w))
                        if k[0] == "nongbr_y":
                            yd.append((delay, srv_w))
            self.gate_state = {"self": self.q.class_backlog_frac("be") < adm.theta,
                               "protected": self.q.class_backlog_frac("gaming") < adm.theta}
        self.t += seconds
        row = {}
        for f in ("voice", "gaming", "nongbr"):
            # gaming's own excess tier ("gaming_y") is deliberately NOT folded in here -- see the matching
            # note in admission.run_cell; row["gaming_excess"] below carries its numbers separately.
            ks = [k for k, _ in self.flows if k[0] == f or (f == "nongbr" and k[0] == "nongbr_y")]
            tx = sum(acc[k]["tx"] for k in ks)
            srv = sum(acc[k]["srv"] for k in ks)
            drop_a = sum(acc[k]["drop_a"] for k in ks)
            drop_q = sum(acc[k]["drop_q"] for k in ks)
            wsum = sum(acc[k]["wsum"] for k in ks)
            delay = sum(acc[k]["dsum"] for k in ks) / wsum if wsum > _EPS else self.rr.prop_delay_ms
            row[f] = dict(tx_mbps=tx / seconds, thr_mbps=srv / seconds, loss_frac=((drop_a + drop_q) / tx if tx > _EPS else 0.0),
                          drop_admission_frac=(drop_a / tx if tx > _EPS else 0.0), drop_queue_frac=(drop_q / tx if tx > _EPS else 0.0),
                          delay_ms=delay, n=sum(1 for k in ks if k[0] == f))
            if self.cell.loss_floor > 0 and f != "nongbr":
                apply_loss_floor(row[f], self.cell.loss_floor)
        gks = [k for k, _ in self.flows if k[0] == "gaming_y"]
        if gks:
            gtx = sum(acc[k]["adm"] for k in gks)
            gsrv = sum(acc[k]["srv"] for k in gks)
            gwsum = sum(acc[k]["wsum"] for k in gks)
            row["gaming_excess"] = dict(
                tx_mbps=gtx / seconds, thr_mbps=gsrv / seconds, loss_frac=max(0.0, (gtx - gsrv) / gtx) if gtx > _EPS else 0.0,
                delay_ms=(sum(acc[k]["dsum"] for k in gks) / gwsum if gwsum > _EPS else self.rr.prop_delay_ms))
        for f in ("gaming", "nongbr"):
            bt = bin_tx[f]
            row[f]["peak_to_mean"] = float(bt.max() / bt.mean()) if bt.mean() > _EPS else 1.0
        # SLA score for the window (same margins as run_cell, on the window means)
        sat = {}
        for f in ("voice", "gaming"):
            p = self.prof[f]
            x = row[f]
            n = max(1, x["n"])
            sat[f] = min(sla.m_delay(x["delay_ms"], p.pdb_ms), sla.m_drop(x["loss_frac"], p.loss_tol),
                         sla.m_thr(x["thr_mbps"] / n, p.gbr_mbps, x["tx_mbps"] / n))
        row["gbr_score"] = min(sat.values())
        # per UE (window means): margin on MBR-conforming loss, as admission.run_cell's gbr_worst_ue
        from admission import UE_MBR_MBPS
        ms = []
        for k, _c in self.flows:
            if k[0] in ("voice", "gaming"):
                a_ = acc[k]; p = self.prof[k[0]]
                tx_, srv_ = a_["tx"] / seconds, a_["srv"] / seconds * (1.0 - self.cell.loss_floor)
                loss_ = (a_["drop_q"] + a_["drop_a"]) / a_["tx"] if a_["tx"] > _EPS else 0.0
                conf = min(tx_, UE_MBR_MBPS[k[0]])
                loss_c = max(0.0, 1.0 - srv_ / conf) if conf > _EPS else 0.0
                d_ = a_["dsum"] / a_["wsum"] if a_["wsum"] > _EPS else self.rr.prop_delay_ms
                ms.append(min(sla.m_delay(d_, p.pdb_ms), sla.m_drop(min(loss_, loss_c), p.loss_tol), sla.m_thr(srv_, p.gbr_mbps, tx_)))
        row["gbr_worst_ue"] = float(min(ms)) if ms else 1.0
        ok = be_sec_tx > 1e-9
        row["be_starve"] = float(np.min(be_sec_srv[ok] / be_sec_tx[ok])) if ok.any() else 1.0
        # per-flow detail for the spec-G2 metrics (pl_metrics.py): Mbit offered / served / dropped at admission (incl. the
        # voice/gaming MBR buckets) / dropped in the queue, and served-weighted mean delay; the yellow-tier queue of a
        # best-effort flow is folded into that flow
        fl = {}
        for k, _c in self.flows:
            key = ("nongbr", k[1]) if k[0] == "nongbr_y" else k
            a_ = acc[k]; d = fl.setdefault(key, dict(tx=0.0, srv=0.0, drop_a=0.0, drop_q=0.0, dsum=0.0, wsum=0.0))
            for f in ("tx", "srv", "drop_a", "drop_q", "dsum", "wsum"):
                d[f] += a_[f]
        for k, smp in fds.items():                      # byte-weighted p95 of the flow's queueing delay in this window
            a = np.asarray(smp, float); o = np.argsort(a[:, 0]); c = np.cumsum(a[o, 1])
            fl[k]["dp95"] = float(a[o, 0][np.searchsorted(c, 0.95 * c[-1])])
        row["flows"] = fl
        # colour breakdown per best-effort flow (spec A7 metrics): this window's offered / green / excess admitted / red
        # dropped at the bucket, and the excess queue's served / dropped / delay samples (empty without a bucket)
        col = {}
        for k, _c in self.flows:
            if k[0] == "nongbr":
                a = self.class_adms.get("nongbr", {}).get(k)
                st = dict(a.stats) if a is not None else {}
                prev = self._colour_prev.get(k, {}) if hasattr(self, "_colour_prev") else {}
                if st.get("offered", 0.0) < prev.get("offered", 0.0):     # the bucket was rebuilt (set_admission)
                    prev = {}
                dlt = {f: st.get(f, 0.0) - prev.get(f, 0.0) for f in ("offered", "admitted_green", "admitted_yellow", "dropped_red", "dropped")}
                if not hasattr(self, "_colour_prev"):
                    self._colour_prev = {}
                self._colour_prev[k] = st
                yk = ("nongbr_y", k[1])
                ya = acc.get(yk, {})
                col[k[1]] = dict(dlt, excess_srv=ya.get("srv", 0.0), excess_drop_q=ya.get("drop_q", 0.0),
                                 excess_dsum=ya.get("dsum", 0.0), excess_wsum=ya.get("wsum", 0.0))
        row["colour"] = col
        row["excess_delay_samples"] = [x for x in yd]
        row["gaming_delay_samples"] = gd
        row["be_delay_samples"] = bd
        row["be_frac"] = row["nongbr"]["thr_mbps"] / row["nongbr"]["tx_mbps"] if row["nongbr"]["tx_mbps"] > _EPS else 1.0
        row["J"] = row["gbr_score"] + LAMBDA * row["be_frac"]
        row["backlog_frac"] = {c: self.q.class_backlog_frac(c) for c in CLASSES}
        row["backlog_frac"]["be_y"] = self.q.class_backlog_frac(YELLOW_CLASS)   # 0.0 when no yellow queue exists this step
        row["be_shaper_held_mbit"] = sum(a.held for a in self.adms.values())
        return row


# ── cell distribution for training ────────────────────────────────────────────

def sample_cell(rng: np.random.Generator, families=("constant", "onoff", "pareto", "trace_netflix", "trace_amazon", "trace_download"),
                gaming_families=("constant", "onoff"), loss_floor_max: float = 0.0, class_buckets: bool = False) -> Cell:
    """A traffic cell from a CONTINUOUS distribution around the grid's design (so no grid cell is ever seen exactly).
    loss_floor_max > 0: half the cells get a residual GBR loss floor ~ U(0, loss_floor_max) outside the queue (domain
    randomisation for the testbed's 1-2% radio loss, which the first agent read as congestion and over-tightened on).
    class_buckets: give voice and gaming their own admission bucket too (item 2/3); gaming_admission starts at
    class_admission()'s safe default (CIR=guarantee) and is only ever changed by the agent's own action from then on."""
    ng = int(rng.integers(1, 5))
    nn = int(rng.integers(1, 5))
    rho = float(rng.uniform(0.9, 1.5))
    be = families[int(rng.integers(len(families)))]
    g = gaming_families[int(rng.integers(len(gaming_families)))]
    lf = float(rng.uniform(0.0, loss_floor_max)) if (loss_floor_max > 0 and rng.uniform() < 0.5) else 0.0
    return Cell(mix=(1, ng, nn), rho=rho, be_source=be, gaming_source=g,
                be_onoff_duty=float(rng.uniform(0.3, 0.7)), be_onoff_period_s=float(rng.uniform(1.0, 4.0)),
                gaming_onoff_duty=float(rng.uniform(0.3, 0.7)), gaming_onoff_period_s=float(rng.uniform(0.5, 2.0)),
                pareto_alpha=float(rng.uniform(1.3, 1.8)), loss_floor=lf, class_buckets=class_buckets)


# Item 4's ablation: with red dropped unconditionally, gate=lowprio + PIR=CIR degenerates to plain 2-colour
# POLICING (a zero-width yellow band), but never reaches 2-colour SHAPING (the held-FIFO path only exists
# when gate="none"). So a single "learned" action space that lets the agent pick the gate bit can reach
# "3-colour" and "2-colour police" but under-explores "2-colour shape" -- it is reachable only via a
# different branch of the SAME dimension, not a natural point PPO's continuous action noise wanders into.
# colour_mode makes each ablation arm EXPLICIT and each gets the same 4 best-effort dims either way (the
# gate bit is fixed, not learned, so it costs no action-space dimension in either arm -- a fair comparison
# per the request: same agent/reward/budget/seeds/observation space, only which 4th dimension differs):
#   "learned"  (default, unchanged): [rate, police/shape, depth, gate] -- today's mixed space, 4 dims.
#   "2colour"  gate FIXED to "none": [rate, police/shape, depth, <unused>] -- PIR never applies.
#   "3colour"  gate FIXED to "lowprio": [rate, police/shape (-> the YELLOW queue's buffer, unchanged
#              semantics from today's gate=lowprio), depth, PIR headroom] -- CIR bucket always feeds a
#              yellow tier, PIR headroom is always a real, exercised dimension instead of a conditional one.
COLOUR_MODES = ("learned", "2colour", "3colour")


def action_to_admission(cell: Cell, action, colour_mode: str = "learned") -> AdmissionConfig:
    """Best-effort's admission config. Dims [0] rate fraction of the residual (CIR), [1] police(<=0)/shape(>0),
    [2] log-depth of the CIR bucket are shared by every colour_mode. Dim [3]'s meaning depends on colour_mode:
    "learned" -> gate none(<=0)/lowprio(>0), PIR only applies when the gate lands on lowprio (dim [4], if
    present); "2colour" -> dim [3] is ignored, gate is always "none", no PIR ever; "3colour" -> gate is always
    "lowprio", dim [3] IS the PIR headroom (so 3colour is still a 4-dim space, matching 2colour's width).
    PIR = CIR + u * (link - CIR), u in [0,1], in every case that has one; PIR >= CIR HOLDS BY CONSTRUCTION (u is
    clipped non-negative by the mapping itself, never by a penalty). Dims [5],[6] (or [4],[5] in 3colour mode)
    are gaming's own action; see action_to_gaming_admission, which reads them from the END of the array so
    colour_mode doesn't shift their position."""
    if colour_mode not in COLOUR_MODES:
        raise ValueError(f"colour_mode must be one of {COLOUR_MODES}, got {colour_mode!r}")
    rf = float(np.clip(action[0], -1, 1))
    rate_frac = RATE_LO + (rf + 1) / 2 * (RATE_HI - RATE_LO)
    shape = float(action[1]) > 0.0
    ld = float(np.clip(action[2], -1, 1))
    depth = math.exp(math.log(DEPTH_LO) + (ld + 1) / 2 * (math.log(DEPTH_HI) - math.log(DEPTH_LO)))
    per_ue = cell.residual_mbps() / max(1, cell.mix[2]) * rate_frac

    def _pir(a):
        u = PIR_FRAC_LO + (float(np.clip(a, -1, 1)) + 1) / 2 * (PIR_FRAC_HI - PIR_FRAC_LO)
        return per_ue + u * max(0.0, cell.capacity_mbps() - per_ue)

    pir = None
    if colour_mode == "2colour":
        gate = "none"
    elif colour_mode == "3colour":
        gate = "lowprio"
        pir = _pir(action[3])
    else:
        gate = "lowprio" if (len(action) > 3 and float(action[3]) > 0.0) else "none"
        if gate == "lowprio" and len(action) > 4:
            pir = _pir(action[4])
    return AdmissionConfig(rate_mbps=per_ue, depth_s=depth, gate=gate, excess="shape" if shape else "police",
                           shaper_s=1.0, pir_mbps=pir)


def admission_to_action(cell: Cell, adm: AdmissionConfig, colour_mode: str = "learned"):
    per_ue = cell.residual_mbps() / max(1, cell.mix[2])
    rf = (adm.rate_mbps / per_ue) if (adm.rate_mbps is not None and per_ue > _EPS) else RATE_HI
    a0 = (min(max(rf, RATE_LO), RATE_HI) - RATE_LO) / (RATE_HI - RATE_LO) * 2 - 1
    a1 = 1.0 if adm.excess == "shape" else -1.0
    a2 = (math.log(min(max(adm.depth_s, DEPTH_LO), DEPTH_HI)) - math.log(DEPTH_LO)) / (math.log(DEPTH_HI) - math.log(DEPTH_LO)) * 2 - 1
    def _pir_a(default_top=True):
        if adm.pir_mbps is not None and adm.rate_mbps is not None:
            span = cell.capacity_mbps() - adm.rate_mbps
            u = (adm.pir_mbps - adm.rate_mbps) / span if span > _EPS else 1.0
            return (min(max(u, PIR_FRAC_LO), PIR_FRAC_HI) - PIR_FRAC_LO) / (PIR_FRAC_HI - PIR_FRAC_LO) * 2 - 1
        return 1.0 if default_top else -1.0
    if colour_mode == "2colour":
        return np.array([a0, a1, a2, 0.0], dtype=np.float32)
    if colour_mode == "3colour":
        return np.array([a0, a1, a2, _pir_a()], dtype=np.float32)
    a3 = 1.0 if adm.gate == "lowprio" else -1.0
    a4 = _pir_a()
    return np.array([a0, a1, a2, a3, a4], dtype=np.float32)


GAMING_N_DIMS = 2   # CIR headroom, CIR-bucket depth -- always the LAST 2 dims of the array, whatever colour_mode
                    # the leading best-effort dims use (4 for 2colour/3colour, 5 for learned), so a caller never
                    # needs to know colour_mode to find gaming's own action.


def action_to_gaming_admission(cell: Cell, action) -> AdmissionConfig | None:
    """Gaming's admission config from the LAST 2 action dims (CIR headroom above the guarantee, then the CIR
    bucket's own burst depth) -- always at the end of the array regardless of how many best-effort dims (4 or
    5, depending on colour_mode) precede them. None of gate/excess/shaper_s/PIR are ever taken from the
    action -- they are fixed by class_admission() itself (gate=lowprio, excess=shape, shaper_s=GAMING_YELLOW_S,
    PIR=None/line rate), so the 50 ms PDB and "PIR=line rate for gaming" constraints hold by construction. CIR
    = guarantee + headroom, headroom clipped to [GAMING_CIR_HEADROOM_LO, GAMING_CIR_HEADROOM_HI] by the mapping
    itself, so CIR can never fall below the guarantee, whatever the action says: the same non-negative-by-
    construction pattern as the PIR headroom above, not a penalty the agent has to learn not to trigger.
    Returns None if cell.class_buckets is off, or the action has no room for gaming's 2 dims on top of the
    smallest valid best-effort action (4)."""
    if not cell.class_buckets or len(action) < 4 + GAMING_N_DIMS:
        return None
    hr = GAMING_CIR_HEADROOM_LO + (float(np.clip(action[-2], -1, 1)) + 1) / 2 * (GAMING_CIR_HEADROOM_HI - GAMING_CIR_HEADROOM_LO)
    cir = DEFAULT_GAMING_CIR_MBPS + hr
    ld = float(np.clip(action[-1], -1, 1))
    depth = math.exp(math.log(GAMING_DEPTH_LO) + (ld + 1) / 2 * (math.log(GAMING_DEPTH_HI) - math.log(GAMING_DEPTH_LO)))
    return AdmissionConfig(rate_mbps=cir, depth_s=depth, gate="lowprio")   # excess/shaper_s/pir overridden by class_admission()


def gaming_admission_to_action(cell: Cell, gaming_adm: AdmissionConfig | None):
    if gaming_adm is None or gaming_adm.rate_mbps is None:
        return np.array([-1.0, -1.0], dtype=np.float32)
    hr = gaming_adm.rate_mbps - DEFAULT_GAMING_CIR_MBPS
    a5 = (min(max(hr, GAMING_CIR_HEADROOM_LO), GAMING_CIR_HEADROOM_HI) - GAMING_CIR_HEADROOM_LO) / (GAMING_CIR_HEADROOM_HI - GAMING_CIR_HEADROOM_LO) * 2 - 1
    a6 = (math.log(min(max(gaming_adm.depth_s, GAMING_DEPTH_LO), GAMING_DEPTH_HI)) - math.log(GAMING_DEPTH_LO)) / \
        (math.log(GAMING_DEPTH_HI) - math.log(GAMING_DEPTH_LO)) * 2 - 1
    return np.array([a5, a6], dtype=np.float32)


def observe(cell: Cell, row: dict, action) -> np.ndarray:
    g, b = row["gaming"], row["nongbr"]
    ng, nn = max(1, cell.mix[1]), max(1, cell.mix[2])
    p = sla.DEFAULT_PROFILES["gaming"]
    res = max(_EPS, cell.residual_mbps())
    obs = [
        min(3.0, g["thr_mbps"] / max(_EPS, g["tx_mbps"])),          # gaming delivered / demanded
        min(1.0, g["loss_frac"] * 5),                               # gaming loss (x5 so 20% -> 1)
        min(3.0, g["delay_ms"] / p.pdb_ms),                         # gaming RTT / PDB
        min(5.0, g["peak_to_mean"]) / 5.0,                          # gaming burstiness (100 ms bins)
        min(3.0, b["tx_mbps"] / res),                               # best-effort offered / residual
        min(1.5, b["thr_mbps"] / max(_EPS, b["tx_mbps"])),          # best-effort delivered / offered
        min(10.0, b["peak_to_mean"]) / 10.0,                        # best-effort burstiness
        min(1.0, b["drop_admission_frac"]),                         # dropped at the gate
        min(1.0, b["drop_queue_frac"]),                             # dropped in the queue
        row["backlog_frac"]["gaming"], row["backlog_frac"]["be"],
        row["backlog_frac"].get("be_y", 0.0),                       # yellow-tier queue backlog (0 when the gate is off)
        min(3.0, g["tx_mbps"] / ng / p.gbr_mbps),                   # gaming demand per UE vs its guarantee
    ]
    if "gaming_excess" in row:                                      # only present when cell.class_buckets is on
        ge = row["gaming_excess"]
        obs.append(min(1.5, ge["thr_mbps"] / max(_EPS, ge["tx_mbps"])))   # gaming excess delivered / offered
    return np.array(obs + list(np.asarray(action, dtype=float)), dtype=np.float32)


# ── gymnasium environment ─────────────────────────────────────────────────────

try:
    import gymnasium as gym
    from gymnasium import spaces

    class AdmissionEnv(gym.Env):
        metadata = {"render_modes": []}

        def __init__(self, period_s: float = 5.0, steps_per_episode: int = 12, seed: int = 0, families=None,
                     gaming_families=None, fixed_cell: Cell | None = None, profiles: dict | None = None,
                     loss_floor_max: float = 0.0, class_buckets: bool = False, colour_mode: str = "learned"):
            super().__init__()
            if colour_mode not in COLOUR_MODES:
                raise ValueError(f"colour_mode must be one of {COLOUR_MODES}, got {colour_mode!r}")
            self.loss_floor_max = loss_floor_max
            self.class_buckets = class_buckets
            self.colour_mode = colour_mode
            self.period_s, self.steps_per_episode = period_s, steps_per_episode
            self.rng = np.random.default_rng(seed)
            self.families = families or ("constant", "onoff", "pareto", "trace_netflix", "trace_amazon", "trace_download")
            self.gaming_families = gaming_families or ("constant", "onoff")
            self.fixed_cell = fixed_cell
            self.profiles = profiles
            n_be = 5 if colour_mode == "learned" else 4    # item 4: 2colour/3colour are both 4-dim, a fair ablation
            n_action = n_be + (GAMING_N_DIMS if class_buckets else 0)
            n_obs = (14 if class_buckets else 13) + n_action
            self.action_space = spaces.Box(low=-1.0, high=1.0, shape=(n_action,), dtype=np.float32)
            self.observation_space = spaces.Box(low=-1.0, high=5.0, shape=(n_obs,), dtype=np.float32)
            self.pipe = None
            self.k = 0
            self.cell = None
            self.action = np.full(n_action, -1.0, dtype=np.float32)   # -1 in every dim: BE 'none', gaming CIR=guarantee

        def reset(self, *, seed=None, options=None):
            if seed is not None:
                self.rng = np.random.default_rng(seed)
            self.cell = self.fixed_cell or sample_cell(self.rng, self.families, self.gaming_families,
                                                       self.loss_floor_max, self.class_buckets)
            # start from "no admission" for one window so the first observation shows the raw traffic
            be0 = admission_to_action(self.cell, AdmissionConfig(rate_mbps=None), colour_mode=self.colour_mode)
            self.action = (np.concatenate([be0, gaming_admission_to_action(self.cell, None)])
                          if self.class_buckets else be0).astype(np.float32)
            self.pipe = Pipeline(self.cell, AdmissionConfig(rate_mbps=None), seed=int(self.rng.integers(1 << 30)),
                                 profiles=self.profiles)
            row = self.pipe.advance(self.period_s)
            self.k = 0
            self.last = row
            return observe(self.cell, row, self.action), {}

        def step(self, action):
            self.action = np.asarray(action, dtype=np.float32)
            gaming_adm = action_to_gaming_admission(self.cell, self.action) if self.class_buckets else None
            self.pipe.set_admission(action_to_admission(self.cell, self.action, colour_mode=self.colour_mode),
                                    gaming_adm=gaming_adm)
            row = self.pipe.advance(self.period_s)
            self.k += 1
            self.last = row
            obs = observe(self.cell, row, self.action)
            done = self.k >= self.steps_per_episode
            return obs, float(row["J"]), done, False, dict(gbr_score=row["gbr_score"], be_frac=row["be_frac"])
except ImportError:                                            # gymnasium is optional for the baselines below
    AdmissionEnv = None


# ── baseline controllers (same interface: act(obs_row, cell) -> AdmissionConfig) ──
#
# Item 5's fairness requirement -- "give the feedback rule the same new options" -- is implemented as an
# OPTIONAL second method, act_gaming(cell, row) -> AdmissionConfig | None, that run_policy calls only when
# cell.class_buckets is on and the policy defines it. act() itself is untouched (still returns one
# AdmissionConfig for best-effort), so every existing caller (testbed_controller.py included, which never
# uses class_buckets) keeps working unchanged.

class FixedPolicy:
    def __init__(self, rate_frac=None, depth_s=1.2, excess="police", pir_frac=None, gaming_cir_mbps=None,
                 gaming_depth_s=0.2):
        self.rate_frac, self.depth_s, self.excess = rate_frac, depth_s, excess
        self.pir_frac = pir_frac                    # PIR = pir_frac x residual (fixed CIR/PIR baseline); None = unbounded
        self.gaming_cir_mbps, self.gaming_depth_s = gaming_cir_mbps, gaming_depth_s   # None = leave gaming untouched

    def reset(self, cell):
        pass

    def act(self, cell, row):
        if self.rate_frac is None:
            return AdmissionConfig(rate_mbps=None)
        per_ue = cell.residual_mbps() / max(1, cell.mix[2]) * self.rate_frac
        pir = per_ue * (self.pir_frac / self.rate_frac) if self.pir_frac is not None else None
        gate = "lowprio" if pir is not None else "none"
        return AdmissionConfig(rate_mbps=per_ue, depth_s=self.depth_s, excess=self.excess, gate=gate,
                               shaper_s=1.0, pir_mbps=pir)

    def act_gaming(self, cell, row):
        if self.gaming_cir_mbps is None:
            return None
        return AdmissionConfig(self.gaming_cir_mbps, depth_s=self.gaming_depth_s, gate="lowprio")


class FeedbackPolicy:
    """EyeQ / ElasticSwitch-style adaptive rate limiter: every decision, if the protected class shows loss above
    `loss_thr` or a queue backlog above `backlog_thr`, cut the best-effort rate multiplicatively (x `dec`);
    otherwise raise it additively (+ `inc` x residual). Starts at the residual. Policing by default; `excess`
    can be set to shape for the stronger variant.

    gaming_lever=True (item 5's fairness extension): the SAME feedback signal ALSO drives gaming's own CIR --
    raise it (more of gaming's own traffic gets priority treatment) when gaming is in trouble, lower it back
    toward the guarantee when it is not, exactly mirroring the best-effort logic above but in the opposite
    direction and bounded below by the guarantee (never by penalty -- AdmissionConfig construction can't go
    lower, same as the RL action mapping)."""

    def __init__(self, inc=0.05, dec=0.7, loss_thr=0.005, backlog_thr=0.2, depth_s=0.05, excess="police",
                 lo=0.05, hi=1.5, gaming_lever=False, gaming_inc_mbps=2.0, gaming_dec_mbps=1.0,
                 gaming_hi_mbps=30.0):
        self.inc, self.dec, self.loss_thr, self.backlog_thr = inc, dec, loss_thr, backlog_thr
        self.depth_s, self.excess, self.lo, self.hi = depth_s, excess, lo, hi
        self.gaming_lever = gaming_lever
        self.gaming_inc_mbps, self.gaming_dec_mbps, self.gaming_hi_mbps = gaming_inc_mbps, gaming_dec_mbps, gaming_hi_mbps
        self.frac = 1.0
        self.gaming_cir = None

    def reset(self, cell):
        self.frac = 1.0
        from admission import DEFAULT_GAMING_CIR_MBPS
        self.gaming_cir = DEFAULT_GAMING_CIR_MBPS

    def act(self, cell, row):
        g = row["gaming"]
        if g["loss_frac"] > self.loss_thr or row["backlog_frac"]["gaming"] > self.backlog_thr:
            self.frac = max(self.lo, self.frac * self.dec)
            if self.gaming_lever:
                self.gaming_cir = min(self.gaming_hi_mbps, self.gaming_cir + self.gaming_inc_mbps)
        else:
            self.frac = min(self.hi, self.frac + self.inc)
            if self.gaming_lever:
                from admission import DEFAULT_GAMING_CIR_MBPS
                self.gaming_cir = max(DEFAULT_GAMING_CIR_MBPS, self.gaming_cir - self.gaming_dec_mbps)
        per_ue = cell.residual_mbps() / max(1, cell.mix[2]) * self.frac
        return AdmissionConfig(rate_mbps=per_ue, depth_s=self.depth_s, excess=self.excess)

    def act_gaming(self, cell, row):
        if not self.gaming_lever:
            return None
        return AdmissionConfig(self.gaming_cir, depth_s=0.2, gate="lowprio")


def run_policy(cell: Cell, policy, seed=0, period_s=5.0, steps=12, warm_steps=1, profiles=None, fb_period_s=None):
    """Run a baseline controller in the same decision loop as the agent. Returns mean gbr_score / be_frac / J over
    the scored steps (after `warm_steps`). fb_period_s lets a feedback controller act faster than the scoring window."""
    pipe = Pipeline(cell, AdmissionConfig(rate_mbps=None), seed=seed, profiles=profiles)
    policy.reset(cell)
    row = pipe.advance(period_s)
    scores = []
    sub = fb_period_s or period_s
    n_sub = max(1, int(round(period_s / sub)))
    has_gaming = cell.class_buckets and hasattr(policy, "act_gaming")
    for k in range(steps):
        agg = None
        for _ in range(n_sub):
            gaming_adm = policy.act_gaming(cell, row) if has_gaming else None
            pipe.set_admission(policy.act(cell, row), gaming_adm=gaming_adm)
            row = pipe.advance(sub)
        # score the whole period: re-run stats are per sub-window; approximate the period by the last sub-window
        # when n_sub > 1 the controller's own sub-window rows are what it reacts to; scoring uses a full-period pass
        if n_sub > 1:
            row = _period_row(pipe, row, sub, n_sub)
        if k >= warm_steps:
            scores.append((row["gbr_score"], row["be_frac"], row["J"]))
    a = np.array(scores)
    return dict(gbr_score=float(a[:, 0].mean()), be_frac=float(a[:, 1].mean()), J=float(a[:, 2].mean()))


def _period_row(pipe, last_row, sub, n_sub):
    """Scoring consistency for fast feedback controllers: the last sub-window row is used as the period's row.
    (Feedback controllers are evaluated with fb_period_s = period_s in the main comparison; this path is kept
    for the faster variant and documented as an approximation.)"""
    return last_row


class AgentPolicy:
    """Wraps a trained SB3 model for run_policy-style evaluation. One model.predict() call per decision covers
    both best-effort and gaming (when the model was trained with class_buckets): run_policy calls act_gaming()
    first, which runs the prediction and caches it; act() then just decodes the best-effort half of the SAME
    cached action, never re-predicting. colour_mode MUST match how the model was trained (it changes how many
    best-effort dims to expect, 4 or 5) -- it is not recoverable from the model object itself."""

    def __init__(self, model, deterministic=True, colour_mode: str = "learned"):
        self.model, self.deterministic = model, deterministic
        self.colour_mode = colour_mode
        self.action = None
        self._predicted_this_step = False

    def reset(self, cell):
        n = self.model.action_space.shape[0] if hasattr(self.model, "action_space") else (4 if self.colour_mode != "learned" else 5)
        be0 = admission_to_action(cell, AdmissionConfig(rate_mbps=None), colour_mode=self.colour_mode)
        self.action = (np.concatenate([be0, gaming_admission_to_action(cell, None)]) if n > len(be0) else be0).astype(np.float32)
        self._predicted_this_step = False

    def _predict(self, cell, row):
        obs = observe(cell, row, self.action)
        a, _ = self.model.predict(obs, deterministic=self.deterministic)
        self.action = np.asarray(a, dtype=np.float32)
        self._predicted_this_step = True

    def act_gaming(self, cell, row):
        self._predict(cell, row)
        return action_to_gaming_admission(cell, self.action)

    def act(self, cell, row):
        if not self._predicted_this_step:
            self._predict(cell, row)
        self._predicted_this_step = False
        return action_to_admission(cell, self.action, colour_mode=self.colour_mode)


if __name__ == "__main__":
    c = Cell(mix=(1, 2, 2), rho=1.4, be_source="onoff")
    for name, pol in (("none", FixedPolicy(None)), ("residual police", FixedPolicy(1.0, 1.2, "police")),
                      ("residual shape", FixedPolicy(1.0, 0.05, "shape")), ("feedback (EyeQ-style)", FeedbackPolicy()),
                      ("feedback + shape", FeedbackPolicy(excess="shape"))):
        r = run_policy(c, pol, seed=0)
        print(f"{name:24s} GBR {r['gbr_score']:.3f}  BE {r['be_frac']*100:3.0f}%  J {r['J']:.3f}")
