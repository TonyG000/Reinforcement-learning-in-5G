#!/usr/bin/env python3
"""
compare_sla.py — three-way comparison (static / heuristic / agent) using the
SLA metric from evaluate_sla.py.

Usage:
  python3 scripts/compare_sla.py <static_dir> <heuristic_dir> <agent_dir> [--out OUT]

Each *_dir is either a single round directory (e.g.
collected_data_rl_staticA/round_1/) or a dataset directory containing
full_dataset_timeseries.csv. Whichever is provided, the script will run
evaluate_sla.py on it (which produces *_phase_summary.csv and
*_round_summary.csv next to the input).

Outputs (written to OUT, default = ./sla_compare_out/):
  headline.csv          one row per flow (incl. overall): static vs heuristic vs agent
  per_phase.csv         per-phase per-flow side-by-side
  wins.csv              for each (phase, flow) which mode wins on each metric
  report.txt            human-readable summary printed to stdout too
"""
from __future__ import annotations
import argparse
import subprocess
import sys
from pathlib import Path

import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
EVALUATE = SCRIPT_DIR / "evaluate_sla.py"
MODES = ["static", "heuristic", "agent"]


def find_timeseries(input_path: Path) -> Path:
    if input_path.is_file():
        return input_path
    full = input_path / "full_dataset_timeseries.csv"
    if full.exists():
        return full
    for child in input_path.glob("round_*_dataset_timeseries.csv"):
        return child
    raise FileNotFoundError(f"No timeseries CSV under {input_path}")


def ensure_summaries(input_path: Path) -> tuple[Path, Path]:
    """Run evaluate_sla.py if needed, return (phase_csv, round_csv) paths."""
    ts = find_timeseries(input_path)
    base = ts.with_suffix("")
    phase_csv = Path(f"{base}_phase_summary.csv")
    round_csv = Path(f"{base}_round_summary.csv")
    if not (phase_csv.exists() and round_csv.exists()):
        print(f"[compare_sla] (re)running evaluate_sla on {input_path}")
        subprocess.run(
            [sys.executable, str(EVALUATE), str(input_path)],
            check=True,
        )
    return phase_csv, round_csv


def load_phase(p: Path, mode: str) -> pd.DataFrame:
    df = pd.read_csv(p)
    df["mode"] = mode
    return df


def load_round(p: Path, mode: str) -> pd.DataFrame:
    df = pd.read_csv(p)
    df["mode"] = mode
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("static_dir",   help="static (no PCF action) round/dataset dir")
    ap.add_argument("heuristic_dir", help="heuristic ladder (RL_MODE=off) round/dataset dir")
    ap.add_argument("agent_dir",     help="agent (RL_MODE=live) round/dataset dir")
    ap.add_argument("--out", default="sla_compare_out", help="output directory")
    args = ap.parse_args()

    inputs = {
        "static":    Path(args.static_dir),
        "heuristic": Path(args.heuristic_dir),
        "agent":     Path(args.agent_dir),
    }
    summaries = {m: ensure_summaries(p) for m, p in inputs.items()}

    phase_dfs = []
    round_dfs = []
    for mode, (pp, rp) in summaries.items():
        phase_dfs.append(load_phase(pp, mode))
        round_dfs.append(load_round(rp, mode))
    phase = pd.concat(phase_dfs, ignore_index=True)
    rnd   = pd.concat(round_dfs, ignore_index=True)

    # ── Headline: round-level pivot ────────────────────────────────────────
    headline = rnd.pivot(index="scope", columns="mode", values=[
        "sat_mean", "pct_sla_met", "pct_seconds_violated", "violation_severity_mean"
    ])
    # Flatten the MultiIndex columns
    headline.columns = [f"{a}.{b}" for a, b in headline.columns]
    headline = headline.reset_index()

    # Deltas (agent vs heuristic; agent vs static)
    for metric in ("sat_mean", "pct_sla_met", "pct_seconds_violated", "violation_severity_mean"):
        a = headline.get(f"{metric}.agent")
        h = headline.get(f"{metric}.heuristic")
        s = headline.get(f"{metric}.static")
        if a is not None and h is not None:
            headline[f"{metric}.delta_vs_heuristic"] = a - h
        if a is not None and s is not None:
            headline[f"{metric}.delta_vs_static"]   = a - s

    # ── Per-phase pivot ────────────────────────────────────────────────────
    per_phase = phase.pivot_table(
        index=["phase", "flow"], columns="mode",
        values=["sat_mean", "pct_sla_met", "pct_seconds_violated", "violation_severity_mean"],
        aggfunc="first",
    )
    per_phase.columns = [f"{a}.{b}" for a, b in per_phase.columns]
    per_phase = per_phase.reset_index()
    for metric in ("sat_mean", "pct_sla_met", "pct_seconds_violated", "violation_severity_mean"):
        a = per_phase.get(f"{metric}.agent")
        h = per_phase.get(f"{metric}.heuristic")
        s = per_phase.get(f"{metric}.static")
        if a is not None and h is not None:
            per_phase[f"{metric}.delta_vs_heuristic"] = a - h
        if a is not None and s is not None:
            per_phase[f"{metric}.delta_vs_static"]   = a - s

    # ── Wins table: which mode wins on each (phase, flow, metric) ──────────
    wins_rows = []
    for (phase_v, flow_v), sub in phase.groupby(["phase", "flow"]):
        rec = {"phase": phase_v, "flow": flow_v}
        for metric, higher_better in [
            ("sat_mean",                True),
            ("pct_sla_met",             True),
            ("pct_seconds_violated",   False),
            ("violation_severity_mean", False),
        ]:
            vals = {m: float(sub.loc[sub["mode"] == m, metric].iloc[0])
                    if (sub["mode"] == m).any() else float("nan") for m in MODES}
            best = max(vals, key=lambda m: (vals[m] if higher_better else -vals[m])) \
                if all(not pd.isna(v) for v in vals.values()) else None
            rec[f"{metric}.winner"] = best
            for m, v in vals.items():
                rec[f"{metric}.{m}"] = v
        wins_rows.append(rec)
    wins = pd.DataFrame(wins_rows)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    headline.to_csv(out_dir / "headline.csv", index=False)
    per_phase.to_csv(out_dir / "per_phase.csv", index=False)
    wins.to_csv(out_dir / "wins.csv", index=False)

    report = []
    report.append("=== HEADLINE (round-level) ===")
    cols = ["scope"] + [f"sat_mean.{m}" for m in MODES] + [f"pct_sla_met.{m}" for m in MODES]
    cols = [c for c in cols if c in headline.columns]
    report.append(headline[cols].to_string(index=False))
    report.append("")
    report.append("=== PER-PHASE (sat_mean) ===")
    cols = ["phase", "flow"] + [f"sat_mean.{m}" for m in MODES] + ["sat_mean.delta_vs_heuristic", "sat_mean.delta_vs_static"]
    cols = [c for c in cols if c in per_phase.columns]
    report.append(per_phase[cols].to_string(index=False))
    report.append("")
    report.append("=== PER-PHASE (pct_sla_met) ===")
    cols = ["phase", "flow"] + [f"pct_sla_met.{m}" for m in MODES] + ["pct_sla_met.delta_vs_heuristic"]
    cols = [c for c in cols if c in per_phase.columns]
    report.append(per_phase[cols].to_string(index=False))
    report.append("")
    report.append("=== WINNERS PER (phase, flow, metric) ===")
    wcols = ["phase", "flow"] + [c for c in wins.columns if c.endswith(".winner")]
    report.append(wins[wcols].to_string(index=False))
    txt = "\n".join(report)
    print(txt)
    (out_dir / "report.txt").write_text(txt + "\n")
    print()
    print(f"[compare_sla] wrote to {out_dir}/")


if __name__ == "__main__":
    sys.exit(main())
