#!/usr/bin/env python3
"""
analyze_controllability.py — verdict for the controllability gate.

Reads one collected_data_controllability/ dir:
  experiment_start_unix.txt   t0
  cl_gaming_*.json            per-second gaming throughput/loss (the GBR flow)
  pcf_congestion.log          per-cycle non-GBR reduction_rate -> MBR timeline

Aligns gaming performance with the non-GBR MBR the PCF was applying, and reports
whether lowering the MBR improves gaming (the whole premise of RL-as-PCF).
"""
import sys, json, re
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import pandas as pd

INITIAL_MBR = 15.0

def t0_of(d: Path) -> int:
    return int((d / "experiment_start_unix.txt").read_text().strip())

def load_gaming(d: Path, t0: int) -> pd.DataFrame:
    rows = []
    for jf in sorted(d.glob("cl_gaming_*.json")):
        try:
            data = json.loads(jf.read_text())
            off = int(round(data["start"]["timestamp"]["timesecs"] - t0))
        except Exception:
            continue
        for iv in data.get("intervals", []):
            s = iv["sum"]
            rows.append({"rel_second": off + int(s["start"]),
                         "mbps": s["bits_per_second"] / 1e6,
                         "loss": s.get("lost_percent", 0.0)})
    if not rows:
        return pd.DataFrame(columns=["rel_second", "gaming_mbps", "gaming_loss"])
    df = pd.DataFrame(rows).groupby("rel_second").agg(
        gaming_mbps=("mbps", "sum"), gaming_loss=("loss", "mean")).reset_index()
    return df

def load_mbr(d: Path, t0: int, max_sec: int) -> pd.DataFrame:
    pat = re.compile(r"(\d{2}/\d{2} \d{2}:\d{2}:\d{2}\.\d+).*new_level=(-?\d+) new_reduction=([\d.]+)")
    year = datetime.fromtimestamp(t0, tz=timezone.utc).year
    seen = {}
    for line in (d / "pcf_congestion.log").read_text().splitlines() if (d/"pcf_congestion.log").exists() else []:
        m = pat.search(line)
        if not m:
            continue
        dt = datetime.strptime(f"{year}/{m.group(1)}", "%Y/%m/%d %H:%M:%S.%f").replace(tzinfo=timezone.utc)
        sec = int(round(dt.timestamp() - t0))
        seen[sec] = float(m.group(3))            # new_reduction (last wins per second)
    ts = pd.DataFrame({"rel_second": range(max_sec + 1)})
    ts["nongbr_mbr"] = INITIAL_MBR
    cur = INITIAL_MBR
    red = dict(sorted(seen.items()))
    for s in ts["rel_second"]:
        if s in red:
            cur = red[s] * INITIAL_MBR
        ts.loc[ts.rel_second == s, "nongbr_mbr"] = cur
    return ts

def main(dir_str: str):
    d = Path(dir_str); t0 = t0_of(d)
    g = load_gaming(d, t0)
    if g.empty:
        print("  [FAIL] no gaming throughput captured — load didn't flow."); return 2
    ts = load_mbr(d, t0, int(g["rel_second"].max()))
    df = g.merge(ts, on="rel_second", how="left").dropna()
    # only look at the congested window (where the PCF actually throttled)
    df = df[df["nongbr_mbr"] < INITIAL_MBR - 0.01]
    print(f"  seconds analysed (PCF throttling active): {len(df)}")
    if len(df) < 8 or df["nongbr_mbr"].nunique() < 3:
        print("  [INCONCLUSIVE] PCF didn't sweep enough MBR levels under load.")
        print(f"  MBR levels seen: {sorted(df['nongbr_mbr'].round(1).unique())}")
        return 1

    r_thr  = df[["nongbr_mbr", "gaming_mbps"]].corr().iloc[0, 1]
    r_loss = df[["nongbr_mbr", "gaming_loss"]].corr().iloc[0, 1]
    print(f"\n  corr(non-GBR MBR, gaming throughput) = {r_thr:+.2f}   (want NEGATIVE: less MBR -> more gaming)")
    print(f"  corr(non-GBR MBR, gaming loss)       = {r_loss:+.2f}   (want POSITIVE: less MBR -> less loss)")

    hi = df[df.nongbr_mbr >= df.nongbr_mbr.median()]
    lo = df[df.nongbr_mbr <  df.nongbr_mbr.median()]
    print(f"\n  {'MBR band':<18}{'gaming Mbps':>12}{'gaming loss%':>14}")
    print(f"  {'high MBR (more nonGBR)':<18}{hi['gaming_mbps'].mean():>12.2f}{hi['gaming_loss'].mean():>14.2f}")
    print(f"  {'low MBR (throttled)':<18}{lo['gaming_mbps'].mean():>12.2f}{lo['gaming_loss'].mean():>14.2f}")

    improved = (lo["gaming_mbps"].mean() > hi["gaming_mbps"].mean() + 0.3) or \
               (lo["gaming_loss"].mean() < hi["gaming_loss"].mean() - 1.0)
    print()
    if improved and (r_thr < -0.2 or r_loss > 0.2):
        print("  ✅ CONTROLLABLE — throttling non-GBR measurably helps the GBR flow.")
        print("     → the RL-as-PCF premise holds; proceed to patch the PCF.")
        return 0
    print("  ❌ NOT controllable — throttling non-GBR did NOT help gaming on this testbed.")
    print("     → fix GBR enforcement in the UPF scheduler before deploying any RL-PCF.")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "collected_data_controllability"))
