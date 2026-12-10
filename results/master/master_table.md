# Master table (overnight 2, T1a): core20 profile, 12 cells x 10 seeds, regimes by achieved voice+gaming load (0.95 line)

Regimes: light ['grid-r0.6-g55', 'grid-r0.6-g75', 'grid-r0.6-g85', 'grid-r0.8-g55', 'grid-r0.8-g75', 'grid-r1.0-g55']; near capacity ['grid-r0.8-g85', 'grid-r1.0-g75', 'grid-r1.0-g85', 'grid-r1.2-g55', 'grid-r1.2-g75']; overload ['grid-r1.2-g85'].
Values: SLA score gap to the oracle at lambda 20 (pp) / gaming late-or-lost pp above the oracle / voice-violating runs (sum over cells of violating seeds per pick) / best-effort-starving runs. A policy with several picks per cell (agents, measured-style lookups) is averaged over its picks.

| policy | light (6) | near capacity (5) | overload (1) | hard (6) | all (12) |
|---|---|---|---|---|---|
| oracle (best setup per cell, lambda 20) | 0.00 / +0.00 / 0 / 0 | 0.00 / +0.00 / 0 / 0 | 0.00 / +0.00 / 0 / 10 | 0.00 / +0.00 / 0 / 10 | 0.00 / +0.00 / 0 / 10 |
| best single safe setup | 0.00 / +0.00 / 0 / 0 | 1.50 / +1.50 / 0 / 0 | 5.11 / +6.90 / 0 / 0 | 2.10 / +2.40 / 0 / 0 | 1.05 / +1.20 / 0 / 0 |
| PCF-reach strict (best of 4 per cell) | 0.00 / +0.00 / 0 / 0 | 13.47 / +10.77 / 0 / 13 | 72.25 / +72.22 / 0 / 10 | 23.27 / +21.01 / 0 / 23 | 11.63 / +10.51 / 0 / 23 |
| PCF-reach generous (best of 8 per cell) | 0.00 / +0.00 / 0 / 0 | 13.47 / +10.77 / 0 / 13 | 72.25 / +72.22 / 0 / 10 | 23.27 / +21.01 / 0 / 23 | 11.63 / +10.51 / 0 / 23 |
| nearest-neighbour lookup (nominal state) | 0.00 / +0.00 / 0 / 1 | 0.00 / +0.00 / 0 / 0 | 5.10 / +6.90 / 0 / 0 | 0.85 / +1.15 / 0 / 0 | 0.43 / +0.57 / 0 / 1 |
| nearest-neighbour lookup (measured-style states) | 0.00 / +0.00 / 0 / 1 | 0.00 / +0.00 / 0 / 0 | 4.08 / +5.52 / 0 / 2 | 0.68 / +0.92 / 0 / 2 | 0.34 / +0.46 / 0 / 3 |
| closed-form rule R0 | 0.38 / +0.37 / 0 / 1 | 1.36 / -0.77 / 0 / 10 | 0.05 / +0.05 / 0 / 10 | 1.14 / -0.63 / 0 / 20 | 0.76 / -0.13 / 0 / 21 |
| strict priority (vendor default) | 0.00 / +0.00 / 0 / 1 | 15.10 / +12.03 / 0 / 13 | 76.46 / +58.26 / 0 / 10 | 25.33 / +19.74 / 0 / 23 | 12.66 / +9.87 / 0 / 24 |
| shared queue (no scheduler) | 29.03 / +12.36 / 10 / 0 | 150.43 / +68.43 / 41 / 0 | 188.54 / +90.34 / 10 / 0 | 156.78 / +72.08 / 51 / 0 | 92.90 / +42.22 / 61 / 0 |
| 7 Oct one-setting-for-all | 8.82 / +8.82 / 0 / 0 | 41.87 / +41.87 / 0 / 0 | 66.92 / +66.90 / 0 / 10 | 46.04 / +46.04 / 0 / 10 | 27.43 / +27.43 / 0 / 10 |
| UPF agent, unmasked (run 1, 5 seeds, measured-style states) | 0.00 / +0.00 / 0 / 1 | 0.24 / +0.24 / 0 / 0 | 2.04 / +2.76 / 0 / 6 | 0.54 / +0.66 / 0 / 6 | 0.27 / +0.33 / 0 / 7 |
| UPF agent, unmasked (run 1, 5 seeds, nominal state) | 0.00 / +0.00 / 0 / 1 | 0.24 / +0.24 / 0 / 0 | 2.04 / +2.76 / 0 / 6 | 0.54 / +0.66 / 0 / 6 | 0.27 / +0.33 / 0 / 7 |
| UPF agent, projection-masked (run 1) | 0.00 / +0.00 / 0 / 1 | 0.08 / +0.08 / 0 / 0 | 5.10 / +6.90 / 0 / 0 | 0.92 / +1.22 / 0 / 0 | 0.46 / +0.61 / 0 / 1 |
| UPF agent, projection-masked (run 1, nominal state) | 0.00 / +0.00 / 0 / 1 | 0.08 / +0.08 / 0 / 0 | 5.10 / +6.90 / 0 / 0 | 0.92 / +1.22 / 0 / 0 | 0.46 / +0.61 / 0 / 1 |
| PCF-reach agent (run 1) | 0.00 / +0.00 / 0 / 1 | 14.15 / +11.33 / 0 / 13 | 76.14 / +57.93 / 0 / 10 | 24.48 / +19.09 / 0 / 23 | 12.24 / +9.55 / 0 / 24 |
| PCF-reach agent (run 1, nominal state) | 0.00 / +0.00 / 0 / 1 | 14.15 / +11.33 / 0 / 13 | 76.14 / +57.93 / 0 / 10 | 24.48 / +19.09 / 0 / 23 | 12.24 / +9.55 / 0 / 24 |

## Score gap at every lambda (hard cells; the oracle is re-chosen per lambda)

| policy | lambda 0 | 5 | 20 | 100 | best-effort Mbit/s (hard) | gaming % (hard) | voice % (hard) |
|---|---|---|---|---|---|---|---|
| oracle (best setup per cell, lambda 20) | 1.35 | 0.39 | 0.00 | 0.35 | 2.47 | 3.06 | 0.000 |
| best single safe setup | 3.75 | 2.71 | 2.10 | 1.25 | 2.98 | 5.46 | 0.000 |
| PCF-reach strict (best of 4 per cell) | 22.37 | 21.97 | 23.27 | 32.64 | 2.25 | 24.07 | 0.000 |
| PCF-reach generous (best of 8 per cell) | 22.37 | 21.97 | 23.27 | 32.64 | 2.25 | 24.07 | 0.000 |
| nearest-neighbour lookup (nominal state) | 2.50 | 1.46 | 0.85 | 0.00 | 2.78 | 4.21 | 0.000 |
| nearest-neighbour lookup (measured-style states) | 2.27 | 1.25 | 0.68 | 0.07 | 2.72 | 3.98 | 0.000 |
| closed-form rule R0 | 0.72 | 0.20 | 1.14 | 8.58 | 2.28 | 2.42 | 0.000 |
| strict priority (vendor default) | 21.09 | 21.52 | 25.33 | 48.03 | 2.18 | 22.80 | 0.000 |
| shared queue (no scheduler) | 158.43 | 157.39 | 156.78 | 155.93 | 3.82 | 75.14 | 74.134 |
| 7 Oct one-setting-for-all | 47.39 | 46.43 | 46.04 | 46.40 | 2.65 | 49.10 | 0.000 |
| UPF agent, unmasked (run 1, 5 seeds, measured-style states) | 2.01 | 1.01 | 0.54 | 0.40 | 2.62 | 3.72 | 0.000 |
| UPF agent, unmasked (run 1, 5 seeds, nominal state) | 2.01 | 1.01 | 0.54 | 0.40 | 2.62 | 3.72 | 0.000 |
| UPF agent, projection-masked (run 1) | 2.57 | 1.53 | 0.92 | 0.07 | 2.79 | 4.28 | 0.000 |
| UPF agent, projection-masked (run 1, nominal state) | 2.57 | 1.53 | 0.92 | 0.07 | 2.79 | 4.28 | 0.000 |
| PCF-reach agent (run 1) | 20.45 | 20.83 | 24.48 | 46.35 | 2.18 | 22.15 | 0.000 |
| PCF-reach agent (run 1, nominal state) | 20.45 | 20.83 | 24.48 | 46.35 | 2.18 | 22.15 | 0.000 |

## Per cell (score gap at lambda 20 / gaming gap)

| cell | load | regime | oracle (best setup per cell, lambda 20) | best single safe setup | PCF-reach strict (best of 4 per cell) | PCF-reach generous (best of 8 per cell) | nearest-neighbour lookup (nominal state) | nearest-neighbour lookup (measured-style states) | closed-form rule R0 | strict priority (vendor default) | shared queue (no scheduler) | 7 Oct one-setting-for-all | UPF agent, unmasked (run 1, 5 seeds, measured-style states) | UPF agent, unmasked (run 1, 5 seeds, nominal state) | UPF agent, projection-masked (run 1) | UPF agent, projection-masked (run 1, nominal state) | PCF-reach agent (run 1) | PCF-reach agent (run 1, nominal state) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| grid-r0.6-g55 | 0.359 | light | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.35 / +0.35 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 |
| grid-r0.6-g75 | 0.469 | light | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.31 / +0.31 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 |
| grid-r0.6-g85 | 0.579 | light | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.43 / +0.43 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 |
| grid-r0.8-g55 | 0.474 | light | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.31 / +0.31 | 0.00 / +0.00 | 0.00 / +0.00 | 0.03 / +0.03 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 |
| grid-r0.8-g75 | 0.584 | light | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.43 / +0.43 | 0.00 / +0.00 | 0.02 / +0.02 | 0.13 / +0.13 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 |
| grid-r0.8-g85 | 0.694 | near capacity | 0.00 / +0.00 | 0.01 / +0.01 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.36 / +0.36 | 0.00 / +0.00 | 10.17 / +0.17 | 0.20 / +0.20 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 |
| grid-r1.0-g55 | 0.596 | light | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.43 / +0.43 | 0.00 / +0.00 | 174.14 / +74.14 | 52.79 / +52.79 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 |
| grid-r1.0-g75 | 0.816 | near capacity | 0.00 / +0.00 | 2.28 / +2.28 | 2.18 / +2.18 | 2.18 / +2.18 | 0.00 / +0.00 | 0.00 / +0.00 | 0.27 / +0.27 | 3.47 / +3.47 | 174.82 / +74.82 | 53.49 / +53.49 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 3.47 / +3.47 | 3.47 / +3.47 |
| grid-r1.0-g85 | 0.926 | near capacity | 0.00 / +0.00 | 0.37 / +0.37 | 33.28 / +24.68 | 33.28 / +24.68 | 0.00 / +0.00 | 0.00 / +0.00 | 4.54 / -2.50 | 36.63 / +27.28 | 171.93 / +71.93 | 49.88 / +49.88 | 0.17 / +0.17 | 0.17 / +0.17 | 0.42 / +0.42 | 0.42 / +0.42 | 33.95 / +25.20 | 33.95 / +25.20 |
| grid-r1.2-g55 | 0.711 | near capacity | 0.00 / +0.00 | 0.17 / +0.17 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.36 / +0.36 | 0.00 / +0.00 | 199.65 / +99.65 | 55.65 / +55.65 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 | 0.00 / +0.00 |
| grid-r1.2-g75 | 0.931 | near capacity | 0.00 / +0.00 | 4.67 / +4.67 | 31.91 / +26.99 | 31.91 / +26.99 | 0.00 / +0.00 | 0.00 / +0.00 | 1.27 / -2.34 | 35.41 / +29.42 | 195.57 / +95.57 | 50.11 / +50.11 | 1.01 / +1.01 | 1.01 / +1.01 | 0.00 / +0.00 | 0.00 / +0.00 | 33.31 / +27.96 | 33.31 / +27.96 |
| grid-r1.2-g85 | 1.041 | overload | 0.00 / +0.00 | 5.11 / +6.90 | 72.25 / +72.22 | 72.25 / +72.22 | 5.10 / +6.90 | 4.08 / +5.52 | 0.05 / +0.05 | 76.46 / +58.26 | 188.54 / +90.34 | 66.92 / +66.90 | 2.04 / +2.76 | 2.04 / +2.76 | 5.10 / +6.90 | 5.10 / +6.90 | 76.14 / +57.93 | 76.14 / +57.93 |
