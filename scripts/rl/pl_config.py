#!/usr/bin/env python3
"""
pl_config.py — the ONE shared configuration for the admission stage, the scheduling stage and the end-to-end grid
(spec 5g_pipeline_next_steps.md, Task G1). Every experiment script imports its constants from here; nothing is copied.

    from pl_config import CFG, config_hash, regime_of, seen_or_unseen, sla_thresholds

Everything a result depends on is in CFG and is written, with its hash, into every results file.
"""
from __future__ import annotations
import copy, hashlib, json, os, subprocess

import sla
from rr_queue import RrConfig
from traffic_model import MODELS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))

_RR = RrConfig(link_mbps=1.0)

CFG = {
    # ── traffic (spec 1.4) ──────────────────────────────────────────────────────────────────────────────────────────
    "traffic_models": {name: dict(flows=list(m.n_ue), dirichlet_mix=list(m.mix_alpha), dirichlet_concentration=m.concentration,
                                  load_rho=list(m.rho), best_effort_shapes=list(m.be_families), gaming_shapes=list(m.gaming_families),
                                  heavy_hitter=m.heavy)
                       for name, m in MODELS.items()},
    "flow_rates_mbps": {"voice": 0.12, "gaming": 12.0, "best_effort": 20.0},        # mean offered rate per flow
    "flows_per_device": 1,                                                          # assumption: one flow per device
    # ── held-out traffic (spec 3.4): a scenario is UNSEEN if any flow uses one of these shapes ──────────────────────
    "held_out_shapes": ["pareto", "trace_amazon"],
    # ── regimes (spec 3.3): by traffic model; rho is also recorded per scenario ─────────────────────────────────────
    "regimes": {"light": ["light load, bursty"],
                "near-capacity": ["voice-heavy", "gaming heavy hitter"],
                "overload": ["balanced, smooth", "balanced, bursty", "gaming-heavy, smooth", "gaming-heavy, bursty",
                             "best-effort-heavy, streaming", "best-effort-heavy, downloads", "best-effort heavy hitter"]},
    # ── SLA thresholds per class (sla.DEFAULT_PROFILES) ─────────────────────────────────────────────────────────────
    "sla": {c: dict(guaranteed_rate_mbps=p.gbr_mbps, delay_budget_ms=p.pdb_ms, loss_tolerance=p.loss_tol)
            for c, p in (("voice", sla.DEFAULT_PROFILES["voice"]), ("gaming", sla.DEFAULT_PROFILES["gaming"]))},
    # a flow-second MEETS its SLA iff delivered >= (1 - rate_slack) x min(offered, guaranteed rate)
    #                                AND mean queueing delay (incl. 1.5 ms floor) <= delay budget
    #                                AND loss of MBR-conforming traffic <= loss tolerance
    "sla_rate_slack": 0.01,
    # delay statistic of the per-flow-second delay test: "mean" (default, served-weighted mean) or "p95" (byte-weighted
    # 95th percentile within the second; round-5 sensitivity, env PL_SLA_DELAY_STAT=p95)
    "sla_delay_statistic": os.environ.get("PL_SLA_DELAY_STAT", "mean"),
    "mbr_mbps": {"voice": 0.128, "gaming": 20.0},                                   # per-flow MBR policed before the queue
    # ── metric thresholds (spec 3.2, 3.6) ────────────────────────────────────────────────────────────────────────────
    "starvation_threshold": 0.10,       # a second is STARVED if best-effort delivered < 10 % of its offered demand in it
    "oracle_epsilon": 0.02,             # worst-flow SLA satisfaction (fraction) within 0.02 of the best
    "improvement_rule": dict(min_relative=0.05, ci=0.95),                           # claim rule used in SUMMARY.md
    # ── seeds and runs (spec 3.5) ─────────────────────────────────────────────────────────────────────────────────────
    "seeds": list(range(20)),           # per traffic model; each seed draws one scenario from the model
    "run_seconds": 65, "warmup_seconds": 5, "step_ms": 10, "decision_period_s": 5,
    "bootstrap_resamples": 2000,
    # ── link and buffers (spec G1) ────────────────────────────────────────────────────────────────────────────────────
    "link": "capacity = mean offered traffic of the scenario / rho (wire rate; payload 512 B in 576 B packets)",
    "class_buffer_packets": dict(_RR.limit_pkts),
    "packet_bytes": _RR.pkt_bytes,
    "propagation_floor_ms": _RR.prop_delay_ms,
}


def sla_thresholds():
    return copy.deepcopy(CFG["sla"])


def regime_of(model: str) -> str:
    for r, ms in CFG["regimes"].items():
        if model in ms:
            return r
    raise KeyError(model)


def seen_or_unseen(cell) -> str:
    shapes = {cell.be_source, cell.gaming_source}
    return "unseen" if shapes & set(CFG["held_out_shapes"]) else "seen"


def config_hash(extra: dict | None = None) -> str:
    """sha256 (first 12 hex) of CFG plus any experiment-specific settings."""
    blob = json.dumps({"cfg": CFG, "extra": extra or {}}, sort_keys=True, default=str).encode()
    return hashlib.sha256(blob).hexdigest()[:12]


def code_version() -> dict:
    """git commit + whether the tree is dirty + a hash of the simulator sources that produce the numbers."""
    def git(*a):
        try:
            return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, timeout=20).stdout.strip()
        except Exception:
            return ""
    srcs = ["admission.py", "scheduler.py", "rr_queue.py", "traffic_model.py", "sla.py", "pl_config.py", "pl_sim.py",
            "pl_metrics.py", "pl_stats.py", "pl_rl.py"]
    h = hashlib.sha256()
    for f in srcs:
        fp = os.path.join(HERE, f)
        if os.path.exists(fp):
            h.update(open(fp, "rb").read())
    return dict(git_commit=git("rev-parse", "HEAD"), git_dirty=bool(git("status", "--porcelain", "scripts/rl")),
                source_hash=h.hexdigest()[:12])


if __name__ == "__main__":
    print(json.dumps(CFG, indent=1, default=str)[:3000])
    print("config hash:", config_hash(), code_version())
