# Overnight 2 plan and time estimates (00:55 Africa/Cairo, deadline 08:00)

Nothing tonight needs the simulator except backlog B1 (7 cells x 528 x 10 seeds = 37 000 runs, about 15 min on 31 cores) and B3 to B5. T1 to T4 are table lookups and small models on the run 1 tables (grid 63 480 runs, training 126 960 runs).

| task | content | estimate | slot |
|---|---|---|---|
| T0 | orient, defaults, this plan, package install | 20 min | 00:51 to 01:10 |
| T1 | metrics.py + master table; corrected voice bound (max packet per class), bound table, mask update | 50 min | 01:10 to 02:00 |
| T2 | rule family R0 to R3 tuned on the training table; PCF-reach variants; D1 | 40 min | 02:00 to 02:40 |
| T3 | offline selectors (kNN, MLP regressor, MLP classifier, boosted trees) x 5 seeds, learning curve; warm start; D2 | 40 min | 02:40 to 03:20 |
| T4 | online environment, smoke test, then M1 to M7 x gap levels x 20 schedules x 3 seeds in parallel processes; D3 to D6 | code 45 min, runs 60 to 90 min in the background | 03:20 launch; analysis 05:00 |
| T5 | figures (main figure, regime map, regret curves, decisions to epsilon) | 30 min | while T4 runs |
| T6 | paper sections 4 to 6, references, evidence map | 40 min | while T4 runs |
| handoff | SUMMARY2.md, FILES2.md, commits | 30 min | 05:30 to 06:00, refreshed to 07:30 |
| backlog | B1 knee map first (simulator, background), then B2, B6, B7 as time allows | until 08:00 | |

Risks: sb3-contrib may not install (no network): logit masking is then implemented by hand in a small PPO loop, which is simpler to control (n_envs = 1, gamma 0) than adapting SB3 anyway. The T4 run count (7 methods x 5 gap levels x 60 sessions x 360 decisions) is about 7.5 million decisions of a tiny network; at 1 ms per decision that is 2 hours of core time, spread over 31 processes.
