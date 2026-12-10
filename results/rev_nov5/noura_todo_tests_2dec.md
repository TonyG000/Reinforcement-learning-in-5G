# Tests for Prof. Limam's TODOs (main.tex, 2 Dec 2026) — results

## Status at hand-over (2 Dec 16:00)

| TODO | test | status |
|---|---|---|
| l.434 ablation | RL-PCF / +drop-late / +drop-late+multi-queue / RL-UPF / RL-UPF Lagrangian; stationary check; static nested-subset table | done (section 1). Missing cell RL-PCF + multi-queue with TAIL drop: 3 seeds training, resumes after 17:00, ready 3 Dec evening |
| l.451 composition vs load | C0 load-only, C1-C3 mix-only, same start as T | done, oracle row added 11 Dec 00:00 |
| l.420 threshold-rule configs | read from policy7.json | done |
| l.420 non-learning adaptive baseline | lookup of nearest swept cell, 11 scenarios | done (in-sample caveat stated) |
| l.378 buffer sizing | 21 configs x 5 conditions, D_k vs PDB buffers | done (fixed configurations; no retraining) |
| l.320 best-effort throughput/loss | testbed logs | done |
| l.347 bandit vs RL | stored Oct bandit vs DQN/PPO, sim + testbed | done (not same-code gamma 0) |
| l.200 rate-adjusting PCF | two-rate bucket sweep bound | done as justification for the stated limitation |
| l.424 / 428 / 590 facts | code and logs | done |
| l.420 FQ-CoDel | - | not done, limitation |
| l.451 mix change in overload (set M) | balanced/gaming-heavy/video-heavy at 1.2 -> another mix at 1.2 | done: UPF 18-20 % better, CIs exclude 0 |
| stress traffic (our own check) | 3 harder mixes, 528-config sweep | not started; queued after the C sweep |

Score everywhere = SLA penalty per 10-s window, lower is better. CI = 95 % paired block bootstrap (blocks of 3 windows, 2000 resamples).
Simulator = window-chained engine (overnight7/fqi_env.py), same as the paper's convergence ramps. Nothing in results/v7 was modified.

## TODO l.434 — ablation: mechanism vs adaptation, and the restricted controller + dropping, + multi-queue, full controller

### Lead result (testbed, 2 Dec 16:00; results/v7/testbed/runs/live7_{dqnpcf,fixed,dqn}_*/metrics7.json, 110 scored windows per run, paired block bootstrap)

The fixed baseline already has deadline-aware dropping (1pf|OHOL|WFQ-pdb|FIFO|late|none). Mean SLA penalty, lower is better:

| mix | RL-PCF | fixed drop-late | RL-UPF | fixed vs RL-PCF | RL-UPF vs fixed | RL-UPF vs RL-PCF |
|---|---|---|---|---|---|---|
| balanced | 51.2 | 74.4 | 38.2 | +45 % [+34, +56] | -49 % [-60, -38] | -25 % [-33, -18] |
| gaming-heavy | 63.1 | 54.9 | 46.2 | -13 % [-22, -3] | -16 % [-27, -7] | -27 % [-36, -18] |
| video-heavy | 59.5 | 35.4 | 41.6 | -41 % [-53, -29] | +18 % [+9, +26] | -30 % [-40, -20] |
| voice-video | 38.0 | 36.8 | 30.7 | -3 % [-13, +8] | -17 % [-30, -5] | -19 % [-29, -9] |
| pooled | 52.9 | 50.4 | 39.2 | -5 % [-13, +3] | -22 % [-30, -15] | -26 % [-31, -22] |

Installing deadline-aware dropping as a FIXED configuration recovers 19 % of RL-UPF's gain over RL-PCF (pooled fixed-vs-PCF difference not
significant); 81 % of the gain is adaptation. The fixed drop-late configuration is the best choice on video-heavy and the worst on balanced
(+45 % vs RL-PCF), so no fixed choice is right for all traffic. RL-PCF adapts but cannot reach the mechanism; RL-UPF reaches it and adapts around it.
Simulator (T set, default start): fixed drop-late start recovers 53 % of the gain on T2, is worse than RL-PCF on T1, and is the oracle on T3.

### Restricted-controller ablation (simulator)

Two sources, both with 3 training seeds x 5 traffic seeds, 60 pre + 60 post windows.

(a) Fixed-base ablation, S1-S4 (results/shift_exp/analysis/table.md). RL-PCF keeps its 8 actions (4 inter-class rules x bucket on/off) but is
retrained on the queue layout + drop rule of the pre-shift best static configuration B*(pre). Post-shift mean penalty:

| scenario (pre -> post) | B*(pre) base | static B*(pre) | RL-PCF published base | RL-PCF on B*(pre) base | RL-UPF | oracle B*(post) |
|---|---|---|---|---|---|---|
| S1 balanced 0.8 -> 1.2 | 4 q/class, drop-late | 95.3 | 81.8 | 62.8 | 66.2 | 61.0 |
| S2 gaming-heavy 1.2 -> video-heavy 1.2 | 4 q/class, drop-late | 72.3 | 92.4 | 69.8 | 74.4 | 63.4 |
| S3 voice-video 0.8 -> gaming-heavy 1.2 | 1 q/class, drop-late | 101.7 | 112.5 | 86.5 | 92.1 | 84.8 |
| S4 video-heavy 1.2 -> voice-video 0.8 | 4 q/class, drop-late | 0.0 | 6.5 | 0.6 | 6.4 | 0.0 |

RL-UPF minus RL-PCF-on-B*-base, paired: S1 +3.4 [+1.4, +5.9]; S2 +4.6 [+3.4, +6.3]; S3 +5.6 [+2.3, +9.0]; S4 +5.8 [+3.8, +7.8].
Stationary ramps (results/rev_nov5/conv/eval_cache.json, selected checkpoint, 3 seeds): RL-PCF published base 49.7/50.0/50.4; RL-UPF 46.3/44.7/40.8;
RL-PCF + drop-late (1 q/class) 37.4/37.6/37.2; RL-PCF + drop-late + 4 q/class 37.4-39.3.

(b) Drop-late-only static ablation, T1-T3 (results/shift_exp/analysis_late/droplate_ablation.md): start config with only tail -> late, held fixed.
Post-shift: T1 static 178.9 / late-only 117.0 / RL-PCF 81.8 / RL-UPF 66.3 / oracle 61.0; T2 142.8 / 101.7 / 112.5 / 92.1 / 84.8; T3 89.8 / 63.4 / 92.4 / 74.2 / 63.4.

Reading (corrected 2 Dec 15:05): two parts. (1) Mechanism: deadline-aware dropping, which no PCC parameter reaches, is the setting that
separates the published RL-PCF from everything else (tail-drop bases are 16-28 points off the optimum in the sweep; drop-late bases <= 2.8).
(2) Adaptation: on top of drop-late, adapting the inter-class rule (and bucket) to the traffic is worth a further 10-20 % (testbed: RL-UPF beats the
FIXED drop-late baseline by 22 % pooled; T1 43 %, T2 9 %, T3 -17 %). The PCF has (2) but not (1); a fixed configuration has (1) but not (2); only a
controller with UPF reach has both. The ablation's new point is narrower: that controller does not need 528 actions. 8 actions on a drop-late base
(itself a UPF-level controller, since the drop rule is not a PCC parameter) capture the adaptation as well as the full space and learn it faster;
the full-space agent is 3-6 points behind after the shifts and 10-20 % behind on ramps at 300k decisions (a learning-efficiency gap, see Lagrangian
section below).

Stationary check (2 Dec, results/shift_exp/runs/*_Z1_*): gaming-heavy 1.2, no shift, all agents start on B* = 4pc.RR-pkt|RR|SP|FIFO|late|none.
static 83.8; RL-PCF on B*-base 84.7 / 84.0 / 83.7 (holds B* 93-119 of 120 windows); RL-UPF 96.5 / 90.5 / 88.9 (two seeds leave B* in window 1
for 4pc.JSQP-flow|LQF|SP|FIFO|late|none, sweep rank 21/528, 89.1; seed 0 wanders, 85 reinstalls); RL-PCF published base 110 (1pc|-|SP|FIFO|tail|none).

## TODO l.420 — exact configurations selected by the threshold rule  (results/v7/policy7.json, overnight7/multi.py:116)

Regime from achieved QoS load rho_ach: light < 0.65, near capacity 0.65-1.0, overload > 1.0.
light -> 4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none ; near capacity -> 1pc|-|WFQ-pdb|FIFO|late|none ; overload -> 1pf|RR|WFQ-pdb|FIFO|late|none.
(queues | intra-class | inter-class | FIFO | drop | bucket). Three configurations in total, all drop-late, all WFQ-pdb.

## TODO l.320 — best-effort throughput and loss on the testbed  (results/v7/testbed/runs/live7_dqn*/metrics7.json, be class, non-settle windows)

| agent | mix | windows | be offered Mb/s | be delivered Mb/s | delivered/offered % | be lost % | be late (> 300 ms) % |
|---|---|---|---|---|---|---|---|
| RL-PCF | balanced | 110 | 3.63 | 1.80 | 49.7 | 70.7 | 19.0 |
| RL-UPF | balanced | 110 | 3.63 | 1.91 | 52.7 | 66.1 | 24.6 |
| RL-PCF | gaming-heavy | 110 | 4.39 | 2.66 | 60.7 | 56.1 | 34.2 |
| RL-UPF | gaming-heavy | 110 | 4.39 | 2.60 | 59.2 | 59.7 | 33.1 |
| RL-PCF | video-heavy | 110 | 4.39 | 2.59 | 59.0 | 61.9 | 37.0 |
| RL-UPF | video-heavy | 110 | 4.39 | 2.60 | 59.3 | 61.1 | 37.9 |
| RL-PCF | voice-video | 110 | 4.39 | 2.43 | 55.4 | 68.8 | 30.1 |
| RL-UPF | voice-video | 110 | 4.39 | 2.69 | 61.3 | 57.2 | 41.9 |

Pooled by load (delivered/offered %, RL-PCF vs RL-UPF): 0.6: 80.7 vs 80.4; 0.8: 63.8 vs 66.1; 1.0: 20.1 vs 45.8; 1.2: 2.7 vs 1.9; 1.4: 11.8 vs 1.3.
Best effort is the sink class: it absorbs the overload under both agents; the agents differ mainly at rho 1.0 (UPF delivers 2x more BE) and 1.4 (PCF more).

## TODO l.424 / l.428 / l.590 — facts from code and logs

- Training traffic: random stories (overnight7/rl_env7.py sample_story): Dirichlet class shares [2,2,2,1,1], random flow counts, heavy gaming flow
  factor U(1.8, 3.0) with p 0.35, 4 segments x 120 s at rho ~ U(0.5, 1.5). Checkpoint validation during training: 8 fixed held-out stories
  (held_out_stories(8), seed 9901), never the four test mixes. Final test: the four named mixes on 0.6 -> 1.4 ramps (simulator) and the testbed.
- Testbed checkpoints (meta.json): results/v7/ppo/dqn_upf_seed0_best.zip etc. = the trainer's held-out-story best. The convergence ramps
  (results/rev_nov5/conv) were NOT used to pick them. The rev_nov5 convergence runs are a separate retraining; their ramp-selected checkpoints are
  used only in the shift experiment, and results/rev_nov5/ckpt_selection_altmix.md shows held-out selection would pick different ones.
- DQN (overnight7/dqn7.py:159): lr 3e-4, replay 200k, learning starts 2k, batch 256, gamma 0.9, train every 4 steps, target update 2k,
  epsilon 1.0 -> 0.05 over 30 % of 300k steps, MLP 256x256, 4 envs. PPO (overnight7/ppo7.py:56): n_steps 256, batch 512, 10 epochs, lr 3e-4,
  gamma 0.9, GAE 0.95, entropy 0.01, clip 0.2, MLP 128x128, 8 envs, 300k steps. gamma 0.9 justified by results/v7/flush_horizon7.md.
- Independent runs: testbed 1 run per (agent, mix) of 110 scored windows (5 loads x 22); error bars = block bootstrap over windows, paired by
  window when a difference is reported (overnight7/rev_paper_ci7.py; stratified version rev_paper_ci_strat7.py). Simulator: 3 training seeds x
  5 traffic seeds per arm and scenario. Block length 3 windows = 30 s, from the flush-horizon measurement (a switch's cost is confined to its own
  window, results/v7/flush_horizon7.md), so 3 windows exceed the measured dependence.
- Simulation vs testbed gap: on the testbed RL-PCF is penalised by token-bucket and buffer-full losses that the simulator reproduces in direction but
  not magnitude (results/gaming_loss_breakdown.md); the simulator's RL-PCF reach is the same 8 configurations.

## TODO l.451 — traffic mix changes at constant load, vs load change alone (set C; results/shift_exp/analysis_C/table.md)

Both agents start on the published default pipeline (1pc|-|WFQ-pdb|FIFO|tail|none) at voice-video 0.8, same as T1-T3. Published checkpoints,
3 training x 5 traffic seeds, 60 + 60 windows. Post-shift mean penalty [95 % CI]. The "best fixed configuration for the new traffic" column
(oracle) comes from the 528-configuration x 5-seed sweep of the three new conditions, completed 10 Dec 23:58 (sweep best.json / table.md).

| shift from voice-video 0.8 to | default, held | default with drop-late only, held | RL-PCF (published) | RL-UPF | best fixed cfg for new traffic (oracle) | UPF - PCF [CI] |
|---|---|---|---|---|---|---|
| C0 voice-video 1.2 (load only) | 91.6 [90.8, 92.8] | 64.8 [63.9, 65.7] | 60.1 [57.8, 62.3] | 47.9 [45.0, 50.8] | 41.4 [40.3, 42.4] `4pc.RR-pkt|RR|SP|FIFO|late|none` | -12.2 [-14.9, -9.5] (+20 %) |
| C1 balanced 0.8 (mix only) | 50.7 [36.9, 65.8] | 13.8 [7.5, 22.4] | 15.9 [13.3, 19.1] | 14.3 [12.1, 16.8] | 10.2 [6.1, 15.0] `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` | -1.6 [-4.0, +0.8] |
| C2 gaming-heavy 0.8 (mix only) | 5.9 [1.1, 13.1] | 1.4 [0.0, 4.8] | 8.4 [6.0, 11.1] | 7.3 [4.8, 10.5] | 1.4 [0.0, 4.6] `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|none` | -1.0 [-3.0, +0.8] |
| C3 video-heavy 0.8 (mix only) | 0.2 [0.1, 0.6] | 0.1 [0.1, 0.1] | 6.7 [5.1, 9.2] | 12.6 [12.0, 13.3] | 0.1 [0.1, 0.1] `1pc|-|WFQ-pdb|FIFO|late|none` | +5.9 [+3.2, +7.8] |

Oracle reading: on the load-only shift (C0) RL-UPF closes 73 % of the gap from the held default to the best fixed configuration (91.6 -> 47.9
vs 41.4) and RL-PCF 63 %; the drop-late-only default closes 53 %. On the three mix-only shifts the best fixed configuration is within 0.1 of
the drop-late-only default on C2 and C3 (the default drop-late pipeline is already optimal there) and 3.6 better on C1; both learned agents
end above it by 5 to 12 points because they keep switching when nothing needs to change.

Reading: the load change alone reproduces the paper's gain (RL-UPF 20 % better than RL-PCF, CI excludes 0). A mix change alone at load 0.8 does
not: on balanced the agents tie, and on gaming-heavy and video-heavy both agents are WORSE than holding the default, which is already near zero
penalty there; RL-UPF is worst on video-heavy (12.6, 18 reinstalls per run). The agents do not hold still when holding still is optimal (same
defect as S4). The gain reported in the paper comes from overload, not from composition change at moderate load.

## TODO l.420 — state-aware non-learning adaptive baseline (arm `lookup`; results/shift_exp/analysis_{T,C}/table.md, runs lookup_*)

Rule: every 10-s window, take the measured per-class offered load (state[1:9]), find the nearest of the five swept (mix, load) conditions,
install that condition's best static configuration. No learning. 5 traffic seeds per scenario. Post-shift mean penalty [CI]:

| scenario | default held | default, drop-late only | lookup | RL-PCF (published) | RL-UPF | oracle |
|---|---|---|---|---|---|---|
| T1 vv 0.8 -> balanced 1.2 | 178.9 | 117.0 | 62.6 [57.8, 67.6] | 81.8 | 66.3 | 61.0 |
| T2 vv 0.8 -> gaming-heavy 1.2 | 142.8 | 101.7 | 85.9 [77.1, 94.5] | 112.5 | 92.1 | 84.8 |
| T3 vv 0.8 -> video-heavy 1.2 | 89.8 | 63.4 | 63.4 [62.7, 64.0] | 92.4 | 74.2 | 63.4 |
| C0 vv 0.8 -> vv 1.2 | 91.6 | 64.8 | 64.8 | 60.1 | 47.9 | 41.4 |
| C1 -> balanced 0.8 | 50.7 | 13.8 | 10.4 | 15.9 | 14.3 | 10.2 |
| C2 -> gaming-heavy 0.8 | 5.9 | 1.4 | 2.0 | 8.4 | 7.3 | 1.4 |
| C3 -> video-heavy 0.8 | 0.2 | 0.1 | 0.1 | 6.7 | 12.6 | 0.1 |
| S1-S4 (B*(pre) start) | - | - | 62.6 / 63.4 / 85.9 / 0.0 | 81.8 / 92.4 / 112.5 / 6.5 | 66.2 / 74.4 / 92.1 / 6.4 | 61.0 / 63.4 / 84.8 / 0.0 |

CAVEAT (must be stated if used): the lookup table was built from the 528-configuration sweep ON THE TEST CONDITIONS themselves, so wherever the
post-shift traffic is a swept cell (T1-T3, S1-S4) the rule is the oracle plus a one-window detection lag, and it beats both agents. Where the cell
was not swept (C0, C2, C3) it falls back to the nearest cell and equals the drop-late default. A fair version needs a table built from training
mixes only (one sweep per training mix, ~2.5 h of PC2 per mix). As it stands it answers "how much is left for learning once the mechanisms and the
traffic-to-configuration map are known": about zero. It does not show a deployable non-learning controller.

## TODO l.378 — buffers sized by the local deadline D_k instead of the 3GPP PDB  (2 Dec 15:55; results/shift_exp/buffer_sensitivity.md)

Static re-run of 21 configurations (the 8 published RL-PCF configurations, their 8 drop-late twins, the fixed baseline, and each swept
condition's best) on the 5 swept conditions, 5 traffic seeds, 600 s, windows 3-60, with buffers B_k = D_k x C / wire(payload) instead of
PDB_k x C / wire(payload) (packets per class, PDB -> D_k: ptt 648->128, voice 872->168, gaming 88->32, cvideo 264->48, bvideo 536->104,
tcp 536->104, igame 176->32, be 528 unchanged; overnight7/multi.py:199-206, BUF_MODE=budget). Paired with a same-seed reference at the PDB
sizing (results/shift_exp/sweep_pdbref/). No agent was retrained on the small buffers (one night; not run).

| condition | best config, PDB buffers | best config, D_k buffers | best tail-drop, PDB -> D_k | best drop-late, PDB -> D_k |
|---|---|---|---|---|
| balanced 0.8 | 9.5 `4pc.JSQB-flow\|RR\|WFQ-pdb\|FIFO\|late\|none` | 9.5 same | 16.4 -> 16.0 | 9.5 -> 9.5 |
| balanced 1.2 | 61.8 `1pf\|OHOL\|SP\|FIFO\|late\|none` | 62.1 same | 83.1 -> 80.2 | 61.8 -> 62.1 |
| gaming-heavy 1.2 | 84.5 `4pc.RR-pkt\|RR\|SP\|FIFO\|late\|none` | 84.7 `1pc\|-\|SP\|FIFO\|late\|none` (tie within 0.2) | 110.1 -> 105.5 | 84.5 -> 84.7 |
| video-heavy 1.2 | 63.5 `4pc.JSQB-pkt\|RR\|WFQ-pdb\|FIFO\|late\|none` | 63.5 same | 92.3 -> 89.7 | 63.5 -> 63.5 |
| voice-video 0.8 | 0.0 `1pc\|-\|WFQ-pdb\|FIFO\|late\|none` | 0.0 same | 0.1 -> 0.1 | 0.0 -> 0.0 |

Reading: sizing buffers by D_k changes drop-late configurations by at most 0.3 points and improves tail-drop ones by 0.4 to 4.6 points
(a smaller buffer is a crude deadline). The drop-late advantage over tail drop stays at 18 to 26 points under overload. The analysis's
conclusion does not depend on the PDB-sized buffers. The published RL-PCF configurations (1pc tail) remain 20-25 points behind.

## Better-trained RL-UPF vs the fixed-base RL-PCF (2 Dec 14:20, S1-S4, results/shift_exp/runs/upf_lag_*)

Lagrangian-trained RL-UPF (results/rev_nov5/train/beta0.2_lag, same 300k budget, same ramp selection; ramp score 39.3 vs 43.9 plain).
Post-shift mean penalty; CI = paired block bootstrap (blocks of 3, 2000 resamples, training seeds averaged first).

| scenario | RL-PCF on B*(pre) base | RL-UPF plain | RL-UPF Lagrangian | Lagrangian - PCF_base [CI] | Lagrangian - plain [CI] |
|---|---|---|---|---|---|
| S1 | 62.8 | 66.2 | 61.1 | -1.7 [-2.9, -0.7] | -5.1 [-6.8, -2.6] |
| S2 | 69.8 | 74.4 | 72.4 | +2.6 [+1.9, +3.1] | -2.0 [-2.9, -0.7] |
| S3 | 86.5 | 92.1 | 86.1 | -0.4 [-2.6, +1.5] | -6.0 [-8.7, -2.9] |
| S4 | 0.6 | 6.4 | 7.7 | +7.1 [+4.4, +11.2] | +1.4 [-1.0, +4.5] |

Reading: better training closes most of the gap (wins S1, ties S3, 2.6 behind in S2). S4 (load relief to voice-video 0.8, where the optimum is
~0) stays 7 points behind: RL-UPF does not settle at zero penalty. The gap to the fixed-base controller is a learning-efficiency gap, not a
capability gap, but it is not fully closed at 300k decisions.

## TODO l.200 — fixed GFBR/MFBR values and a rate-adjusting PCF controller  (no new compute; results/rev_nov5/tb3/table.md, 27 Nov 2026)

A two-rate three-colour bucket (RFC 2698, PIR = 1.5x and 2x GFBR, i.e. an MFBR above the GFBR) was added to the simulator and all 528
configurations re-swept on the four test mixes (5 intensities x 2 seeds). Best fixed configuration per mix, penalty (GFBR-only bucket -> PIR 1.5 -> PIR 2):
balanced 37.16 -> 43.02 -> 34.24; gaming-heavy 45.92 -> 45.81 -> 45.93; video-heavy 34.18 -> 39.20 -> 34.18; voice-video 27.17 -> 32.12 -> 27.15.
The best configuration changes in 1 of 4 mixes (balanced, -2.9 points at PIR 2x); PIR 1.5x is worse everywhere under load.
So a controller that varies GFBR/MFBR over time has a bounded expected gain (about 3 points on balanced, none elsewhere) in this traffic family.
Not built; retained as the explicit limitation the TODO allows, with this bound as the justification.

## TODO l.347 — contextual bandit vs sequential RL  (no new compute)

Testbed SLA penalty per window (110 windows per run; results/v7/testbed/runs): bandit RL-UPF (Oct learner, seed 0) balanced 41.3, gaming-heavy 51.6,
video-heavy 50.7, voice-video not run; DQN RL-UPF 38.2 / 46.2 / 41.6 / 30.7; DQN RL-PCF 51.2 / 63.1 / 59.5 / 38.0; fixed baseline 74.4 / 54.9 / 35.4 / 36.8.
Simulator excess over the static oracle (results/v7/fqi/eval7_bandit.md, eval7_deeprl_all.md; 4 test mixes / 30 random mixes): bandit RL-UPF
11.7 / 11.7 (3 seeds); PPO RL-UPF 13.0 / 12.7; DQN RL-UPF 19.0 / 18.4; threshold rule 12.8 / 12.1.
Caveats: the bandit is the October learner (partial feedback on the static table, different state vector, two-in-a-row hysteresis), one testbed seed.
Not a same-code gamma 0 vs 0.9 comparison (that is one night of training, not run). Conclusion for the text: sequential RL was 3-9 points better in
deployment and about equal in simulation; do not claim RL is necessary.

Earlier evidence on the same point (Sep-Oct 2026 phase, results/FULL_REPORT.md, results/EXPLAINED.md s.14, results/E2E_GRID.md, results/pktsched/PKTSCHED_REPORT.md
Task 6): the testbed pipeline exposed a per-UE rate interface set_rates(cir, cbs, pir, pbs) with CIR = GFBR and PIR = MFBR, built as the RL-PCF
action interface; bucket rates at MFBR never bound (buckets inert), rates at GFBR policed bursty gaming (7.8 % drops at light load); an agent that
varies the rates was deliberately deferred (one unified agent first). Together with the 27 Nov PIR sweep this bounds the leverage of GFBR/MFBR control.

## TODO l.428 — basis for the 3-window bootstrap block (2 Dec 15:55, measured from results/v7/testbed/runs/live7_dqn*/metrics7.json)

Autocorrelation of the per-window SLA penalty (110 scored windows per run) after removing each (run, load level) mean, so the ramp is not counted:

| run | lag 1 | lag 2 | lag 3 | lag 4 | lag 5 |
|---|---|---|---|---|---|
| RL-UPF balanced | +0.29 | -0.02 | -0.03 | -0.18 | +0.04 |
| RL-UPF gaming-heavy | +0.42 | -0.10 | -0.18 | -0.11 | +0.11 |
| RL-UPF video-heavy | +0.34 | +0.48 | +0.17 | +0.12 | +0.13 |
| RL-UPF voice-video | +0.44 | +0.19 | +0.12 | +0.01 | +0.10 |
| RL-PCF balanced | +0.46 | +0.21 | +0.03 | +0.01 | -0.01 |
| RL-PCF gaming-heavy | +0.35 | +0.21 | +0.17 | -0.01 | +0.13 |
| RL-PCF video-heavy | +0.05 | +0.38 | +0.00 | +0.23 | -0.13 |
| RL-PCF voice-video | +0.47 | +0.31 | +0.05 | -0.07 | +0.10 |
| mean | +0.35 | +0.21 | +0.04 | +0.00 | +0.06 |

Dependence is gone by lag 3, so blocks of 3 windows (30 s) cover the serial correlation. Supporting mechanism: results/v7/flush_horizon7.md
(a reconfiguration costs 0.04 points in its own window, 0.00 +- 0.01 in the next three; testbed install effects fade within ~2 windows).

## Status of the items left pending at 17:00 on 2 Dec (updated 11 Dec)
PC2 rebooted on 2 Dec at 19:43 and killed every running job. The C-set sweep was restarted on 10 Dec 20:29 and finished 23:58; the oracle
column above and in the lookup table is from it. Not finished, and NOT restarted (each needs a decision because of its cost):
- ablation cell RL-PCF + 4 queues per class, tail drop: 3 seeds stopped at 12,288 of 300,000 decisions (checkpoints
  results/shift_exp/train/beta0.2_pcfbase-4pc.RR-pkt.RR.tail/ckpt/*_12288.zip); about 3 days of PC2 time to finish. Stated as a limitation:
  the nested ablation (l.434) has three of its four cells; the tail-drop multi-queue cell is missing.
- stress-traffic sweep (balanced with a 3x gaming flow, 28-flow balanced, video-heavy 1.4): never started; about 10 h.

## Mix change in overload, load 1.2 before and after (set M, 2 Dec 16:15; results/shift_exp/analysis_M/table.md)

Default start (1pc|-|WFQ-pdb|FIFO|tail|none), published checkpoints, 3 training x 5 traffic seeds, 60 + 60 windows. Post-shift mean penalty [CI]:

| from -> to (both at 1.2) | default held | default, drop-late only | RL-PCF (published) | RL-UPF | oracle | UPF - PCF [CI] |
|---|---|---|---|---|---|---|
| M1 balanced -> gaming-heavy | 142.8 | 101.7 | 112.5 | 92.3 | 84.8 | -20.2 [-24.5, -15.8] (+18 %) |
| M2 gaming-heavy -> video-heavy | 89.8 | 63.4 | 92.4 | 74.4 | 63.4 | -18.0 [-19.6, -16.4] (+20 %) |
| M3 video-heavy -> balanced | 178.9 | 117.0 | 81.8 | 66.2 | 61.0 | -15.5 [-18.1, -13.0] (+19 %) |

Composition-only shifts in overload reproduce the paper's T1-T3 gains (18-20 %, all CIs exclude 0). The post-shift numbers nearly equal those of
T1-T3 (same post-shift traffic, different start mix): in overload the post-shift traffic decides the outcome and the start mix barely matters.
Together with set C (mix change at 0.8: no gain, both agents worse than holding) this answers TODO l.451: the gain needs overload, not a
particular composition.
Caveat (verified 2 Dec 16:45): each phase is a fresh simulator instance with empty queues at the shift, and the post-shift traffic is seeded by
(traffic seed, segment) only, so the RL-PCF post-shift series of M1/M2/M3 are IDENTICAL window by window to those of T2/T3/T1 (same post traffic);
RL-UPF differs by 0.1-3 points only through the configuration it carries over the shift. Set M therefore confirms T1-T3 rather than adding
independent evidence; the statement "the start mix barely matters" is partly built into the simulator (no queue carried across the shift).
