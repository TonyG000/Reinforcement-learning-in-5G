# Gap table (T3): core20 profile, lambda = 20, 12 grid cells x seeds, gap to the oracle per cell

Runs loaded: 63480 (0 simulator errors); setups 528 + shared queue; seeds per cell 10-10.
Regimes by target voice+gaming load: light ['grid-r0.6-g55', 'grid-r0.6-g75', 'grid-r0.6-g85', 'grid-r0.8-g55', 'grid-r0.8-g75', 'grid-r1.0-g55']; near capacity ['grid-r0.8-g85', 'grid-r1.0-g75', 'grid-r1.0-g85', 'grid-r1.2-g55']; overload ['grid-r1.2-g75', 'grid-r1.2-g85'] (grid-r1.2-g75 achieved 0.931, borderline).
Best single safe setup (no voice violation in any run, best mean score): `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|none` = WFQ delay-budget, 4 queues per class (JSQB-flow), oldest head of line, drop late, no bucket.

Values: gaming late-or-lost pp above the oracle | score gap (oracle - policy, pp) | voice violations (runs with > 1 % voice late-or-lost) | best-effort starvation (runs under 5 % of the link while backlogged).

| policy | light (6) | near capacity (4) | overload (2) | average (12) | hard cells (6) |
|---|---|---|---|---|---|
| oracle (best setup per cell) | +0.00 / 0.00 / 0 / 0 | +0.00 / 0.00 / 0 / 0 | +0.00 / 0.00 / 0 / 10 | +0.00 / 0.00 / 0 / 10 | +0.00 / 0.00 / 0 / 10 |
| best single safe setup | +0.00 / 0.00 / 0 / 0 | +0.71 / 0.71 / 0 / 0 | +5.78 / 4.89 / 0 / 0 | +1.20 / 1.05 / 0 / 0 | +2.40 / 2.10 / 0 / 0 |
| PCF-reach strict (best of 4 per cell) | +0.00 / 0.00 / 0 / 0 | +6.72 / 8.86 / 0 / 8 | +49.61 / 52.08 / 0 / 15 | +10.51 / 11.63 / 0 / 23 | +21.01 / 23.27 / 0 / 23 |
| PCF-reach generous (best of 8 per cell) | +0.00 / 0.00 / 0 / 0 | +6.72 / 8.86 / 0 / 8 | +49.61 / 52.08 / 0 / 15 | +10.51 / 11.63 / 0 / 23 | +21.01 / 23.27 / 0 / 23 |
| nearest-neighbour lookup | +0.00 / 0.00 / 0 / 1 | +0.00 / 0.00 / 0 / 0 | +3.45 / 2.55 / 0 / 0 | +0.57 / 0.43 / 0 / 1 | +1.15 / 0.85 / 0 / 0 |
| closed-form rule | +0.37 / 0.38 / 0 / 1 | -0.38 / 1.38 / 0 / 6 | -1.14 / 0.66 / 0 / 14 | -0.13 / 0.76 / 0 / 21 | -0.63 / 1.14 / 0 / 20 |
| strict priority (vendor default) | +0.00 / 0.00 / 0 / 1 | +7.69 / 10.02 / 0 / 8 | +43.84 / 55.93 / 0 / 15 | +9.87 / 12.66 / 0 / 24 | +19.74 / 25.33 / 0 / 23 |
| shared queue (no scheduler) | +12.36 / 29.03 / 10 / 0 | +61.64 / 139.14 / 31 / 0 | +92.95 / 192.06 / 20 / 0 | +42.22 / 92.90 / 61 / 0 | +72.08 / 156.78 / 51 / 0 |
| 7 Oct one-setting-for-all | +8.82 / 8.82 / 0 / 0 | +39.81 / 39.81 / 0 / 0 | +58.50 / 58.52 / 0 / 10 | +27.43 / 27.43 / 0 / 10 | +46.04 / 46.04 / 0 / 10 |

Absolute gaming late-or-lost % (mean over the cells of the group) / voice % / best-effort delivered Mbit/s:

| policy | light | near capacity | overload | average |
|---|---|---|---|---|
| oracle (best setup per cell) | 0.00 / 0.00 / 4.14 | 1.13 / 0.00 / 2.97 | 6.91 / 0.00 / 1.48 | 1.53 / 0.00 / 3.31 |
| best single safe setup | 0.00 / 0.00 / 4.13 | 1.84 / 0.00 / 3.05 | 12.70 / 0.00 / 2.86 | 2.73 / 0.00 / 3.56 |
| PCF-reach strict (best of 4 per cell) | 0.00 / 0.00 / 4.14 | 7.85 / 0.00 / 2.85 | 56.52 / 0.00 / 1.04 | 12.04 / 0.00 / 3.19 |
| PCF-reach generous (best of 8 per cell) | 0.00 / 0.00 / 4.14 | 7.85 / 0.00 / 2.85 | 56.52 / 0.00 / 1.04 | 12.04 / 0.00 / 3.19 |
| nearest-neighbour lookup | 0.00 / 0.00 / 4.14 | 1.13 / 0.00 / 2.96 | 10.36 / 0.00 / 2.42 | 2.10 / 0.00 / 3.46 |
| closed-form rule | 0.37 / 0.00 / 4.15 | 0.75 / 0.00 / 2.87 | 5.77 / 0.00 / 1.10 | 1.40 / 0.00 / 3.22 |
| strict priority (vendor default) | 0.00 / 0.00 / 4.14 | 8.82 / 0.00 / 2.83 | 50.75 / 0.00 / 0.87 | 11.40 / 0.00 / 3.16 |
| shared queue (no scheduler) | 12.36 / 11.84 / 4.20 | 62.78 / 61.29 / 3.84 | 99.87 / 99.83 / 3.78 | 43.75 / 42.99 / 4.01 |
| 7 Oct one-setting-for-all | 8.82 / 0.00 / 4.20 | 40.94 / 0.00 / 3.25 | 65.42 / 0.00 / 1.44 | 28.96 / 0.00 / 3.42 |

## Per cell (lambda = 20): oracle setup and the gaming gap of each policy

| cell | regime | voice+gaming achieved | oracle setup | oracle gaming % | best single safe setup | PCF-reach strict (best of 4 per cell) | PCF-reach generous (best of 8 per cell) | nearest-neighbour lookup | closed-form rule | strict priority (vendor default) | shared queue (no scheduler) | 7 Oct one-setting-for-all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| grid-r0.6-g55 | light | 0.359 | strict priority, 1 queue per class, drop late, no bucket | 0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.35 | +0.00 | +0.00 | +0.00 |
| grid-r0.6-g75 | light | 0.469 | strict priority, 1 queue per class, drop late, no bucket | 0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.31 | +0.00 | +0.00 | +0.00 |
| grid-r0.6-g85 | light | 0.579 | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket | 0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.43 | +0.00 | +0.00 | +0.00 |
| grid-r0.8-g55 | light | 0.474 | strict priority, 1 queue per class, drop late, no bucket | 0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.31 | +0.00 | +0.00 | +0.03 |
| grid-r0.8-g75 | light | 0.584 | strict priority, 1 queue per class, drop late, no bucket | 0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.43 | +0.00 | +0.02 | +0.13 |
| grid-r0.8-g85 | near capacity | 0.694 | strict priority, 1 queue per class, drop late, no bucket | 0.00 | +0.01 | +0.00 | +0.00 | +0.00 | +0.36 | +0.00 | +0.17! | +0.20 |
| grid-r1.0-g55 | light | 0.596 | WFQ delay-budget, 1 queue per class, drop late, no bucket | 0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.43 | +0.00 | +74.14! | +52.79 |
| grid-r1.0-g75 | near capacity | 0.816 | strict priority, 1 queue per class, drop late, no bucket | 0.10 | +2.28 | +2.18 | +2.18 | +0.00 | +0.27 | +3.47 | +74.82! | +53.49 |
| grid-r1.0-g85 | near capacity | 0.926 | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket | 4.43 | +0.37 | +24.68 | +24.68 | +0.00 | -2.50 | +27.28 | +71.93! | +49.88 |
| grid-r1.2-g55 | near capacity | 0.711 | strict priority, 1 queue per flow, round robin, drop late, no bucket | 0.00 | +0.17 | +0.00 | +0.00 | +0.00 | +0.36 | +0.00 | +99.65! | +55.65 |
| grid-r1.2-g75 | overload | 0.931 | WFQ guaranteed-rate, 4 queues per class (JSQB-flow), oldest head of line, drop late, no bucket | 4.43 | +4.67 | +26.99 | +26.99 | +0.00 | -2.34 | +29.42 | +95.57! | +50.11 |
| grid-r1.2-g85 | overload | 1.041 | WFQ guaranteed-rate, 4 queues per class (JSQB-flow), oldest head of line, drop late, bucket per class | 9.39 | +6.90 | +72.22 | +72.22 | +6.90 | +0.05 | +58.26 | +90.34! | +66.90 |

`!` = at least one seed with a voice violation under that policy in that cell.
