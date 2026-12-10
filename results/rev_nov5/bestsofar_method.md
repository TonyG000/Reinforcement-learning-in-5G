# How the best-so-far convergence figure was computed (written 11 Nov 2026)

Figure: `fig_convergence_dqn_bestsofar.{pdf,png}` (and the PPO twin). Code: `overnight7/rev_conv_eval7.py` (evaluation) and
`overnight7/rev_conv_fig7.py` (figure). Numbers: `convergence_points.csv`, cache `conv/eval_cache.json`.

## 1. Training runs
- Three fresh DQN runs per agent (seeds 0, 1, 2), beta 0.2, hyperparameters of the paper (lr 3e-4, buffer 200k, batch 256,
  gamma 0.9, train every 4 steps, target update 2000, epsilon 1 -> 0.05 over the first 30 %, MLP 256x256), 3 parallel simulator
  environments per run, 300k decisions per run. Training stories are the simulator's training set; the checkpoint-selection ramps
  below are never used for training.
- A checkpoint (the full network) is saved every 12,288 decisions: 24 checkpoints per run, the last at 294,912.
  The trainer also evaluates each checkpoint on 8 held-out stories during training; that held-out number is NOT used anywhere
  in this figure.

## 2. Evaluation of every checkpoint (the raw curve)
- Each of the 24 x 3 x 2 = 144 checkpoints is loaded once and run, greedily (deterministic action, no exploration), on the four
  checkpoint-selection ramps: balanced, gaming-heavy, video-heavy, voice-video.
- A ramp is five consecutive 240-s segments at load 0.6, 0.8, 1.0, 1.2, 1.4, one simulator run per segment, with the
  configuration chosen at the end of a segment carried into the next. The agent decides every 10 s (24 decisions per segment,
  120 per ramp); every run starts from the same configuration (the bss fixed configuration, policy7.json "bss"). A configuration
  switch flushes the queue, as in the paper's evaluation. The simulator seed (rep=1) is the same for every checkpoint, so all
  checkpoints see identical traffic.
- Per 10-s window the SLA penalty at beta 0.2 is recorded (P = sum_k V_k 1[m_k > theta_k] + 0.2 sum_{K'} m_k, same thresholds,
  penalties and scored classes as the paper). The checkpoint's score is the mean of its 480 window penalties (4 ramps x 120),
  computed as the mean over ramps of the per-ramp mean (equal weighting since every ramp has 120 windows).
- This score is what the raw figure plots. It is the same call (`fqi_env.ramp_episode`) and the same four ramps that
  produced the paper's checkpoint selection and its 57.1 / 48.7 ramp numbers, i.e. the selection set, not the held-out set.

## 3. The best-so-far transform
- For each seed separately, the plotted value at checkpoint t is min over checkpoints t' <= t of score(t'), i.e. a cumulative
  minimum (`numpy.minimum.accumulate`) over the 24 raw scores in order of training step. The curve is non-increasing by
  construction.
- The thick line is the arithmetic mean of the three per-seed cumulative minima at each checkpoint (all runs share the same
  grid of 24 steps). It is NOT the cumulative minimum of the mean raw curve; the two differ, and the per-seed version is the one
  that matches the selection rule (which is applied per run).
- Convergence mark: first checkpoint after which the seed-mean curve stays within 5 % of its value at 294,912 for all later
  checkpoints (relative tolerance, absolute value). For DQN: RL-PCF 111k, RL-UPF 197k. Per-seed marks are in the CSV.
- The end value of the curve equals, exactly, the mean over seeds of each run's selected checkpoint under the paper's rule
  (lowest selection-ramp penalty among checkpoints <= 300k): RL-PCF 50.0, RL-UPF 43.9, the numbers in the beta-0.2 row of
  `beta_sensitivity.md`.

## 4. What the curve means, and what it does not
- Meaning: "if training were stopped at t and the best checkpoint seen so far (judged on the selection ramps) were deployed,
  this is its selection-ramp penalty." It is a curve of deployed-policy quality under the paper's checkpoint-selection rule,
  as a function of training budget.
- It is NOT a learning curve of the policy at step t. The raw figure is that, and for DQN RL-UPF it does not converge (seed-mean
  final 73.8, swings 41-108 between adjacent checkpoints). Any text that says "the RL-UPF policy converges" must point at the
  best-so-far curve and say that the deployed policy is a selected checkpoint.
- Selection and reporting use the same ramps. The best-so-far value is therefore an optimistic (minimum-of-24) estimate of what
  that checkpoint does on those ramps; with 24 draws per run the expected optimism is non-trivial for a noisy learner such as
  DQN RL-UPF (raw std across checkpoints ~15 points) and small for a stable one (RL-PCF ~3 points). The unbiased check is
  the held-out set: `heldout_fixed_vs_dqn.txt` lists each run's best held-out penalty and the fixed baseline on the same
  stories (fixed 35.8 at beta 0.2; DQN RL-UPF runs 34.6-50.7 best held-out). The held-out ranking agrees with the ramp ranking
  (UPF below PCF), but the held-out margins are smaller and one RL-UPF seed is above fixed on held-out.
- Cumulative minimum over 24 draws rewards variance: a learner that swings widely gets a lower best-so-far value than a learner
  with the same mean and less variance. Part of the RL-UPF vs RL-PCF gap on this curve is exactly that; the raw figure shows
  RL-PCF has the lower mean and RL-UPF the lower minimum. The paper should state RL-UPF's advantage as "lower selected
  checkpoint" and RL-PCF's as "stable across checkpoints", not as "RL-UPF learns a better policy".
- Checkpoint spacing is 12,288 decisions. A finer grid would give more draws and a lower (more optimistic) best-so-far; a
  coarser grid the opposite. The 24-checkpoint grid is the one the paper's runs used, which is why it was kept.
- The convergence mark on a best-so-far curve measures when the selection rule stops finding better checkpoints, not when
  the network stops changing. The 5 % tolerance is relative to the final value and was chosen before the runs; with the
  stair-shaped curve the mark sits at the last large drop (RL-UPF at 197k is the drop from 49.4 to 44.9).
- Fresh runs, not the paper's original runs. Absolute values differ from the paper (57.1 / 48.7): same ramps, same evaluation,
  but newly trained networks. The paper's RL-UPF runs used 4-5 environments, the fresh ones 3 (slightly more gradient updates
  per transition for RL-UPF than before); everything else is identical to the paper's hyperparameters.
- Neither learner beats the fixed configuration (49.4 on these ramps) by a wide margin: RL-PCF's best-so-far floor 50.0 is at
  the fixed value and above the rule (47.4); RL-UPF's 43.9 is below both.
- Nothing is smoothed, no seed is dropped, no checkpoint beyond 300k is used, the evaluation code is unchanged from the paper's.

## 5. Reproduce
    OMP_NUM_THREADS=1 python3 overnight7/rev_conv_eval7.py 8 results/rev_nov5/train/beta0.2/ckpt results/rev_nov5/pc2/train/beta0.2/ckpt
    python3 overnight7/rev_conv_fig7.py dqn 0.2
The cache is keyed per checkpoint file; re-running evaluates only checkpoints not yet in it.
