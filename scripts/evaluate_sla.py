#!/usr/bin/env python3
"""
evaluate_sla.py — SLA-based per-flow, per-phase evaluation of a collected round
or a full multi-round dataset.

Metric (agreed 2026-06-11):
  Per-metric satisfaction (quadratic-violation, harsh-when-below-SLA):
    "lower-is-better" (RTT_p99, loss%, jitter):
        s = 1                       if x <= threshold
        s = -((x/threshold) - 1)**2 if x >  threshold   (unbounded negative)
    "higher-is-better" (throughput):
        s = 1                       if x >= threshold
        s = -(1 - x/threshold)**2   if x <  threshold

  Per-flow satisfaction = weighted avg of its metrics' satisfactions.
  Overall(t) = 0.45*voice + 0.35*gaming + 0.20*nongbr.

  Thresholds (3GPP TS 23.501 Tab 5.7.4-1 + project memory):
    voice  (5QI=1, GBR):       RTT_p99 <= 100ms, loss% <= 1.0, jitter <= 30ms
    gaming (5QI=3, GBR):       RTT_p99 <= 50ms,  loss% <= 0.1, jitter <= 20ms
    nongbr (5QI=7/8, non-GBR): throughput >= 6 Mbps, loss% <= 1.0

Usage:
  python3 scripts/evaluate_sla.py <round_dir_or_dataset_dir> [--out out_prefix]

Outputs (CSVs alongside the input):
  *_per_second_sat.csv    per-second per-flow + overall satisfaction
  *_phase_summary.csv     per-phase per-flow {sat_mean, pct_sla_met, viol_severity}
  *_round_summary.csv     single-row headline numbers
  *_round_summary.txt     human-readable table printed to stdout too
"""
from __future__ import annotations
import argparse
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# ── SLA thresholds (3GPP TS 23.501 Tab 5.7.4-1 + project memory) ───────────────
THRESHOLDS = {
    "voice":  {"rtt_p99_ms": 100.0, "loss_pct": 1.0,  "jitter_ms": 30.0, "thr_mbps": None},
    "gaming": {"rtt_p99_ms":  50.0, "loss_pct": 0.1,  "jitter_ms": 20.0, "thr_mbps": None},
    "nongbr": {"rtt_p99_ms": 100.0, "loss_pct": 1.0,  "jitter_ms": None, "thr_mbps": 6.0},
}

# ── Per-flow metric weights (sum to 1 within each flow) ───────────────────────
FLOW_WEIGHTS = {
    "voice":  {"rtt_p99_ms": 0.30, "loss_pct": 0.30, "jitter_ms": 0.30, "thr_mbps": 0.10},
    "gaming": {"rtt_p99_ms": 0.55, "loss_pct": 0.20, "jitter_ms": 0.20, "thr_mbps": 0.05},
    "nongbr": {"rtt_p99_ms": 0.10, "loss_pct": 0.10, "jitter_ms": 0.00, "thr_mbps": 0.80},
}

# ── Aggregate weights across flows ─────────────────────────────────────────────
FLOW_AGG_WEIGHTS = {"voice": 0.45, "gaming": 0.35, "nongbr": 0.20}

# ── Map flow → expected column names in the timeseries ────────────────────────
FLOW_COLUMNS = {
    "voice":  {"rtt_p99_ms": "voice_rtt_p99_ms",  "loss_pct": "voice_loss_pct",  "jitter_ms": "voice_jitter_ms",  "thr_mbps": "voice_throughput_mbps"},
    "gaming": {"rtt_p99_ms": "gaming_rtt_p99_ms", "loss_pct": "gaming_loss_pct", "jitter_ms": "gaming_jitter_ms", "thr_mbps": "gaming_throughput_mbps"},
    "nongbr": {"rtt_p99_ms": "nongbr_rtt_p99_ms", "loss_pct": "nongbr_loss_pct", "jitter_ms": "nongbr_jitter_ms", "thr_mbps": "nongbr_throughput_mbps"},
}

# Metrics whose direction is "higher is better" — opposite of the default.
HIGHER_BETTER = {"thr_mbps"}


def metric_satisfaction(x: float, threshold: float, higher_better: bool) -> float:
    """Quadratic-violation satisfaction. Returns NaN if x is NaN."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return float("nan")
    if threshold is None or threshold <= 0:
        return float("nan")
    if higher_better:
        if x >= threshold:
            return 1.0
        return -((1.0 - x / threshold) ** 2)
    else:
        if x <= threshold:
            return 1.0
        return -((x / threshold - 1.0) ** 2)


def per_metric_sla_met(x: float, threshold: float, higher_better: bool) -> int | float:
    """1 if metric meets SLA, 0 if violated, NaN if missing."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return float("nan")
    if threshold is None or threshold <= 0:
        return float("nan")
    if higher_better:
        return 1 if x >= threshold else 0
    return 1 if x <= threshold else 0


def compute_per_second(ts: pd.DataFrame) -> pd.DataFrame:
    out = ts[["rel_second"]].copy()
    if "experiment_phase" in ts.columns:
        out["experiment_phase"] = ts["experiment_phase"]
    else:
        out["experiment_phase"] = "unknown"

    for flow, weights in FLOW_WEIGHTS.items():
        cols = FLOW_COLUMNS[flow]
        ths = THRESHOLDS[flow]
        metric_sats = {}
        metric_met  = {}
        for m, col in cols.items():
            if col not in ts.columns or ths[m] is None or weights[m] == 0.0:
                metric_sats[m] = pd.Series([float("nan")] * len(ts), index=ts.index)
                metric_met[m]  = pd.Series([float("nan")] * len(ts), index=ts.index)
                continue
            hb = m in HIGHER_BETTER
            metric_sats[m] = ts[col].apply(lambda x: metric_satisfaction(x, ths[m], hb))
            metric_met[m]  = ts[col].apply(lambda x: per_metric_sla_met(x, ths[m], hb))

        # Weighted average across metrics, ignoring NaN columns and renormalizing.
        sat_matrix = pd.DataFrame(metric_sats)
        wt_matrix  = pd.DataFrame({m: [weights[m]] * len(ts) for m in cols}, index=ts.index)
        wt_matrix  = wt_matrix.where(~sat_matrix.isna(), 0.0)
        wsum = wt_matrix.sum(axis=1)
        # avoid div by zero — leave NaN where no metric was available
        flow_sat = (sat_matrix.fillna(0.0) * wt_matrix).sum(axis=1)
        flow_sat = np.where(wsum > 0, flow_sat / wsum, float("nan"))
        out[f"{flow}_sat"]      = flow_sat
        # SLA-met fraction across metrics for this flow at this second
        met_matrix = pd.DataFrame(metric_met)
        out[f"{flow}_sla_met"]  = met_matrix.mean(axis=1, skipna=True)
        # Persist component satisfactions for debugging
        for m in cols:
            out[f"{flow}_sat_{m}"] = metric_sats[m]

    # Overall = weighted aggregate across flows (renormalize over flows that have data this second)
    sat_cols = [f"{flow}_sat" for flow in FLOW_WEIGHTS]
    flow_w   = np.array([FLOW_AGG_WEIGHTS[f] for f in FLOW_WEIGHTS])
    sat_arr  = out[sat_cols].to_numpy()
    mask     = ~np.isnan(sat_arr)
    w_mat    = np.tile(flow_w, (len(sat_arr), 1)) * mask
    wsum     = w_mat.sum(axis=1)
    sat_arr_filled = np.nan_to_num(sat_arr, nan=0.0)
    out["overall_sat"] = np.where(wsum > 0, (sat_arr_filled * w_mat).sum(axis=1) / wsum, float("nan"))
    return out


def summarize_phase(per_sec: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for phase, sub in per_sec.groupby("experiment_phase"):
        for flow in FLOW_WEIGHTS:
            sat_col = f"{flow}_sat"
            met_col = f"{flow}_sla_met"
            sat = sub[sat_col].dropna()
            met = sub[met_col].dropna()
            if len(sat) == 0:
                continue
            below = sat[sat < 0]
            viol_sev = float((-below).mean()) if len(below) > 0 else 0.0
            rows.append({
                "phase": phase,
                "flow":  flow,
                "n_sec": int(len(sat)),
                "sat_mean":        float(sat.mean()),
                "sat_min":         float(sat.min()),
                "sat_p10":         float(np.percentile(sat, 10)),
                "pct_sla_met":     float(100.0 * met.mean()),
                "pct_seconds_violated": float(100.0 * (sat < 0).mean()),
                "violation_severity_mean": viol_sev,
            })
        # Overall row per phase
        ov  = sub["overall_sat"].dropna()
        if len(ov) > 0:
            below = ov[ov < 0]
            viol_sev = float((-below).mean()) if len(below) > 0 else 0.0
            rows.append({
                "phase": phase,
                "flow":  "overall",
                "n_sec": int(len(ov)),
                "sat_mean":        float(ov.mean()),
                "sat_min":         float(ov.min()),
                "sat_p10":         float(np.percentile(ov, 10)),
                "pct_sla_met":     float("nan"),
                "pct_seconds_violated": float(100.0 * (ov < 0).mean()),
                "violation_severity_mean": viol_sev,
            })
    return pd.DataFrame(rows)


def summarize_round(per_sec: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for flow in FLOW_WEIGHTS:
        sat = per_sec[f"{flow}_sat"].dropna()
        met = per_sec[f"{flow}_sla_met"].dropna()
        if len(sat) == 0:
            continue
        below = sat[sat < 0]
        rows.append({
            "scope": flow,
            "n_sec": int(len(sat)),
            "sat_mean":        float(sat.mean()),
            "sat_min":         float(sat.min()),
            "pct_sla_met":     float(100.0 * met.mean()),
            "pct_seconds_violated": float(100.0 * (sat < 0).mean()),
            "violation_severity_mean": float((-below).mean()) if len(below) > 0 else 0.0,
        })
    ov = per_sec["overall_sat"].dropna()
    if len(ov) > 0:
        below = ov[ov < 0]
        rows.append({
            "scope": "overall",
            "n_sec": int(len(ov)),
            "sat_mean":        float(ov.mean()),
            "sat_min":         float(ov.min()),
            "pct_sla_met":     float("nan"),
            "pct_seconds_violated": float(100.0 * (ov < 0).mean()),
            "violation_severity_mean": float((-below).mean()) if len(below) > 0 else 0.0,
        })
    return pd.DataFrame(rows)


def find_timeseries(input_path: Path) -> Path:
    """Find the right CSV: prefer full_dataset_timeseries.csv, fall back to round_*_dataset_timeseries.csv."""
    if input_path.is_file():
        return input_path
    full = input_path / "full_dataset_timeseries.csv"
    if full.exists():
        return full
    # round_dir form
    for child in input_path.glob("round_*_dataset_timeseries.csv"):
        return child
    raise FileNotFoundError(f"No timeseries CSV found under {input_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input", help="round_dir, dataset dir, or timeseries CSV")
    ap.add_argument("--out", default=None, help="output prefix (default: alongside input)")
    args = ap.parse_args()

    in_path = Path(args.input)
    ts_path = find_timeseries(in_path)
    print(f"[evaluate_sla] using timeseries: {ts_path}")
    ts = pd.read_csv(ts_path)
    print(f"[evaluate_sla] {len(ts)} rows, {len(ts.columns)} cols")

    per_sec = compute_per_second(ts)
    phase_sum = summarize_phase(per_sec)
    round_sum = summarize_round(per_sec)

    out_prefix = Path(args.out) if args.out else ts_path.with_suffix("")
    per_sec_csv  = Path(f"{out_prefix}_per_second_sat.csv")
    phase_csv    = Path(f"{out_prefix}_phase_summary.csv")
    round_csv    = Path(f"{out_prefix}_round_summary.csv")
    round_txt    = Path(f"{out_prefix}_round_summary.txt")

    per_sec.to_csv(per_sec_csv, index=False)
    phase_sum.to_csv(phase_csv, index=False)
    round_sum.to_csv(round_csv, index=False)

    with open(round_txt, "w") as f:
        f.write("=== ROUND HEADLINE ===\n")
        f.write(round_sum.to_string(index=False))
        f.write("\n\n=== PER-PHASE PER-FLOW ===\n")
        f.write(phase_sum.to_string(index=False))
        f.write("\n")

    print()
    print("=== ROUND HEADLINE ===")
    print(round_sum.to_string(index=False))
    print()
    print("=== PER-PHASE PER-FLOW ===")
    print(phase_sum.to_string(index=False))
    print()
    print(f"[evaluate_sla] wrote:")
    print(f"  {per_sec_csv}")
    print(f"  {phase_csv}")
    print(f"  {round_csv}")
    print(f"  {round_txt}")


if __name__ == "__main__":
    sys.exit(main())
