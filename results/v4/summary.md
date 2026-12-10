# results/v4/summary.md (overnight 4): every number below comes from a results file in results/v4/

## Verdicts

1. V5 oracle validation: FLAG: selection bias up to 0.78 points in the hard cells
2. TA hardness: H1 4.45 (pass), H2 9.65 (pass), H3 3.37 (pass), H4 2 structures with >= 10 % (fail) -> EASY (81 hard-regime mixes)
3. TB hardness: H1 5.14 (pass), H2 18.87 (pass), H3 5.74 (pass), H4 1 structures with >= 10 % (fail) -> EASY (31 hard-regime mixes)
4. W1: best learned route 4 direct method (DM) (eps 0.05, N 10k) 1.45 vs best non-learned PCF-reach generous, drop-late (best of set on training) 3.37 on T-A hard; difference +1.92 [CI +1.43, +2.43]; T-A EASY -> FAIL
5. W1-W (slice W, 294 mixes; prevalence among T-A 93 %): learned 0.96 vs non-learned 1.81, difference +0.85 [CI +0.61, +1.09] -> PASS (slice result)
6. W2 distillation of route 4 direct method (DM) (eps 0.05, N 10k) (hard gap 1.45): depth 3 / 4 / 5 trees hard gap 5.19 / 13.18 / 10.30 with 8 / 16 / 32 leaves -> FAIL (depth 4 within 0.3)
7. H-G (curriculum vs uniform; W gap uniform -> curr, T-A hard uniform -> curr): knn: 2.60 -> 1.46, 5.83 -> 2.72 (pass); rf_cls: 4.00 -> 1.90, 11.86 -> 3.81 (pass); hgb_cls: 5.39 -> 5.12, 13.02 -> 6.20 (pass); hgb_reg: 1.72 -> 1.37, 4.10 -> 2.21 (pass); mlp_reg: 2.97 -> 1.78, 6.19 -> 2.73 (pass); ppo: 2.99 -> 1.02, 7.00 -> 1.59 (pass) -> PASS
8. H-R1 (S1): gaps with >= 30 % regret reduction vs the frozen rule ['G0', 'G1:0.5', 'G1:1.0', 'G1:1.8', 'G1:3.0', 'G2:0.5', 'G2:1.0', 'G2:2.0']; harm gaps none; g* = G0 -> PASS
9. H-R1 (S2): gaps with >= 30 % regret reduction vs the frozen rule ['G0', 'G1:0.5', 'G1:1.0', 'G1:1.8', 'G1:3.0', 'G2:0.5', 'G2:1.0', 'G2:2.0']; harm gaps none; g* = G0 -> PASS
10. H-R2 (route 3a): cells where PPO beats the best non-learned policy by >= 0.1 per decision with CI > 0: ['0.5|0.5', '1.0|0.5', '2.0|0.5', '5.0|0.5'] -> PASS
11. H-R3 (route 3b, multi-class): not run; the simulator has three fixed class slots (DECISIONS4 7)
12. H-R4 (route 4, eps 0.05, N 10k, DR): -11.16 vs the full-table selector on T-A hard (<= 0.3 needed); +13.52 better than R* on W (>= 0.3 needed, CI [12.214714429586767, 14.81175138068868]) -> PASS
13. OUTCOME TABLE -> RL-on-top-of-the-rule paper, restricted to the conditions where a route holds
14. Surrogate: held-out Spearman 0.89 on 242 training mixes; on T-W predicted vs actual rule gap Spearman 0.52; R* = R2 (strict priority + class policer)

## T-A master table (eval/ta_table.md)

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


## T-B master table (eval/tb_table.md)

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


## T-W table (eval/tw_table.md)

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


## Oracle validation (T6) (validation.md)

# Oracle validation (T6) on the 12 grid cells

## V1 selection bias: in-sample oracle (seeds 1-10) scored on 10 new seeds (16-25)

| cell | regime | in-sample oracle | in-sample score | out-of-sample score of the same setup | bias | out-of-sample oracle | same structure |
|---|---|---|---|---|---|---|---|
| grid-r0.6-g55 | light | strict priority, 1 queue per class, drop when full, no bucket | 0.00 | 0.00 | +0.00 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | yes |
| grid-r0.6-g75 | light | strict priority, 1 queue per class, drop when full, no bucket | 0.00 | 0.00 | +0.00 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | yes |
| grid-r0.6-g85 | light | WFQ guaranteed-rate, 1 queue per class, drop when full, no bucket | 0.00 | 0.00 | +0.00 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | no |
| grid-r0.8-g55 | light | strict priority, 1 queue per class, drop when full, no bucket | 0.00 | 0.00 | +0.00 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | yes |
| grid-r0.8-g75 | light | strict priority, 1 queue per class, drop when full, no bucket | 0.00 | 0.00 | +0.00 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | yes |
| grid-r0.8-g85 | near capacity | strict priority, 1 queue per class, drop when full, no bucket | 0.00 | 0.00 | +0.00 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | yes |
| grid-r1.0-g55 | light | strict priority, 1 queue per class, drop when full, no bucket | 0.00 | 0.00 | +0.00 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | yes |
| grid-r1.0-g75 | near capacity | strict priority, 1 queue per class, drop late, no bucket | -0.10 | -0.08 | -0.02 | strict priority, 1 queue per class, drop late, no bucket (-0.08) | yes |
| grid-r1.0-g85 | near capacity | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket | -4.43 | -4.51 | +0.07 | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket (-4.51) | yes |
| grid-r1.2-g55 | near capacity | strict priority, 1 queue per class, drop when full, no bucket | 0.00 | 0.00 | +0.00 | strict priority, 1 queue per class, drop when full, no bucket (0.00) | yes |
| grid-r1.2-g75 | near capacity | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket | -4.43 | -4.51 | +0.08 | WFQ guaranteed-rate, 1 queue per class, drop late, no bucket (-4.51) | yes |
| grid-r1.2-g85 | overload | WFQ guaranteed-rate, 4 queues per class (RR-flow), oldest head of line, drop late, bucket per class | -11.19 | -11.97 | +0.78 | WFQ guaranteed-rate, 4 queues per class (RR-flow), round robin, drop late, bucket per class (-11.94) | yes |

Selection bias over the hard cells: mean +0.15, max |bias| 0.78 points.

## V2 oracle as a set (within 0.3 of the best or not separable by a one-sided paired bootstrap at 95 %)

| cell | set size (seeds 1-10) | structures (seeds 1-10) | set size (seeds 16-25) | structures (seeds 16-25) | structures agree |
|---|---|---|---|---|---|
| grid-r0.6-g55 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | yes |
| grid-r0.6-g75 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | yes |
| grid-r0.6-g85 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | yes |
| grid-r0.8-g55 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | yes |
| grid-r0.8-g75 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | yes |
| grid-r0.8-g85 | 176 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | 150 | 64: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | yes |
| grid-r1.0-g55 | 110 | 40: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | 122 | 48: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | yes |
| grid-r1.0-g75 | 44 | 16: SP|late|flow|1pc, SP|late|flow|1pf, SP|late|flow|4pc.JSQB-flow, SP|late|flow|4pc.JSQB-pkt, SP|late|flow|4pc.JSQP-flow, SP|late|flow|4pc.JSQP-pkt, SP|late|flow|4 | 22 | 8: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | yes |
| grid-r1.0-g85 | 36 | 16: WFQ-gbr|late|flow|1pc, WFQ-gbr|late|flow|1pf, WFQ-gbr|late|flow|4pc.JSQB-flow, WFQ-gbr|late|flow|4pc.JSQB-pkt, WFQ-gbr|late|flow|4pc.JSQP-flow, WFQ-gbr|late|flo | 51 | 32: WFQ-gbr|late|flow|1pc, WFQ-gbr|late|flow|1pf, WFQ-gbr|late|flow|4pc.JSQB-flow, WFQ-gbr|late|flow|4pc.JSQB-pkt, WFQ-gbr|late|flow|4pc.JSQP-flow, WFQ-gbr|late|flo | yes |
| grid-r1.2-g55 | 66 | 24: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | 66 | 24: SP|late|none|1pc, SP|late|none|1pf, SP|late|none|4pc.JSQB-flow, SP|late|none|4pc.JSQB-pkt, SP|late|none|4pc.JSQP-flow, SP|late|none|4pc.JSQP-pkt, SP|late|none|4 | yes |
| grid-r1.2-g75 | 80 | 32: SP|late|flow|1pc, SP|late|flow|1pf, SP|late|flow|4pc.JSQB-flow, SP|late|flow|4pc.JSQB-pkt, SP|late|flow|4pc.JSQP-flow, SP|late|flow|4pc.JSQP-pkt, SP|late|flow|4 | 76 | 32: SP|late|flow|1pc, SP|late|flow|1pf, SP|late|flow|4pc.JSQB-flow, SP|late|flow|4pc.JSQB-pkt, SP|late|flow|4pc.JSQP-flow, SP|late|flow|4pc.JSQP-pkt, SP|late|flow|4 | yes |
| grid-r1.2-g85 | 36 | 24: WFQ-gbr|late|class|1pc, WFQ-gbr|late|class|1pf, WFQ-gbr|late|class|4pc.JSQB-flow, WFQ-gbr|late|class|4pc.JSQB-pkt, WFQ-gbr|late|class|4pc.JSQP-flow, WFQ-gbr|lat | 35 | 24: WFQ-gbr|late|class|1pc, WFQ-gbr|late|class|1pf, WFQ-gbr|late|class|4pc.JSQB-flow, WFQ-gbr|late|class|4pc.JSQB-pkt, WFQ-gbr|late|class|4pc.JSQP-flow, WFQ-gbr|lat | yes |

## V3 sensitivity: oracle structure per cell under score variants (seeds 1-10)

| variant | r0.6-g55 | r0.6-g75 | r0.6-g85 | r0.8-g55 | r0.8-g75 | r0.8-g85 | r1.0-g55 | r1.0-g75 | r1.0-g85 | r1.2-g55 | r1.2-g75 | r1.2-g85 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| lambda 0 | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|late|none|1pc | SP|late|none|1pc | SP|tail|none|1pc | SP|late|none|1pc | SP|late|class|1pc |
| lambda 5 | SP|tail|none|1pc | SP|tail|none|1pc | WFQ-gbr|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|late|none|1pc | SP|late|flow|4pc.RR-flow | SP|tail|none|1pc | SP|late|flow|4pc.RR-flow | WFQ-gbr|late|class|4pc.RR-flow |
| lambda 20 (base) | SP|tail|none|1pc | SP|tail|none|1pc | WFQ-gbr|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|late|none|1pc | WFQ-gbr|late|none|1pc | SP|tail|none|1pc | WFQ-gbr|late|none|1pc | WFQ-gbr|late|class|4pc.RR-flow |
| lambda 100 | SP|tail|none|1pc | SP|tail|none|1pc | WFQ-gbr|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|late|none|1pc | WFQ-gbr|late|none|1pc | SP|tail|none|1pc | WFQ-gbr|late|none|1pc | WFQ-pdb|late|class|1pc |
| legacy budgets | SP|tail|none|1pc | SP|tail|none|1pc | WFQ-gbr|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|4pc.JSQP-pkt | WFQ-gbr|tail|none|4pc.JSQB-pkt | SP|tail|none|1pc | WFQ-gbr|tail|none|4pc.JSQB-pkt | WFQ-gbr|tail|class|4pc.JSQP-pkt |
| floor 3 % | SP|tail|none|1pc | SP|tail|none|1pc | WFQ-gbr|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|late|none|1pc | WFQ-gbr|late|none|1pc | SP|tail|none|1pc | SP|late|flow|4pc.RR-flow | WFQ-gbr|late|class|4pc.RR-flow |
| floor 10 % | SP|tail|none|1pc | SP|tail|none|1pc | WFQ-gbr|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|late|none|4pc.JSQB-pkt | SP|tail|class|1pc | SP|tail|none|1pc | WFQ-gbr|late|class|1pf | WFQ-pdb|late|class|1pc |
| voice threshold 2 % | SP|tail|none|1pc | SP|tail|none|1pc | WFQ-gbr|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|tail|none|1pc | SP|late|none|1pc | WFQ-gbr|late|none|1pc | SP|tail|none|1pc | WFQ-gbr|late|none|1pc | WFQ-gbr|late|class|4pc.RR-flow |

## V4 analytic cross-check (seeds 1-10)

| cell | load | pairs (outer, bucket, queue) where drop late beats drop when full / total | mean gain of drop late (points) | Eq. 3 predicts | oracle outer rule | agrees |
|---|---|---|---|---|---|---|
| grid-r0.6-g55 | 0.359 | 0 / 264 | +0.00 | SP | SP | tie |
| grid-r0.6-g75 | 0.469 | 0 / 264 | +0.00 | SP | SP | tie |
| grid-r0.6-g85 | 0.579 | 0 / 264 | +0.00 | SP | WFQ-gbr | tie |
| grid-r0.8-g55 | 0.474 | 44 / 264 | +0.01 | SP | SP | tie |
| grid-r0.8-g75 | 0.584 | 88 / 264 | +0.02 | SP | SP | tie |
| grid-r0.8-g85 | 0.694 | 132 / 264 | +0.05 | SP | SP | tie |
| grid-r1.0-g55 | 0.596 | 110 / 264 | +7.62 | SP | SP | tie |
| grid-r1.0-g75 | 0.816 | 216 / 264 | +23.07 | SP | SP | yes |
| grid-r1.0-g85 | 0.926 | 231 / 264 | +31.24 | SP | WFQ-gbr | NO |
| grid-r1.2-g55 | 0.711 | 153 / 264 | +14.00 | SP | SP | yes |
| grid-r1.2-g75 | 0.931 | 233 / 264 | +46.05 | SP | WFQ-gbr | NO |
| grid-r1.2-g85 | 1.041 | 264 / 264 | +63.67 | WFQ | WFQ-gbr | yes |

Cells where the oracle contradicts Eq. 3 (not a tie): ['grid-r1.0-g85', 'grid-r1.2-g75'] (the knee lies between 0.88 and 0.92 on this traffic, B1 of run 2).

## V5 verdict: **FLAG**

- selection bias up to 0.78 points in the hard cells


## Route 1 break-even map (online/breakeven.md)

# Route 1 break-even map (ASSUMED reality gaps; regret on the gapped scores; 40 schedules x 3 seeds, H = 360)

Values: cumulative regret mean ± std / violations per 100 decisions (voice + starvation) / fallback triggers / switches per hour; reductions = 1 - hybrid / comparator with paired bootstrap 95 % CI over schedules.

## schedule source S1

| gap | hybrid H | H no fallback | LinUCB | PPO warm | frozen R* | frozen selector | M5 (route 4 prior) | H vs R* reduction [CI] | H vs selector reduction [CI] |
|---|---|---|---|---|---|---|---|---|---|
| G0 | 501.3 ± 15.5 / 8.33 / 5.9 / 192 | 35.1 ± 4.8 / 8.33 / 0.0 / 216 | 489.2 ± 19.5 / 8.33 / 5.9 / 109 | 479.6 ± 17.8 / 8.32 / 6.0 / 38 | 2000.9 ± 0.0 / 8.33 / 5.9 / 0 | 478.5 ± 15.2 / 8.33 / 5.9 / 24 | 559.4 ± 40.9 / 8.30 / 5.9 / 184 | +75 % [+75, +75] | -5 % [-5, -4] |
| G1:0.5 | 517.9 ± 16.5 / 8.33 / 5.9 / 193 | 54.4 ± 4.9 / 8.33 / 0.0 / 220 | 500.5 ± 21.1 / 8.33 / 5.9 / 93 | 509.5 ± 17.9 / 8.32 / 5.9 / 38 | 2030.9 ± 0.0 / 8.33 / 5.9 / 0 | 508.5 ± 15.2 / 8.33 / 5.9 / 24 | 568.2 ± 37.0 / 8.29 / 5.9 / 183 | +74 % [+74, +75] | -2 % [-2, -1] |
| G1:1.0 | 530.5 ± 18.0 / 8.33 / 5.9 / 191 | 69.0 ± 6.3 / 8.33 / 0.0 / 222 | 500.3 ± 24.9 / 8.33 / 5.9 / 94 | 539.4 ± 17.9 / 8.32 / 5.9 / 38 | 2060.9 ± 0.0 / 8.33 / 5.9 / 0 | 538.5 ± 15.2 / 8.33 / 5.9 / 24 | 578.1 ± 37.9 / 8.27 / 5.9 / 182 | +74 % [+74, +75] | +1 % [+1, +2] |
| G1:1.8 | 544.0 ± 20.8 / 8.33 / 5.9 / 185 | 83.7 ± 9.3 / 8.31 / 0.0 / 221 | 500.5 ± 27.2 / 8.33 / 5.9 / 94 | 587.2 ± 17.8 / 8.32 / 5.9 / 38 | 2108.9 ± 0.0 / 8.33 / 5.9 / 0 | 586.5 ± 15.2 / 8.33 / 5.9 / 24 | 589.4 ± 40.6 / 8.25 / 5.9 / 178 | +74 % [+74, +75] | +7 % [+6, +8] |
| G1:3.0 | 556.4 ± 24.8 / 8.33 / 5.9 / 182 | 94.2 ± 12.8 / 8.29 / 0.0 / 219 | 498.2 ± 20.8 / 8.33 / 5.9 / 100 | 658.8 ± 17.8 / 8.32 / 6.0 / 38 | 2180.9 ± 0.0 / 8.33 / 5.9 / 0 | 658.5 ± 15.2 / 8.33 / 5.9 / 24 | 603.3 ± 39.6 / 8.21 / 5.9 / 169 | +74 % [+74, +75] | +15 % [+15, +16] |
| G2:0.5 | 671.8 ± 54.3 / 8.33 / 5.9 / 182 | 193.5 ± 43.3 / 8.33 / 0.0 / 207 | 609.6 ± 70.5 / 8.33 / 5.9 / 25 | 702.2 ± 81.5 / 8.33 / 6.0 / 38 | 2188.6 ± 128.2 / 8.33 / 5.9 / 0 | 700.2 ± 80.3 / 8.33 / 5.9 / 24 | 741.8 ± 62.4 / 8.30 / 5.9 / 178 | +69 % [+69, +70] | +4 % [+1, +7] |
| G2:1.0 | 793.2 ± 103.0 / 8.33 / 5.9 / 152 | 286.6 ± 76.4 / 8.33 / 0.0 / 176 | 747.4 ± 134.4 / 8.33 / 5.9 / 16 | 950.4 ± 159.6 / 8.32 / 6.0 / 38 | 2401.8 ± 261.4 / 8.33 / 5.9 / 0 | 947.4 ± 158.5 / 8.33 / 5.9 / 24 | 893.5 ± 112.2 / 8.27 / 5.9 / 161 | +67 % [+66, +68] | +16 % [+12, +21] |
| G2:2.0 | 988.0 ± 231.0 / 8.33 / 5.9 / 98 | 420.4 ± 164.5 / 8.30 / 0.0 / 112 | 1025.3 ± 249.2 / 8.33 / 5.9 / 14 | 1464.1 ± 320.5 / 8.32 / 6.0 / 38 | 2845.6 ± 529.5 / 8.33 / 5.9 / 0 | 1459.0 ± 320.5 / 8.33 / 5.9 / 24 | 1136.7 ± 214.3 / 8.22 / 5.9 / 132 | +65 % [+63, +68] | +32 % [+26, +38] |

## schedule source S2

| gap | hybrid H | H no fallback | LinUCB | PPO warm | frozen R* | frozen selector | M5 (route 4 prior) | H vs R* reduction [CI] | H vs selector reduction [CI] |
|---|---|---|---|---|---|---|---|---|---|
| G0 | 879.2 ± 479.4 / 6.98 / 7.8 / 173 | 256.6 ± 131.5 / 7.33 / 0.0 / 217 | 792.7 ± 532.8 / 6.93 / 7.7 / 114 | 935.6 ± 544.9 / 8.99 / 9.9 / 50 | 4997.7 ± 1030.1 / 8.65 / 7.1 / 0 | 880.4 ± 526.3 / 8.48 / 9.2 / 20 | 815.3 ± 492.6 / 7.25 / 7.7 / 172 | +82 % [+80, +85] | +0 % [-13, +11] |
| G1:0.5 | 879.1 ± 470.4 / 6.88 / 7.8 / 171 | 272.9 ± 132.7 / 7.28 / 0.0 / 219 | 739.9 ± 468.8 / 6.62 / 7.1 / 117 | 970.2 ± 538.2 / 8.99 / 9.9 / 51 | 5037.1 ± 1028.0 / 8.65 / 7.1 / 0 | 913.1 ± 522.1 / 8.48 / 9.2 / 20 | 859.4 ± 495.8 / 7.31 / 7.9 / 172 | +83 % [+80, +85] | +4 % [-9, +14] |
| G1:1.0 | 905.6 ± 488.3 / 7.08 / 7.8 / 171 | 290.9 ± 137.1 / 7.19 / 0.0 / 219 | 761.6 ± 477.4 / 6.61 / 7.1 / 108 | 1005.4 ± 531.9 / 8.99 / 9.9 / 51 | 5077.6 ± 1025.9 / 8.65 / 7.1 / 0 | 946.8 ± 518.2 / 8.48 / 9.2 / 20 | 884.1 ± 488.1 / 7.30 / 7.8 / 173 | +82 % [+80, +85] | +4 % [-6, +14] |
| G1:1.8 | 935.2 ± 486.0 / 7.28 / 8.0 / 169 | 309.4 ± 140.2 / 7.09 / 0.0 / 220 | 768.0 ± 458.1 / 6.60 / 7.0 / 109 | 1063.4 ± 522.7 / 8.99 / 9.9 / 51 | 5143.8 ± 1022.7 / 8.65 / 7.1 / 0 | 1002.3 ± 513.3 / 8.48 / 9.2 / 20 | 949.5 ± 502.7 / 7.36 / 8.0 / 172 | +82 % [+79, +84] | +7 % [-4, +16] |
| G1:3.0 | 989.1 ± 485.4 / 7.56 / 8.1 / 163 | 336.1 ± 142.3 / 6.79 / 0.0 / 220 | 760.4 ± 506.5 / 6.56 / 7.0 / 104 | 1154.1 ± 513.0 / 8.99 / 9.9 / 51 | 5247.0 ± 1019.7 / 8.65 / 7.1 / 0 | 1089.3 ± 511.8 / 8.48 / 9.2 / 20 | 1031.9 ± 483.1 / 7.36 / 8.2 / 168 | +81 % [+79, +84] | +9 % [+0, +17] |
| G2:0.5 | 1056.5 ± 493.2 / 6.80 / 7.7 / 165 | 401.6 ± 133.7 / 7.28 / 0.0 / 208 | 836.8 ± 502.8 / 6.44 / 7.2 / 43 | 1160.2 ± 540.3 / 8.98 / 9.9 / 51 | 5182.0 ± 1020.3 / 8.65 / 7.1 / 0 | 1107.0 ± 525.3 / 8.48 / 9.2 / 20 | 1023.6 ± 535.4 / 7.38 / 8.0 / 164 | +80 % [+77, +82] | +5 % [-6, +13] |
| G2:1.0 | 1144.8 ± 516.2 / 6.82 / 7.7 / 146 | 490.9 ± 169.7 / 7.21 / 0.0 / 182 | 972.3 ± 494.0 / 6.63 / 7.2 / 38 | 1402.9 ± 561.0 / 8.97 / 9.9 / 51 | 5385.7 ± 1034.8 / 8.65 / 7.1 / 0 | 1353.0 ± 548.3 / 8.48 / 9.2 / 20 | 1177.4 ± 577.8 / 7.44 / 8.1 / 156 | +79 % [+76, +81] | +15 % [+9, +22] |
| G2:2.0 | 1333.6 ± 638.2 / 7.13 / 7.7 / 111 | 629.5 ± 248.4 / 7.37 / 0.0 / 130 | 1217.8 ± 612.1 / 6.82 / 7.3 / 33 | 1926.9 ± 672.0 / 8.97 / 9.9 / 51 | 5829.2 ± 1127.6 / 8.65 / 7.1 / 0 | 1881.2 ± 654.7 / 8.48 / 9.2 / 20 | 1400.8 ± 677.5 / 7.61 / 8.3 / 132 | +77 % [+74, +80] | +29 % [+23, +36] |

H-R1 on S1: gaps with >= 30 % reduction vs R* (CI > 0, violations within 0.5): ['G0', 'G1:0.5', 'G1:1.0', 'G1:1.8', 'G1:3.0', 'G2:0.5', 'G2:1.0', 'G2:2.0']; gaps where the hybrid exceeds 1.1 x R*: none -> **PASS**
H-R1 on S2: gaps with >= 30 % reduction vs R* (CI > 0, violations within 0.5): ['G0', 'G1:0.5', 'G1:1.0', 'G1:1.8', 'G1:3.0', 'G2:0.5', 'G2:1.0', 'G2:2.0']; gaps where the hybrid exceeds 1.1 x R*: none -> **PASS**


## Route 3a (kappa, p) map (route3a/map.md)

# Route 3a: switching cost kappa x persistence p (test schedules from the pooled test mixes; reward per decision; PPO minus the best non-learned policy with paired bootstrap 95 % CI over 50 schedules)

| kappa | p | greedy | lookahead | hysteresis | PPO | best non-learned | PPO minus best non-learned [CI] | switches/h greedy / hysteresis / PPO |
|---|---|---|---|---|---|---|---|---|
| 0.0 | 0.5 | -3.04 | -3.04 | -3.02 | -2.94 | hysteresis | +0.08 [-0.01, 0.17] | 109 / 41 / 0 |
| 0.0 | 0.9 | -3.10 | -3.10 | -2.96 | -3.20 | hysteresis | -0.24 [-0.42, -0.05] | 26 / 10 / 0 |
| 0.0 | 0.98 | -3.00 | -3.00 | -2.94 | -3.21 | hysteresis | -0.27 [-0.80, 0.27] | 12 / 5 / 0 |
| 0.5 | 0.5 | -3.20 | -3.06 | -3.08 | -2.94 | lookahead | +0.12 [0.02, 0.21] | 109 / 41 / 0 |
| 0.5 | 0.9 | -3.14 | -3.05 | -2.97 | -3.20 | hysteresis | -0.22 [-0.41, -0.02] | 26 / 10 / 0 |
| 0.5 | 0.98 | -3.02 | -3.01 | -2.94 | -3.21 | hysteresis | -0.27 [-0.77, 0.31] | 12 / 5 / 0 |
| 1.0 | 0.5 | -3.35 | -3.11 | -3.14 | -2.94 | lookahead | +0.17 [0.08, 0.26] | 109 / 41 / 0 |
| 1.0 | 0.9 | -3.18 | -3.07 | -2.99 | -3.20 | hysteresis | -0.21 [-0.40, -0.01] | 26 / 10 / 0 |
| 1.0 | 0.98 | -3.04 | -3.03 | -2.95 | -3.09 | hysteresis | -0.14 [-0.53, 0.28] | 12 / 5 / 0 |
| 2.0 | 0.5 | -3.65 | -3.15 | -3.25 | -2.94 | lookahead | +0.21 [0.13, 0.29] | 109 / 41 / 0 |
| 2.0 | 0.9 | -3.25 | -3.11 | -3.02 | -3.20 | hysteresis | -0.18 [-0.36, 0.01] | 26 / 10 / 0 |
| 2.0 | 0.98 | -3.07 | -3.05 | -2.97 | -3.09 | hysteresis | -0.12 [-0.52, 0.29] | 12 / 5 / 0 |
| 5.0 | 0.5 | -4.56 | -3.54 | -3.60 | -2.94 | lookahead | +0.59 [0.51, 0.67] | 109 / 41 / 0 |
| 5.0 | 0.9 | -3.47 | -3.17 | -3.10 | -3.20 | hysteresis | -0.10 [-0.27, 0.09] | 26 / 10 / 0 |
| 5.0 | 0.98 | -3.17 | -3.10 | -3.01 | -3.09 | hysteresis | -0.08 [-0.48, 0.36] | 12 / 5 / 0 |

H-R2: cells where PPO beats the best non-learned policy by >= 0.1 per decision with CI excluding 0: ['0.5|0.5', '1.0|0.5', '2.0|0.5', '5.0|0.5'].

Reading (written after the result): the PPO policy switches 0 times per hour in every cell, that is, it collapsed to one fixed setup and its reward (-2.94 at p = 0.5, -3.09 to -3.21 elsewhere) does not depend on kappa; it beats the switching rules only where traffic changes every other decision (p = 0.5) and switching is penalised, and loses to the hysteresis rule at p = 0.9 (CI excludes 0 for kappa <= 1). A "best fixed arm" comparator was not pre-registered; the reader should take the p = 0.5 cells as "never switching beats switching" rather than as a learned sequential policy.


## Route 4 data-efficiency curves (route4/curves.md)

# Route 4: log-trained policies (data-efficiency curves): gap on the T-A hard regime / on slice W

Reference full-table selector: 13.02 / 5.39; best heuristic R*: 9.65 / 14.73; |W| = 294.

| epsilon | N | filtered BC | direct method | doubly robust |
|---|---|---|---|---|
| 0.0 | 1000 | 9.09 / 5.82 | 6.84 / 4.55 | 6.84 / 4.55 |
| 0.0 | 10000 | 43.42 / 22.10 | 7.45 / 4.74 | 7.45 / 4.74 |
| 0.0 | 100000 | 30.78 / 13.78 | 9.47 / 4.24 | 9.47 / 4.24 |
| 0.05 | 1000 | 14.31 / 6.94 | 3.28 / 2.66 | 3.01 / 2.19 |
| 0.05 | 10000 | 8.31 / 4.97 | 1.45 / 0.96 | 1.86 / 1.21 |
| 0.05 | 100000 | 42.68 / 21.35 | 1.97 / 1.25 | 2.15 / 1.34 |
| 0.2 | 1000 | 10.30 / 6.17 | 4.12 / 2.71 | 3.65 / 2.55 |
| 0.2 | 10000 | 4.54 / 2.15 | 1.58 / 0.98 | 1.71 / 1.09 |
| 0.2 | 100000 | 7.79 / 4.99 | 1.65 / 1.02 | 1.47 / 0.93 |

H-R4 (eps 0.05, N 10k, DR): within -11.16 of the full-table selector on T-A hard (needs <= 0.3); +13.52 better than R* on W (needs >= 0.3, CI (12.214714429586767, 14.81175138068868)) -> **PASS**

