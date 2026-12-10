# tb: gaps to the deployable oracle (oracle-A scored on B; APPROXIMATE oracle from halving), 100 noisy states per mix

Mixes 60; regimes light 29, near capacity 21, overload 10. Hardness: H1 5.14 (pass), H2 18.87 (pass), H3 5.74 (pass), H4 1 structures (fail) -> **EASY**.

| policy | light | near capacity | overload | hard (95 % CI) | all | gaming pp gap (hard) | voice-violating picks (hard) | starving picks (hard) | unkept picks |
|---|---|---|---|---|---|---|---|---|---|
| R4 (a 0.91, b 0.0) | 0.12 | 1.44 | 2.31 | 1.72 [0.68, 2.80] | 0.94 | +1.92 | 0.0 | 4.0 | 0.000 |
| R1 (theta 0.91) | 0.08 | 1.77 | 2.96 | 2.16 [0.73, 3.90] | 1.15 | +2.35 | 0.0 | 4.0 | 0.000 |
| hgb_reg [uniform] | 0.03 | 1.77 | 6.72 | 3.36 [1.25, 5.99] | 1.75 | +3.63 | 0.0 | 1.0 | 0.189 |
| PCF-reach strict, drop-late (best of set on training) | 5.39 | 4.70 | 1.28 | 3.60 [2.42, 4.82] | 4.46 | +3.84 | 0.0 | 2.0 | 0.000 |
| hgb_reg [curr] | 0.19 | 3.67 | 3.60 | 3.64 [2.24, 5.34] | 1.97 | +3.92 | 0.0 | 0.5 | 0.304 |
| knn [curr] | 0.04 | 3.03 | 5.15 | 3.72 [1.94, 5.62] | 1.94 | +3.96 | 0.0 | 0.9 | 0.102 |
| ppo [curr] | 0.04 | 1.91 | 8.30 | 3.97 [1.73, 6.67] | 2.07 | +4.25 | 0.0 | 1.3 | 0.064 |
| R0 (run 1 rule) | 5.39 | 4.70 | 3.41 | 4.29 [2.99, 5.55] | 4.82 | +4.60 | 0.0 | 2.0 | 0.000 |
| mlp_reg [curr] | 0.56 | 5.46 | 2.33 | 4.45 [2.73, 6.57] | 2.57 | +4.75 | 0.0 | 1.2 | 0.361 |
| rf_cls [curr] | 0.10 | 3.31 | 6.90 | 4.47 [2.18, 7.06] | 2.36 | +4.64 | 0.0 | 1.6 | 0.045 |
| hgb_cls [curr] | 0.12 | 4.04 | 5.56 | 4.53 [2.81, 6.58] | 2.40 | +4.62 | 0.0 | 2.5 | 0.100 |
| route 4 direct method (DM) (eps 0.05, N 10k) | 0.25 | 5.16 | 3.22 | 4.53 [2.52, 7.00] | 2.46 | +4.77 | 0.0 | 1.5 | 0.017 |
| route 4 doubly robust (DR) (eps 0.05, N 10k) | 0.06 | 5.13 | 4.42 | 4.90 [3.05, 7.01] | 2.56 | +5.11 | 0.0 | 1.8 | 0.001 |
| best single safe setup | -0.00 | 4.70 | 6.08 | 5.14 [3.34, 7.42] | 2.66 | +5.47 | 0.0 | 0.0 | 0.400 |
| knn [uniform] | 0.10 | 3.46 | 9.11 | 5.28 [2.57, 8.22] | 2.78 | +5.49 | 0.0 | 1.2 | 0.069 |
| PCF-reach generous, drop-late (best of set on training) | 0.15 | 5.34 | 6.57 | 5.74 [3.89, 8.02] | 3.03 | +6.06 | 0.0 | 0.0 | 0.000 |
| mlp_reg [uniform] | 0.18 | 4.94 | 7.73 | 5.84 [3.18, 8.85] | 3.11 | +6.13 | 0.0 | 0.3 | 0.334 |
| rf_cls [uniform] | 0.10 | 5.11 | 10.29 | 6.78 [3.36, 10.54] | 3.55 | +6.92 | 0.0 | 2.0 | 0.033 |
| hgb_cls [uniform] | 0.10 | 4.49 | 12.06 | 6.93 [3.19, 11.18] | 3.63 | +6.54 | 0.0 | 3.7 | 0.040 |
| ppo [uniform] | 0.10 | 4.39 | 12.64 | 7.06 [3.62, 10.93] | 3.69 | +6.77 | 0.0 | 2.8 | 0.097 |
| route 4 filtered BC (eps 0.05, N 10k) | 1.43 | 7.04 | 8.17 | 7.40 [4.61, 10.48] | 4.52 | +7.30 | 0.0 | 3.4 | 0.097 |
| PCF-reach strict, drop-when-full (best of set on training) | 5.39 | 5.68 | 19.73 | 10.22 [6.56, 14.60] | 7.88 | +9.25 | 0.0 | 4.0 | 0.000 |
| PCF-reach generous, drop-when-full (best of set on training) | 5.39 | 5.68 | 19.73 | 10.22 [6.56, 14.60] | 7.88 | +9.25 | 0.0 | 4.0 | 0.000 |
| R3 (theta 0.95, class policer) | 15.58 | 21.00 | 13.77 | 18.67 [13.63, 23.97] | 17.18 | +18.98 | 0.0 | 1.0 | 0.000 |
| R2 (strict priority + class policer) | 15.58 | 21.00 | 14.39 | 18.87 [13.90, 24.07] | 17.28 | +18.91 | 0.0 | 1.0 | 0.000 |
| strict priority | 0.10 | 5.65 | 50.95 | 20.26 [11.87, 29.89] | 10.52 | +16.54 | 0.0 | 13.0 | 0.000 |
| shared queue | 24.47 | 164.62 | 182.75 | 170.47 [154.19, 184.38] | 99.90 | +76.60 | 31.0 | 0.0 | 0.000 |

Oracle structures over hard-regime mixes: SP|late|none|1pf: 0.48, WFQ-gbr|late|none|1pf: 0.10, SP|tail|none|1pf: 0.10, SP|tail|none|1pc: 0.10, SP|late|none|1pc: 0.06, WFQ-pdb|late|none|1pf: 0.03, SP|late|flow|1pf: 0.03, SP|late|class|4pc.JSQB-pkt: 0.03, WFQ-gbr|late|none|4pc.RR-flow: 0.03, SP|late|none|4pc.JSQP-pkt: 0.03
