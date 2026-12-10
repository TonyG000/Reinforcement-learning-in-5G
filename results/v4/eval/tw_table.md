# tw: gaps to the deployable oracle (oracle-A scored on B; APPROXIMATE oracle from halving), 100 noisy states per mix

Mixes 100; regimes light 50, near capacity 20, overload 30. Hardness: H1 3.24 (pass), H2 15.02 (pass), H3 2.37 (pass), H4 4 structures (pass) -> **HARD**.

| policy | light | near capacity | overload | hard (95 % CI) | all | gaming pp gap (hard) | voice-violating picks (hard) | starving picks (hard) | unkept picks |
|---|---|---|---|---|---|---|---|---|---|
| route 4 direct method (DM) (eps 0.05, N 10k) | -0.03 | 0.29 | 0.79 | 0.59 [0.27, 0.99] | 0.28 | +0.42 | 0.0 | 20.1 | 0.008 |
| ppo [curr] | 0.01 | 0.64 | 1.31 | 1.04 [0.58, 1.58] | 0.53 | +1.21 | 0.0 | 17.6 | 0.036 |
| route 4 doubly robust (DR) (eps 0.05, N 10k) | -0.02 | 0.68 | 1.69 | 1.29 [0.68, 1.98] | 0.63 | +0.36 | 0.0 | 18.6 | 0.028 |
| hgb_reg [uniform] | -0.02 | 0.13 | 2.43 | 1.51 [0.65, 2.54] | 0.74 | +1.60 | 0.0 | 18.1 | 0.198 |
| ppo [uniform] | 0.01 | 0.57 | 2.68 | 1.84 [1.00, 2.85] | 0.92 | +1.98 | 0.0 | 18.0 | 0.070 |
| rf_cls [uniform] | 0.01 | 1.22 | 2.56 | 2.02 [1.03, 3.38] | 1.02 | +1.66 | 0.2 | 21.3 | 0.038 |
| hgb_reg [curr] | 0.13 | 1.27 | 2.72 | 2.14 [1.43, 2.96] | 1.13 | +1.86 | 0.0 | 15.3 | 0.445 |
| PCF-reach generous, drop-late (best of set on training) | -0.02 | 1.46 | 2.98 | 2.37 [1.69, 3.06] | 1.18 | +3.03 | 0.0 | 1.0 | 0.000 |
| knn [curr] | -0.02 | 0.49 | 4.35 | 2.81 [1.19, 5.57] | 1.40 | +1.53 | 0.7 | 12.8 | 0.047 |
| mlp_reg [curr] | 0.03 | 0.76 | 4.59 | 3.06 [1.38, 5.24] | 1.55 | +0.99 | 0.9 | 17.9 | 0.255 |
| rf_cls [curr] | 0.00 | 0.98 | 4.53 | 3.11 [1.51, 5.48] | 1.56 | +0.95 | 0.9 | 21.1 | 0.038 |
| best single safe setup | -0.02 | 1.56 | 4.35 | 3.24 [2.18, 4.35] | 1.61 | +3.89 | 0.0 | 1.0 | 0.340 |
| knn [uniform] | 0.01 | 1.02 | 5.11 | 3.47 [2.31, 4.79] | 1.74 | +3.76 | 0.1 | 8.9 | 0.083 |
| mlp_reg [uniform] | 0.17 | 2.89 | 4.19 | 3.67 [1.85, 6.30] | 1.92 | +3.99 | 0.0 | 12.6 | 0.186 |
| hgb_cls [uniform] | 0.01 | 1.11 | 9.70 | 6.26 [2.66, 11.37] | 3.14 | +0.98 | 2.0 | 23.5 | 0.073 |
| PCF-reach strict, drop-late (best of set on training) | 0.75 | 1.22 | 12.24 | 7.83 [6.19, 9.48] | 4.29 | -2.33 | 0.0 | 30.0 | 0.000 |
| route 4 filtered BC (eps 0.05, N 10k) | 0.20 | 2.31 | 17.39 | 11.36 [7.89, 15.87] | 5.78 | -0.30 | 2.4 | 30.1 | 0.086 |
| R2 (strict priority + class policer) | 21.92 | 16.59 | 13.96 | 15.02 [12.77, 17.44] | 18.47 | +4.28 | 0.0 | 31.0 | 0.000 |
| hgb_cls [curr] | 0.17 | 1.88 | 28.89 | 18.09 [9.77, 27.61] | 9.13 | +4.80 | 6.2 | 23.9 | 0.096 |
| R0 (run 1 rule) | 0.75 | 1.22 | 34.42 | 21.14 [11.32, 32.03] | 10.95 | -0.72 | 11.0 | 30.0 | 0.000 |
| R4 (a 0.91, b 0.0) | 0.45 | 1.35 | 34.97 | 21.52 [11.53, 32.79] | 10.99 | -0.79 | 11.0 | 31.0 | 0.000 |
| R1 (theta 0.91) | -0.02 | 0.53 | 36.64 | 22.20 [12.20, 33.83] | 11.09 | -0.59 | 11.0 | 34.0 | 0.000 |
| R3 (theta 0.95, class policer) | 21.92 | 16.59 | 36.63 | 28.62 [18.40, 39.40] | 25.27 | +5.89 | 11.0 | 31.0 | 0.000 |
| PCF-reach strict, drop-when-full (best of set on training) | 0.75 | 3.97 | 79.82 | 49.48 [38.69, 60.40] | 25.12 | +39.08 | 0.0 | 30.0 | 0.000 |
| PCF-reach generous, drop-when-full (best of set on training) | 0.75 | 3.97 | 79.82 | 49.48 [38.69, 60.40] | 25.12 | +39.08 | 0.0 | 30.0 | 0.000 |
| strict priority | 0.01 | 5.40 | 91.09 | 56.81 [44.80, 68.62] | 28.41 | +45.53 | 0.0 | 35.0 | 0.000 |
| shared queue | 11.50 | 109.60 | 182.99 | 153.64 [136.81, 168.53] | 82.57 | +65.90 | 49.0 | 0.0 | 0.000 |

Oracle structures over hard-regime mixes: SP|tail|none|1pf: 0.16, WFQ-gbr|late|class|1pf: 0.12, WFQ-gbr|late|none|1pf: 0.12, SP|late|none|1pc: 0.10, WFQ-gbr|late|class|4pc.RR-flow: 0.08, WFQ-pdb|late|class|4pc.RR-flow: 0.06, WFQ-gbr|tail|none|1pf: 0.06, WFQ-pdb|late|class|1pf: 0.04, WFQ-pdb|late|none|1pf: 0.04, WFQ-pdb|late|class|1pc: 0.04, WFQ-pdb|late|flow|4pc.RR-flow: 0.04, SP|tail|none|1pc: 0.04, WFQ-gbr|late|flow|4pc.RR-flow: 0.02, WFQ-pdb|late|none|4pc.RR-flow: 0.02, SP|late|flow|1pf: 0.02, WFQ-gbr|late|class|1pc: 0.02, SP|late|none|4pc.JSQB-pkt: 0.02
