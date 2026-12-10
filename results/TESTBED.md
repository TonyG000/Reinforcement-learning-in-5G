# Scheduling designs on the real testbed (script-generated: `scripts/rl/pl_testbed_analysis.py`)

Source: `results/csv/testbed_designs.csv` (config 86882e8faa9e, code c3220b3b6080), harness `scripts/rl/pl_testbed.py`; derived tables `testbed_agreement.csv`, `testbed_design_diffs.csv` (config e3eeb19034e3). Raw iperf JSONs per run: `results/raw/testbed_designs/`.

Testbed: Open5GS UPF2 with the design's tc tree on n3 (rate = scenario capacity x 590/576), UERANSIM gNB + UE (one UE per flow), iperf servers on PC2; 3–3 valid reps of 1 attempt(s) max per design and scenario, 40 s each. Every row: all flows reported, UPF socket drops = tc drops (max hidden pre-tc drops 0), UE radio receive-buffer drops max 0, no radio link failure. Model = the fluid simulator (`admission.run_cell`) on the same inputs, scored with the hardware's metric definitions (`pl_testbed.metrics_model_flows`: per-flow byte-weighted delivered / offered, class RTT).

## 1. Hardware vs fluid model, per design (mean over reps; hardware range in brackets)

**balanced, smooth** (feasible)

| design | worst-flow delivered (%) HW [min, max] / model | GBR flows meeting SLA (%) HW [min, max] / model | gaming delivered (%) HW [min, max] / model | gaming RTT (ms) HW [min, max] / model | best-effort delivered (%) HW [min, max] / model |
|---|---|---|---|---|---|
| Q1 SP | 100.0 [100.0, 100.0] / 100.0 | 100.0 [100.0, 100.0] / 100.0 | 100.0 [100.0, 100.0] / 100.0 | 11.4 [2.1, 29.8] / 1.5 | 16.1 [16.0, 16.1] / 19.7 |
| Q2 split SP | 100.0 [100.0, 100.0] / 100.0 | 100.0 [100.0, 100.0] / 100.0 | 100.0 [100.0, 100.0] / 100.0 | 2.0 [1.8, 2.2] / 1.5 | 16.1 [16.0, 16.1] / 19.7 |
| Q2 full SP | 100.0 [100.0, 100.0] / 100.0 | 100.0 [100.0, 100.0] / 100.0 | 100.0 [100.0, 100.0] / 100.0 | 1.9 [1.8, 2.1] / 1.5 | 16.0 [16.0, 16.0] / 19.7 |
| Q1 scaled SP | 99.1 [97.5, 100.0] / 100.0 | 66.7 [0.0, 100.0] / 100.0 | 99.1 [97.5, 100.0] / 100.0 | 26.7 [1.9, 66.0] / 1.5 | 16.3 [16.0, 16.5] / 19.7 |
| Q1 SPF | 87.6 [85.7, 88.7] / 97.4 | 83.3 [83.3, 83.3] / 100.0 | 96.0 [95.9, 96.0] / 97.4 | 12.3 [12.2, 12.5] / 12.7 | 25.7 [25.7, 25.8] / 26.1 |
| Q2 full SPF | 95.8 [95.8, 95.8] / 97.4 | 100.0 [100.0, 100.0] / 100.0 | 96.0 [96.0, 96.0] / 97.4 | 44.9 [44.6, 45.1] / 46.4 | 25.7 [25.6, 25.7] / 26.1 |

**light load, bursty** (feasible)

| design | worst-flow delivered (%) HW [min, max] / model | GBR flows meeting SLA (%) HW [min, max] / model | gaming delivered (%) HW [min, max] / model | gaming RTT (ms) HW [min, max] / model | best-effort delivered (%) HW [min, max] / model |
|---|---|---|---|---|---|
| Q1 SP | 99.1 [98.6, 99.8] / 99.8 | 100.0 [100.0, 100.0] / 100.0 | 99.5 [99.0, 99.9] / 99.8 | 3.0 [2.7, 3.3] / 2.5 | 35.5 [34.9, 36.5] / 36.8 |
| Q2 split SP | 99.3 [98.8, 99.8] / 99.6 | 100.0 [100.0, 100.0] / 100.0 | 99.5 [99.3, 99.9] / 99.7 | 2.8 [2.5, 3.0] / 2.3 | 35.4 [34.3, 36.6] / 36.9 |
| Q2 full SP | 99.5 [99.1, 100.0] / 99.8 | 100.0 [100.0, 100.0] / 100.0 | 99.7 [99.4, 100.0] / 99.8 | 3.9 [2.9, 4.8] / 3.2 | 35.2 [33.9, 36.4] / 36.6 |
| Q1 scaled SP | 99.6 [99.1, 100.0] / 99.9 | 100.0 [100.0, 100.0] / 100.0 | 99.8 [99.6, 100.0] / 99.9 | 4.3 [2.7, 5.7] / 3.5 | 35.0 [33.6, 36.4] / 36.6 |
| Q1 SPF | 94.6 [93.3, 95.3] / 97.0 | 100.0 [100.0, 100.0] / 100.0 | 96.8 [96.0, 97.8] / 97.3 | 4.8 [4.3, 5.2] / 5.2 | 40.4 [40.0, 40.6] / 41.4 |
| Q2 full SPF | 95.6 [94.0, 97.0] / 96.2 | 100.0 [100.0, 100.0] / 100.0 | 97.0 [96.0, 98.2] / 97.5 | 8.8 [7.6, 10.7] / 9.0 | 40.0 [39.8, 40.3] / 41.1 |

**gaming-heavy, smooth** (infeasible)

| design | worst-flow delivered (%) HW [min, max] / model | GBR flows meeting SLA (%) HW [min, max] / model | gaming delivered (%) HW [min, max] / model | gaming RTT (ms) HW [min, max] / model | best-effort delivered (%) HW [min, max] / model |
|---|---|---|---|---|---|
| Q1 SP | 53.8 [50.6, 55.7] / 90.9 | 58.3 [50.0, 62.5] / 100.0 | 87.0 [86.2, 87.4] / 90.9 | 16.0 [8.1, 32.0] / 8.4 | 0.5 [0.0, 1.6] / 0.0 |
| Q2 split SP | 89.4 [89.3, 89.5] / 90.9 | 12.5 [12.5, 12.5] / 100.0 | 89.5 [89.5, 89.6] / 90.9 | 8.1 [7.8, 8.4] / 8.4 | 0.2 [0.1, 0.4] / 0.0 |
| Q2 full SP | 89.4 [89.2, 89.6] / 90.9 | 12.5 [12.5, 12.5] / 100.0 | 89.6 [89.4, 89.6] / 90.9 | 47.8 [46.8, 48.4] / 49.6 | 0.2 [0.0, 0.7] / 0.0 |
| Q1 scaled SP | 62.0 [54.9, 69.2] / 90.9 | 45.8 [37.5, 50.0] / 100.0 | 85.9 [85.2, 87.4] / 90.9 | 48.9 [48.3, 49.3] / 49.6 | 0.8 [0.8, 0.8] / 0.0 |
| Q1 SPF | 42.1 [28.5, 64.2] / 81.8 | 54.2 [37.5, 62.5] / 12.5 | 80.6 [80.6, 80.6] / 81.8 | 8.8 [8.6, 8.9] / 9.1 | 37.7 [37.6, 37.9] / 38.2 |
| Q2 full SPF | 80.4 [80.3, 80.5] / 81.8 | 12.5 [12.5, 12.5] / 12.5 | 80.6 [80.4, 80.6] / 81.8 | 64.7 [54.1, 86.1] / 54.9 | 37.6 [37.5, 37.6] / 38.2 |

**gaming-heavy, bursty** (infeasible)

| design | worst-flow delivered (%) HW [min, max] / model | GBR flows meeting SLA (%) HW [min, max] / model | gaming delivered (%) HW [min, max] / model | gaming RTT (ms) HW [min, max] / model | best-effort delivered (%) HW [min, max] / model |
|---|---|---|---|---|---|
| Q1 SP | 75.9 [70.6, 78.6] / 82.7 | 22.2 [16.7, 33.3] / 16.7 | 83.2 [81.0, 84.3] / 83.6 | 25.9 [12.2, 37.1] / 8.7 | 3.7 [2.0, 4.5] / 4.1 |
| Q2 split SP | 79.1 [74.2, 81.8] / 79.7 | 27.8 [16.7, 33.3] / 27.8 | 82.9 [81.1, 83.9] / 83.4 | 5.4 [4.4, 6.3] / 6.9 | 3.9 [2.1, 5.0] / 4.4 |
| Q2 full SP | 79.2 [73.9, 82.0] / 79.8 | 27.8 [16.7, 33.3] / 27.8 | 83.4 [81.7, 84.3] / 83.9 | 21.7 [15.7, 28.2] / 29.0 | 3.2 [1.8, 3.9] / 3.7 |
| Q1 scaled SP | 70.2 [63.3, 74.7] / 83.4 | 27.8 [16.7, 50.0] / 16.7 | 83.2 [82.0, 84.5] / 84.3 | 51.4 [28.9, 67.8] / 37.5 | 2.7 [1.7, 3.2] / 3.1 |
| Q1 SPF | 66.7 [65.3, 67.9] / 79.1 | 38.9 [33.3, 50.0] / 16.7 | 79.7 [78.4, 82.0] / 79.9 | 8.2 [8.1, 8.3] / 10.0 | 12.0 [8.9, 15.3] / 12.3 |
| Q2 full SPF | 75.1 [71.4, 77.6] / 75.8 | 22.2 [16.7, 33.3] / 22.2 | 79.6 [78.5, 81.5] / 80.1 | 22.9 [14.7, 31.5] / 34.0 | 11.8 [8.8, 15.1] / 12.2 |

Mean |hardware − model| over all design × scenario cells: worst-flow delivered (%) 6.7 (bias -6.7); GBR flows meeting SLA (%) 16.7 (bias -10.0); gaming delivered (%) 0.9 (bias -0.9); gaming RTT (ms) 4.8 (bias +2.5); best-effort delivered (%) 1.2 (bias -1.0).

## 2. Design comparisons: does the hardware agree with the model? (B − A, paired by rep)

`clear` = all reps same sign and |mean| ≥ threshold (worst_flow_delivered 2, flows_meeting_sla 10, gaming_delivered_ratio 2, gaming_rtt_ms 5, be_delivered 2). `agree` = hardware and model both clear with the same sign, or both not clear.

**balanced, smooth** (feasible)

| comparison | worst-flow delivered (%): HW (reps same sign) / model / agree | GBR flows meeting SLA (%): HW (reps same sign) / model / agree | gaming delivered (%): HW (reps same sign) / model / agree | gaming RTT (ms): HW (reps same sign) / model / agree | best-effort delivered (%): HW (reps same sign) / model / agree |
|---|---|---|---|---|---|
| Q2 split SP − Q1 SP | -0.0 (2/3) / +0.0 / yes | +0.0 (0/3) / +0.0 / yes | -0.0 (2/3) / +0.0 / yes | -9.4 (2/3) / +0.0 / yes | +0.0 (2/3) / +0.0 / yes |
| Q2 full SP − Q1 SP | +0.0 (2/3) / +0.0 / yes | +0.0 (0/3) / +0.0 / yes | +0.0 (2/3) / +0.0 / yes | -9.4 (3/3, clear) / +0.0 / **no** | -0.0 (2/3) / +0.0 / yes |
| Q1 scaled SP − Q1 SP | -0.9 (2/3) / +0.0 / yes | -33.3 (1/3) / +0.0 / yes | -0.9 (2/3) / +0.0 / yes | +15.4 (2/3) / +0.0 / yes | +0.2 (3/3) / +0.0 / yes |
| Q1 SPF − Q1 SP | -12.4 (3/3, clear) / -2.6 / yes | -16.7 (3/3, clear) / +0.0 / **no** | -4.0 (3/3, clear) / -2.6 / yes | +1.0 (2/3) / +11.2 / **no** | +9.7 (3/3, clear) / +6.4 / yes |
| Q2 full SPF − Q2 full SP | -4.2 (3/3, clear) / -2.6 / yes | +0.0 (0/3) / +0.0 / yes | -4.0 (3/3, clear) / -2.6 / yes | +43.0 (3/3, clear) / +44.9 / yes | +9.6 (3/3, clear) / +6.4 / yes |

**light load, bursty** (feasible)

| comparison | worst-flow delivered (%): HW (reps same sign) / model / agree | GBR flows meeting SLA (%): HW (reps same sign) / model / agree | gaming delivered (%): HW (reps same sign) / model / agree | gaming RTT (ms): HW (reps same sign) / model / agree | best-effort delivered (%): HW (reps same sign) / model / agree |
|---|---|---|---|---|---|
| Q2 split SP − Q1 SP | +0.2 (2/3) / -0.2 / yes | +0.0 (0/3) / +0.0 / yes | +0.1 (2/3) / -0.1 / yes | -0.2 (3/3) / -0.2 / yes | -0.1 (2/3) / +0.1 / yes |
| Q2 full SP − Q1 SP | +0.4 (3/3) / +0.0 / yes | +0.0 (0/3) / +0.0 / yes | +0.2 (3/3) / +0.1 / yes | +0.9 (3/3) / +0.7 / yes | -0.3 (2/3) / -0.1 / yes |
| Q1 scaled SP − Q1 SP | +0.5 (3/3) / +0.1 / yes | +0.0 (0/3) / +0.0 / yes | +0.3 (3/3) / +0.1 / yes | +1.4 (3/3) / +0.9 / yes | -0.5 (3/3) / -0.2 / yes |
| Q1 SPF − Q1 SP | -4.5 (3/3, clear) / -2.7 / yes | +0.0 (0/3) / +0.0 / yes | -2.7 (3/3, clear) / -2.5 / yes | +1.8 (3/3) / +2.7 / yes | +4.9 (3/3, clear) / +4.6 / yes |
| Q2 full SPF − Q2 full SP | -4.0 (3/3, clear) / -3.5 / yes | +0.0 (0/3) / +0.0 / yes | -2.6 (3/3, clear) / -2.4 / yes | +4.9 (3/3) / +5.8 / **no** | +4.8 (3/3, clear) / +4.5 / yes |

**gaming-heavy, smooth** (infeasible)

| comparison | worst-flow delivered (%): HW (reps same sign) / model / agree | GBR flows meeting SLA (%): HW (reps same sign) / model / agree | gaming delivered (%): HW (reps same sign) / model / agree | gaming RTT (ms): HW (reps same sign) / model / agree | best-effort delivered (%): HW (reps same sign) / model / agree |
|---|---|---|---|---|---|
| Q2 split SP − Q1 SP | +35.6 (3/3, clear) / +0.0 / **no** | -45.8 (3/3, clear) / +0.0 / **no** | +2.6 (3/3, clear) / +0.0 / **no** | -8.0 (2/3) / -0.0 / yes | -0.3 (2/3) / +0.0 / yes |
| Q2 full SP − Q1 SP | +35.6 (3/3, clear) / +0.0 / **no** | -45.8 (3/3, clear) / +0.0 / **no** | +2.6 (3/3, clear) / +0.0 / **no** | +31.7 (3/3, clear) / +41.2 / yes | -0.3 (1/3) / +0.0 / yes |
| Q1 scaled SP − Q1 SP | +8.2 (2/3) / +0.0 / yes | -12.5 (3/3, clear) / +0.0 / **no** | -1.1 (2/3) / +0.0 / yes | +32.9 (3/3, clear) / +41.2 / yes | +0.2 (2/3) / +0.0 / yes |
| Q1 SPF − Q1 SP | -11.7 (2/3) / -9.1 / **no** | -4.2 (1/3) / -87.5 / **no** | -6.4 (3/3, clear) / -9.1 / yes | -7.3 (2/3) / +0.8 / yes | +37.2 (3/3, clear) / +38.2 / yes |
| Q2 full SPF − Q2 full SP | -9.0 (3/3, clear) / -9.1 / yes | +0.0 (0/3) / -87.5 / **no** | -9.0 (3/3, clear) / -9.1 / yes | +17.0 (3/3, clear) / +5.3 / yes | +37.4 (3/3, clear) / +38.2 / yes |

**gaming-heavy, bursty** (infeasible)

| comparison | worst-flow delivered (%): HW (reps same sign) / model / agree | GBR flows meeting SLA (%): HW (reps same sign) / model / agree | gaming delivered (%): HW (reps same sign) / model / agree | gaming RTT (ms): HW (reps same sign) / model / agree | best-effort delivered (%): HW (reps same sign) / model / agree |
|---|---|---|---|---|---|
| Q2 split SP − Q1 SP | +3.2 (3/3, clear) / -3.0 / **no** | +5.6 (1/3) / +11.1 / **no** | -0.3 (2/3) / -0.2 / yes | -20.5 (3/3, clear) / -1.8 / **no** | +0.2 (3/3) / +0.3 / yes |
| Q2 full SP − Q1 SP | +3.3 (3/3, clear) / -2.9 / **no** | +5.6 (1/3) / +11.1 / **no** | +0.2 (2/3) / +0.3 / yes | -4.1 (2/3) / +20.3 / **no** | -0.5 (3/3) / -0.5 / yes |
| Q1 scaled SP − Q1 SP | -5.7 (2/3) / +0.7 / yes | +5.6 (1/3) / +0.0 / yes | +0.0 (2/3) / +0.7 / yes | +25.6 (3/3, clear) / +28.8 / yes | -1.0 (3/3) / -1.0 / yes |
| Q1 SPF − Q1 SP | -9.2 (3/3, clear) / -3.7 / yes | +16.7 (2/3) / +0.0 / yes | -3.5 (3/3, clear) / -3.7 / yes | -17.6 (3/3, clear) / +1.3 / **no** | +8.3 (3/3, clear) / +8.2 / yes |
| Q2 full SPF − Q2 full SP | -4.1 (3/3, clear) / -4.0 / yes | -5.6 (1/3) / -5.6 / yes | -3.8 (3/3, clear) / -3.8 / yes | +1.2 (2/3) / +5.0 / **no** | +8.6 (3/3, clear) / +8.5 / yes |

Agreement: 78 of 100 (comparison × metric × scenario) cells; by metric: worst-flow delivered (%) 15/20; GBR flows meeting SLA (%) 12/20; gaming delivered (%) 18/20; gaming RTT (ms) 13/20; best-effort delivered (%) 20/20.

Disagreements (hardware vs model):

- balanced, smooth, Q2 full SP − Q1 SP, gaming RTT (ms): hardware -9.4 [-27.8, -0.3], model +0.0
- balanced, smooth, Q1 SPF − Q1 SP, GBR flows meeting SLA (%): hardware -16.7 [-16.7, -16.7], model +0.0
- balanced, smooth, Q1 SPF − Q1 SP, gaming RTT (ms): hardware +1.0 [-17.5, +10.3], model +11.2
- light load, bursty, Q2 full SPF − Q2 full SP, gaming RTT (ms): hardware +4.9 [+4.0, +5.9], model +5.8
- gaming-heavy, smooth, Q2 split SP − Q1 SP, worst-flow delivered (%): hardware +35.6 [+33.8, +38.8], model +0.0
- gaming-heavy, smooth, Q2 split SP − Q1 SP, GBR flows meeting SLA (%): hardware -45.8 [-50.0, -37.5], model +0.0
- gaming-heavy, smooth, Q2 split SP − Q1 SP, gaming delivered (%): hardware +2.6 [+2.1, +3.3], model +0.0
- gaming-heavy, smooth, Q2 full SP − Q1 SP, worst-flow delivered (%): hardware +35.6 [+33.9, +38.6], model +0.0
- gaming-heavy, smooth, Q2 full SP − Q1 SP, GBR flows meeting SLA (%): hardware -45.8 [-50.0, -37.5], model +0.0
- gaming-heavy, smooth, Q2 full SP − Q1 SP, gaming delivered (%): hardware +2.6 [+2.0, +3.4], model +0.0
- gaming-heavy, smooth, Q1 scaled SP − Q1 SP, GBR flows meeting SLA (%): hardware -12.5 [-12.5, -12.5], model +0.0
- gaming-heavy, smooth, Q1 SPF − Q1 SP, worst-flow delivered (%): hardware -11.7 [-22.1, +8.5], model -9.1
- gaming-heavy, smooth, Q1 SPF − Q1 SP, GBR flows meeting SLA (%): hardware -4.2 [-12.5, +0.0], model -87.5
- gaming-heavy, smooth, Q2 full SPF − Q2 full SP, GBR flows meeting SLA (%): hardware +0.0 [+0.0, +0.0], model -87.5
- gaming-heavy, bursty, Q2 split SP − Q1 SP, worst-flow delivered (%): hardware +3.2 [+2.9, +3.5], model -3.0
- gaming-heavy, bursty, Q2 split SP − Q1 SP, GBR flows meeting SLA (%): hardware +5.6 [+0.0, +16.7], model +11.1
- gaming-heavy, bursty, Q2 split SP − Q1 SP, gaming RTT (ms): hardware -20.5 [-30.8, -7.8], model -1.8
- gaming-heavy, bursty, Q2 full SP − Q1 SP, worst-flow delivered (%): hardware +3.3 [+3.2, +3.4], model -2.9
- gaming-heavy, bursty, Q2 full SP − Q1 SP, GBR flows meeting SLA (%): hardware +5.6 [+0.0, +16.7], model +11.1
- gaming-heavy, bursty, Q2 full SP − Q1 SP, gaming RTT (ms): hardware -4.1 [-8.9, +3.5], model +20.3
- gaming-heavy, bursty, Q1 SPF − Q1 SP, gaming RTT (ms): hardware -17.6 [-28.9, -4.0], model +1.3
- gaming-heavy, bursty, Q2 full SPF − Q2 full SP, gaming RTT (ms): hardware +1.2 [-1.1, +3.3], model +5.0

## 3. Do the simulator's conclusions hold on the testbed?

**(a) Throughput trade-offs: yes.** Gaming delivered and best-effort delivered agree with the model to 0.9 and 1.2 pp on average (hardware bias -0.9 and -1.0 pp), and every design comparison on best-effort agrees (20/20). The 10 % best-effort floor's trade-off (Q1 SPF − Q1 SP) on hardware vs model: balanced, smooth: best-effort +9.7 vs +6.4 pp, gaming -4.0 vs -2.6 pp; light load, bursty: best-effort +4.9 vs +4.6 pp, gaming -2.7 vs -2.5 pp; gaming-heavy, smooth: best-effort +37.2 vs +38.2 pp, gaming -6.4 vs -9.1 pp; gaming-heavy, bursty: best-effort +8.3 vs +8.2 pp, gaming -3.5 vs -3.7 pp.

**(b) Gaming overload breaks the default: yes.** Q1 SP worst-flow delivered on hardware: gaming-heavy, smooth 53.8 % (model 90.9 %); gaming-heavy, bursty 75.9 % (model 82.7 %) — worse than the model predicts (see (d)).

**(c) 'One FIFO per class ties per-flow queues at 1x buffer': only when the guaranteed demand fits.** Q2 split SP − Q1 SP worst-flow delivered, hardware vs model: balanced, smooth (feasible) -0.0 (2/3 reps same sign) vs +0.0; light load, bursty (feasible) +0.2 (2/3 reps same sign) vs -0.2; gaming-heavy, smooth (infeasible) +35.6 (3/3 reps same sign) vs +0.0; gaming-heavy, bursty (infeasible) +3.2 (3/3 reps same sign) vs -3.0. Gaming RTT, Q2 split SP − Q1 SP: balanced, smooth -9.4 ms (model +0.0); light load, bursty -0.2 ms (model -0.2); gaming-heavy, smooth -8.0 ms (model -0.0); gaming-heavy, bursty -20.5 ms (model -1.8). On hardware, per-flow queues protect the worst gaming flow in overload and remove the RTT excursions of the shared class FIFO; the model scores them equal. **The simulator's default (Q1 SP) should not be carried to hardware for overloaded cells without this caveat.**

**(d) Where the fluid model is wrong: sharing within a FIFO.** Mean hardware − model worst-flow delivered: designs with one FIFO per class -12.7 pp, designs with per-flow queues -0.7 pp. The fluid model splits a shared FIFO's service in proportion to arrivals; on hardware, flows of one class sharing a tail-drop FIFO lose very different fractions (e.g. one gaming flow near 100 %, another near 50 % in the same run; per-flow values in `hw_raw`). Gaming RTT in the shared class FIFO is also bimodal across reps (balanced smooth Q1 SP range 2.1–29.8 ms vs model 1.5 ms). This extends the simulator's own caveat that the fluid model misses packet-level burst effects.

**(e) 'GBR flows meeting SLA' is a knife-edge metric here.** It is pass/fail per flow with a 10 % loss tolerance; where gaming loss sits near it, a ~1 pp throughput offset flips every gaming flow at once: gaming-heavy, smooth Q2 split SP: gaming loss 10.5 % on hardware vs 9.1 % in the model; gaming-heavy, smooth Q2 full SP: gaming loss 10.4 % on hardware vs 9.1 % in the model. Read it next to worst-flow and gaming delivered, which agree.

**Not tested on hardware:** the admission designs (token bucket on), the closed-loop controllers (spec simple rule, SLA-keyed rule, RL checkpoint) and the paired-significance claims of SUMMARY.md §5 (3 reps per cell, one seed per traffic model). In the bursty scenarios gaming and best-effort come from the trace/on-off generators, whose per-second series are not archived; their whole-run totals are 96–99 % of the link.
