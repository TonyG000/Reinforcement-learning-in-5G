# Would checkpoint selection on non-test traffic mixes pick the same checkpoints? (30 Nov 2026, read-only)

Nothing was run. Every number below is copied from stored files. No existing file was modified.

## 1. Inventory of stored checkpoint evaluations

| file | checkpoints covered | traffic mixes | test dists or other? |
|---|---|---|---|
| results/rev_nov5/conv/eval_cache.json (858 entries) | every saved checkpoint of the rev_nov5 convergence runs: DQN 24 ckpts x 3 seeds x {upf, pcf} (+ variants ddqn, lag, mask, pcflate, pcfbase-*), PPO 19 ckpts x 3 seeds x {upf, pcf} | 4 ramps: balanced, gaming-heavy, video-heavy, voice-video, each 0.6 -> 1.4 | the four test distributions only. This is the paper's checkpoint-selection rule ("lowest mean ramp penalty"). |
| results/rev_nov5/train/beta0.2/{dqn,ppo}_{upf,pcf}_seed{0,1,2}_curve.json | the SAME checkpoints as eval_cache (DQN 24 per seed at 12,288-step spacing, PPO 19 per seed at 16,384-step spacing), scored by the trainer at save time | 8 held-out random stories, rl_env7.held_out_stories(8) (seed 9901): Dirichlet class shares, random flow counts, a heavy gaming flow with p = 0.35, 4 segments of 120 s at rho ~ U(0.5, 1.5) each | OTHER mixes (random draws from the training-story family, never the four test distributions). Per-checkpoint. |
| results/v7/ppo/*_curve.json and *_best.json | the published (paper) training runs: DQN 49 evals per seed (to ~600k steps), PPO 10-50 per seed; only the latest and the best network are kept on disk, the intermediate checkpoints were not saved | the same 8 held-out random stories | OTHER mixes. The published *_best.zip networks were chosen by this held-out score, i.e. the paper's deployed checkpoints were already selected on non-test mixes. |
| results/v7/fqi/eval7_raw_deeprl_all.json (748 records) | the 12 published best checkpoints only (one per algo x agent x seed) plus fixed rules | 4 test ramps + 30 generated random mixes gen00-gen29 (overnight7/gen7.distributions, seed 7801, same sampling family as the held-out stories), ramps 0.6 -> 1.4 | BOTH. Not per-checkpoint, so it cannot re-select checkpoints, but it can compare seeds on non-test mixes. |
| results/v7/fqi/eval7_raw.json | same 12 best checkpoints | 4 test ramps | test distributions only |
| results/rev_nov5/droplate_INVALID/fqi_raw/*.json | drop-late variants | 4 test ramps | test only; directory is marked INVALID, not used |
| results/shift_exp/* | T1-T3 and S1-S4 shift runs | named shifts | not a checkpoint-selection evaluation |

So YES: stored evaluations on non-test mixes exist, per checkpoint, in the trainers' curve files, and seed-level in the 30-random-mix evaluation.

Caveat: the held-out score (8 fixed random stories, 4 x 120 s, fixed start configuration) is a different protocol from the ramp score (4 x 20-min ramps, 0.6 -> 1.4). Both are SLA penalty per 10-s window, so they are on the same scale, but they are not interchangeable.

## 2. Alternative selection (held-out random stories) vs the current ramp selection, rev_nov5 runs

"ramp" = mean penalty on the four test ramps (eval_cache); "held-out" = trainer's 8 random stories (curve.json). Lower is better.

| algo | agent | seed | ramp-best step (ramp pen; held-out pen) | held-out-best step (held-out pen; ramp pen) | same? | gap |
|---|---|---|---|---|---|---|
| DQN | UPF | 0 (deployed) | 208,896 (46.30; 52.00) | 245,760 (50.74; 89.64) | different | held-out 1.3 better, ramp 43.3 worse |
| DQN | UPF | 1 | 147,456 (41.18; 45.37) | 233,472 (34.55; 68.25) | different | held-out 10.8 better, ramp 27.1 worse |
| DQN | UPF | 2 | 172,032 (40.79; 49.88) | 49,152 (35.83; 104.04) | different | held-out 14.1 better, ramp 63.3 worse |
| DQN | PCF | 0 | 208,896 (48.70; 51.00) | 110,592 (47.35; 53.23) | different | held-out 3.7 better, ramp 4.5 worse |
| DQN | PCF | 1 | 172,032 (49.23; 50.52) | 282,624 (45.35; 50.77) | different | held-out 5.2 better, ramp 1.5 worse |
| DQN | PCF | 2 (deployed) | 270,336 (49.15; 49.27) | 221,184 (45.93; 54.04) | different | held-out 3.3 better, ramp 4.9 worse |
| PPO | UPF | 0 | 311,296 (38.48; 41.22) | 180,224 (40.37; 38.90) | different | held-out 0.9 better, ramp 0.4 worse |
| PPO | UPF | 1 (deployed) | 294,912 (42.73; 42.61) | 163,840 (34.93; 49.00) | different | held-out 7.7 better, ramp 6.3 worse |
| PPO | UPF | 2 | 81,920 (39.87; 48.68) | 196,608 (38.00; 48.59) | different | held-out 10.7 better, ramp 1.3 worse |
| PPO | PCF | 0 (deployed) | 294,912 (50.04; 58.08) | 311,296 (55.15; 50.18) | different (adjacent) | held-out 2.9 better, ramp 0.1 worse |
| PPO | PCF | 1 | 65,536 (50.22; 62.05) | 49,152 (56.75; 62.42) | different (adjacent) | held-out 5.3 better, ramp 2.2 worse |
| PPO | PCF | 2 | 49,152 (50.21; 62.05) | 212,992 (56.25; 62.42) | different | held-out 5.8 better, ramp 6.7 worse |

Result: in all 12 cases the held-out random stories pick a DIFFERENT checkpoint from the ramp rule. For the four deployed ones:
- DQN UPF seed 0: 208,896 -> 245,760. Ramp penalty of the alternative: 89.64 vs 46.30.
- DQN PCF seed 2: 270,336 -> 221,184. Ramp 54.04 vs 49.15.
- PPO UPF seed 1: 294,912 -> 163,840. Ramp 49.00 vs 42.73.
- PPO PCF seed 0: 294,912 -> 311,296 (one checkpoint later). Ramp 50.18 vs 50.04.

The DQN RL-UPF curves are the unstable case: the checkpoint that is best on random stories is very poor on the test ramps (ramp penalty 68 to 104 against 41 to 46), i.e. the DQN UPF selection is sensitive to the selection mix.

Note on "deployed": the networks actually loaded on the testbed are the published runs in results/v7/ppo (dqn_upf_seed0_best 356,500 steps, dqn_pcf_seed2_best 447,456, ppo_upf_seed1_best 425,984, ppo_pcf_seed0_best 86,016). Those were selected by the held-out random stories, not by the ramps. Their intermediate checkpoints were not kept, so they cannot be re-selected on the ramps from stored data.

## 3. Does every RL-UPF seed still beat every RL-PCF seed?

Stored numbers only.

| selection rule and score | DQN UPF seeds 0/1/2 | DQN PCF seeds 0/1/2 | every UPF < every PCF? | PPO UPF 0/1/2 | PPO PCF 0/1/2 | every UPF < every PCF? |
|---|---|---|---|---|---|---|
| current: ramp-best, ramp score (paper) | 46.30 / 41.18 / 40.79 | 48.70 / 49.23 / 49.15 | yes | 38.48 / 42.73 / 39.87 | 50.04 / 50.22 / 50.21 | yes |
| held-out-best, held-out score | 50.74 / 34.55 / 35.83 | 47.35 / 45.35 / 45.93 | NO (UPF seed 0 worse than all three PCF seeds) | 40.37 / 34.93 / 38.00 | 55.15 / 56.75 / 56.25 | yes |
| held-out-best checkpoints scored on the ramps | 89.64 / 68.25 / 104.04 | 53.23 / 50.77 / 54.04 | NO (every UPF seed worse than every PCF seed) | 38.90 / 49.00 / 48.59 | 50.18 / 62.42 / 56.91 | yes |
| published best checkpoints, 30 random mixes (eval7_raw_deeprl_all) | 44.85 / 49.32 / 40.95 | 46.39 / 46.48 / 46.39 | NO (UPF seed 1 worse than all PCF; seeds 0 and 2 better) | 39.78 / 37.53 / 40.57 | 49.95 / 52.24 / 49.82 | yes |
| published best checkpoints, 4 test ramps (same file) | 52.70 / 58.44 / 49.79 | 50.93 / 52.79 / 49.87 | NO | 48.61 / 44.85 / 49.37 | 50.22 / 61.83 / 50.87 | yes |

Summary: the PPO result (every RL-UPF seed beats every RL-PCF seed) holds under every stored selection rule and score. The DQN result holds only under the paper's ramp selection scored on the ramps; under random-story selection, or for the published checkpoints on 30 random mixes, at least one DQN UPF seed is worse than all DQN PCF seeds.

## 4. Smallest evaluation that would settle it properly (not run)

The held-out trainer score uses a different protocol from the ramps, so the clean test is: score every saved rev_nov5 checkpoint on ramps built from non-test mixes, with the same ramp protocol as eval_cache, and re-select.
- Checkpoints: 144 DQN + 114 PPO = 258 (variants excluded).
- Mixes: the 8 held-out stories' mixes or 8 of the gen00-gen29 mixes, as 0.6 -> 1.4 ramps.
- Cost: the early pass scored 72 checkpoints x 4 ramps in 41 min on 14 workers (trainers paused), about 2 min of one core per ramp. 258 x 8 ramps -> about 5 h on 14 cores with the trainers paused; with all 30 generated mixes about 18 h. A cheaper first check, 24 candidate checkpoints (the ramp-best and held-out-best per seed) on all 30 mixes, is about 1.7 h and tells whether the alternative picks are also better on independent random ramps, but it cannot show that no third checkpoint would be chosen.
