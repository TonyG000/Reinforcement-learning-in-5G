#!/usr/bin/env python3
"""
verify_nongbr_probe.py — confirm the non-GBR latency probe actually worked.

The non-GBR RTT probe (run-end2end-iperf.sh, NONGBR_RTT_PROBE=1) only returns
real round-trip times if the DN host echoes UDP packets on the probe port. If
the DN does NOT echo that port, every probe packet times out and the non-GBR
latency column is useless. This script checks one round's nongbr_rtt.csv and
prints a clear PASS / FAIL so you know whether to trust the data.

Usage:
  python3 scripts/verify_nongbr_probe.py <round_dir>
  python3 scripts/verify_nongbr_probe.py collected_data/round_1

Exit code: 0 = PASS (probe got real RTTs), 1 = FAIL / missing.
"""

import sys
import csv
from pathlib import Path


def main(round_dir_str: str) -> int:
    round_dir  = Path(round_dir_str)
    round_name = round_dir.name
    raw = round_dir / f"{round_name}_nongbr_rtt.csv"

    print(f"\nChecking non-GBR probe for {round_name}")
    print(f"  file: {raw}")

    if not raw.exists():
        print("  RESULT: FAIL — nongbr_rtt.csv not found.")
        print("  → The probe did not run. Re-run with NONGBR_RTT_PROBE=1 (now the")
        print("    default) and make sure the copy-back step succeeded.")
        return 1

    total = ok = timeout = 0
    rtts = []
    with open(raw) as f:
        for row in csv.DictReader(f):
            total += 1
            status = (row.get("status") or "").strip()
            if status == "ok":
                ok += 1
                try:
                    rtts.append(float(row["rtt_ms"]))
                except (ValueError, KeyError):
                    pass
            else:
                timeout += 1

    if total == 0:
        print("  RESULT: FAIL — file is empty (no probe packets recorded).")
        return 1

    ok_pct = 100.0 * ok / total
    print(f"  packets: {total}   ok: {ok} ({ok_pct:.1f}%)   timeout: {timeout}")
    if rtts:
        print(f"  rtt_ms: min={min(rtts):.3f}  avg={sum(rtts)/len(rtts):.3f}  max={max(rtts):.3f}")

    # PASS if a meaningful fraction of probes were echoed back with real RTTs.
    if ok >= 10 and ok_pct >= 5.0:
        print("  RESULT: PASS — the DN echoed port 6030; non-GBR latency is real.")
        print("  → process_round.py will populate nongbr rtt_avg_ms / rtt_p99_ms.")
        return 0

    print("  RESULT: FAIL — (almost) every probe timed out.")
    print("  → The DN at the probe destination is NOT echoing UDP port 6030.")
    print("    Non-GBR throughput is still fine; non-GBR latency cannot be")
    print("    measured this way until an echo responder listens on that port")
    print("    (same as whatever already echoes 16414/voice and 27031/gaming).")
    return 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python3 scripts/verify_nongbr_probe.py <round_dir>")
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
