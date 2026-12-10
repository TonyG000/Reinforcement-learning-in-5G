#!/usr/bin/env python3
"""
High-rate UDP probe for non-GBR traffic.
Sends at ~33 Mbps using batched sends every 10ms.
Measures per-second throughput and loss to show effect of policy actions.
"""

import socket
import struct
import time
import csv
import sys
import threading
from collections import OrderedDict

# ── CLI args ───────────────────────────────────────────────────────
DST_IP       = sys.argv[1] if len(sys.argv) > 1 else "129.97.168.127"
DST_PORT     = int(sys.argv[2])   if len(sys.argv) > 2 else 6030
DURATION     = int(sys.argv[3])   if len(sys.argv) > 3 else 60       # seconds
TARGET_MBPS  = float(sys.argv[4]) if len(sys.argv) > 4 else 33.0
TIMEOUT      = float(sys.argv[5]) if len(sys.argv) > 5 else 1.0
CSV_FILE     = sys.argv[6]        if len(sys.argv) > 6 else f"nongbr_rtt_{DST_IP}_{DST_PORT}.csv"
SRC_IP       = sys.argv[7]        if len(sys.argv) > 7 else "10.42.0.30"
PAYLOAD_SIZE = int(sys.argv[8])   if len(sys.argv) > 8 else 1400

# ── Derived constants ──────────────────────────────────────────────
SUMMARY_FILE   = CSV_FILE.replace(".csv", "_per_second.csv")
BURST_INTERVAL = 0.01   # 10ms between bursts
BURSTS_PER_SEC = int(1.0 / BURST_INTERVAL)  # 100

bits_per_pkt    = PAYLOAD_SIZE * 8
target_bps      = TARGET_MBPS * 1_000_000
pkts_per_sec    = target_bps / bits_per_pkt
PKTS_PER_BURST  = max(1, int(pkts_per_sec / BURSTS_PER_SEC))
TOTAL_BURSTS    = DURATION * BURSTS_PER_SEC
TOTAL_PKTS      = TOTAL_BURSTS * PKTS_PER_BURST

actual_mbps = (PKTS_PER_BURST * BURSTS_PER_SEC * bits_per_pkt) / 1_000_000

# ── Packet format ──────────────────────────────────────────────────
PKT_FMT     = "!IQ"                          # seq (4B) + send_time_ns (8B)
HEADER_SIZE = struct.calcsize(PKT_FMT)       # 12 bytes
PADDING     = b'\x00' * (PAYLOAD_SIZE - HEADER_SIZE)

# ── Shared state ───────────────────────────────────────────────────
pending      = OrderedDict()
pending_lock = threading.Lock()

results      = []
results_lock = threading.Lock()

send_done    = threading.Event()

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
sock.bind((SRC_IP, DST_PORT))


# ── Sender thread ─────────────────────────────────────────────────
def sender():
    print(f"Non-GBR probe -> {DST_IP}:{DST_PORT}")
    print(f"target={TARGET_MBPS} Mbps  actual={actual_mbps:.1f} Mbps")
    print(f"payload={PAYLOAD_SIZE}B  pkts/burst={PKTS_PER_BURST}  bursts/s={BURSTS_PER_SEC}")
    print(f"duration={DURATION}s  total_pkts={TOTAL_PKTS}")

    seq = 0
    next_burst = time.monotonic()

    for _ in range(TOTAL_BURSTS):
        for _ in range(PKTS_PER_BURST):
            send_time_ns = time.monotonic_ns()
            pkt = struct.pack(PKT_FMT, seq, send_time_ns) + PADDING

            try:
                sock.sendto(pkt, (DST_IP, DST_PORT))
            except OSError:
                pass  # send buffer full, count as sent anyway

            with pending_lock:
                pending[seq] = send_time_ns

            seq += 1

        # pace bursts at 10ms intervals
        next_burst += BURST_INTERVAL
        sleep_for = next_burst - time.monotonic()
        if sleep_for > 0:
            time.sleep(sleep_for)

    send_done.set()
    print(f"Sender finished. Sent {seq} packets.")


# ── Receiver thread ────────────────────────────────────────────────
def receiver():
    sock.settimeout(0.05)

    while True:
        try:
            data, _ = sock.recvfrom(4096)
            recv_time_ns = time.monotonic_ns()

            if len(data) < HEADER_SIZE:
                continue

            rx_seq, rx_send_ns = struct.unpack(PKT_FMT, data[:HEADER_SIZE])

            with pending_lock:
                if rx_seq in pending and pending[rx_seq] == rx_send_ns:
                    del pending[rx_seq]
                    rtt_ms = (recv_time_ns - rx_send_ns) / 1_000_000.0
                    with results_lock:
                        results.append((rx_seq, rx_send_ns, recv_time_ns, rtt_ms, "ok"))

        except socket.timeout:
            if send_done.is_set():
                break

    print("Receiver done.")


# ── Per-second summary ─────────────────────────────────────────────
def compute_per_second_stats(all_results, total_sent_per_sec):
    if not all_results:
        return []

    t0_ns = min(r[1] for r in all_results)

    buckets = {}
    for seq, send_ns, recv_ns, rtt, status in all_results:
        sec = int((send_ns - t0_ns) / 1_000_000_000)
        if sec not in buckets:
            buckets[sec] = {"sent": 0, "ok": 0, "lost": 0, "rtts": [], "ok_bytes": 0}
        buckets[sec]["sent"] += 1
        if status == "ok":
            buckets[sec]["ok"] += 1
            buckets[sec]["rtts"].append(rtt)
            buckets[sec]["ok_bytes"] += PAYLOAD_SIZE
        else:
            buckets[sec]["lost"] += 1

    rows = []
    for sec in sorted(buckets.keys()):
        b = buckets[sec]
        loss_pct = (b["lost"] / b["sent"] * 100) if b["sent"] else 0
        avg_rtt  = sum(b["rtts"]) / len(b["rtts"]) if b["rtts"] else None
        rx_mbps  = (b["ok_bytes"] * 8) / 1_000_000  # received throughput over 1s
        tx_mbps  = (b["sent"] * PAYLOAD_SIZE * 8) / 1_000_000
        rows.append({
            "second":   sec,
            "sent":     b["sent"],
            "ok":       b["ok"],
            "lost":     b["lost"],
            "loss_pct": loss_pct,
            "tx_mbps":  tx_mbps,
            "rx_mbps":  rx_mbps,
            "avg_rtt":  avg_rtt,
        })
    return rows


# ── Main ───────────────────────────────────────────────────────────
def main():
    t_send = threading.Thread(target=sender, daemon=True)
    t_recv = threading.Thread(target=receiver, daemon=True)

    t_send.start()
    t_recv.start()

    t_send.join()
    time.sleep(TIMEOUT)
    send_done.set()
    t_recv.join(timeout=3)

    # mark remaining as timeout
    with pending_lock:
        for seq, send_ns in pending.items():
            with results_lock:
                results.append((seq, send_ns, None, None, "timeout"))

    # ── Per-packet CSV ─────────────────────────────────────────────
    results.sort(key=lambda r: r[0])

    with open(CSV_FILE, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["seq", "send_time_ns", "recv_time_ns", "rtt_ms", "status"])
        for seq, send_ns, recv_ns, rtt, status in results:
            writer.writerow([
                seq, send_ns,
                recv_ns if recv_ns else "",
                f"{rtt:.3f}" if rtt else "",
                status,
            ])

    # ── Per-second CSV ─────────────────────────────────────────────
    pkts_per_sec = PKTS_PER_BURST * BURSTS_PER_SEC
    per_sec = compute_per_second_stats(results, pkts_per_sec)

    with open(SUMMARY_FILE, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["second", "sent", "ok", "lost", "loss_pct",
                          "tx_mbps", "rx_mbps", "avg_rtt_ms"])
        for row in per_sec:
            writer.writerow([
                row["second"], row["sent"], row["ok"], row["lost"],
                f"{row['loss_pct']:.2f}",
                f"{row['tx_mbps']:.2f}",
                f"{row['rx_mbps']:.2f}",
                f"{row['avg_rtt']:.3f}" if row["avg_rtt"] is not None else "",
            ])

    # ── Print summary ──────────────────────────────────────────────
    total    = len(results)
    ok_count = sum(1 for r in results if r[4] == "ok")
    lost     = total - ok_count
    loss_pct = (lost / total * 100) if total else 0

    print(f"\n{'='*60}")
    print(f"OVERALL: {ok_count}/{total} received, {lost} lost ({loss_pct:.2f}%)")
    print(f"{'='*60}")
    print(f"{'sec':>4} {'sent':>6} {'ok':>6} {'lost':>6} {'loss%':>7} {'tx':>8} {'rx':>8} {'rtt':>8}")
    for row in per_sec:
        avg = f"{row['avg_rtt']:.2f}" if row["avg_rtt"] is not None else "n/a"
        print(f"{row['second']:>4} {row['sent']:>6} {row['ok']:>6} {row['lost']:>6} "
              f"{row['loss_pct']:>6.2f}% {row['tx_mbps']:>7.2f}M {row['rx_mbps']:>7.2f}M {avg:>8}")

    print(f"\nPer-packet CSV: {CSV_FILE}")
    print(f"Per-second CSV: {SUMMARY_FILE}")


if __name__ == "__main__":
    main()