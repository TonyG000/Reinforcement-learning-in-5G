# Offline selectors (T3): training table 48 mixes x 528 setups; noisy measured-style states; 12 grid cells x 100 states

Values: SLA score gap to the oracle at lambda 20 / gaming pp gap / best-effort-starving runs / voice-violating runs; mean ± std over 5 seeds.

| selector | training mixes | hard (6) | all (12) | near capacity (5) | overload (1) | light (6) |
|---|---|---|---|---|---|---|
| kNN (K = 3, run 1 lookup) | 12 | 1.11 ± 0.80 / +1.10 / 5.7 / 0.0 | 0.56 ± 0.40 / +0.55 / 6.7 / 0.0 | 0.77 ± 0.53 / +0.56 / 1.2 / 0.0 | 2.81 ± 2.34 / +3.80 / 4.5 / 0.0 | 0.00 ± 0.00 / +0.00 / 1.0 / 0.0 |
| MLP score regressor (argmax inside the feasible set) | 12 | 3.26 ± 2.68 / +2.04 / 11.6 / 0.0 | 1.63 ± 1.34 / +1.02 / 12.6 / 0.0 | 3.10 ± 3.42 / +2.28 / 3.6 / 0.0 | 4.08 ± 5.93 / +0.85 / 8.0 / 0.0 | 0.00 ± 0.00 / +0.00 / 1.0 / 0.0 |
| MLP classifier (best setup) | 12 | 2.29 ± 1.31 / -0.26 / 14.9 / 0.0 | 1.14 ± 0.66 / -0.13 / 15.9 / 0.0 | 1.29 ± 0.34 / -0.36 / 6.9 / 0.0 | 7.28 ± 6.67 / +0.21 / 8.0 / 0.0 | 0.00 ± 0.00 / +0.00 / 1.0 / 0.0 |
| HistGradientBoosting classifier (best setup) | 12 | 0.53 ± 1.06 / -0.07 / 10.0 / 0.0 | 0.27 ± 0.53 / -0.03 / 11.0 / 0.0 | 0.03 ± 0.06 / +0.03 / 0.0 / 0.0 | 3.05 ± 6.07 / -0.55 / 10.0 / 0.0 | 0.00 ± 0.00 / +0.00 / 1.0 / 0.0 |
| kNN (K = 3, run 1 lookup) | 24 | 0.58 ± 0.18 / +0.62 / 5.6 / 0.0 | 0.29 ± 0.09 / +0.31 / 6.6 / 0.0 | 0.16 ± 0.11 / +0.02 / 0.8 / 0.0 | 2.68 ± 1.37 / +3.62 / 4.8 / 0.0 | 0.00 ± 0.00 / +0.00 / 1.0 / 0.0 |
| MLP score regressor (argmax inside the feasible set) | 24 | 0.98 ± 0.79 / +1.15 / 4.0 / 0.0 | 0.49 ± 0.40 / +0.58 / 5.0 / 0.0 | 0.56 ± 0.56 / +0.56 / 0.0 / 0.0 | 3.07 ± 2.49 / +4.15 / 4.0 / 0.0 | 0.00 ± 0.00 / +0.00 / 1.0 / 0.0 |
| MLP classifier (best setup) | 24 | 2.84 ± 0.66 / +0.63 / 10.1 / 0.0 | 1.42 ± 0.33 / +0.32 / 11.1 / 0.0 | 1.60 ± 0.25 / +0.14 / 6.2 / 0.0 | 9.04 ± 4.81 / +3.10 / 3.9 / 0.0 | 0.00 ± 0.00 / +0.00 / 1.0 / 0.0 |
| HistGradientBoosting classifier (best setup) | 24 | 0.93 ± 1.22 / -0.38 / 13.6 / 0.0 | 0.46 ± 0.61 / -0.19 / 14.6 / 0.0 | 0.50 ± 0.44 / -0.35 / 3.6 / 0.0 | 3.05 ± 6.07 / -0.55 / 10.0 / 0.0 | 0.00 ± 0.00 / +0.00 / 1.0 / 0.0 |
| kNN (K = 3, run 1 lookup) | 48 | 0.58 ± 0.00 / +0.66 / 4.3 / 0.0 | 0.29 ± 0.00 / +0.33 / 5.3 / 0.0 | 0.06 ± 0.00 / -0.06 / 0.6 / 0.0 | 3.17 ± 0.00 / +4.28 / 3.8 / 0.0 | 0.00 ± 0.00 / +0.00 / 1.0 / 0.0 |
| MLP score regressor (argmax inside the feasible set) | 48 | 0.97 ± 0.03 / +1.27 / 0.0 / 0.0 | 0.48 ± 0.02 / +0.63 / 1.0 / 0.0 | 0.12 ± 0.04 / +0.12 / 0.0 / 0.0 | 5.18 ± 0.10 / +6.98 / 0.0 / 0.0 | 0.00 ± 0.00 / +0.00 / 1.0 / 0.0 |
| MLP classifier (best setup) | 48 | 1.38 ± 0.36 / +0.98 / 3.7 / 0.0 | 0.69 ± 0.18 / +0.49 / 4.7 / 0.0 | 0.64 ± 0.43 / -0.21 / 3.7 / 0.0 | 5.11 ± 0.00 / +6.90 / 0.0 / 0.0 | 0.00 ± 0.00 / +0.00 / 1.0 / 0.0 |
| HistGradientBoosting classifier (best setup) | 48 | 0.00 ± 0.00 / +0.01 / 10.0 / 0.0 | 0.00 ± 0.00 / +0.00 / 11.0 / 0.0 | 0.00 ± 0.00 / +0.00 / 0.0 / 0.0 | 0.02 ± 0.00 / +0.04 / 10.0 / 0.0 | 0.00 ± 0.00 / +0.00 / 1.0 / 0.0 |

Best selector at 48 mixes: **HistGradientBoosting classifier (best setup)**, hard-cell score gap 0.00 vs kNN 0.58; D2: **selector adds something** (criterion: at least 0.2 below kNN).

Learning curve (hard-cell score gap, mean over seeds):

| selector | 12 | 24 | 48 |
|---|---|---|---|
| kNN (K = 3, run 1 lookup) | 1.11 | 0.58 | 0.58 |
| MLP score regressor (argmax inside the feasible set) | 3.26 | 0.98 | 0.97 |
| MLP classifier (best setup) | 2.29 | 2.84 | 1.38 |
| HistGradientBoosting classifier (best setup) | 0.53 | 0.93 | 0.00 |
