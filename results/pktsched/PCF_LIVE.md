# Task 3 — PCF set_bucket mid-run (testbed)

WFQ W-GBR, gaming 0.6 C, best-effort 0.5 C; best-effort class bucket CIR 1000 → 2 Mbit/s at t = 20 s; 5 change runs, 5 control runs (same traffic). Windows: before = 10–20 s, after = 22–32 s (send time).

| | change runs | control runs |
|---|---|---|
| gaming late or lost %, before | 45.20 | 45.17 |
| gaming late or lost %, after | 12.70 | 43.43 |
| gaming p95 delay ms, before | 46.62 | 46.39 |
| gaming p95 delay ms, after | 4.68 | 39.19 |
| best-effort Mbit/s, before | 7.50 | 7.50 |
| best-effort Mbit/s, after | 1.88 | 7.44 |
| voice p95 delay ms, before | 6.02 | 5.64 |
| voice p95 delay ms, after | 3.08 | 5.37 |

**Paired effect on gaming (after window, change − control, same traffic):** -30.7 pp late-or-lost (per rep: -23.1, -15.8, -31.6, +0.0, -83.2).

| timing (s after the scheduled call time) | mean | per run |
|---|---|---|
| call returned | 20.08 | 0.075, 0.078, 0.072, 0.079, 0.073 |
| first bucket drop (qdisc counter, 100 ms sampling) | 0.127 | 0.136, 0.127, 0.119, 0.126, 0.129 |
| gaming p95 back below 50 ms and staying there ≥ 1 s | 3.22 | 3.70, 3.80, 3.80, 1.10, 3.70 |

![pcf](figures/pcf_live.png)
