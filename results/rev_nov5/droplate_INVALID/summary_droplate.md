# INVALID: marked invalid by Tony on 6 Nov 2026 16:00 ("something is conceptually wrong in this test because mathematically the 26% should not close"). Not to be used in the paper. Kept for the record only.

Record note: the strict-priority drop-late configuration (1pc|-|SP|FIFO|late|none) is one of RL-UPF's own 528 actions, so an optimal RL-UPF policy is bounded by it; the trained DQN policy did not select it. No error was found in the evaluation code path (same ramp_episode, start configuration, penalty and beta for every arm).

# Drop-late ablation, state at 6 Nov 14:36 (table: ablation_droplate.md / .csv; the RL-PCF drop-late-reach arm is training)

Question (reviewer): is RL-UPF's gain mostly "having deadline-aware dropping", which a static default or RL-PCF could also have?

Facts from the stored data
1. The paper's fixed baseline is itself the best static drop-late configuration (bss = 1pf|OHOL|WFQ-pdb|FIFO|late|none). Every RL-UPF-vs-fixed number in the paper is already RL against a static drop-late default.
2. Testbed (logged, 110 windows per arm and distribution): DQN RL-UPF 39.2 vs static drop-late 50.4, paired -11.2 [-15.1, -7.4], -22 %, lower on 3 of 4 (balanced -49 %, gaming-heavy -16 %, voice-video -17 %; video-heavy +18 %). The rule gives -5 %. DQN RL-PCF (tail-drop reach) is +5 % (not different from static drop-late).
3. Mechanism on the testbed: RL-UPF moves loss out of gaming (15-25 % late-or-lost under static drop-late -> 0), conversational and buffered video, into TCP and the low-value game class (per-class table results/v7/export/testbed_lol_by_class.csv). That is a scheduling reallocation across classes, not a dropping effect.
4. Simulator, ramps of the four testbed distributions (same evaluation as the convergence figure): static drop-late 49.4; rule 47.4; best static tail-drop 50.8; tail-drop twin of bss 74.3; fresh DQN RL-UPF (best checkpoint per seed) 43.9 = -11 % vs static drop-late [-8.7, -2.1], lower on 3 of 4, and -12 % vs fresh DQN RL-PCF [-7.8, -4.3], lower on 4 of 4. The stored (overwritten-best) DQN snapshots in the paper's factorial are worse (53.6); PPO RL-UPF 47.6.
5. Simulator, 30 random distributions (stored checkpoints): static drop-late 40.6, rule 38.7, PPO RL-UPF 39.3, DQN RL-UPF 45.0, DQN RL-PCF 46.4, best static tail-drop 49.5. Here only PPO RL-UPF edges the static drop-late default (-1.3 [-1.9, -0.8]); DQN RL-UPF does not (+4.4). Switching the drop mode alone explains the static-vs-static picture only when every other factor is frozen (twin 64.8 vs 40.6); the best tail-drop static (49.5) is no better than the PCF-reach static (49.9).

What this means
- "A static drop-late default gets most of the way" is already the paper's fixed arm, and the testbed shows RL-UPF 22 % below it. The simulator shows a smaller margin (11 % on the testbed ramps with the fresh checkpoints; none for the stored DQN snapshots on the random distributions).
- The decisive arm is RL-PCF with a drop-late reach (same DQN, 3 seeds, 300k, running since 14:32 (seed 0), seeds 1-2 queued). It separates "dynamic control over the UPF scheduler" from "having drop-late at all". Rows will be added to the table when its checkpoints are evaluated (same ramps, same selection rule).

## Update 6 Nov 15:22: the static strict-priority drop-late configuration
- Scoring all eight drop-late PCF-shape configurations on the four selection ramps: 1pc|-|SP|FIFO|late|none (one queue per class, strict priority, deadline-aware dropping) = 39.0 (balanced 37.7, gaming-heavy 47.1, video-heavy 40.7, voice-video 30.4). The other seven: 49.4-80.3.
- Paired on the four ramps, SP-late vs: static drop-late fixed arm 49.4 (-21 %, [-14.1, -6.9]); rule 47.4 (-18 %); fresh DQN RL-UPF best checkpoints 43.9 (-11 %, [-6.2, -3.8], lower on 4 of 4); fresh DQN RL-PCF 50.0 (-22 %).
- On the 30 random distributions SP-late = 37.6, the lowest of every arm (rule 38.7, PPO RL-UPF 39.3, fixed 40.6, DQN RL-UPF 45.0); DQN RL-UPF is lower on 10 of 30, PPO RL-UPF on fewer.
- The drop-late-reach RL-PCF agent finds this configuration within 12k decisions (82 of 120 decisions on balanced) and scores 39.4 at its first checkpoint.
- Why the paper's fixed arm is not this one: the fixed arm was chosen as the best mean over the 120 sampled training mixes, where SP-late ranks 23rd of 528 (47.8 vs 40.8; it loses in overload, 79.3 vs 69.2). On the 15 stationary testbed points SP-late is 41.1 vs 51.4, and on the ramps it wins. The training mixes do not represent the evaluation distributions; the fixed baseline inherited that.
- Testbed: no measurement of SP-late exists. RL-UPF's testbed 39.2 is against the WFQ-pdb drop-late fixed arm (50.4). A testbed run of SP-late (four distributions, ~1.5 h) is the measurement that decides the paper's claim; it needs Tony's OK.

Bottom line as of now: in the simulator, a static strict-priority drop-late UPF default beats RL-UPF, RL-PCF and the rule on the testbed-shaped ramps and on the random distributions. "Dynamic multi-setting control" is not what RL-UPF's simulator gain comes from; the gain over the paper's fixed arm comes from that arm being a poor choice for these distributions.
