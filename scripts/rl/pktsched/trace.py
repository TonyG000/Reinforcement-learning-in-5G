"""Input trace: packets (arrival_time_s, flow_id, class, size_bytes, seq_in_flow).

Accepted forms: a list/tuple of 5-tuples, a numpy structured array with those field names, a dict of
equal-length arrays with those keys, or a CSV file (header with those column names) via load_csv.
Unmatched traffic (flow_id None/negative or class None/empty) is best-effort flow 0 (spec §11).
"""
from __future__ import annotations

import csv
import numpy as np

from .config import class_index

FIELDS = ("arrival_time_s", "flow_id", "class", "size_bytes", "seq_in_flow")
TRACE_DTYPE = np.dtype([("arrival_time_s", "f8"), ("flow_id", "i8"), ("class", "i8"),
                        ("size_bytes", "i8"), ("seq_in_flow", "i8")])


def _cls(v):
    if v is None or (isinstance(v, str) and v.strip() == "") or (not isinstance(v, str) and int(v) < 0):
        return None
    return class_index(v)


def normalize(trace) -> np.ndarray:
    """Return a TRACE_DTYPE array in input order (classes as indices 0/1/2)."""
    if isinstance(trace, np.ndarray) and trace.dtype.names:
        cols = [trace[f] for f in FIELDS]
        rows = zip(*cols)
    elif isinstance(trace, dict):
        rows = zip(*[trace[f] for f in FIELDS])
    else:
        rows = trace
    out = []
    for t, f, c, L, s in rows:
        ci = _cls(c)
        fi = None if f is None else int(f)
        if fi is None or fi < 0 or ci is None:
            fi, ci = 0, 2                       # §11: unmatched -> best-effort flow 0
        L = int(L)
        if L <= 0:
            raise ValueError("size_bytes must be > 0")
        out.append((float(t), fi, ci, L, int(s)))
    arr = np.array(out, dtype=TRACE_DTYPE)
    # one flow, one class
    fc = {}
    for f, c in zip(arr["flow_id"].tolist(), arr["class"].tolist()):
        if fc.setdefault(f, c) != c:
            raise ValueError(f"flow {f} appears with two classes")
    return arr


def load_csv(path) -> np.ndarray:
    with open(path, newline="") as fh:
        rd = csv.DictReader(fh)
        rows = [(r["arrival_time_s"], r["flow_id"], r["class"], r["size_bytes"], r["seq_in_flow"]) for r in rd]
    return normalize([(float(t), int(f), c, int(float(L)), int(s)) for t, f, c, L, s in rows])


def save_csv(arr, path):
    arr = normalize(arr)
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(FIELDS)
        for r in arr.tolist():
            w.writerow([repr(r[0]), r[1], r[2], r[3], r[4]])


# ---------------------------------------------------------------- generators (tests / sweeps)
def poisson_flow(rng, rate_pps, n, flow, cls, size="exp", mean_size=1000.0, t0=0.0, l_min=1):
    """n packets of one flow, Poisson arrivals at rate_pps; size 'exp' (exponential with mean_size, rounded
    is NOT applied: sizes are integers >= l_min via ceil of an exponential, see SIM_NOTES) or 'const'."""
    gaps = rng.exponential(1.0 / rate_pps, n)
    t = t0 + np.cumsum(gaps)
    if size == "const":
        L = np.full(n, int(mean_size))
    elif size == "exp":
        L = np.maximum(l_min, np.ceil(rng.exponential(mean_size, n)).astype(np.int64))
    elif callable(size):
        L = size(rng, n)
    else:
        raise ValueError(size)
    arr = np.zeros(n, dtype=TRACE_DTYPE)
    arr["arrival_time_s"] = t
    arr["flow_id"] = flow
    arr["class"] = class_index(cls)
    arr["size_bytes"] = L
    arr["seq_in_flow"] = np.arange(n)
    return arr


def merge(*arrs) -> np.ndarray:
    a = np.concatenate(arrs)
    return a[np.argsort(a["arrival_time_s"], kind="stable")]
