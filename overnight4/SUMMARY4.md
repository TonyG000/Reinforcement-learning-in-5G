# Overnight 4 (19/20 Oct 2026): summary and handoff (final, 07:02 Africa/Cairo; branch overnight-2026-10-20, tag frozen-v4)

## Verdict block (pre-registered criteria, FROZEN/prereg.md; every number from results/v4/; test oracles are APPROXIMATE (halving); online gaps are ASSUMED)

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

Notes on validity: V5 is FLAG (selection bias up to 0.78 points in the overload grid cell, mean +0.15 over the hard cells; oracle-set structures agree across seed sets in the other cells), so every grid-based number (route 1 schedule source S1, the grid rows) is marked UNVALIDATED for the overload cell; T-B is included; H-R3 not run (route 3b needs a simulator change). The frozen rule R* = R2 is weak on the grid and on the test sets (DECISIONS4 16, 20, 22), which inflates every 'vs the rule' pass and the size of slice W; the 'vs the selector' and 'vs PCF-reach drop-late' numbers are the ones to read.

## The three biggest problems
1. **The frozen rule R* is the wrong baseline for the grid and for slice W.** R* = R2 (strict priority + class policer) was chosen by training score on UNIFORM+CURRICULUM, where the curriculum had been selected to defeat the threshold rules; on the grid R2 is 5.6 points per decision behind the oracle and on T-A 9.65 behind, so "the hybrid cuts regret vs the frozen rule" (route 1, S1) and "slice W covers 93 % of T-A" are statements about R2's weakness. The informative comparisons are hybrid vs frozen selector (route 1) and learned vs PCF-reach drop-late (W1, 3.37), which the tables also carry. A pre-registered rule R* chosen on UNIFORM only (R1, theta 0.91) would have given a different W; this is a deviation to discuss, not one that was made.
2. **T-A is EASY by H4 (two oracle structures with >= 10 % share) although H1 to H3 pass by wide margins.** The structure definition counts the queue layout, which splits ties among equivalent layouts (WFQ delay-budget with 1 or 4 queues per class, strict priority with 1 queue per class or per flow); under a coarser structure (outer rule, drop rule, bucket) T-A would count more than four. The criterion was frozen, so W1 is FAIL by the letter; the numbers that would support W1 (+1.92 [1.43, 2.43]) are reported next to it.
3. **Route 1's fallback and route 3a's PPO behave trivially; the only route-1 gain that survives the right comparator is at the largest synthetic gap.** Against the frozen selector the hybrid is level up to G1(3.0) and +15 % / +29 % at G2(1.0) / G2(2.0) on S2 (CI > 0 but below the 30 % bar); LinUCB over F is best at small gaps. The safe fallback installs R* for six decisions after any flagged decision, and the overload mixes flag 8 % of decisions under every arm (best-effort starvation of the oracle itself), so the hybrid with fallback spends much of the hour on R2; without the fallback its regret is 35 instead of 500 at G0. Route 3a's PPO never switches; it wins at p = 0.5 only because never switching beats switching rules when traffic changes every other decision.

## What held up (the positive findings, with their conditions)
- **Learning from heuristic logs with a little exploration (route 4)** is the best policy on both test sets: a direct-method value model over the 12-setup family trained on 10 000 logged decisions of the nine heuristics with 5 % random picks is 1.45 points behind the oracle on T-A hard (PCF-reach drop-late 3.37, best single safe 4.45) and 0.59 on T-W hard (2.37, 3.24). Without exploration (epsilon 0) the same learner is 6.8 to 9.5 behind; with 20 % exploration 1.5 to 1.7. More logs do not help beyond 10 000 (100 000: 1.97).
- **The curriculum (route 2) helps every learner on the hard regime** (H-G passes for 5 of 6; the boosted classifier is the exception on W), and the surrogate's predicted rule gap tracks the actual gap on T-W with Spearman 0.52.
- **T-W is HARD by all four pre-registered criteria**; T-A fails only H4 (structure count). The hardness is real: the best fixed configuration is 3 to 4.5 points behind the oracle on the hard regimes of both sets.

## Deviations (overnight4/DEVIATIONS.md)
1. Hybrid hyper-parameters tuned on grid schedules (ids 900 to 903) instead of training-mix schedules (no B-seed tables for training mixes).
2. Test sweeps started before the tag; no result was read before the tag (DECISIONS4 17).
3. Family F filled structure-first (DECISIONS4 18) and the offline PPO budget cut to 150 updates (DECISIONS4 15), both before the tag.

## Questions for Aly and Tony
1. Keep R* = R2 (the pre-registered "best by training score" on UNIFORM+CURRICULUM) or re-register R* on UNIFORM only (R1) and recompute slice W and route 1? Either way the tables for both rules exist.
2. H4's structure definition: keep the queue layout in it (T-A EASY) or coarsen it (outer rule, drop rule, bucket)? This decides whether the paper may claim W1.
3. Route 1: report the hybrid with or without the fallback as the method? The fallback as specified (install R* after any flagged decision) is what hurts.
4. Route 4: the direct-method policy trained on 10 000 logged heuristic decisions is the best learned policy on T-A (1.45). Is "learn from the heuristics' logs" the paper's method, with the online hybrid as the in-situ layer?
5. Testbed slots (overnight4/testbed_slots.md): 9 h over two days; which first?

## Files
overnight4/FILES4.md indexes every output; results/v4/summary.md holds every table; overnight4/README4.md regenerates them; overnight4/testbed_slots.md lists the testbed work for Tony.

## Status (last lines of STATUS4.md)

- 02:06: route 3a tuned and 15 PPO models trained; its test run is armed behind the T-A sweep. Route 1 tune running. T-A stage 2 near the end.
- 02:55: T-A evaluated (EASY by H4: 2 structures; H1 4.45, H2 9.65, H3 3.37; W1 diff +1.92 but T-A EASY -> FAIL; W1-W PASS +0.91, W prevalence 93 %; H-G PASS for all learners). Route 3a done (H-R2 at p = 0.5). T-W sweeping. Next: tw DONE -> gridv, S2, full eval, route 4 eval, validation.
- 02:56: T-W halving stage 2 running (900 shards, about 03:40); chains armed: after tw -> V1 then T-B, S2, full eval, route 4 curves, summary; after V1 -> validation. Paper T-A paragraph added; SUMMARY4 body drafted.
- 04:28: T-W done 04:27; V1 (gridv) sweeping, T-B after it; S2 sessions, full evaluation (ta, tw), route 4 curves and summary running in the post-T-W chain; validation armed after V1; final evaluation (ta, tw, tb) armed after T-B. Tables committed.
- 06:18: T-W HARD; W1 FAIL (T-A EASY by H4) with +1.92 for the log-trained policy; W1-W PASS; W2 FAIL; H-G PASS for 5 of 6 learners; H-R1 PASS vs the rule (weak rule), level vs the selector; H-R2 PASS at p = 0.5 (PPO never switches); V5 FLAG (bias 0.78). T-B stage 2 running (about 06:50); route 4 curves rerunning; final evaluation armed.
- 07:02: T-B done 06:38 (EASY by H4: 1 structure; H1 5.14, H2 18.9, H3 5.74); final evaluation on T-A, T-W, T-B done 07:02; route 4 curves done; composing SUMMARY4. Nothing running.
