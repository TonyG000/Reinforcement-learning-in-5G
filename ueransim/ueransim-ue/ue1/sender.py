#!/usr/bin/env python3
"""
UDP RTT probe – realistic gaming traffic profile.
Separate send/receive threads so lost packets never stall the send cadence.
Per-second loss stats written to a summary CSV.
"""

import socket
import struct
import time
import csv
import sys
import threading
from collections import OrderedDict

# ── CLI args ───────────────────────────────────────────────────────
DST_IP      = sys.argv[1] if len(sys.argv) > 1 else "129.97.168.127"
DST_PORT    = int(sys.argv[2])   if len(sys.argv) > 2 else 27031
COUNT       = int(sys.argv[3])   if len(sys.argv) > 3 else 1500
INTERVAL    = float(sys.argv[4]) if len(sys.argv) > 4 else 0.02
TIMEOUT     = float(sys.argv[5]) if len(sys.argv) > 5 else 0.6
CSV_FILE    = sys.argv[6]        if len(sys.argv) > 6 else f"rtt_{DST_IP}_{DST_PORT}.csv"
SRC_IP      = sys.argv[7]        if len(sys.argv) > 7 else "10.42.0.30"
PAYLOAD_SIZE = int(sys.argv[8]) if len(sys.argv) > 8 else 128

# ── Derived file names ─────────────────────────────────────────────
# e.g. rtt_1.2.3.4_27031.csv -> rtt_1.2.3.4_27031_per_second.csv
SUMMARY_FILE = CSV_FILE.replace(".csv", "_per_second.csv")

# ── Packet format ──────────────────────────────────────────────────
PAYLOAD_SIZE = 128
PKT_FMT      = "!IQ"
HEADER_SIZE   = struct.calcsize(PKT_FMT)
PADDING       = b'\x00' * (PAYLOAD_SIZE - HEADER_SIZE)

# ── Shared state ───────────────────────────────────────────────────
pending = OrderedDict()
pending_lock = threading.Lock()

results = []
results_lock = threading.Lock()

# Track send timestamps so we can bucket packets into seconds
send_times = {}        # seq -> send_time_ns
send_times_lock = threading.Lock()

send_done = threading.Event()

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
sock.bind((SRC_IP, DST_PORT))


# ── Sender thread ─────────────────────────────────────────────────
def sender():
    print(f"Sending {COUNT} UDP probes to {DST_IP}:{DST_PORT}")
    print(f"interval={INTERVAL}s  payload={PAYLOAD_SIZE}B  timeout={TIMEOUT}s")

    next_send = time.monotonic()

    for seq in range(COUNT):
        send_time_ns = time.monotonic_ns()
        pkt = struct.pack(PKT_FMT, seq, send_time_ns) + PADDING

        sock.sendto(pkt, (DST_IP, DST_PORT))

        with pending_lock:
            pending[seq] = send_time_ns
        with send_times_lock:
            send_times[seq] = send_time_ns

        next_send += INTERVAL
        sleep_for = next_send - time.monotonic()
        if sleep_for > 0:
            time.sleep(sleep_for)

    send_done.set()
    print("Sender finished.")


# ── Receiver thread ────────────────────────────────────────────────
def receiver():
    sock.settimeout(0.55)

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
                    print(f"seq={rx_seq} rtt={rtt_ms:.3f} ms")

        except socket.timeout:
            if send_done.is_set():
                break

    print("Receiver finishing – collecting timeouts…")


# ── Per-second summary ─────────────────────────────────────────────
def compute_per_second_stats(all_results):
    """Bucket every packet by the second it was sent, compute loss stats."""
    if not all_results:
        return []

    # find t0 = earliest send time
    t0_ns = min(r[1] for r in all_results)

    # bucket: second_index -> {"sent": 0, "ok": 0, "lost": 0, rtts: []}
    buckets = {}
    for seq, send_ns, recv_ns, rtt, status in all_results:
        sec = int((send_ns - t0_ns) / 1_000_000_000)
        if sec not in buckets:
            buckets[sec] = {"sent": 0, "ok": 0, "lost": 0, "rtts": []}
        buckets[sec]["sent"] += 1
        if status == "ok":
            buckets[sec]["ok"] += 1
            buckets[sec]["rtts"].append(rtt)
        else:
            buckets[sec]["lost"] += 1

    # build sorted rows
    rows = []
    for sec in sorted(buckets.keys()):
        b = buckets[sec]
        loss_pct = (b["lost"] / b["sent"] * 100) if b["sent"] else 0
        avg_rtt  = sum(b["rtts"]) / len(b["rtts"]) if b["rtts"] else None
        max_rtt  = max(b["rtts"]) if b["rtts"] else None
        min_rtt  = min(b["rtts"]) if b["rtts"] else None
        rows.append({
            "second":   sec,
            "sent":     b["sent"],
            "ok":       b["ok"],
            "lost":     b["lost"],
            "loss_pct": loss_pct,
            "avg_rtt":  avg_rtt,
            "min_rtt":  min_rtt,
            "max_rtt":  max_rtt,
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

    # mark remaining pending as timeout
    with pending_lock:
        for seq, send_ns in pending.items():
            with results_lock:
                results.append((seq, send_ns, None, None, "timeout"))
            print(f"seq={seq} timeout")

    # ── Write per-packet CSV ───────────────────────────────────────
    results.sort(key=lambda r: r[0])

    with open(CSV_FILE, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["seq", "send_time_ns", "recv_time_ns", "rtt_ms", "status"])
        for seq, send_ns, recv_ns, rtt, status in results:
            writer.writerow([
                seq,
                send_ns,
                recv_ns if recv_ns else "",
                f"{rtt:.3f}" if rtt else "",
                status,
            ])

    # ── Write per-second summary CSV ───────────────────────────────
    per_sec = compute_per_second_stats(results)

    with open(SUMMARY_FILE, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["second", "sent", "ok", "lost", "loss_pct", "avg_rtt_ms", "min_rtt_ms", "max_rtt_ms"])
        for row in per_sec:
            writer.writerow([
                row["second"],
                row["sent"],
                row["ok"],
                row["lost"],
                f"{row['loss_pct']:.2f}",
                f"{row['avg_rtt']:.3f}" if row["avg_rtt"] is not None else "",
                f"{row['min_rtt']:.3f}" if row["min_rtt"] is not None else "",
                f"{row['max_rtt']:.3f}" if row["max_rtt"] is not None else "",
            ])

    # ── Print summary ──────────────────────────────────────────────
    total    = len(results)
    ok_count = sum(1 for r in results if r[4] == "ok")
    lost     = total - ok_count
    loss_pct = (lost / total * 100) if total else 0

    print(f"\n{'='*50}")
    print(f"OVERALL: {ok_count}/{total} received, {lost} lost ({loss_pct:.2f}% loss)")
    print(f"{'='*50}")
    print(f"{'sec':>4} {'sent':>5} {'ok':>5} {'lost':>5} {'loss%':>7} {'avg_rtt':>9}")
    print(f"{'-'*4:>4} {'-'*5:>5} {'-'*5:>5} {'-'*5:>5} {'-'*7:>7} {'-'*9:>9}")
    for row in per_sec:
        avg = f"{row['avg_rtt']:.2f}" if row["avg_rtt"] is not None else "n/a"
        print(f"{row['second']:>4} {row['sent']:>5} {row['ok']:>5} {row['lost']:>5} {row['loss_pct']:>6.2f}% {avg:>9}")

    print(f"\nPer-packet CSV: {CSV_FILE}")
    print(f"Per-second CSV: {SUMMARY_FILE}")


if __name__ == "__main__":
    main()