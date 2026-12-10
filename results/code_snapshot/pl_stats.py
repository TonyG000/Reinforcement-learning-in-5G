#!/usr/bin/env python3
"""
pl_stats.py — uncertainty (spec G5): mean and 95 % bootstrap CI over seeds, and paired differences (same seeds, same
scenarios, two designs/controllers) with a 95 % bootstrap CI. Percentile bootstrap, CFG["bootstrap_resamples"]
resamples, fixed RNG so every table is reproducible.

Claim rule used in SUMMARY.md (CFG["improvement_rule"]): B improves on A in a metric only if the paired mean difference
is >= 5 % relative to A's mean AND its 95 % CI excludes zero AND B's worst-flow SLA is not lower than A's by more than
epsilon (0.02 = 2 percentage points) with a CI excluding zero.
"""
from __future__ import annotations
import numpy as np

from pl_config import CFG


def boot_ci(x, n=None, seed=0, stat=np.mean):
    x = np.asarray([v for v in x if v == v], float)          # drop NaN
    if len(x) == 0:
        return float("nan"), float("nan"), float("nan")
    n = n or CFG["bootstrap_resamples"]
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(x), size=(n, len(x)))
    bs = stat(x[idx], axis=1)
    return float(stat(x)), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def paired(a, b, **kw):
    """-> (mean of b - a, lo, hi, relative change vs mean(a) in %) over pairs where both are defined."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ok = (a == a) & (b == b)
    m, lo, hi = boot_ci(b[ok] - a[ok], **kw)
    base = float(np.mean(a[ok])) if ok.any() else float("nan")
    rel = 100.0 * m / abs(base) if base and base == base and abs(base) > 1e-12 else float("nan")
    return m, lo, hi, rel


def fmt(m, lo, hi, nd=1):
    if m != m:
        return "n/a"
    return f"{m:.{nd}f} [{lo:.{nd}f}, {hi:.{nd}f}]"
