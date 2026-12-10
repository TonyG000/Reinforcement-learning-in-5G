# Online learning (T4): cumulative regret over H decisions on S_true (ASSUMED reality gap, DECISIONS2 7), 20 schedules x 3 learner seeds per cell of the table

Values: cumulative regret mean ± std [bootstrap 95 % CI over schedules] / mean regret per decision / decisions to within epsilon (20-decision moving average below 0.3; fraction of sessions that get there) / violations per 100 decisions (voice, best-effort starvation) / switches per hour / fallback triggers / mask override rate.

## H = 360

| method | G0 | G1:0.5 | G1:1.8 | G2:0.5 | G2:1.0 |
|---|---|---|---|---|---|
| M1 frozen offline selector | 0.6 ± 0.0 [0.6, 0.6] / 0.002 / 20 (1.00) / 0.00, 9.15 / 4.5 / 0.0 / – | 38.5 ± 0.0 [38.5, 38.5] / 0.107 / 278 (0.80) / 0.00, 9.15 / 4.5 / 0.0 / – | 229.7 ± 0.0 [229.7, 229.7] / 0.638 / 339 (0.50) / 0.00, 9.15 / 4.5 / 0.0 / – | 408.3 ± 134.2 [349.9, 467.5] / 1.134 / 348 (0.15) / 0.00, 9.15 / 4.5 / 0.0 / – | 862.6 ± 264.0 [742.0, 975.6] / 2.396 / 360 (0.05) / 0.00, 9.15 / 4.5 / 0.0 / – |
| M2 PPO cold start (masked, 528) | 3438.2 ± 274.6 [3379.2, 3502.8] / 9.551 / 361 (0.00) / 0.00, 6.65 / 357.0 / 0.0 / 0.000 | 3432.3 ± 273.2 [3371.3, 3495.1] / 9.534 / 361 (0.00) / 0.00, 6.65 / 357.0 / 0.0 / 0.000 | 3512.0 ± 270.5 [3454.1, 3575.6] / 9.755 / 361 (0.00) / 0.00, 6.64 / 357.1 / 0.0 / 0.000 | 3873.5 ± 273.7 [3812.6, 3936.0] / 10.760 / 361 (0.00) / 0.00, 6.65 / 357.1 / 0.0 / 0.000 | 4356.2 ± 277.8 [4293.7, 4421.9] / 12.100 / 361 (0.00) / 0.00, 6.64 / 357.1 / 0.0 / 0.000 |
| M3 PPO warm start (masked, 528) | 158.4 ± 32.4 [152.5, 164.6] / 0.440 / 310 (0.58) / 0.00, 8.16 / 79.2 / 0.0 / 0.000 | 196.4 ± 32.8 [190.0, 202.8] / 0.546 / 342 (0.35) / 0.00, 8.13 / 79.5 / 0.0 / 0.000 | 386.9 ± 32.8 [380.5, 392.7] / 1.075 / 344 (0.35) / 0.00, 8.12 / 79.3 / 0.0 / 0.000 | 570.3 ± 133.1 [514.6, 628.3] / 1.584 / 353 (0.10) / 0.00, 8.16 / 79.3 / 0.0 / 0.000 | 1027.4 ± 255.0 [915.7, 1138.0] / 2.854 / 361 (0.00) / 0.00, 8.12 / 79.1 / 0.0 / 0.000 |
| M4 = M3 + safe fallback | 232.6 ± 33.5 [223.9, 239.7] / 0.646 / 310 (0.62) / 0.00, 2.64 / 61.2 / 9.5 / 0.000 | 270.8 ± 34.0 [262.6, 278.5] / 0.752 / 342 (0.35) / 0.00, 2.63 / 61.7 / 9.5 / 0.000 | 461.1 ± 34.6 [452.7, 468.5] / 1.281 / 344 (0.35) / 0.00, 2.63 / 61.6 / 9.5 / 0.000 | 648.0 ± 132.2 [591.8, 706.8] / 1.800 / 358 (0.10) / 0.00, 2.62 / 61.4 / 9.4 / 0.000 | 1110.7 ± 245.7 [1001.9, 1215.8] / 3.085 / 361 (0.00) / 0.00, 2.63 / 61.3 / 9.5 / 0.000 |
| M5 PCF-reach warm start (8 setups, drop-late default) | 7.5 ± 6.2 [5.9, 9.2] / 0.021 / 95 (1.00) / 0.00, 8.91 / 7.0 / 0.0 / 0.000 | 45.3 ± 5.9 [43.8, 46.9] / 0.126 / 298 (0.80) / 0.00, 8.92 / 7.0 / 0.0 / 0.000 | 236.4 ± 5.9 [234.9, 238.0] / 0.657 / 340 (0.50) / 0.00, 8.92 / 7.0 / 0.0 / 0.000 | 413.7 ± 138.5 [353.3, 473.6] / 1.149 / 349 (0.15) / 0.00, 8.91 / 7.1 / 0.0 / 0.000 | 866.6 ± 270.0 [750.5, 990.7] / 2.407 / 360 (0.05) / 0.00, 8.91 / 7.1 / 0.0 / 0.000 |
| M6 LinUCB (ridge prior) | 365.0 ± 69.7 [334.8, 395.7] / 1.014 / 299 (0.55) / 0.00, 4.64 / 50.3 / 0.0 / – | 396.6 ± 72.1 [366.0, 428.4] / 1.102 / 341 (0.35) / 0.00, 4.56 / 50.4 / 0.0 / – | 581.7 ± 80.6 [546.4, 618.5] / 1.616 / 344 (0.35) / 0.00, 3.69 / 57.2 / 0.0 / – | 800.5 ± 115.6 [753.4, 858.2] / 2.224 / 361 (0.00) / 0.00, 5.03 / 49.2 / 0.0 / – | 1266.8 ± 182.6 [1188.2, 1350.8] / 3.519 / 361 (0.00) / 0.00, 4.64 / 48.2 / 0.0 / – |
| M7 eps-greedy 0.05 on the selector | 254.4 ± 104.4 [229.7, 279.1] / 0.707 / 309 (0.73) / 0.00, 8.42 / 47.2 / 0.0 / – | 286.9 ± 104.3 [264.6, 310.4] / 0.797 / 344 (0.53) / 0.00, 8.41 / 46.7 / 0.0 / – | 453.6 ± 104.5 [431.0, 475.4] / 1.260 / 351 (0.40) / 0.00, 8.41 / 47.6 / 0.0 / – | 640.7 ± 178.4 [570.2, 710.5] / 1.780 / 358 (0.08) / 0.00, 8.41 / 46.8 / 0.0 / – | 1057.3 ± 272.0 [947.5, 1163.2] / 2.937 / 360 (0.03) / 0.00, 8.40 / 46.1 / 0.0 / – |
| M7 eps-greedy 0.10 on the selector | 419.0 ± 136.5 [380.8, 457.0] / 1.164 / 343 (0.58) / 0.00, 8.33 / 79.7 / 0.0 / – | 445.7 ± 136.1 [407.2, 485.6] / 1.238 / 352 (0.38) / 0.00, 8.33 / 79.6 / 0.0 / – | 594.9 ± 134.8 [557.0, 638.5] / 1.653 / 353 (0.35) / 0.00, 8.33 / 79.7 / 0.0 / – | 788.7 ± 180.0 [721.8, 855.5] / 2.191 / 360 (0.05) / 0.00, 8.33 / 78.2 / 0.0 / – | 1186.6 ± 246.2 [1086.0, 1277.5] / 3.296 / 361 (0.00) / 0.00, 8.32 / 77.5 / 0.0 / – |
| M3 without the mask |  |  | 390.7 ± 32.9 [383.5, 397.0] / 1.085 / 345 (0.35) / 0.00, 8.14 / 81.2 / 0.0 / – |  | 1030.8 ± 254.9 [920.5, 1135.0] / 2.863 / 361 (0.00) / 0.00, 8.13 / 80.7 / 0.0 / – |
| M3 with kappa = 1 (switch penalty) |  |  | 386.3 ± 32.4 [380.0, 392.0] / 1.073 / 344 (0.35) / 0.00, 8.15 / 77.8 / 0.0 / 0.000 |  | 1027.6 ± 256.5 [918.2, 1136.8] / 2.855 / 361 (0.00) / 0.00, 8.19 / 78.0 / 0.0 / 0.000 |
| M3 with lag = 1 |  |  | 406.1 ± 32.6 [398.1, 413.2] / 1.128 / 345 (0.35) / 0.00, 8.34 / 79.0 / 0.0 / 0.000 |  | 1046.6 ± 250.1 [943.6, 1154.6] / 2.907 / 361 (0.00) / 0.00, 8.34 / 78.6 / 0.0 / 0.000 |

## H = 1080

| method | G0 | G1:0.5 | G1:1.8 | G2:0.5 | G2:1.0 |
|---|---|---|---|---|---|
| M2 PPO cold start (masked, 528) |  |  | 9960.2 ± 461.0 [9830.0, 10088.6] / 9.222 / 1081 (0.07) / 0.00, 7.65 / 357.7 / 0.0 / 0.000 |  | 12353.8 ± 499.2 [12213.2, 12496.2] / 11.439 / 1081 (0.00) / 0.00, 7.48 / 357.6 / 0.0 / 0.000 |
| M3 PPO warm start (masked, 528) |  |  | 1131.6 ± 81.3 [1119.7, 1143.2] / 1.048 / 1065 (0.40) / 0.00, 9.23 / 77.5 / 0.0 / 0.000 |  | 3047.4 ± 754.9 [2697.4, 3383.6] / 2.822 / 1081 (0.00) / 0.00, 9.19 / 78.4 / 0.0 / 0.000 |

## Regret per regime (mean per decision, H = 360)

| method | gap | light | near capacity | overload |
|---|---|---|---|---|
| M1 frozen offline selector | G0 | 0.000 | 0.000 | 0.018 |
| M1 frozen offline selector | G1:0.5 | 0.000 | 0.253 | 0.018 |
| M1 frozen offline selector | G1:1.8 | 0.000 | 1.527 | 0.018 |
| M1 frozen offline selector | G2:0.5 | 1.279 | 0.997 | 0.948 |
| M1 frozen offline selector | G2:1.0 | 2.639 | 2.183 | 2.004 |
| M2 PPO cold start (masked, 528) | G0 | 2.084 | 12.371 | 40.250 |
| M2 PPO cold start (masked, 528) | G1:0.5 | 2.085 | 12.381 | 39.997 |
| M2 PPO cold start (masked, 528) | G1:1.8 | 2.090 | 13.037 | 39.340 |
| M2 PPO cold start (masked, 528) | G2:0.5 | 3.439 | 13.451 | 41.226 |
| M2 PPO cold start (masked, 528) | G2:1.0 | 4.878 | 14.698 | 42.446 |
| M3 PPO warm start (masked, 528) | G0 | 0.000 | 0.451 | 3.021 |
| M3 PPO warm start (masked, 528) | G1:0.5 | 0.000 | 0.705 | 3.021 |
| M3 PPO warm start (masked, 528) | G1:1.8 | 0.000 | 1.974 | 3.023 |
| M3 PPO warm start (masked, 528) | G2:0.5 | 1.280 | 1.474 | 3.965 |
| M3 PPO warm start (masked, 528) | G2:1.0 | 2.640 | 2.671 | 5.049 |
| M3 with kappa = 1 (switch penalty) | G1:1.8 | 0.000 | 1.963 | 3.060 |
| M3 with kappa = 1 (switch penalty) | G2:1.0 | 2.640 | 2.671 | 5.057 |
| M3 with lag = 1 | G1:1.8 | 0.027 | 2.010 | 3.326 |
| M3 with lag = 1 | G2:1.0 | 2.669 | 2.710 | 5.325 |
| M3 without the mask | G1:1.8 | 0.006 | 1.982 | 3.077 |
| M3 without the mask | G2:1.0 | 2.646 | 2.679 | 5.088 |
| M4 = M3 + safe fallback | G0 | 0.000 | 0.614 | 4.683 |
| M4 = M3 + safe fallback | G1:0.5 | 0.000 | 0.869 | 4.683 |
| M4 = M3 + safe fallback | G1:1.8 | 0.000 | 2.139 | 4.674 |
| M4 = M3 + safe fallback | G2:0.5 | 1.293 | 1.665 | 5.517 |
| M4 = M3 + safe fallback | G2:1.0 | 2.667 | 2.907 | 6.486 |
| M5 PCF-reach warm start (8 setups, drop-late default) | G0 | 0.000 | 0.014 | 0.177 |
| M5 PCF-reach warm start (8 setups, drop-late default) | G1:0.5 | 0.000 | 0.266 | 0.174 |
| M5 PCF-reach warm start (8 setups, drop-late default) | G1:1.8 | 0.000 | 1.540 | 0.174 |
| M5 PCF-reach warm start (8 setups, drop-late default) | G2:0.5 | 1.279 | 1.011 | 1.058 |
| M5 PCF-reach warm start (8 setups, drop-late default) | G2:1.0 | 2.639 | 2.197 | 2.065 |
| M6 LinUCB (ridge prior) | G0 | 0.000 | 1.217 | 6.081 |
| M6 LinUCB (ridge prior) | G1:0.5 | 0.000 | 1.433 | 6.053 |
| M6 LinUCB (ridge prior) | G1:1.8 | 0.000 | 2.693 | 5.925 |
| M6 LinUCB (ridge prior) | G2:0.5 | 1.362 | 2.291 | 7.054 |
| M6 LinUCB (ridge prior) | G2:1.0 | 2.787 | 3.475 | 8.128 |
| M7 eps-greedy 0.05 on the selector | G0 | 0.101 | 0.688 | 4.433 |
| M7 eps-greedy 0.05 on the selector | G1:0.5 | 0.102 | 0.907 | 4.416 |
| M7 eps-greedy 0.05 on the selector | G1:1.8 | 0.106 | 2.023 | 4.373 |
| M7 eps-greedy 0.05 on the selector | G2:0.5 | 1.314 | 1.638 | 5.280 |
| M7 eps-greedy 0.05 on the selector | G2:1.0 | 2.577 | 2.753 | 6.016 |
| M7 eps-greedy 0.10 on the selector | G0 | 0.214 | 1.305 | 6.155 |
| M7 eps-greedy 0.10 on the selector | G1:0.5 | 0.215 | 1.487 | 6.128 |
| M7 eps-greedy 0.10 on the selector | G1:1.8 | 0.218 | 2.479 | 6.132 |
| M7 eps-greedy 0.10 on the selector | G2:0.5 | 1.353 | 2.231 | 7.013 |
| M7 eps-greedy 0.10 on the selector | G2:1.0 | 2.539 | 3.304 | 7.797 |

## Verdicts

- D3 online value at G1:1.8: M3 386.9 vs M1 229.7 (-68 %) and M6 581.7 (+33 %): FAIL: no online gain in simulation by the 20 % criterion
- D3 online value at G2:1.0: M3 1027.4 vs M1 862.6 (-19 %) and M6 1266.8 (+19 %): FAIL: no online gain in simulation by the 20 % criterion
- D4 cold start at G1:1.8|H360: decisions to epsilon 361, reached in 0 % of sessions: cold start infeasible at this decision rate
- D4 cold start at G2:1.0|H360: decisions to epsilon 361, reached in 0 % of sessions: cold start infeasible at this decision rate
- D4 cold start at G1:1.8|H1080: decisions to epsilon 1081, reached in 7 % of sessions: cold start infeasible at this decision rate
- D4 cold start at G2:1.0|H1080: decisions to epsilon 1081, reached in 0 % of sessions: cold start infeasible at this decision rate
- D5 action set at G0: M3 (528) decisions to epsilon 310, cumulative 158.4; M5 (PCF-reach 8) 95, 7.5
- D5 action set at G1:0.5: M3 (528) decisions to epsilon 342, cumulative 196.4; M5 (PCF-reach 8) 298, 45.3
- D5 action set at G1:1.8: M3 (528) decisions to epsilon 344, cumulative 386.9; M5 (PCF-reach 8) 340, 236.4
- D5 action set at G2:0.5: M3 (528) decisions to epsilon 353, cumulative 570.3; M5 (PCF-reach 8) 349, 413.7
- D5 action set at G2:1.0: M3 (528) decisions to epsilon 361, cumulative 1027.4; M5 (PCF-reach 8) 360, 866.6
- D6 mask at G1:1.8: violations per 100 decisions masked 8.12 vs unmasked 8.14; cumulative regret 386.9 vs 390.7: mask claim does not stand
- D6 mask at G2:1.0: violations per 100 decisions masked 8.12 vs unmasked 8.13; cumulative regret 1027.4 vs 1030.8: mask claim does not stand
