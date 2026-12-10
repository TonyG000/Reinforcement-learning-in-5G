# ta: gaps to the deployable oracle (oracle-A scored on B; APPROXIMATE oracle from halving), 100 noisy states per mix

Mixes 150; regimes light 69, near capacity 41, overload 40. Hardness: H1 4.45 (pass), H2 9.65 (pass), H3 3.37 (pass), H4 2 structures (fail) -> **EASY**.

| policy | light | near capacity | overload | hard (95 % CI) | all | gaming pp gap (hard) | voice-violating picks (hard) | starving picks (hard) | unkept picks |
|---|---|---|---|---|---|---|---|---|---|
| route 4 direct method (DM) (eps 0.05, N 10k) | -0.01 | 1.02 | 1.90 | 1.45 [0.98, 1.93] | 0.78 | +1.18 | 0.0 | 11.2 | 0.018 |
| ppo [curr] | -0.00 | 1.48 | 1.70 | 1.59 [0.98, 2.30] | 0.86 | +1.17 | 0.0 | 14.1 | 0.069 |
| route 4 doubly robust (DR) (eps 0.05, N 10k) | -0.01 | 1.35 | 2.39 | 1.86 [1.33, 2.43] | 1.00 | +1.44 | 0.0 | 11.9 | 0.008 |
| hgb_reg [curr] | -0.01 | 0.83 | 3.62 | 2.21 [1.20, 3.46] | 1.19 | +1.49 | 0.0 | 13.3 | 0.318 |
| knn [curr] | -0.01 | 2.13 | 3.32 | 2.72 [1.49, 4.26] | 1.46 | +1.42 | 0.7 | 11.5 | 0.046 |
| mlp_reg [curr] | 0.02 | 0.88 | 4.62 | 2.73 [1.42, 4.41] | 1.48 | +2.32 | 0.0 | 9.5 | 0.233 |
| PCF-reach generous, drop-late (best of set on training) | -0.01 | 2.25 | 4.52 | 3.37 [2.75, 4.04] | 1.81 | +3.56 | 0.0 | 0.0 | 0.000 |
| rf_cls [curr] | 0.00 | 3.86 | 3.75 | 3.81 [2.10, 5.86] | 2.06 | +2.64 | 0.4 | 15.9 | 0.024 |
| PCF-reach strict, drop-late (best of set on training) | 1.06 | 0.73 | 7.04 | 3.84 [2.80, 5.02] | 2.56 | -1.20 | 0.0 | 32.0 | 0.000 |
| hgb_reg [uniform] | -0.01 | 0.77 | 7.51 | 4.10 [2.66, 5.69] | 2.21 | +2.18 | 0.0 | 22.4 | 0.345 |
| best single safe setup | -0.01 | 2.32 | 6.64 | 4.45 [3.38, 5.66] | 2.40 | +4.63 | 0.0 | 1.0 | 0.347 |
| knn [uniform] | 0.00 | 6.14 | 5.51 | 5.83 [3.67, 8.24] | 3.15 | +4.12 | 0.7 | 17.2 | 0.045 |
| mlp_reg [uniform] | -0.01 | 4.54 | 7.88 | 6.19 [3.63, 9.42] | 3.34 | +4.93 | 0.0 | 18.2 | 0.321 |
| hgb_cls [curr] | 0.01 | 3.01 | 9.48 | 6.20 [3.36, 9.89] | 3.35 | +3.05 | 1.7 | 16.3 | 0.086 |
| ppo [uniform] | 0.00 | 5.06 | 8.99 | 7.00 [4.14, 10.09] | 3.78 | +4.61 | 0.0 | 25.9 | 0.156 |
| route 4 filtered BC (eps 0.05, N 10k) | 0.10 | 3.88 | 12.84 | 8.31 [6.23, 11.10] | 4.53 | +2.59 | 1.1 | 26.1 | 0.111 |
| R2 (strict priority + class policer) | 9.74 | 10.47 | 8.81 | 9.65 [8.20, 11.12] | 9.70 | +5.87 | 0.0 | 20.0 | 0.000 |
| rf_cls [uniform] | 0.00 | 8.36 | 15.45 | 11.86 [6.89, 17.21] | 6.41 | +7.53 | 1.7 | 28.6 | 0.033 |
| R0 (run 1 rule) | 1.06 | 0.73 | 25.43 | 12.93 [6.71, 20.12] | 7.47 | +0.09 | 10.0 | 22.0 | 0.000 |
| hgb_cls [uniform] | 0.00 | 6.53 | 19.67 | 13.02 [8.26, 18.55] | 7.03 | +6.62 | 2.7 | 29.7 | 0.072 |
| R4 (a 0.91, b 0.0) | 0.05 | 3.36 | 25.31 | 14.20 [7.29, 21.85] | 7.69 | +0.17 | 11.0 | 21.0 | 0.000 |
| R1 (theta 0.91) | 0.00 | 4.00 | 27.48 | 15.60 [8.91, 23.17] | 8.42 | +1.37 | 11.0 | 27.0 | 0.000 |
| R3 (theta 0.95, class policer) | 9.74 | 10.47 | 28.16 | 19.21 [12.91, 26.20] | 14.86 | +6.41 | 10.0 | 20.0 | 0.000 |
| PCF-reach strict, drop-when-full (best of set on training) | 1.06 | 3.66 | 47.75 | 25.43 [18.49, 33.16] | 14.22 | +20.01 | 0.0 | 33.0 | 0.000 |
| PCF-reach generous, drop-when-full (best of set on training) | 1.06 | 3.66 | 47.75 | 25.43 [18.49, 33.16] | 14.22 | +20.01 | 0.0 | 33.0 | 0.000 |
| strict priority | 0.00 | 9.60 | 78.82 | 43.78 [35.69, 51.81] | 23.64 | +34.00 | 0.0 | 55.0 | 0.000 |
| shared queue | 25.02 | 165.37 | 188.34 | 176.72 [167.39, 184.81] | 106.94 | +81.08 | 80.0 | 2.0 | 0.000 |

Oracle structures over hard-regime mixes: WFQ-pdb|late|none|1pf: 0.17, SP|tail|none|1pc: 0.12, SP|tail|none|1pf: 0.10, SP|late|none|1pc: 0.10, WFQ-pdb|late|class|1pf: 0.09, WFQ-gbr|late|none|1pc: 0.07, WFQ-gbr|late|none|1pf: 0.07, WFQ-gbr|late|class|1pf: 0.04, SP|tail|flow|1pf: 0.04, SP|late|none|1pf: 0.02, WFQ-gbr|late|class|4pc.RR-flow: 0.02, SP|late|flow|1pc: 0.02, WFQ-gbr|tail|flow|1pf: 0.01, WFQ-pdb|late|flow|1pc: 0.01, WFQ-pdb|late|class|1pc: 0.01, WFQ-gbr|tail|none|1pf: 0.01, WFQ-prio|late|none|1pf: 0.01, WFQ-gbr|late|class|1pc: 0.01, WFQ-gbr|late|none|4pc.RR-flow: 0.01, SP|tail|flow|1pc: 0.01, WFQ-gbr|late|flow|1pf: 0.01, SP|late|flow|1pf: 0.01
