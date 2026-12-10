#!/usr/bin/env python3
"""
pl_sim.py — the evaluation harness (spec Task G5): (traffic model, seed, pipeline config, controller) -> per-second,
per-flow records -> G2 metrics (pl_metrics.py). Built on admission_env.Pipeline (10 ms fluid steps, live
reconfiguration), with pipeline configurations named as in the spec.

PIPELINE CONFIG (dict; `pipeline_label` gives its id):
  admission  "ADM-0"  no token bucket (best-effort uncapped)
             "ADM-2P" two-colour token bucket on every best-effort flow, excess dropped (police)
             "ADM-2S" two-colour token bucket, excess held in a 1 s FIFO and released at the token rate (shape)
             "LEGACY-OVF" the old "yellow tier": token bucket whose excess goes to a lowest-priority overflow queue
  cir_mult   CIR per best-effort flow = cir_mult x residual capacity / number of best-effort flows
             (residual = app-layer capacity - mean voice - mean gaming demand); CBS = cbs_s seconds at CIR
  queue      "Q1" one queue per class | "Q2" one queue per flow, round robin across them | "K3" 3 queues per class,
             flows dispatched round robin by flow index (flow i -> queue i mod 3), round robin across the 3 queues
  buffer     "split" class buffer divided equally among the class's queues | "full" every queue gets the full class buffer
             "scaled" (Q1 only, a control): the single class queue gets n_flows x the class buffer = Q2/full's total memory
             "xM" (round 3, memory sweep): the class buffer is multiplied by M, then split among the class's queues
  outer      "O-SP" strict priority voice > gaming > BE | "O-SP-G" gaming > voice > BE | "O-SPF" O-SP + 10 % BE floor
             "O-WRR" / "O-WFQ" weights from CIRs and capacity (spec S4) | "O-FIFO" FIFO across classes
  NOTE: the simulator is a FLUID model; in it WFQ and WRR allocate identically (both converge to weighted max-min).
        O-WFQ is kept as a separate label so hardware results (qfq vs drr) can be attached to it.

CONTROLLERS: FixedController(pcfg); SimpleRule(base, safe, threshold); AgentController (pl_rl.py). A controller is
asked for a config at t=0 and then every decision_period_s seconds with the per-second records of the last window.
"""
from __future__ import annotations
import zlib
import numpy as np

from admission import AdmissionConfig, ENCAP
from admission_env import Pipeline
from scheduler import SchedConfig
from traffic_model import MODELS
from pl_config import CFG

OUTERS = ("O-SP", "O-SP-G", "O-SPF", "O-WRR", "O-WFQ", "O-FIFO")
ADMISSIONS = ("ADM-0", "ADM-2P", "ADM-2S", "LEGACY-OVF")
QUEUES = ("Q1", "Q2", "K3")


def pcfg(admission="ADM-0", queue="Q1", outer="O-SP", buffer="split", cir_mult=1.0, cbs_s=0.05, floor=0.10):
    return dict(admission=admission, queue=queue, outer=outer, buffer=buffer, cir_mult=cir_mult, cbs_s=cbs_s, floor=floor)


def pipeline_label(p) -> str:
    adm = p["admission"] + ("" if p["admission"] == "ADM-0" else f"@{p['cir_mult']:g}")
    buf = "" if (p["queue"] == "Q1" and p["buffer"] in ("split", "full")) else f"/{p['buffer']}"
    flo = f"{p['floor']:g}" if p["outer"] == "O-SPF" and abs(p["floor"] - 0.10) > 1e-9 else ""
    flo += "-D" if p.get("weights") == "demand" else ""
    return f"{adm}|{p['queue']}{buf}|{p['outer']}{flo}"


def scenario(model: str, seed: int, split: str | None = None):
    """The scenario drawn by (traffic model, seed): deterministic, independent of the controller.
    split=None   the model's natural draw (it is "unseen" if its best-effort shape is a held-out shape)
    split="seen" the same draw, but a held-out best-effort shape is replaced by the model's first non-held-out shape
                 (or on/off if it has none) -- used for training, tuning and the seen half of the controller test
    split="unseen" the same draw (same flows, mix, load), with the best-effort shape replaced by a held-out shape
                 (Pareto for even seeds, Amazon Prime trace for odd) -- the unseen half; seen and unseen scenarios
                 are therefore paired and differ ONLY in the best-effort time shape (assumption, stated in results)"""
    rng = np.random.default_rng(zlib.crc32(f"{model}#{seed}".encode()))
    cell = MODELS[model].sample(rng)
    held = CFG["held_out_shapes"]
    if split == "seen" and cell.be_source in held:
        cell.be_source = next((f for f in MODELS[model].be_families if f not in held), "onoff")
    elif split == "unseen":
        cell.be_source = held[seed % 2]
    return cell


def class_weights(cell) -> dict:
    """Spec S4: w_voice = CIR_voice / C, w_gaming = CIR_gaming / C, w_BE = (C - CIR_voice - CIR_gaming) / C, with CIR =
    sum of the class's guaranteed rates. When the guaranteed rates exceed C, best-effort keeps 5 % and the two GBR
    classes share the rest in proportion to their CIRs (assumption, recorded in every results file)."""
    nv, ng, nn = cell.mix
    C = cell.capacity_mbps() * ENCAP
    cv = nv * CFG["sla"]["voice"]["guaranteed_rate_mbps"]
    cg = ng * CFG["sla"]["gaming"]["guaranteed_rate_mbps"]
    cb = C - cv - cg
    if cb < 0.05 * C:
        cb = 0.05 * C
        scale = 0.95 * C / (cv + cg)
        cv, cg = cv * scale, cg * scale
    return {"voice": cv / C, "gaming": cg / C, "be": cb / C}


def demand_weights(cell) -> dict:
    """Labelled variant (not the spec's formula): weights from the MEAN OFFERED rate of voice and gaming (capped at their
    MBR), i.e. CIR = what the classes actually send, BE = the rest (at least 5 %). A stronger WRR/WFQ baseline for
    traffic whose GBR classes send more than their guaranteed rate."""
    off = cell.average_offered()
    nv, ng, nn = cell.mix
    C = cell.capacity_mbps() * ENCAP
    cv = min(off["voice"], nv * CFG["mbr_mbps"]["voice"])
    cg = min(off["gaming"], ng * CFG["mbr_mbps"]["gaming"])
    cb = C - cv - cg
    if cb < 0.05 * C:
        cb = 0.05 * C
        scale = 0.95 * C / (cv + cg)
        cv, cg = cv * scale, cg * scale
    return {"voice": cv / C, "gaming": cg / C, "be": cb / C}


def build(cell, p):
    """-> (AdmissionConfig, SchedConfig) for scenario `cell` and pipeline config `p`."""
    a = p["admission"]
    if a == "ADM-0":
        adm = AdmissionConfig(rate_mbps=None)
    else:
        per_flow = max(0.0, cell.residual_mbps()) / max(1, cell.mix[2]) * p["cir_mult"]
        per_flow = max(per_flow, 1e-3)                       # a zero residual still admits a trickle (tc needs rate > 0)
        adm = AdmissionConfig(rate_mbps=per_flow, depth_s=p["cbs_s"],
                              gate="lowprio" if a == "LEGACY-OVF" else "none",
                              excess="shape" if a in ("ADM-2S", "LEGACY-OVF") else "police", shaper_s=1.0)
    inner, queues = {"Q1": ("fifo", None), "Q2": ("wrr", None), "K3": ("wrr", 3)}[p["queue"]]
    o = p["outer"]
    if o in ("O-SP", "O-SPF", "O-SP-G"):
        order = ("gaming", "voice", "be") if o == "O-SP-G" else ("voice", "gaming", "be")
        sc = SchedConfig("pq", inner, order=order, starvation_floor={"be": p["floor"]} if o == "O-SPF" else None,
                         queues=queues, buffer=p["buffer"])
    elif o in ("O-WRR", "O-WFQ"):
        w = demand_weights(cell) if p.get("weights") == "demand" else class_weights(cell)
        if p.get("gaming_weight_scale"):                     # spec S4 optional sensitivity variant
            w = dict(w, gaming=w["gaming"] * p["gaming_weight_scale"])
        sc = SchedConfig("wrr" if o == "O-WRR" else "wfq", inner, weight=w, queues=queues, buffer=p["buffer"])
    else:
        sc = SchedConfig("fifo", inner, queues=queues, buffer=p["buffer"])
    return adm, sc


class FixedController:
    def __init__(self, p):
        self.p, self.name = p, "fixed:" + pipeline_label(p)

    def reset(self, cell):
        pass

    def act(self, cell, window):
        return self.p


class SimpleRule:
    """Spec 6.1: default = `base`; if best-effort's worst second over the last window drops below `threshold` of its
    demand, switch (for good) to `safe` (strict priority with a best-effort floor, same admission and queues)."""
    def __init__(self, base, safe, threshold=0.20, name=None):
        self.base, self.safe, self.threshold = base, safe, threshold
        self.name = name or f"simple_rule(th={threshold:g},safe={pipeline_label(safe)})"
        self.cur = base

    def reset(self, cell):
        self.cur = self.base

    def act(self, cell, window):
        if window and self.cur is self.base:
            shares = [w["be_tx"] > 1e-9 and w["be_srv"] / w["be_tx"] for w in window if w["be_tx"] > 1e-9]
            if shares and min(shares) < self.threshold:
                self.cur = self.safe
        return self.cur


class ToggleRule:
    """Round 4 baseline (non-learned, reverting): run `base`; switch to `safe` (same pipeline with the best-effort floor)
    when best-effort's worst second of the last window is below `threshold` of its demand; switch BACK to `base` when,
    in the last window under `safe`, any voice/gaming flow-second missed its SLA. Unlike SimpleRule it can switch any
    number of times."""
    def __init__(self, base, safe, threshold=0.2, name=None):
        self.base, self.safe, self.threshold = base, safe, threshold
        self.name = name or f"toggle_rule(th={threshold:g})"
        self.cur = base

    def reset(self, cell):
        self.cur = self.base

    def act(self, cell, window):
        if not window:
            return self.cur
        from pl_metrics import flow_second_ok
        if self.cur is self.base:
            shares = [w["be_srv"] / w["be_tx"] for w in window if w["be_tx"] > 1e-9]
            if shares and min(shares) < self.threshold:
                self.cur = self.safe
        else:
            miss = any(not flow_second_ok(k.split(":")[0], d) for w in window for k, d in w["flows"].items()
                       if k.split(":")[0] in ("voice", "gaming") and d["tx"] > 1e-9)
            if miss:
                self.cur = self.base
        return self.cur


class SlaKeyedRule:
    """Round 7 baseline (non-learned): run `base`; for the next interval use `safe` (best-effort floor) whenever, in the
    last interval, more than `threshold` of the voice/gaming flow-seconds missed their SLA (i.e. the guarantees are
    already not being met, so the floor costs no SLA pass rate); otherwise `base`."""
    def __init__(self, base, safe, threshold=0.25, name=None):
        self.base, self.safe, self.threshold = base, safe, threshold
        self.name = name or f"sla_keyed_rule(th={threshold:g})"
        self.cur = base

    def reset(self, cell):
        self.cur = self.base

    def act(self, cell, window):
        if not window:
            return self.cur
        from pl_metrics import flow_second_ok
        fs = [flow_second_ok(k.split(":")[0], d) for w in window for k, d in w["flows"].items()
              if k.split(":")[0] in ("voice", "gaming") and d["tx"] > 1e-9]
        miss = 1.0 - (sum(fs) / len(fs)) if fs else 0.0
        self.cur = self.safe if miss > self.threshold else self.base
        return self.cur


class FeasibilityRule:
    """Round 7 baseline (non-learned, static per scenario): `safe` if the mean guaranteed (voice + gaming, <= MBR) demand
    exceeds the link capacity (the PCF knows both), else `base`."""
    def __init__(self, base, safe, name=None):
        self.base, self.safe = base, safe
        self.name = name or "feasibility_rule"

    def reset(self, cell):
        from admission import ENCAP
        off = cell.average_offered(); nv, ng, _ = cell.mix
        g = min(off["voice"], nv * CFG["mbr_mbps"]["voice"]) + min(off["gaming"], ng * CFG["mbr_mbps"]["gaming"])
        self.cur = self.safe if g / (cell.capacity_mbps() * ENCAP) > 1.0 else self.base

    def act(self, cell, window):
        return self.cur


def run(model: str, seed: int, controller, seconds=None, loss_floor=0.0, split=None):
    """One run. -> dict(records=[per-second dicts], switches, labels_used, cell)."""
    seconds = seconds or CFG["run_seconds"]
    cell = scenario(model, seed, split)
    cell.loss_floor = loss_floor
    controller.reset(cell)
    p = controller.act(cell, [])
    adm, sc = build(cell, p)
    pipe = Pipeline(cell, adm, seed=seed, sched=sc)
    cur_label = pipeline_label(p)
    used, switches, recs, window = [cur_label], 0, [], []
    period = CFG["decision_period_s"]
    for t in range(seconds):
        row = pipe.advance(1.0)
        rec = second_record(t, row, cur_label)
        recs.append(rec)
        window.append(rec)
        if (t + 1) % period == 0 and t + 1 < seconds:
            np_ = controller.act(cell, window)
            window = []
            lab = pipeline_label(np_)
            if lab != cur_label:
                adm, sc = build(cell, np_)
                pipe.set_sched(sc)
                pipe.set_admission(adm)
                cur_label = lab
                switches += 1
                used.append(lab)
    return dict(records=recs, switches=switches, labels_used=used, cell=cell)


def second_record(t, row, label):
    fl = {}
    for (cls, i), d in row["flows"].items():
        dm = (d["dsum"] / d["wsum"]) if d["wsum"] > 1e-12 else CFG["propagation_floor_ms"]
        fl[f"{cls}:{i}"] = dict(tx=d["tx"], srv=d["srv"], drop_a=d["drop_a"], drop_q=d["drop_q"], delay=dm,
                                delay_p95=d.get("dp95", dm))
    be = [d for k, d in fl.items() if k.startswith("nongbr:")]
    return dict(t=t, pipeline=label, flows=fl, be_tx=sum(d["tx"] for d in be), be_srv=sum(d["srv"] for d in be),
                gaming_delay_samples=row.get("gaming_delay_samples", []), be_delay_samples=row.get("be_delay_samples", []))
