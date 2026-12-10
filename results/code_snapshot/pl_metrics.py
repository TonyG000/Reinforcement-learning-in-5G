#!/usr/bin/env python3
"""
pl_metrics.py — the ONE metrics module (spec Task G2). Input: the per-second records of one run (pl_sim.run);
output: the separate metrics below. No combined score is computed anywhere in this module.

Definitions (all after the warm-up seconds CFG["warmup_seconds"]):
  flow-second      one voice or gaming flow in one second in which it offered traffic (tx > 0). Seconds with no
                   offered traffic (the off period of an on/off source) are not counted: there is nothing to satisfy.
  meets its SLA    rate:  delivered >= (1 - sla_rate_slack) x min(offered, guaranteed rate)
                   delay: served-weighted mean queueing delay in that second (incl. the 1.5 ms floor) <= delay budget
                   loss:  loss of the flow's MBR-conforming traffic <= loss tolerance, where loss = 1 - delivered /
                          min(offered, MBR) (traffic above the MBR is policed by the UPF QER before the queue and is
                          not an SLA failure of the pipeline)
  sla_mean_{voice,gaming,all}   % of flow-seconds of that class (or both) that meet all three targets
  sla_worst_flow                min over voice and gaming flows of the flow's own % of flow-seconds met
  be_delivered                  best-effort delivered bytes / offered bytes, %, over the WHOLE run incl. the warm-up
                                (round 5: a post-warm-up window let warm-up backlog count as delivered, up to 208 %)
  starvation_rate               % of seconds with best-effort offered > 0 in which it received < starvation_threshold
                                of that second's offered bytes
  worst_be_second               min over those seconds of the delivered share, %
  switches                      pipeline changes made by the controller (0 for fixed designs)
  gaming_delay_p95/p99          percentiles of gaming queueing delay, weighted by the bytes served at that delay
                                (fluid model: every 10 ms sub-step of every gaming flow is one sample), ms
  loss_{class}_admission / _queue   % of the class's offered bytes dropped at admission (token bucket or QER MBR
                                policer) / by queue overflow
  {gaming,voice}_delivery_ratio  depth of violation (round 2): delivered / MBR-conforming offered bytes of the class, %
                                (100 = everything the flows were entitled to arrived; lower = how far short)
  worst_flow_delivery_ratio     the same for the voice/gaming flow with the lowest ratio, %
  gaming_inprofile_delivery     gaming bytes delivered within each flow-second's guaranteed part (min(offered, 10 Mbps)), %
  gaming_excess_delivery        gaming bytes delivered above the guarantee, % of the offered excess (up to the MBR)
  gaming_delay_fail_p95         % of gaming flow-seconds whose byte-weighted p95 queueing delay exceeds the 50 ms budget
  gaming_delay_fail_p95_only    % of gaming flow-seconds failing ONLY that p95 delay test (they pass the mean-delay SLA)
  sla_*_p95delay                the SLA metrics with the delay test applied to the flow's byte-weighted p95 queueing
                                delay within the second instead of its mean (round 5 sensitivity; fluid model only)
  be_delay_p50/p95/p99          best-effort queueing (sojourn) delay percentiles, byte-weighted as for gaming (round 3), ms
  jitter_ms, reordering         placeholders (spec G2), empty
"""
from __future__ import annotations
import numpy as np

from pl_config import CFG

METRICS = ["sla_mean_all", "sla_mean_voice", "sla_mean_gaming", "sla_worst_flow", "be_delivered", "starvation_rate",
           "worst_be_second", "switches", "gaming_delay_p95", "gaming_delay_p99",
           "gaming_delivery_ratio", "voice_delivery_ratio", "worst_flow_delivery_ratio",
           "be_delay_p50", "be_delay_p95", "be_delay_p99",
           "sla_worst_flow_p95delay", "sla_mean_gaming_p95delay", "sla_mean_voice_p95delay",
           "gaming_inprofile_delivery", "gaming_excess_delivery", "gaming_delay_fail_p95", "gaming_delay_fail_p95_only",
           "loss_voice_admission", "loss_voice_queue", "loss_gaming_admission", "loss_gaming_queue",
           "loss_be_admission", "loss_be_queue", "jitter_ms", "reordering"]


def flow_second_ok(cls: str, d: dict, delay_stat: str | None = None) -> bool:
    s = CFG["sla"][cls]
    tx, srv = d["tx"], d["srv"]
    rate_ok = srv >= (1.0 - CFG["sla_rate_slack"]) * min(tx, s["guaranteed_rate_mbps"]) - 1e-12
    dly = d.get("delay_p95", d["delay"]) if (delay_stat or CFG["sla_delay_statistic"]) == "p95" else d["delay"]
    delay_ok = dly <= s["delay_budget_ms"]
    conf = min(tx, CFG["mbr_mbps"][cls])
    loss = max(0.0, 1.0 - srv / conf) if conf > 1e-12 else 0.0
    return rate_ok and delay_ok and loss <= s["loss_tolerance"] + 1e-12


def weighted_percentile(samples, q):
    if not samples:
        return float("nan")
    a = np.asarray(samples, float)
    order = np.argsort(a[:, 0])
    d, w = a[order, 0], a[order, 1]
    c = np.cumsum(w)
    return float(d[np.searchsorted(c, q / 100.0 * c[-1])])


def compute(result: dict) -> dict:
    recs = [r for r in result["records"] if r["t"] >= CFG["warmup_seconds"]]
    per_flow = {}                                   # flow -> [n_seconds, n_ok]
    gsplit = [0.0, 0.0, 0.0, 0.0]                   # gaming in-profile delivered/offered, excess delivered/offered
    gdel = [0, 0, 0]                                # gaming flow-seconds; p95 delay > budget; of which passing the mean-delay SLA
    per_flow_p95 = {}                               # the same with the per-second p95 delay in the delay test (sensitivity)
    ent = {}                                        # flow -> [delivered, MBR-conforming offered]
    cls_tot = {c: dict(tx=0.0, srv=0.0, drop_a=0.0, drop_q=0.0) for c in ("voice", "gaming", "nongbr")}
    be_shares, gsamp, bsamp = [], [], []
    for r in recs:
        for k, d in r["flows"].items():
            cls = k.split(":")[0]
            for f in ("tx", "srv", "drop_a", "drop_q"):
                cls_tot[cls][f] += d[f]
            if cls in ("voice", "gaming") and d["tx"] > 1e-9:
                e = ent.setdefault(k, [0.0, 0.0])
                e[0] += d["srv"]; e[1] += min(d["tx"], CFG["mbr_mbps"][cls])
                if cls == "gaming":                     # round 6: gaming delivery split into in-profile and excess
                    g_ = CFG["sla"]["gaming"]["guaranteed_rate_mbps"]
                    inp = min(d["tx"], g_)
                    exc = max(0.0, min(d["tx"], CFG["mbr_mbps"]["gaming"]) - g_)
                    gsplit[0] += min(d["srv"], inp); gsplit[1] += inp
                    gsplit[2] += max(0.0, d["srv"] - inp); gsplit[3] += exc
                    dfail = d.get("delay_p95", d["delay"]) > CFG["sla"]["gaming"]["delay_budget_ms"]
                    gdel[0] += 1; gdel[1] += dfail
                    gdel[2] += bool(dfail and flow_second_ok("gaming", d, "mean"))
                pf = per_flow.setdefault(k, [0, 0])
                pf[0] += 1
                pf[1] += flow_second_ok(cls, d)
                p9 = per_flow_p95.setdefault(k, [0, 0])
                p9[0] += 1
                p9[1] += flow_second_ok(cls, d, "p95")
        if r["be_tx"] > 1e-9:
            be_shares.append(r["be_srv"] / r["be_tx"])
        gsamp.extend(r["gaming_delay_samples"])
        bsamp.extend(r.get("be_delay_samples", []))

    def pct_class(c):
        n = sum(v[0] for k, v in per_flow.items() if c is None or k.startswith(c + ":"))
        ok = sum(v[1] for k, v in per_flow.items() if c is None or k.startswith(c + ":"))
        return 100.0 * ok / n if n else float("nan")

    # best-effort delivered is measured over the WHOLE run (round 5 fix): with a post-warm-up window, bytes offered during
    # the warm-up but delivered after it were counted as delivered without being counted as offered (up to 208 %)
    be_all = dict(tx=0.0, srv=0.0)
    for r in result["records"]:
        for k, d in r["flows"].items():
            if k.startswith("nongbr:"):
                be_all["tx"] += d["tx"]; be_all["srv"] += d["srv"]
    be = cls_tot["nongbr"]
    shares = np.asarray(be_shares)
    out = dict(
        sla_mean_all=pct_class(None), sla_mean_voice=pct_class("voice"), sla_mean_gaming=pct_class("gaming"),
        sla_worst_flow=min((100.0 * ok / n for n, ok in per_flow.values()), default=float("nan")),
        be_delivered=100.0 * be_all["srv"] / be_all["tx"] if be_all["tx"] > 1e-9 else float("nan"),
        starvation_rate=100.0 * float(np.mean(shares < CFG["starvation_threshold"])) if len(shares) else 0.0,
        worst_be_second=100.0 * float(shares.min()) if len(shares) else float("nan"),
        switches=result.get("switches", 0),
        gaming_delay_p95=weighted_percentile(gsamp, 95), gaming_delay_p99=weighted_percentile(gsamp, 99),
        be_delay_p50=weighted_percentile(bsamp, 50), be_delay_p95=weighted_percentile(bsamp, 95),
        be_delay_p99=weighted_percentile(bsamp, 99), jitter_ms="", reordering="")
    out["gaming_inprofile_delivery"] = 100.0 * gsplit[0] / gsplit[1] if gsplit[1] > 1e-9 else float("nan")
    out["gaming_excess_delivery"] = 100.0 * gsplit[2] / gsplit[3] if gsplit[3] > 1e-9 else float("nan")
    out["gaming_delay_fail_p95"] = 100.0 * gdel[1] / gdel[0] if gdel[0] else float("nan")
    out["gaming_delay_fail_p95_only"] = 100.0 * gdel[2] / gdel[0] if gdel[0] else float("nan")
    out["sla_worst_flow_p95delay"] = min((100.0 * ok / n for n, ok in per_flow_p95.values()), default=float("nan"))
    for c in ("gaming", "voice"):
        n_ = sum(v[0] for k, v in per_flow_p95.items() if k.startswith(c + ":"))
        out[f"sla_mean_{c}_p95delay"] = 100.0 * sum(v[1] for k, v in per_flow_p95.items() if k.startswith(c + ":")) / n_ if n_ else float("nan")
    for c in ("gaming", "voice"):
        es = [v for k, v in ent.items() if k.startswith(c + ":")]
        tot = sum(v[1] for v in es)
        out[f"{c}_delivery_ratio"] = 100.0 * sum(v[0] for v in es) / tot if tot > 1e-9 else float("nan")
    out["worst_flow_delivery_ratio"] = min((100.0 * v[0] / v[1] for v in ent.values() if v[1] > 1e-9), default=float("nan"))
    for c, lab in (("voice", "voice"), ("gaming", "gaming"), ("nongbr", "be")):
        t = cls_tot[c]
        out[f"loss_{lab}_admission"] = 100.0 * t["drop_a"] / t["tx"] if t["tx"] > 1e-9 else 0.0
        out[f"loss_{lab}_queue"] = 100.0 * t["drop_q"] / t["tx"] if t["tx"] > 1e-9 else 0.0
    return out


def scenario_stats(cell, records) -> dict:
    """Difficulty statistics of the offered traffic (spec G4): rho, per-class peak-to-mean and coefficient of
    variation of the per-second offered rate; and FEASIBILITY (round 2): gbr_load = mean offered voice + gaming traffic
    (capped at MBR) / app-layer link capacity; a scenario is "feasible" if gbr_load <= 1, i.e. the link can carry the
    guaranteed classes' mean demand; otherwise no pipeline can meet every voice/gaming SLA on average, and the oracle's
    worst-flow criterion only ranks degrees of failure."""
    recs = [r for r in records if r["t"] >= CFG["warmup_seconds"]]
    from admission import ENCAP
    off = cell.average_offered()
    nv, ng, _ = cell.mix
    gbr_off = min(off["voice"], nv * CFG["mbr_mbps"]["voice"]) + min(off["gaming"], ng * CFG["mbr_mbps"]["gaming"])
    gbr_load = gbr_off / (cell.capacity_mbps() * ENCAP)
    out = dict(rho=cell.rho, gbr_load=gbr_load, feasibility=("feasible" if gbr_load <= 1.0 else "infeasible"), n_flows=sum(cell.mix), n_voice=cell.mix[0], n_gaming=cell.mix[1], n_be=cell.mix[2],
               capacity_mbps=cell.capacity_mbps(), be_shape=cell.be_source, gaming_shape=cell.gaming_source)
    for c, lab in (("gaming", "gaming"), ("nongbr", "be")):
        x = np.array([sum(d["tx"] for k, d in r["flows"].items() if k.startswith(c + ":")) for r in recs])
        m = x.mean() if len(x) else 0.0
        out[f"{lab}_peak_to_mean"] = float(x.max() / m) if m > 1e-9 else float("nan")
        out[f"{lab}_cv"] = float(x.std() / m) if m > 1e-9 else float("nan")
    return out
