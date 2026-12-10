"""Discrete-event packet-level simulator of the 5G downlink packet scheduler (results/pktsched/SPEC.md).

    from pktsched import SimConfig, ClassConfig, simulate, compute_metrics, metrics_table
    res = simulate(trace, SimConfig(...))
    print(metrics_table(compute_metrics(res)))

Modules: config (stage selection), trace (input format), bucket (§6), dispatch (§3), queues (§5 ordering +
AQM), inner (§4), outer (§7), sim (event loop, invariants), metrics (§9), cli (run one config on one trace).
"""
from .config import SimConfig, ClassConfig, CLASSES
from .sim import Simulator, simulate, Result, InvariantError, check_invariants
from .metrics import compute_metrics, metrics_table, rfc4737
from .bucket import default_bucket_rates
from .trace import normalize, load_csv, save_csv, poisson_flow, merge


def run_one(trace, cfg, controls=(), duration_s=None):
    """Run one config on one trace; returns (result, metrics dict, table string). See cli.run_one."""
    from .cli import run_one as _run_one
    return _run_one(trace, cfg, controls, duration_s)


__all__ = ["SimConfig", "ClassConfig", "CLASSES", "Simulator", "simulate", "Result", "InvariantError",
           "check_invariants", "compute_metrics", "metrics_table", "rfc4737", "default_bucket_rates",
           "normalize", "load_csv", "save_csv", "poisson_flow", "merge", "run_one"]
