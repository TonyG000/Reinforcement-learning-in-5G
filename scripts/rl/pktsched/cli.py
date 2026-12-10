"""Run one config on one trace and print/return the §9 metrics table.

    python3 -m pktsched.cli --trace trace.csv --config cfg.json [--controls ctl.json] [--out per_packet.csv]

cfg.json: a SimConfig as a dict, e.g. {"C_bps": 20e6, "outer": "wfq", "wfq_weights": "pdb",
  "classes": {"gaming": {"n_queues": 3, "dispatch": "jsq_b", "inner": "rr", "ordering": "edf"}}}
ctl.json: [[t, placement, target_id, cir_bps, cbs_bytes], ...] (PCF set_bucket writes).
Run from scripts/rl (so that `pktsched` is importable).
"""
from __future__ import annotations

import argparse
import csv
import json

from .config import SimConfig
from .metrics import compute_metrics, metrics_table
from .queues import CAUSE_NAMES
from .sim import simulate
from .trace import load_csv, normalize


def run_one(trace, cfg, controls=(), duration_s=None):
    """Run one config (SimConfig or dict) on one trace (any accepted form or CSV path).
    Returns (result, metrics dict, table string)."""
    if isinstance(trace, str):
        trace = load_csv(trace)
    if isinstance(cfg, dict):
        cfg = SimConfig.from_dict(cfg)
    res = simulate(trace, cfg, controls=controls)
    met = compute_metrics(res, duration_s=duration_s)
    return res, met, metrics_table(met)


def write_per_packet(res, path):
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["flow", "seq", "size", "arrival", "dequeue", "departure", "drop_time", "drop_cause", "queue"])
        for i in range(len(res.arrival)):
            c = int(res.cause[i])
            w.writerow([int(res.flow[i]), int(res.seq[i]), int(res.size[i]), repr(float(res.arrival[i])),
                        "" if c or res.dequeue[i] != res.dequeue[i] else repr(float(res.dequeue[i])),
                        "" if c or res.departure[i] != res.departure[i] else repr(float(res.departure[i])),
                        repr(float(res.drop_time[i])) if c else "", CAUSE_NAMES.get(c, ""), int(res.queue[i])])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trace", required=True)
    ap.add_argument("--config", required=True)
    ap.add_argument("--controls")
    ap.add_argument("--out")
    ap.add_argument("--duration", type=float)
    a = ap.parse_args(argv)
    with open(a.config) as fh:
        cfg = json.load(fh)
    ctl = []
    if a.controls:
        with open(a.controls) as fh:
            ctl = [tuple(x) for x in json.load(fh)]
    res, met, table = run_one(a.trace, cfg, ctl, a.duration)
    print(table)
    if a.out:
        write_per_packet(res, a.out)


if __name__ == "__main__":
    main()
