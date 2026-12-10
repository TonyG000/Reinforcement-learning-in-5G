#!/usr/bin/env python3
"""
monitoring/ingest_csv.py
Ingest experiment CSV data into Prometheus with correct timestamps.

Usage:
    python3 monitoring/ingest_csv.py <csv_file> [--namespace monitoring] [--dry-run]

Example:
    python3 monitoring/ingest_csv.py collected_data_rl_v2/full_dataset_timeseries.csv
    python3 monitoring/ingest_csv.py collected_data_rl_v2/round_1/round_1_voice_rtt_per_second.csv
"""

import argparse
import csv
import subprocess
import sys
import tempfile
import os
from datetime import datetime, timezone


# ---------------------------------------------------------------------------
# Metric definitions: maps CSV column names to Prometheus metric info.
# Each entry: (metric_name, labels_dict, help_text)
# Labels can reference other CSV columns via {col_name} syntax.
# ---------------------------------------------------------------------------

def build_metrics(row, round_id, phase):
    """
    Given a CSV row dict, yield (metric_name, labels, value, timestamp_unix) tuples.
    """
    base_labels = {"round_id": round_id, "phase": phase}

    def emit(name, extra_labels, col, scale=1.0):
        v = row.get(col, "").strip()
        if v == "" or v is None:
            return None
        try:
            return (name, {**base_labels, **extra_labels}, float(v) * scale, None)
        except ValueError:
            return None

    metrics = []

    # --- RTT ---
    for m in [
        emit("experiment_rtt_avg_ms",  {"slice": "voice"},   "voice_rtt_avg_ms"),
        emit("experiment_rtt_avg_ms",  {"slice": "gaming"},  "gaming_rtt_avg_ms"),
        emit("experiment_rtt_p99_ms",  {"slice": "voice"},   "voice_rtt_p99_ms"),
        emit("experiment_rtt_p99_ms",  {"slice": "gaming"},  "gaming_rtt_p99_ms"),

        # --- Jitter ---
        emit("experiment_jitter_ms",   {"slice": "voice"},   "voice_jitter_ms"),
        emit("experiment_jitter_ms",   {"slice": "gaming"},  "gaming_jitter_ms"),
        emit("experiment_jitter_ms",   {"slice": "nongbr"},  "nongbr_jitter_ms"),

        # --- Loss ---
        emit("experiment_loss_pct",    {"slice": "voice"},   "voice_loss_pct"),
        emit("experiment_loss_pct",    {"slice": "gaming"},  "gaming_loss_pct"),
        emit("experiment_loss_pct",    {"slice": "nongbr"},  "nongbr_loss_pct"),

        # --- SLA ---
        emit("experiment_sla_ok",      {"slice": "voice"},   "voice_sla_ok"),
        emit("experiment_sla_ok",      {"slice": "gaming"},  "gaming_sla_ok"),

        # --- Voice MOS ---
        emit("experiment_voice_mos",   {}, "voice_mos"),

        # --- Throughput ---
        emit("experiment_throughput_mbps", {"slice": "nongbr"}, "nongbr_throughput_mbps"),
        emit("experiment_thr_std_mbps",    {"slice": "nongbr"}, "nongbr_thr_std_mbps"),
        emit("experiment_thr_min_mbps",    {"slice": "nongbr"}, "nongbr_thr_min_mbps"),

        # --- MBR ---
        emit("experiment_mbr_dl_mbps", {"slice": "voice"},   "nongbr_mbr_dl_mbps"),
        emit("experiment_mbr_dl_mbps", {"slice": "gaming"},  "nongbr_mbr_dl_mbps"),
        emit("experiment_mbr_ul_mbps", {"slice": "nongbr"},  "nongbr_mbr_ul_mbps"),
        emit("experiment_mbr_dl_bps",  {"slice": "voice"},   "voice_mbr_dl_bps"),
        emit("experiment_mbr_dl_bps",  {"slice": "gaming"},  "gaming_mbr_dl_bps"),

        # --- PCF policy ---
        emit("experiment_pcf_reduction_rate",  {}, "pcf_action_reduction_rate"),
        emit("experiment_pcf_mbr_dl_mbps",     {}, "pcf_action_mbr_dl_mbps"),
        emit("experiment_congestion_level",    {}, "congestion_level"),
        emit("experiment_prev_congestion_level",{}, "prev_congestion_level"),
        emit("experiment_improvement_count",   {}, "improvement_count"),
        emit("experiment_recovery_enabled",    {}, "recovery_enabled"),
        emit("experiment_seconds_since_action",{}, "seconds_since_action"),
        emit("experiment_action_index",        {}, "action_index"),
        emit("experiment_reward",              {}, "reward"),
    ]:
        if m is not None:
            metrics.append(m)

    return metrics


def labels_str(labels):
    parts = [f'{k}="{v}"' for k, v in sorted(labels.items())]
    return "{" + ",".join(parts) + "}"


def csv_to_openmetrics(csv_path):
    """Convert a CSV file to OpenMetrics text format with timestamps."""
    lines = []
    seen_types = set()

    with open(csv_path, newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    if not rows:
        print("ERROR: CSV is empty", file=sys.stderr)
        sys.exit(1)

    # Detect format: full_dataset vs per-second slice CSVs
    has_timestamp = "timestamp_utc" in rows[0]

    for row in rows:
        round_id = row.get("round_id", "unknown")
        phase    = row.get("experiment_phase", "unknown")

        # Parse timestamp
        if has_timestamp:
            ts_str = row.get("timestamp_utc", "").strip()
            try:
                ts = datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S").replace(
                    tzinfo=timezone.utc
                ).timestamp()
            except Exception:
                continue
        else:
            # per-second CSV: use rel_second as offset from unix 0 (won't have real ts)
            try:
                ts = float(row.get("second", row.get("rel_second", 0)))
            except Exception:
                ts = 0.0

        metrics = build_metrics(row, round_id, phase)

        for name, labels, value, _ in metrics:
            if name not in seen_types:
                lines.append(f"# HELP {name} Open5GS experiment metric")
                lines.append(f"# TYPE {name} gauge")
                seen_types.add(name)
            lines.append(f"{name}{labels_str(labels)} {value} {ts:.3f}")

    lines.append("# EOF")
    return "\n".join(lines)


def get_prometheus_pod(namespace):
    result = subprocess.run(
        ["kubectl", "get", "pods", "-n", namespace, "-l", "app=prometheus",
         "-o", "jsonpath={.items[0].metadata.name}"],
        capture_output=True, text=True
    )
    pod = result.stdout.strip()
    if not pod:
        print("ERROR: Could not find Prometheus pod", file=sys.stderr)
        sys.exit(1)
    return pod


def run(cmd, check=True):
    print(f"  $ {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.stdout:
        print(result.stdout.strip())
    if result.stderr:
        print(result.stderr.strip(), file=sys.stderr)
    if check and result.returncode != 0:
        print(f"ERROR: command failed (exit {result.returncode})", file=sys.stderr)
        sys.exit(1)
    return result


def main():
    parser = argparse.ArgumentParser(description="Ingest experiment CSV into Prometheus")
    parser.add_argument("csv_file", help="Path to experiment CSV file")
    parser.add_argument("--namespace", default="monitoring", help="Kubernetes namespace")
    parser.add_argument("--dry-run", action="store_true", help="Print OpenMetrics output only")
    args = parser.parse_args()

    if not os.path.exists(args.csv_file):
        print(f"ERROR: File not found: {args.csv_file}", file=sys.stderr)
        sys.exit(1)

    print(f"==> Converting {args.csv_file} to OpenMetrics format...")
    om_text = csv_to_openmetrics(args.csv_file)
    line_count = om_text.count("\n")
    print(f"    {line_count} metric lines generated")

    if args.dry_run:
        print("\n--- OpenMetrics preview (first 40 lines) ---")
        print("\n".join(om_text.splitlines()[:40]))
        return

    # Write to temp file
    with tempfile.NamedTemporaryFile(mode="w", suffix=".om", delete=False) as f:
        f.write(om_text)
        tmp_path = f.name

    try:
        pod = get_prometheus_pod(args.namespace)
        print(f"==> Prometheus pod: {pod}")

        # Copy OpenMetrics file into pod
        print("==> Copying data into pod...")
        run(["kubectl", "cp", tmp_path, f"{args.namespace}/{pod}:/tmp/import.om"])

        # Create TSDB blocks from OpenMetrics
        print("==> Creating TSDB blocks (promtool)...")
        run(["kubectl", "exec", "-n", args.namespace, pod, "--",
             "promtool", "tsdb", "create-blocks-from", "openmetrics",
             "/tmp/import.om", "/prometheus"])

        # Restart Prometheus to pick up new blocks
        print("==> Restarting Prometheus to load new blocks...")
        run(["kubectl", "scale", "deployment", "prometheus",
             "-n", args.namespace, "--replicas=0"])
        run(["kubectl", "scale", "deployment", "prometheus",
             "-n", args.namespace, "--replicas=1"])
        run(["kubectl", "rollout", "status", "deployment/prometheus",
             "-n", args.namespace, "--timeout=60s"])

        print("\nDone. Open Grafana and set the time range to match your experiment.")

    finally:
        os.unlink(tmp_path)


if __name__ == "__main__":
    main()
