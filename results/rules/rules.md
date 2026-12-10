# Rule family and PCF-reach variants (T2): core20, lambda 20, grid cells; regimes by achieved load

Values: SLA score gap to the oracle / gaming pp gap / best-effort-starving runs / voice-violating runs. Hard cells = near capacity + overload (6).

| policy | light (6) | near capacity (5) | overload (1) | hard (6) | all (12) | training-mix score gap (mean over 48) |
|---|---|---|---|---|---|---|
| R0 (run 1 rule, per-flow bucket) | 0.38 / +0.37 / 1 / 0 | 1.36 / -0.77 / 10 / 0 | 0.05 / +0.05 / 10 / 0 | 1.14 / -0.63 / 20 / 0 | 0.76 / -0.13 / 21 / 0 | 5.68 |
| R2 (strict priority + class policer, drop late) | 5.87 / +5.87 / 0 / 0 | 3.19 / +3.19 / 0 / 0 | 15.18 / -2.87 / 10 / 0 | 5.19 / +2.18 / 10 / 0 | 5.53 / +4.03 / 10 / 0 | 9.13 |
| R1 (theta tuned on training mixes = 0.91) | 0.00 / +0.00 / 1 / 0 | 0.00 / +0.00 / 0 / 0 | 0.01 / +0.01 / 10 / 0 | 0.00 / +0.00 / 10 / 0 | 0.00 / +0.00 / 11 / 0 | 4.00 |
| R1 (theta chosen on the grid = 0.92, optimistic) | 0.00 / +0.00 / 1 / 0 | 0.00 / +0.00 / 0 / 0 | 0.01 / +0.01 / 10 / 0 | 0.00 / +0.00 / 10 / 0 | 0.00 / +0.00 / 11 / 0 | 4.18 |
| R3 (theta tuned on training mixes = 0.95) | 5.87 / +5.87 / 0 / 0 | 3.19 / +3.19 / 0 / 0 | 0.00 / +0.00 / 10 / 0 | 2.66 / +2.66 / 10 / 0 | 4.26 / +4.26 / 10 / 0 | 12.05 |
| R3 (theta chosen on the grid = 0.95, optimistic) | 5.87 / +5.87 / 0 / 0 | 3.19 / +3.19 / 0 / 0 | 0.00 / +0.00 / 10 / 0 | 2.66 / +2.66 / 10 / 0 | 4.26 / +4.26 / 10 / 0 | 12.05 |
| PCF-reach strict, drop-when-full default | 0.00 / +0.00 / 0 / 0 | 13.47 / +10.77 / 13 / 0 | 72.25 / +72.22 / 10 / 0 | 23.27 / +21.01 / 23 / 0 | 11.63 / +10.51 / 23 / 0 |  |
| PCF-reach strict, drop-late default | 0.00 / +0.00 / 0 / 0 | 0.00 / +0.00 / 0 / 0 | 0.01 / +0.01 / 10 / 0 | 0.00 / +0.00 / 10 / 0 | 0.00 / +0.00 / 10 / 0 |  |
| PCF-reach generous, drop-when-full default | 0.00 / +0.00 / 0 / 0 | 13.47 / +10.77 / 13 / 0 | 72.25 / +72.22 / 10 / 0 | 23.27 / +21.01 / 23 / 0 | 11.63 / +10.51 / 23 / 0 |  |
| PCF-reach generous, drop-late default | 0.00 / +0.00 / 0 / 0 | 0.00 / +0.00 / 0 / 0 | 0.01 / +0.01 / 10 / 0 | 0.00 / +0.00 / 10 / 0 | 0.00 / +0.00 / 10 / 0 |  |
| best single safe setup (reference) | 0.00 / +0.00 / 0 / 0 | 1.50 / +1.50 / 0 / 0 | 5.11 / +6.90 / 0 / 0 | 2.10 / +2.40 / 0 / 0 | 1.05 / +1.20 / 0 / 0 |  |

## theta sweeps (score gap: training mixes mean / grid hard cells)

| theta | R1 train | R1 grid hard | R3 train | R3 grid hard |
|---|---|---|---|---|
| 0.80 | 4.40 | 0.71 | 12.05 | 2.66 |
| 0.81 | 4.40 | 0.71 | 12.05 | 2.66 |
| 0.82 | 4.26 | 0.00 | 12.05 | 2.66 |
| 0.83 | 4.00 | 0.00 | 12.05 | 2.66 |
| 0.84 | 4.00 | 0.00 | 12.05 | 2.66 |
| 0.85 | 4.00 | 0.00 | 12.05 | 2.66 |
| 0.86 | 4.00 | 0.00 | 12.05 | 2.66 |
| 0.87 | 4.00 | 0.00 | 12.05 | 2.66 |
| 0.88 | 4.00 | 0.00 | 12.05 | 2.66 |
| 0.89 | 4.00 | 0.00 | 12.05 | 2.66 |
| 0.90 | 4.00 | 0.00 | 12.05 | 2.66 |
| 0.91 | 4.00 | 0.00 | 12.05 | 2.66 |
| 0.92 | 4.18 | 0.00 | 12.05 | 2.66 |
| 0.93 | 4.18 | 0.89 | 12.05 | 2.66 |
| 0.94 | 4.42 | 1.30 | 12.05 | 2.66 |
| 0.95 | 5.13 | 1.30 | 12.05 | 2.66 |
| 0.96 | 5.13 | 1.30 | 12.05 | 2.66 |
| 0.97 | 5.13 | 1.30 | 12.05 | 2.66 |
| 0.98 | 5.13 | 1.30 | 12.05 | 2.66 |
| 0.99 | 5.13 | 1.30 | 12.05 | 2.66 |
| 1.00 | 5.13 | 1.30 | 12.05 | 2.66 |

## PCF-reach picks per cell

| cell | load | PCF-reach strict, drop-when-full default | PCF-reach strict, drop-late default | PCF-reach generous, drop-when-full default | PCF-reach generous, drop-late default |
|---|---|---|---|---|---|
| grid-r0.6-g55 | 0.359 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | strict priority, 1 queue per class, drop late, no bucket (0.00) | strict priority, 1 queue per class, drop when full, no bucket (0.00) | strict priority, 1 queue per class, drop late, no bucket (0.00) |
| grid-r0.6-g75 | 0.469 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | strict priority, 1 queue per class, drop late, no bucket (0.00) | strict priority, 1 queue per class, drop when full, no bucket (0.00) | strict priority, 1 queue per class, drop late, no bucket (0.00) |
| grid-r0.6-g85 | 0.579 | WFQ guaranteed-rate, 1 queue per class, drop when full, no bucket (0.00) | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket (0.00) | WFQ guaranteed-rate, 1 queue per class, drop when full, no bucket (0.00) | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket (0.00) |
| grid-r0.8-g55 | 0.474 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | strict priority, 1 queue per class, drop late, no bucket (0.00) | strict priority, 1 queue per class, drop when full, no bucket (0.00) | strict priority, 1 queue per class, drop late, no bucket (0.00) |
| grid-r0.8-g75 | 0.584 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | strict priority, 1 queue per class, drop late, no bucket (0.00) | strict priority, 1 queue per class, drop when full, no bucket (0.00) | strict priority, 1 queue per class, drop late, no bucket (0.00) |
| grid-r0.8-g85 | 0.694 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | strict priority, 1 queue per class, drop late, no bucket (0.00) | strict priority, 1 queue per class, drop when full, no bucket (0.00) | strict priority, 1 queue per class, drop late, no bucket (0.00) |
| grid-r1.0-g55 | 0.596 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | strict priority, 1 queue per class, drop late, no bucket (0.00) | WFQ delay-budget, 1 queue per class, drop when full, no bucket (0.00) | WFQ delay-budget, 1 queue per class, drop late, no bucket (0.00) |
| grid-r1.0-g75 | 0.816 | strict priority, 1 queue per class, drop when full, bucket per flow (2.18) | strict priority, 1 queue per class, drop late, no bucket (0.00) | strict priority, 1 queue per class, drop when full, bucket per flow (2.18) | strict priority, 1 queue per class, drop late, no bucket (0.00) |
| grid-r1.0-g85 | 0.926 | strict priority, 1 queue per class, drop when full, bucket per flow (33.28) | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket (0.00) | strict priority, 1 queue per class, drop when full, bucket per flow (33.28) | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket (0.00) |
| grid-r1.2-g55 | 0.711 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | strict priority, 1 queue per class, drop late, no bucket (0.00) | strict priority, 1 queue per class, drop when full, no bucket (0.00) | strict priority, 1 queue per class, drop late, no bucket (0.00) |
| grid-r1.2-g75 | 0.931 | strict priority, 1 queue per class, drop when full, bucket per flow (31.91) | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket (0.00) | strict priority, 1 queue per class, drop when full, bucket per flow (31.91) | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket (0.00) |
| grid-r1.2-g85 | 1.041 | WFQ guaranteed-rate, 1 queue per class, drop when full, bucket per flow (72.25) | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket (0.01) | WFQ guaranteed-rate, 1 queue per class, drop when full, bucket per flow (72.25) | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket (0.01) |

Best tuned rule (not optimistic) on the hard cells: **R1 (theta tuned on training mixes = 0.91)**, score gap 0.00.
