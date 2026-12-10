# PLAN4 (19:55 Africa/Cairo; deadline 08:00, no new work after 07:15)

Simulator: 0.225 s per run per core; 30 processes at nice 19 (another user holds 2 cores): about 100 runs/s in practice.

| task | content | simulation | slot |
|---|---|---|---|
| T0 | prereg, plan, status | none | 19:40 to 20:00 |
| T1a | generators (T-A sampler, T-B wrapper, dedup), noisy states, R4 rule, surrogate on the 192 training mixes | none (states only) | 20:00 to 21:00 |
| T1b | curriculum: 2 rounds x 25 mixes, training protocol (5 seeds x 528) | 132k runs, 25 min | 21:00 to 21:30 (background) |
| T1c | build T-A (150), T-W (100), T-B (60); train kNN, RF, boosted classifier, boosted regressor, MLP regressor, PPO on UNIFORM and UNIFORM+CURRICULUM; freeze tag + manifest | none | 21:00 to 22:30 |
| T2 | test sweeps with successive halving: T-A, T-W, T-B, plus V1 (grid, new seeds) | 200k + 135k + 80k + 63k runs, about 1.5 h | 22:30 to 00:00 (background) |
| T4 | route 1 hybrid (Thompson sampling over F, bootstrapping, fallback), run on S1 (grid) during the sweeps, S2 after | tables only | 22:30 to 00:30 |
| T3 | route 4 logs and log-trained learners on the training tables | tables only | 00:30 to 01:30 |
| T6 | V2 to V5 on the grid (V1 from the sweep) | tables only | 01:30 to 02:00 |
| T7/T8 | evaluation of the frozen policies on T-A, T-B, T-W, slice W; route 1 on S2; route 4 curves; H1 to H4, W1, W1-W, W2, H-G, H-R1, H-R4 | tables only | 00:00 to 03:00 |
| T5 | route 3a MDP (kappa, p), hysteresis, greedy with lookahead, PPO; DQN only if time | tables only | 03:00 to 04:30 |
| T9 | route 3b: skipped (simulator has three fixed class slots; DECISIONS4 7) | | |
| T10 | results/v4/summary.md, testbed protocols, validate_testbed.py, SUMMARY4, FILES4 | | 04:30 to 06:30 |
| backlog | 4 (unit tests), 5 (README), 6 (references), then 1 and 2 if time | | 06:30 to 07:15 |

Cuts if behind (brief order): T9 (already), DQN, T-B, curriculum rounds beyond 2 (already at 2), 1080-decision runs.

## Revision 20:05
Measured throughput on the broad mixes is about 45 runs/s (not 100: mixes with up to 12 gaming flows at 1.4 x the link carry 3 to 4 times the packets of the grid cells). Revised: trainU 48 new mixes about 45 min (to 20:40); curriculum 2 x 25 mixes about 50 min (to 21:40); training and freeze about 30 min (to 22:10); test sweeps T-A 80 min, T-W 55 min, T-B 30 min, V1 25 min (to about 01:30). Projected T-A + T-W + T-B + curriculum = 3.6 h, under the 4.5 h scale-rule limit, so the set sizes stay as pre-registered. Route 1 S1 runs and route 4 logs start as soon as the freeze is tagged (they use the grid and training tables); S2, T7, T8 after the test sweeps.
