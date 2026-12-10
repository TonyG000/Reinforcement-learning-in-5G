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
