#!/usr/bin/env python3
"""
process_round.py — Build RL-ready dataset from one experiment round,
                   or combine all rounds into a single full dataset.

Usage:
  # Process one round (called automatically by run-end2end-iperf.sh)
  python3 scripts/process_round.py <round_directory>
  python3 scripts/process_round.py collected_data/round_1

  # Combine all processed rounds into one dataset
  python3 scripts/process_round.py combine <out_directory>
  python3 scripts/process_round.py combine collected_data

Output files per round:
  {round}_dataset_timeseries.csv          1 row per second, all metrics (wide)
  {round}_dataset_transitions.csv         1 row per PCF action (pre/post windows)
  {round}_dataset_perflow_timeseries.csv  long per-QoS-Flow table: 1 row per
                                          (second, QFI) — voice/gaming/non-GBR
                                          share one schema; per-flow SLA
                                          satisfaction + reward contribution

Output files for combine:
  full_dataset_timeseries.csv          all rounds concatenated, with round_id column
  full_dataset_transitions.csv         all transitions concatenated, with round_id column
  full_dataset_perflow_timeseries.csv  all per-flow rows concatenated, with round_id

Per-flow (per-QFI) columns
──────────────────────────
  flow / qfi                voice(2) | gaming(3) | nongbr(1)
  throughput_mbps           per-class total throughput (sum across UEs, iperf3)
  rtt_avg_ms / rtt_p99_ms   latency from UDP probe (voice/gaming; nongbr if probed)
  jitter_ms / loss_pct      per-flow jitter and loss
  mos                       E-model MOS (voice only; NaN otherwise)
  mbr_dl_bps / mbr_dl_mbps  actual data-plane MBR for this QFI (UPF QER updates)
  sla_ok                    binary SLA flag for this flow
  sla_sat                   continuous SLA satisfaction [0,1] for this flow
  reward_weight             flow weight (0.45/0.35/0.20)
  reward_contribution       reward_weight · sla_sat. The wide `reward` is the
                            weighted mean over flows active that second:
                              reward = Σ reward_contribution / Σ reward_weight
                            (summing only flows whose sla_sat is non-NaN; the
                            denominator is 1.0 when all three flows are active).
  nongbr_active_ue_cnt/thr_std_mbps/thr_min_mbps   nongbr fairness (NaN for GBR)
  congestion_level, …, action_index                shared network/PCF state

Timeseries columns
──────────────────
  timestamp_utc             wall-clock second (UTC)
  rel_second                seconds since experiment T=0
  experiment_phase          traffic phase label from iperf.log

  voice_rtt_avg_ms          avg RTT of voice UDP probes this second
  voice_rtt_p99_ms          max RTT of voice probes (p99 proxy)
  voice_jitter_ms           RTT std-dev within the second (inter-packet delay variation)
  voice_loss_pct            % probes lost
  voice_mos                 E-model MOS estimate 1–4.5 (lower = worse)
  voice_sla_ok              1 if RTT<300ms AND jitter<50ms AND loss<1%

  gaming_rtt_avg_ms         same metrics for gaming flow
  gaming_rtt_p99_ms
  gaming_jitter_ms
  gaming_loss_pct
  gaming_sla_ok             1 if RTT<100ms AND jitter<50ms AND loss<5%

  nongbr_throughput_mbps    total received throughput across all UEs
  nongbr_jitter_ms          mean per-UE jitter from iperf3
  nongbr_loss_pct           mean per-UE packet loss
  nongbr_active_ue_cnt      number of UEs reporting this second
  nongbr_thr_std_mbps       std-dev of per-UE throughput (fairness)
  nongbr_thr_min_mbps       min per-UE throughput (starvation indicator)
  nongbr_floor_ok           1 if total throughput >= 1 Mbps

  nongbr_mbr_dl_mbps        current nongbr MBR (from PCF log, carried forward)
  nongbr_mbr_ul_mbps
  voice_mbr_dl_bps          actual voice MBR in UPF data plane (from QER updates)
  gaming_mbr_dl_bps         actual gaming MBR in UPF data plane
  pcf_action_reduction_rate reduction rate applied at this second (NaN if no action)
  pcf_action_mbr_dl_mbps    absolute MBR set at this second (NaN if no action)

  congestion_level          NWDAF congestion score 0–100, carried forward every 5 s
  prev_congestion_level     score from the previous NWDAF cycle
  improvement_count         consecutive cycles where congestion improved
  recovery_enabled          whether PCF recovery mode is active

  seconds_since_action      seconds elapsed since last PCF policy change (-1 = none yet)
  action_index              how many actions have fired so far (0 = none yet)
  voice_sla_ok              (see above)
  gaming_sla_ok
  nongbr_floor_ok
  reward                    composite SLA satisfaction in [0,1] — RL training target
"""

import sys
import json
import re
import math
import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime, timezone

# ── Constants ──────────────────────────────────────────────────────────────────
INITIAL_MBR_DL_MBPS = 15.0
INITIAL_MBR_UL_MBPS = 15.0

PRE_WINDOW_S  = 5
POST_OFFSET_S = 5
POST_WINDOW_S = 5

# SLA thresholds (3GPP TS 23.501 Table 5.7.4-1)
VOICE_RTT_THRESH_MS     = 300.0   # 5QI-2: 100 ms one-way
VOICE_JITTER_THRESH_MS  =  50.0
VOICE_LOSS_THRESH_PCT   =   1.0
GAMING_RTT_THRESH_MS    = 100.0   # 5QI-3: 50 ms one-way
GAMING_JITTER_THRESH_MS =  50.0
GAMING_LOSS_THRESH_PCT  =   5.0
NONGBR_FLOOR_MBPS       =   1.0

W_VOICE  = 0.45
W_GAMING = 0.35
W_NONGBR = 0.20

# Per-flow (per-QoS-Flow / per-QFI) descriptors. In 5G a "flow" is a QoS Flow
# identified by its QFI, so the per-flow dataset has one row per (second, QFI).
#   QFI 2 → voice   (5QI-2, GBR)
#   QFI 3 → gaming  (5QI-3, GBR)
#   QFI 1 → nongbr  (5QI-7, non-GBR, best-effort)
FLOW_SPEC = {
    "voice":  {"qfi": 2, "weight": W_VOICE},
    "gaming": {"qfi": 3, "weight": W_GAMING},
    "nongbr": {"qfi": 1, "weight": W_NONGBR},
}


# ── Helpers ────────────────────────────────────────────────────────────────────

def _nan(*vals):
    return any(isinstance(v, float) and math.isnan(v) for v in vals)


def parse_log_ts(ts_str: str, t0_unix: int) -> float:
    """
    Convert open5gs log timestamp 'MM/DD HH:MM:SS.mmm' to Unix float (UTC).
    Year is inferred from t0_unix.
    """
    year = datetime.fromtimestamp(t0_unix, tz=timezone.utc).year
    dt   = datetime.strptime(f"{year}/{ts_str}", "%Y/%m/%d %H:%M:%S.%f")
    return dt.replace(tzinfo=timezone.utc).timestamp()


# ── MOS (ITU-T G.107 E-model, simplified) ─────────────────────────────────────

def mos_from_voice(rtt_ms: float, jitter_ms: float, loss_pct: float) -> float:
    if _nan(rtt_ms, jitter_ms, loss_pct):
        return float("nan")
    d      = rtt_ms / 2.0 + 2.0 * jitter_ms
    Id     = 0.024 * d + 0.11 * max(0.0, d - 177.3)
    Ie_eff = (95.0 * loss_pct) / (loss_pct + 25.1)
    R      = max(0.0, min(100.0, 93.2 - Id - Ie_eff))
    mos    = 1.0 + 0.035 * R + 7e-6 * R * (R - 60.0) * (100.0 - R)
    return round(max(1.0, min(4.5, mos)), 3)


# ── SLA satisfaction helpers ──────────────────────────────────────────────────

def _voice_sat(rtt, jitter, loss):
    if _nan(rtt, jitter, loss):
        return float("nan")
    return round(
        max(0.0, 1.0 - max(0.0, rtt    - VOICE_RTT_THRESH_MS)    / VOICE_RTT_THRESH_MS)
      * max(0.0, 1.0 - max(0.0, jitter - VOICE_JITTER_THRESH_MS) / VOICE_JITTER_THRESH_MS)
      * max(0.0, 1.0 - max(0.0, loss   - VOICE_LOSS_THRESH_PCT)  / VOICE_LOSS_THRESH_PCT),
        4)

def _gaming_sat(rtt, jitter, loss):
    if _nan(rtt, jitter, loss):
        return float("nan")
    return round(
        max(0.0, 1.0 - max(0.0, rtt    - GAMING_RTT_THRESH_MS)    / GAMING_RTT_THRESH_MS)
      * max(0.0, 1.0 - max(0.0, jitter - GAMING_JITTER_THRESH_MS) / GAMING_JITTER_THRESH_MS)
      * max(0.0, 1.0 - max(0.0, loss   - GAMING_LOSS_THRESH_PCT)  / GAMING_LOSS_THRESH_PCT),
        4)

def _nongbr_sat(thr, mbr):
    if _nan(thr):
        return float("nan")
    expected = min(mbr, INITIAL_MBR_DL_MBPS)
    return round(min(1.0, thr / expected), 4) if expected > 0 else 1.0


# ── Loaders ────────────────────────────────────────────────────────────────────

def load_experiment_start(round_dir: Path, round_name: str) -> int:
    ref = round_dir / "experiment_start_unix.txt"
    if ref.exists():
        return int(ref.read_text().strip())
    print("  [WARN] experiment_start_unix.txt not found — falling back to iperf3 timestamp")
    for jf in sorted((round_dir / f"{round_name}_iperf-logs").glob("*nongbr*.json")):
        try:
            with open(jf) as f:
                return int(json.load(f)["start"]["timestamp"]["timesecs"])
        except Exception:
            continue
    raise RuntimeError("Cannot determine experiment start time")


def load_rtt_per_second(per_sec_csv: Path, raw_csv: Path, flow: str) -> pd.DataFrame:
    """
    Load per-second RTT summary and compute per-second jitter from raw CSV.
    Jitter = std-dev of RTT within each second (inter-packet delay variation proxy).
    """
    empty = pd.DataFrame(columns=["rel_second",
        f"{flow}_rtt_avg_ms", f"{flow}_rtt_p99_ms",
        f"{flow}_loss_pct",   f"{flow}_jitter_ms"])

    if not per_sec_csv.exists():
        print(f"  [WARN] {per_sec_csv.name} not found — skipping {flow}")
        return empty

    df = pd.read_csv(per_sec_csv).rename(columns={
        "second":     "rel_second",
        "avg_rtt_ms": f"{flow}_rtt_avg_ms",
        "max_rtt_ms": f"{flow}_rtt_p99_ms",
        "loss_pct":   f"{flow}_loss_pct",
    })

    jitter_col = f"{flow}_jitter_ms"
    if raw_csv.exists():
        raw = pd.read_csv(raw_csv)
        if {"send_time_ns", "rtt_ms"}.issubset(raw.columns):
            t0_ns = raw["send_time_ns"].min()
            raw["rel_second"] = ((raw["send_time_ns"] - t0_ns) / 1e9).astype(int)
            jitter = (raw[raw["status"] == "ok"]
                      .groupby("rel_second")["rtt_ms"].std()
                      .reset_index().rename(columns={"rtt_ms": jitter_col}))
            df = df.merge(jitter, on="rel_second", how="left")
        else:
            df[jitter_col] = float("nan")
    else:
        df[jitter_col] = float("nan")

    cols = ["rel_second",
            f"{flow}_rtt_avg_ms", f"{flow}_rtt_p99_ms",
            f"{flow}_loss_pct",   jitter_col]
    return df[[c for c in cols if c in df.columns]]


def load_nongbr_iperf(iperf_dir: Path, t0_unix: int) -> pd.DataFrame:
    """
    Load per-UE iperf3 JSON files. Per second, aggregate across all UEs:
      nongbr_throughput_mbps  total received throughput (sum)
      nongbr_jitter_ms        mean per-UE jitter
      nongbr_loss_pct         mean per-UE packet loss
      nongbr_active_ue_cnt    UEs reporting this second
      nongbr_thr_std_mbps     per-UE throughput std-dev (fairness)
      nongbr_thr_min_mbps     min per-UE throughput (starvation)
    """
    empty = pd.DataFrame(columns=["rel_second", "nongbr_throughput_mbps",
        "nongbr_jitter_ms", "nongbr_loss_pct", "nongbr_active_ue_cnt",
        "nongbr_thr_std_mbps", "nongbr_thr_min_mbps"])

    json_files = sorted(iperf_dir.glob("*nongbr*.json"))
    if not json_files:
        print("  [WARN] No nongbr iperf3 JSON files found")
        return empty

    records = []
    for jf in json_files:
        try:
            with open(jf) as f:
                data = json.load(f)
            offset = int(round(data["start"]["timestamp"]["timesecs"] - t0_unix))
        except (json.JSONDecodeError, KeyError, OSError) as e:
            print(f"  [WARN] skipping malformed iperf3 JSON {jf.name}: {e}")
            continue
        for iv in data.get("intervals", []):
            s = iv["sum"]
            records.append({
                "rel_second": offset + int(s["start"]),
                "ue_id":      jf.stem,
                "mbps":       s["bits_per_second"] / 1e6,
                "jitter_ms":  s.get("jitter_ms", float("nan")),
                "loss_pct":   s.get("lost_percent", 0.0),
            })

    if not records:
        return empty

    df  = pd.DataFrame(records)
    agg = df.groupby("rel_second").agg(
        nongbr_throughput_mbps=("mbps",     "sum"),
        nongbr_jitter_ms      =("jitter_ms","mean"),
        nongbr_loss_pct       =("loss_pct", "mean"),
        nongbr_active_ue_cnt  =("ue_id",    "nunique"),
        nongbr_thr_std_mbps   =("mbps",     "std"),
        nongbr_thr_min_mbps   =("mbps",     "min"),
    ).reset_index()
    agg["nongbr_throughput_mbps"] = agg["nongbr_throughput_mbps"].round(3)
    agg["nongbr_jitter_ms"]       = agg["nongbr_jitter_ms"].round(4)
    agg["nongbr_thr_std_mbps"]    = agg["nongbr_thr_std_mbps"].round(4)
    agg["nongbr_thr_min_mbps"]    = agg["nongbr_thr_min_mbps"].round(3)
    return agg


def load_class_throughput(iperf_dir: Path, t0_unix: int, label: str, flow: str) -> pd.DataFrame:
    """
    Per-second total throughput for one traffic class, summed across all UEs of
    that class, from the per-UE iperf3 JSON files (e.g. *voice*.json, *gaming*.json).
    Used to give voice/gaming flows a throughput column in the per-flow dataset.

    Returns columns: rel_second, {flow}_throughput_mbps
    """
    col   = f"{flow}_throughput_mbps"
    empty = pd.DataFrame(columns=["rel_second", col])

    files = sorted(iperf_dir.glob(f"*{label}*.json"))
    if not files:
        return empty

    records = []
    for jf in files:
        try:
            with open(jf) as f:
                data = json.load(f)
            offset = int(round(data["start"]["timestamp"]["timesecs"] - t0_unix))
        except (json.JSONDecodeError, KeyError, OSError) as e:
            print(f"  [WARN] skipping malformed iperf3 JSON {jf.name}: {e}")
            continue
        for iv in data.get("intervals", []):
            s = iv["sum"]
            records.append({
                "rel_second": offset + int(s["start"]),
                "mbps":       s["bits_per_second"] / 1e6,
            })

    if not records:
        return empty

    agg = (pd.DataFrame(records)
           .groupby("rel_second")["mbps"].sum()
           .reset_index().rename(columns={"mbps": col}))
    agg[col] = agg[col].round(3)
    return agg


def load_pcf_actions(log_path: Path, t0_unix: int) -> pd.DataFrame:
    """
    Parse pcf_actions.log — one row per policy change sent to SMF.
    Timestamps in the log are UTC.
    """
    pat  = re.compile(
        r"\[PCF\]\[Congestion\] change sent to SMF at "
        r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) with reduction rate ([\d.]+)")
    rows = []
    try:
        with open(log_path) as f:
            for line in f:
                m = pat.search(line)
                if not m:
                    continue
                dt   = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
                rate = float(m.group(2))
                rows.append({
                    "rel_second":      int(round(dt.timestamp() - t0_unix)),
                    "wall_clock_utc":  m.group(1),
                    "reduction_rate":  rate,
                    "new_mbr_dl_mbps": round(INITIAL_MBR_DL_MBPS * rate, 3),
                })
    except FileNotFoundError:
        print(f"  [WARN] {log_path.name} not found")
    if not rows:
        return pd.DataFrame(columns=["rel_second", "wall_clock_utc",
                                     "reduction_rate", "new_mbr_dl_mbps"])
    return pd.DataFrame(rows)


def load_pcf_congestion_events(log_path: Path, t0_unix: int) -> pd.DataFrame:
    """
    Parse pcf_congestion_events.log — one row per NWDAF notification cycle.
    The log has one line per active PDU session per cycle; we deduplicate by
    (timestamp, new_level) to get one row per cycle.

    Columns:
      rel_second            seconds since T=0
      congestion_level      NWDAF congestion score for this cycle (0–100)
      prev_congestion_level score from the previous cycle
      new_reduction         MBR reduction rate decided this cycle
      improvement_count     consecutive cycles where congestion improved
      recovery_enabled      whether PCF recovery mode is active
    """
    state_pat = re.compile(
        r"(\d{2}/\d{2} \d{2}:\d{2}:\d{2}\.\d+).*"
        r"psi=\d+ prev_level=(-?\d+) prev_reduction=([\d.]+) "
        r"new_level=(-?\d+) new_reduction=([\d.]+) "
        r"improvement_count=(\d+) recovery_enabled=(\w+)")

    seen = {}   # key=(rel_second, new_level) → row; keeps first occurrence
    try:
        with open(log_path) as f:
            for line in f:
                m = state_pat.search(line)
                if not m:
                    continue
                unix_ts  = parse_log_ts(m.group(1), t0_unix)
                rel_sec  = int(round(unix_ts - t0_unix))
                new_lvl  = int(m.group(4))
                key      = (rel_sec, new_lvl)
                if key not in seen:
                    seen[key] = {
                        "rel_second":            rel_sec,
                        "congestion_level":      new_lvl,
                        "prev_congestion_level": int(m.group(2)),
                        "new_reduction":         float(m.group(5)),
                        "improvement_count":     int(m.group(6)),
                        "recovery_enabled":      int(m.group(7) == "true"),
                    }
    except FileNotFoundError:
        print(f"  [WARN] {log_path.name} not found")

    if not seen:
        return pd.DataFrame(columns=["rel_second", "congestion_level",
            "prev_congestion_level", "new_reduction",
            "improvement_count", "recovery_enabled"])
    return pd.DataFrame(seen.values()).sort_values("rel_second").reset_index(drop=True)


def load_upf_qer_updates(log_path: Path, t0_unix: int) -> pd.DataFrame:
    """
    Parse upf_qer_updates.log — one row per QER update batch.
    The log has one line per QFI per session per update; we deduplicate by
    (rel_second, QFI) to get one row per second containing all three QFIs.

    Columns:
      rel_second        seconds since T=0
      voice_mbr_dl_bps  QFI=2 MBR DL pushed to data plane (bps)
      gaming_mbr_dl_bps QFI=3 MBR DL pushed to data plane (bps)
      nongbr_mbr_dl_bps_actual  QFI=1 MBR DL (cross-check against PCF log)
    """
    pat = re.compile(
        r"(\d{2}/\d{2} \d{2}:\d{2}:\d{2}\.\d+).*"
        r"\[QER\]\[UPDATE\] id=\d+ QFI=(\d+) "
        r"MBR\(UL/DL\)=\((\d+)/(\d+)\)")

    seen = {}   # (rel_second, qfi) → (mbr_ul, mbr_dl)
    try:
        with open(log_path) as f:
            for line in f:
                m = pat.search(line)
                if not m:
                    continue
                unix_ts = parse_log_ts(m.group(1), t0_unix)
                rel_sec = int(round(unix_ts - t0_unix))
                qfi     = int(m.group(2))
                mbr_dl  = int(m.group(4))
                key     = (rel_sec, qfi)
                if key not in seen:
                    seen[key] = (rel_sec, qfi, mbr_dl)
    except FileNotFoundError:
        print(f"  [WARN] {log_path.name} not found")

    if not seen:
        return pd.DataFrame(columns=["rel_second",
            "voice_mbr_dl_bps", "gaming_mbr_dl_bps", "nongbr_mbr_dl_bps_actual"])

    rows = {}   # rel_second → {voice, gaming, nongbr}
    for (rel_sec, qfi, mbr_dl) in seen.values():
        r = rows.setdefault(rel_sec, {"rel_second": rel_sec})
        if qfi == 1:
            r["nongbr_mbr_dl_bps_actual"] = mbr_dl
        elif qfi == 2:
            r["voice_mbr_dl_bps"] = mbr_dl
        elif qfi == 3:
            r["gaming_mbr_dl_bps"] = mbr_dl

    return pd.DataFrame(rows.values()).sort_values("rel_second").reset_index(drop=True)


def load_phase_labels(iperf_log: Path, t0_unix: int) -> dict:
    """
    Parse iperf.log for phase start events.
    Returns {rel_second: phase_name}.
    """
    if not iperf_log.exists():
        return {}
    t0_dt   = datetime.fromtimestamp(t0_unix, tz=timezone.utc)
    phases  = {}
    pat     = re.compile(r"Launching phase '([^']+)' at (\d{2}:\d{2}:\d{2})")
    with open(iperf_log) as f:
        for line in f:
            m = pat.search(line)
            if not m:
                continue
            h, mi, s  = map(int, m.group(2).split(":"))
            phase_dt  = t0_dt.replace(hour=h, minute=mi, second=s, microsecond=0)
            phases[int(round(phase_dt.timestamp() - t0_unix))] = m.group(1)
    return phases


# ── Format 1: Timeseries ───────────────────────────────────────────────────────

def build_timeseries(voice, gaming, nongbr, pcf_actions,
                     congestion, qer_updates, phase_labels, t0_unix) -> pd.DataFrame:
    max_sec = int(max(
        voice["rel_second"].max()  if not voice.empty  else 0,
        gaming["rel_second"].max() if not gaming.empty else 0,
        nongbr["rel_second"].max() if not nongbr.empty else 0,
    ))

    ts = pd.DataFrame({"rel_second": range(max_sec + 1)})
    ts["timestamp_utc"] = ts["rel_second"].apply(
        lambda s: datetime.fromtimestamp(t0_unix + s, tz=timezone.utc)
                          .strftime("%Y-%m-%d %H:%M:%S"))

    ts = ts.merge(voice,  on="rel_second", how="left")
    ts = ts.merge(gaming, on="rel_second", how="left")
    ts = ts.merge(nongbr, on="rel_second", how="left")

    # ── PCF MBR state (carries forward) ───────────────────────────────────────
    ts["nongbr_mbr_dl_mbps"]       = INITIAL_MBR_DL_MBPS
    ts["nongbr_mbr_ul_mbps"]       = INITIAL_MBR_UL_MBPS
    ts["pcf_action_reduction_rate"] = float("nan")
    ts["pcf_action_mbr_dl_mbps"]   = float("nan")
    for _, a in pcf_actions.iterrows():
        sec = int(a["rel_second"])
        ts.loc[ts["rel_second"] >= sec, "nongbr_mbr_dl_mbps"]  = a["new_mbr_dl_mbps"]
        ts.loc[ts["rel_second"] >= sec, "nongbr_mbr_ul_mbps"]  = a["new_mbr_dl_mbps"]
        ts.loc[ts["rel_second"] == sec, "pcf_action_reduction_rate"] = a["reduction_rate"]
        ts.loc[ts["rel_second"] == sec, "pcf_action_mbr_dl_mbps"]   = a["new_mbr_dl_mbps"]

    # ── Data-plane MBR per QFI (carries forward between QER updates) ──────────
    ts["voice_mbr_dl_bps"]          = float("nan")
    ts["gaming_mbr_dl_bps"]         = float("nan")
    ts["nongbr_mbr_dl_bps_actual"]  = float("nan")
    if not qer_updates.empty:
        for _, u in qer_updates.iterrows():
            sec = int(u["rel_second"])
            for col in ["voice_mbr_dl_bps", "gaming_mbr_dl_bps", "nongbr_mbr_dl_bps_actual"]:
                if col in u and not (isinstance(u[col], float) and math.isnan(u[col])):
                    ts.loc[ts["rel_second"] >= sec, col] = u[col]

    # ── NWDAF congestion state (carries forward between 5 s cycles) ───────────
    ts["congestion_level"]      = float("nan")
    ts["prev_congestion_level"] = float("nan")
    ts["improvement_count"]     = float("nan")
    ts["recovery_enabled"]      = float("nan")
    if not congestion.empty:
        for _, c in congestion.iterrows():
            sec = int(c["rel_second"])
            ts.loc[ts["rel_second"] >= sec, "congestion_level"]      = c["congestion_level"]
            ts.loc[ts["rel_second"] >= sec, "prev_congestion_level"] = c["prev_congestion_level"]
            ts.loc[ts["rel_second"] >= sec, "improvement_count"]     = c["improvement_count"]
            ts.loc[ts["rel_second"] >= sec, "recovery_enabled"]      = c["recovery_enabled"]

    # ── Temporal features ─────────────────────────────────────────────────────
    action_secs = sorted(pcf_actions["rel_second"].tolist()) if not pcf_actions.empty else []
    ts["seconds_since_action"] = ts["rel_second"].map(
        lambda s: (s - max((x for x in action_secs if x <= s), default=None))
                  if any(x <= s for x in action_secs) else -1)
    ts["action_index"] = ts["rel_second"].map(
        lambda s: sum(1 for x in action_secs if x <= s))

    # ── Experiment phase ───────────────────────────────────────────────────────
    if phase_labels:
        sorted_phases = sorted(phase_labels.items())
        def _phase(s):
            cur = "pre_experiment"
            for ps, pn in sorted_phases:
                if s >= ps:
                    cur = pn
                else:
                    break
            return cur
        ts["experiment_phase"] = ts["rel_second"].map(_phase)
    else:
        ts["experiment_phase"] = "unknown"

    # ── Derived metrics ────────────────────────────────────────────────────────
    if "voice_rtt_avg_ms" in ts.columns and "voice_jitter_ms" in ts.columns:
        ts["voice_mos"] = ts.apply(lambda r: mos_from_voice(
            r["voice_rtt_avg_ms"], r["voice_jitter_ms"],
            r.get("voice_loss_pct", 0.0)), axis=1)

    def _flag(r, rtt_col, jitter_col, loss_col, rtt_t, jitter_t, loss_t):
        try:
            return int(r[rtt_col] < rtt_t and
                       r.get(jitter_col, 0.0) < jitter_t and
                       r[loss_col] < loss_t)
        except (TypeError, KeyError):
            return float("nan")

    if "voice_rtt_avg_ms"  in ts.columns:
        ts["voice_sla_ok"]  = ts.apply(lambda r: _flag(r,
            "voice_rtt_avg_ms",  "voice_jitter_ms",  "voice_loss_pct",
            VOICE_RTT_THRESH_MS,  VOICE_JITTER_THRESH_MS,  VOICE_LOSS_THRESH_PCT), axis=1)
    if "gaming_rtt_avg_ms" in ts.columns:
        ts["gaming_sla_ok"] = ts.apply(lambda r: _flag(r,
            "gaming_rtt_avg_ms", "gaming_jitter_ms", "gaming_loss_pct",
            GAMING_RTT_THRESH_MS, GAMING_JITTER_THRESH_MS, GAMING_LOSS_THRESH_PCT), axis=1)
    if "nongbr_throughput_mbps" in ts.columns:
        ts["nongbr_floor_ok"] = ts["nongbr_throughput_mbps"].apply(
            lambda x: int(x >= NONGBR_FLOOR_MBPS) if not _nan(x) else float("nan"))

    def _reward(r):
        vs = _voice_sat( r.get("voice_rtt_avg_ms",  float("nan")),
                         r.get("voice_jitter_ms",   float("nan")),
                         r.get("voice_loss_pct",    float("nan")))
        gs = _gaming_sat(r.get("gaming_rtt_avg_ms", float("nan")),
                         r.get("gaming_jitter_ms",  float("nan")),
                         r.get("gaming_loss_pct",   float("nan")))
        ns = _nongbr_sat(r.get("nongbr_throughput_mbps", float("nan")),
                         r.get("nongbr_mbr_dl_mbps", INITIAL_MBR_DL_MBPS))
        parts = [(w, s) for w, s in [(W_VOICE,vs),(W_GAMING,gs),(W_NONGBR,ns)]
                 if not _nan(s)]
        if not parts:
            return float("nan")
        tw = sum(w for w, _ in parts)
        return round(sum(w*s for w,s in parts) / tw, 4)

    ts["reward"] = ts.apply(_reward, axis=1)

    # ── Column order ───────────────────────────────────────────────────────────
    ordered = [
        "timestamp_utc", "rel_second", "experiment_phase",
        "voice_rtt_avg_ms", "voice_rtt_p99_ms", "voice_jitter_ms",
        "voice_loss_pct", "voice_mos", "voice_sla_ok",
        "gaming_rtt_avg_ms", "gaming_rtt_p99_ms", "gaming_jitter_ms",
        "gaming_loss_pct", "gaming_sla_ok",
        "nongbr_throughput_mbps", "nongbr_jitter_ms", "nongbr_loss_pct",
        "nongbr_active_ue_cnt", "nongbr_thr_std_mbps", "nongbr_thr_min_mbps",
        "nongbr_floor_ok",
        "nongbr_mbr_dl_mbps", "nongbr_mbr_ul_mbps",
        "voice_mbr_dl_bps", "gaming_mbr_dl_bps", "nongbr_mbr_dl_bps_actual",
        "pcf_action_reduction_rate", "pcf_action_mbr_dl_mbps",
        "congestion_level", "prev_congestion_level",
        "improvement_count", "recovery_enabled",
        "seconds_since_action", "action_index",
        "reward",
    ]
    return ts[[c for c in ordered if c in ts.columns]]


# ── Format 2: Transition tuples ────────────────────────────────────────────────

def build_transitions(ts: pd.DataFrame, pcf_actions: pd.DataFrame) -> pd.DataFrame:
    """
    One (state_before, action, state_after) row per PCF policy change.
    state_before = mean of PRE_WINDOW_S seconds immediately before the action.
    state_after  = mean of POST_WINDOW_S seconds starting POST_OFFSET_S after the action.
    """
    state_metrics = [
        "voice_rtt_avg_ms", "voice_rtt_p99_ms", "voice_jitter_ms",
        "voice_loss_pct", "voice_mos",
        "gaming_rtt_avg_ms", "gaming_rtt_p99_ms", "gaming_jitter_ms",
        "gaming_loss_pct",
        "nongbr_throughput_mbps", "nongbr_jitter_ms", "nongbr_loss_pct",
        "nongbr_active_ue_cnt", "nongbr_thr_std_mbps", "nongbr_thr_min_mbps",
        "congestion_level", "improvement_count",
        "reward",
    ]
    available = [m for m in state_metrics if m in ts.columns]
    rows = []

    for i, (_, a) in enumerate(pcf_actions.iterrows()):
        sec  = int(a["rel_second"])
        pre  = ts[(ts["rel_second"] >= sec - PRE_WINDOW_S) & (ts["rel_second"] < sec)]
        post = ts[(ts["rel_second"] >= sec + POST_OFFSET_S) &
                  (ts["rel_second"] <  sec + POST_OFFSET_S + POST_WINDOW_S)]

        if pre.empty or post.empty:
            print(f"  [WARN] Insufficient window around action at rel_second={sec} — skipping")
            continue

        row = {
            "action_timestamp_utc":   a["wall_clock_utc"],
            "action_rel_second":      sec,
            "action_index":           i + 1,
            "reduction_rate":         a["reduction_rate"],
            "new_mbr_dl_mbps":        a["new_mbr_dl_mbps"],
            "pre_nongbr_mbr_dl_mbps": (pre["nongbr_mbr_dl_mbps"].iloc[-1]
                                       if "nongbr_mbr_dl_mbps" in pre.columns
                                       else INITIAL_MBR_DL_MBPS),
        }
        for m in available:
            row[f"pre_{m}"]  = round(pre[m].mean(),  4)
            row[f"post_{m}"] = round(post[m].mean(), 4)
        if "pre_reward" in row and "post_reward" in row:
            row["delta_reward"] = round(row["post_reward"] - row["pre_reward"], 4)
        rows.append(row)

    return pd.DataFrame(rows)


# ── Format 3: Per-flow (per-QFI) long timeseries ───────────────────────────────

# Unified metric → source-column mapping for each flow. None means "not measured
# for this flow" (column emitted as NaN so every flow shares one schema).
_FLOW_COLS = {
    "voice": {
        "throughput_mbps": "voice_throughput_mbps",
        "rtt_avg_ms":      "voice_rtt_avg_ms",
        "rtt_p99_ms":      "voice_rtt_p99_ms",
        "jitter_ms":       "voice_jitter_ms",
        "loss_pct":        "voice_loss_pct",
        "mos":             "voice_mos",
        "mbr_dl_bps":      "voice_mbr_dl_bps",
        "sla_ok":          "voice_sla_ok",
    },
    "gaming": {
        "throughput_mbps": "gaming_throughput_mbps",
        "rtt_avg_ms":      "gaming_rtt_avg_ms",
        "rtt_p99_ms":      "gaming_rtt_p99_ms",
        "jitter_ms":       "gaming_jitter_ms",
        "loss_pct":        "gaming_loss_pct",
        "mos":             None,
        "mbr_dl_bps":      "gaming_mbr_dl_bps",
        "sla_ok":          "gaming_sla_ok",
    },
    "nongbr": {
        "throughput_mbps": "nongbr_throughput_mbps",
        "rtt_avg_ms":      "nongbr_rtt_avg_ms",   # only present if a nongbr probe ran
        "rtt_p99_ms":      "nongbr_rtt_p99_ms",
        "jitter_ms":       "nongbr_jitter_ms",
        "loss_pct":        "nongbr_loss_pct",
        "mos":             None,
        "mbr_dl_bps":      "nongbr_mbr_dl_bps_actual",
        "sla_ok":          "nongbr_floor_ok",
    },
}

_SHARED_COLS = [
    "timestamp_utc", "rel_second", "experiment_phase",
    "congestion_level", "prev_congestion_level",
    "improvement_count", "recovery_enabled",
    "pcf_action_reduction_rate", "pcf_action_mbr_dl_mbps",
    "seconds_since_action", "action_index",
]

# nongbr-only fairness/diagnostic columns (NaN for GBR flows)
_NONGBR_EXTRA = ["nongbr_active_ue_cnt", "nongbr_thr_std_mbps", "nongbr_thr_min_mbps"]


def build_perflow_timeseries(ts: pd.DataFrame) -> pd.DataFrame:
    """
    Reshape the wide per-second timeseries into a long per-flow (per-QFI) table:
    one row per (rel_second, flow). Every flow shares one schema, so voice,
    gaming and non-GBR are directly comparable / stackable for the RL agent.

    Per-flow SLA satisfaction reuses the same helpers as the global reward. The
    wide `reward` is the weight-normalised mean of the per-flow contributions
    over the flows active that second:
        reward = Σ reward_contribution / Σ reward_weight   (non-NaN flows only)
    so the per-flow table is consistent with the existing global reward.
    """
    n = len(ts)

    def col(name):
        return ts[name] if name in ts.columns else pd.Series([float("nan")] * n)

    frames = []
    for flow, spec in FLOW_SPEC.items():
        m = _FLOW_COLS[flow]
        sub = pd.DataFrame({c: col(c) for c in _SHARED_COLS})
        sub.insert(2, "flow", flow)
        sub.insert(3, "qfi",  spec["qfi"])

        for unified, src in m.items():
            sub[unified] = col(src) if src is not None else pd.Series([float("nan")] * n)

        sub["mbr_dl_mbps"] = sub["mbr_dl_bps"] / 1e6

        # nongbr-only diagnostics
        for c in _NONGBR_EXTRA:
            sub[c] = col(c) if flow == "nongbr" else pd.Series([float("nan")] * n)

        # ── Per-flow SLA satisfaction + reward contribution ──────────────────
        if flow == "voice":
            sat = sub.apply(lambda r: _voice_sat(
                r["rtt_avg_ms"], r["jitter_ms"], r["loss_pct"]), axis=1)
        elif flow == "gaming":
            sat = sub.apply(lambda r: _gaming_sat(
                r["rtt_avg_ms"], r["jitter_ms"], r["loss_pct"]), axis=1)
        else:  # nongbr — satisfaction vs the current non-GBR MBR cap
            nongbr_mbr_mbps = col("nongbr_mbr_dl_mbps")
            sat = pd.Series([
                _nongbr_sat(t, mbr if not _nan(mbr) else INITIAL_MBR_DL_MBPS)
                for t, mbr in zip(sub["throughput_mbps"], nongbr_mbr_mbps)
            ])

        sub["sla_sat"]            = sat
        sub["reward_weight"]      = spec["weight"]
        sub["reward_contribution"] = (spec["weight"] * sat).round(4)
        frames.append(sub)

    long = pd.concat(frames, ignore_index=True)

    ordered = (
        ["timestamp_utc", "rel_second", "experiment_phase", "flow", "qfi"]
        + ["throughput_mbps", "rtt_avg_ms", "rtt_p99_ms", "jitter_ms",
           "loss_pct", "mos"]
        + ["mbr_dl_bps", "mbr_dl_mbps", "sla_ok", "sla_sat",
           "reward_weight", "reward_contribution"]
        + _NONGBR_EXTRA
        + ["congestion_level", "prev_congestion_level",
           "improvement_count", "recovery_enabled",
           "pcf_action_reduction_rate", "pcf_action_mbr_dl_mbps",
           "seconds_since_action", "action_index"]
    )
    long = long[[c for c in ordered if c in long.columns]]
    return long.sort_values(["rel_second", "qfi"]).reset_index(drop=True)


# ── Per-round entry point ──────────────────────────────────────────────────────

def process_round(round_dir_str: str):
    round_dir  = Path(round_dir_str)
    round_name = round_dir.name
    print(f"\nProcessing {round_name} in {round_dir.parent.name}/")

    t0_unix = load_experiment_start(round_dir, round_name)
    print(f"  T=0 (UTC): {datetime.fromtimestamp(t0_unix, tz=timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}")

    voice  = load_rtt_per_second(
        round_dir / f"{round_name}_voice_rtt_per_second.csv",
        round_dir / f"{round_name}_voice_rtt.csv", "voice")
    gaming = load_rtt_per_second(
        round_dir / f"{round_name}_gaming_rtt_per_second.csv",
        round_dir / f"{round_name}_gaming_rtt.csv", "gaming")
    nongbr      = load_nongbr_iperf(round_dir / f"{round_name}_iperf-logs", t0_unix)
    pcf         = load_pcf_actions(round_dir / f"{round_name}_pcf_actions.log", t0_unix)
    congestion  = load_pcf_congestion_events(
                    round_dir / f"{round_name}_pcf_congestion_events.log", t0_unix)
    qer_updates = load_upf_qer_updates(
                    round_dir / f"{round_name}_upf_qer_updates.log", t0_unix)
    phase_labels = load_phase_labels(round_dir / f"{round_name}_iperf.log", t0_unix)

    # Per-flow extras: voice/gaming throughput (from iperf3 JSON, previously
    # unused) and an optional non-GBR latency probe (present only if collection
    # ran a nongbr sender — see run-end2end-iperf.sh). These feed the per-flow
    # (per-QFI) dataset; the wide timeseries is unaffected.
    iperf_dir   = round_dir / f"{round_name}_iperf-logs"
    voice_thr   = load_class_throughput(iperf_dir, t0_unix, "voice",  "voice")
    gaming_thr  = load_class_throughput(iperf_dir, t0_unix, "gaming", "gaming")
    nongbr_rtt  = load_rtt_per_second(
        round_dir / f"{round_name}_nongbr_rtt_per_second.csv",
        round_dir / f"{round_name}_nongbr_rtt.csv", "nongbr")
    # Keep only the probe's RTT columns; jitter/loss for nongbr come from iperf3.
    nongbr_rtt  = nongbr_rtt[[c for c in
                  ["rel_second", "nongbr_rtt_avg_ms", "nongbr_rtt_p99_ms"]
                  if c in nongbr_rtt.columns]]

    print(f"  Voice rows:          {len(voice)}")
    print(f"  Gaming rows:         {len(gaming)}")
    print(f"  Nongbr rows:         {len(nongbr)}")
    print(f"  PCF actions:         {len(pcf)}")
    print(f"  Congestion cycles:   {len(congestion)}")
    print(f"  QER update batches:  {len(qer_updates)}")
    print(f"  Phase labels:        {phase_labels}")

    ts          = build_timeseries(voice, gaming, nongbr, pcf,
                                   congestion, qer_updates, phase_labels, t0_unix)
    transitions = build_transitions(ts, pcf)

    # Attach per-flow extras to the wide frame, then reshape to long per-QFI.
    for extra in (voice_thr, gaming_thr, nongbr_rtt):
        if not extra.empty:
            ts = ts.merge(extra, on="rel_second", how="left")
    perflow = build_perflow_timeseries(ts)

    ts.to_csv(round_dir / f"{round_name}_dataset_timeseries.csv",  index=False)
    transitions.to_csv(round_dir / f"{round_name}_dataset_transitions.csv", index=False)
    perflow.to_csv(round_dir / f"{round_name}_dataset_perflow_timeseries.csv", index=False)

    print(f"  Saved timeseries:   {round_name}_dataset_timeseries.csv  "
          f"({len(ts)} rows, {len(ts.columns)} cols)")
    print(f"  Saved transitions:  {round_name}_dataset_transitions.csv  "
          f"({len(transitions)} rows)")
    print(f"  Saved per-flow:     {round_name}_dataset_perflow_timeseries.csv  "
          f"({len(perflow)} rows, {len(perflow.columns)} cols)")
    return ts, transitions, perflow


# ── Combine all rounds ─────────────────────────────────────────────────────────

def combine_rounds(out_dir_str: str):
    """
    Concatenate timeseries and transitions from all processed rounds.
    Adds a round_id column. Saves full_dataset_*.csv in out_dir.
    """
    out_dir = Path(out_dir_str)
    ts_files = sorted(out_dir.glob("*/round_*_dataset_timeseries.csv"))
    tr_files = sorted(out_dir.glob("*/round_*_dataset_transitions.csv"))
    pf_files = sorted(out_dir.glob("*/round_*_dataset_perflow_timeseries.csv"))

    if not ts_files:
        print(f"[ERROR] No *_dataset_timeseries.csv files found under {out_dir}")
        sys.exit(1)

    ts_frames, tr_frames, pf_frames = [], [], []

    for f in ts_files:
        round_id = f.parent.name   # e.g. "round_1"
        df = pd.read_csv(f)
        df.insert(0, "round_id", round_id)
        ts_frames.append(df)
        print(f"  + {f.relative_to(out_dir)}  ({len(df)} rows)")

    for f in tr_files:
        if f.stat().st_size <= 1:
            continue
        round_id = f.parent.name
        df = pd.read_csv(f)
        if df.empty:
            continue
        df.insert(0, "round_id", round_id)
        tr_frames.append(df)

    for f in pf_files:
        round_id = f.parent.name
        df = pd.read_csv(f)
        df.insert(0, "round_id", round_id)
        pf_frames.append(df)

    full_ts = pd.concat(ts_frames, ignore_index=True)
    full_tr = pd.concat(tr_frames, ignore_index=True) if tr_frames else pd.DataFrame()
    full_pf = pd.concat(pf_frames, ignore_index=True) if pf_frames else pd.DataFrame()

    ts_out = out_dir / "full_dataset_timeseries.csv"
    tr_out = out_dir / "full_dataset_transitions.csv"
    pf_out = out_dir / "full_dataset_perflow_timeseries.csv"

    full_ts.to_csv(ts_out, index=False)
    full_tr.to_csv(tr_out, index=False)
    if not full_pf.empty:
        full_pf.to_csv(pf_out, index=False)

    print(f"\nFull timeseries:   {ts_out}  ({len(full_ts)} rows, {len(full_ts.columns)} cols)")
    print(f"Full transitions:  {tr_out}  ({len(full_tr)} rows)")
    if not full_pf.empty:
        print(f"Full per-flow:     {pf_out}  ({len(full_pf)} rows, {len(full_pf.columns)} cols)")


# ── CLI ────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python3 process_round.py <round_dir>")
        print("  python3 process_round.py combine <out_dir>")
        sys.exit(1)

    if sys.argv[1] == "combine":
        if len(sys.argv) < 3:
            print("Usage: python3 process_round.py combine <out_dir>")
            sys.exit(1)
        print(f"\nCombining rounds in {sys.argv[2]}/")
        combine_rounds(sys.argv[2])
    else:
        ts, tr, pf = process_round(sys.argv[1])
        pd.set_option("display.max_columns", None)
        pd.set_option("display.width", 200)
        print("\n── Wide timeseries columns ──")
        print(list(ts.columns))
        print("\n── Per-flow (per-QFI) columns ──")
        print(list(pf.columns))
        print("\n── Per-flow preview (first second, all flows) ──")
        print(pf.head(3).to_string(index=False))
        if not tr.empty:
            print("\n── Transitions ──")
            print(tr.to_string(index=False))
        else:
            print("\n[INFO] No transitions — PCF did not act during this round")
