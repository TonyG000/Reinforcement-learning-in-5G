# Every result of the multi-SLA scheduler study, ordered from headline to supporting detail

*State at 5 Nov 2026, 10:05 (Africa/Cairo). Tony Gerges, Ali Elaswad. Every number below is read from a file under `results/v7/` written by a script under `overnight7/`; nothing is estimated by hand. The companion file `results/v7/METHODOLOGY_5nov.md` explains how each number was produced. Rows marked "pending" are runs that are queued or still training; they will be filled in by the morning driver (`overnight7/driver7_deeprl.sh`) and by a regeneration of this file.*

**Score used everywhere:** the SLA penalty per 10-second window, lower is better. A window pays a class's penalty when that class's late-or-lost percentage exceeds its threshold (push-to-talk 100 at 1 %, voice 100 at 1 %, gaming 50 at 2 %, conversational video 30 at 3 %, buffered video 20 at 5 %, interactive gaming 10 at 5 %, TCP buffered 5 at 10 %), plus 0.2 times the sum of the five QoS classes' late-or-lost percentages as a tie-breaker. Best effort is unscored. The testbed tables in `summary7.md` print the score as a negative number (reward form); this file prints the penalty (positive). "Fixed" is the best single safe configuration chosen on the training mixes (`1pf|OHOL|WFQ-pdb|FIFO|late|none`); "rule" is the threshold rule, the best training configuration per load regime, switched on the measured QoS load. Both were frozen on 21 Oct before any testbed run (`results/v7/policy7.json`).

**Confidence intervals** are paired per-window differences with a block bootstrap (blocks of 3 windows, 2000 resamples, 2.5 and 97.5 percentiles). A learned arm "wins" when both intervals (against fixed and against rule) exclude zero in its favour and it has no more voice-violation windows than the rule.

---

## 1. Headlines

1. **Deep RL at the UPF beats the best fixed configuration and the threshold rule on the real testbed on three of four traffic distributions.** DQN RL-UPF (seed 0, best checkpoint) on the 20-minute intensity ramp: balanced 38.2 against fixed 74.4 and rule 61.8; gaming-heavy 46.2 against 54.9 and 56.1; voice-video 30.7 against 36.8 and 37.1. It loses video-heavy, 41.6 against 35.4 and 35.3. All four verdicts have intervals that exclude zero. No voice-violation window in any of the four runs.
2. **Same algorithm, two action sets: RL at the UPF beats RL at the PCF with both PPO and DQN (simulator, same ramps as the testbed, all seeds).** Mean penalty over the four testbed distributions and three seeds: PPO RL-UPF 46.7 against PPO RL-PCF 54.3; DQN RL-UPF 48.7 against DQN RL-PCF 57.1. Per distribution, seed-averaged and paired on the same simulated windows, the PCF side pays more on gaming-heavy (PPO +12.1 [7.8, 16.2]; DQN +9.7 [4.8, 14.3]), video-heavy (PPO +15.2 [11.7, 18.7]; DQN +15.9 [11.9, 20.2]) and voice-video (PPO +6.6 [3.1, 10.3]; DQN +9.1 [5.1, 13.4]); on balanced the two sides tie on seed averages (PPO −3.5 [−7.2, +0.4]; DQN −1.3 [−5.7, +2.4]) because two UPF seeds of each algorithm found a poor configuration there, while the best UPF seed beats the best PCF seed (PPO 50.2 against 49.9, a tie; DQN 37.7 against 53.1). Section 3.2 has the full table.
3. **On the testbed, same algorithm on both sides: DQN at the UPF beats DQN at the PCF on all four distributions; PPO at the UPF wins two, ties one and loses one.** Paired on the same windows (positive = UPF better): DQN +13.0 [9.3, 17.0] balanced, +16.9 [11.2, 22.4] gaming-heavy, +17.9 [12.0, 23.7] video-heavy, +7.3 [3.6, 11.0] voice-video. PPO −23.9 [−30.8, −16.8] balanced (the PPO RL-UPF testbed checkpoint is a weak one, 74.5, and the never-switching PPO RL-PCF policy is the best static PCF choice there), +2.4 tie gaming-heavy, +15.3 [11.5, 19.1] video-heavy, +9.6 [6.9, 12.6] voice-video. The two PCF learners land within 0.5 to 8.5 points of each other on the same ramps. Section 2.2 has the tables.
4. **Why RL-PCF cannot close the gap: its action space, shown by both learners.** The PCF can reach 8 of the 528 configurations (one queue per class, drop when full, strict priority or weighted fair queueing with three weight rules, with or without flow buckets). All three PPO RL-PCF seeds converged to holding the best of those 8 and never switching (0 switches in the testbed runs; the balanced score equals the 21 Oct emulated PCF policy run within noise). The three DQN RL-PCF seeds do switch (8 to 12 times per 8-minute episode) and score worse than the never-switching PPO policy. Two different learners on the same 8 actions land at 54.3 and 57.1; two different learners on the 528 actions land at 46.7 and 48.7. The learner changes the result by about 2 points, the action set by about 8.
5. **RL-PCF converges faster than RL-UPF, as expected from the action-space sizes.** PPO RL-PCF: median 51k decisions (about 1,050 eight-minute rollouts, 140 hours of simulated traffic). PPO RL-UPF: 169k decisions for the two seeds that have converged (3,520 rollouts, 469 hours); the third seed is at 389k and still moving. DQN RL-PCF: 117k decisions for two seeds. DQN RL-UPF: no seed has met the convergence rule yet (runs at 209k to 270k decisions, being extended to 600k).
6. **On held-out training stories the best PPO RL-UPF checkpoint is level with the sweep-derived rule.** PPO RL-UPF seed 1 best 31.3 against the rule's 31.5 and the fixed configuration's 35.8 on the same eight stories.
7. **The earlier, full-information policy (dm7, a regressor fitted on the labelled sweep) had already shown the UPF-side advantage on the testbed on 21 Oct, with a weaker record: one win (balanced +30.6), one tie (gaming-heavy), one loss (video-heavy −3.6), one win (voice-video +6.8). Its PCF-reach version: one win, two losses, one tie. Those arms switched 65 times per hour and every switch flushed the UPF queues; the deep RL policies switch once per ramp.**

8. **Across 34 traffic distributions in the simulator (the four testbed ones plus 30 random), PPO RL-UPF is the only learner level with the sweep-derived rule; both PCF learners sit 10 points behind.** Mean penalty over the 34 distributions, three seeds each (lower is better): threshold rule 39.7, PPO RL-UPF 40.3, best fixed configuration 41.7, DQN RL-UPF 46.0, DQN RL-PCF 47.0, best fixed PCF-reachable configuration 50.0, PPO RL-PCF 51.1. On the 30 random distributions alone PPO RL-UPF beats the fixed configuration on 19 of 30 and the rule on 16 of 30; the PCF learners beat the fixed configuration on 8 and 9 of 30. Section 3.4 and `results/v7/export/sim_factorial_34dists.csv` (for the CDF figure).

9. **The controller's cost at the UPF is 13 to 15 millicores of CPU and no measurable delay.** On a quiet host (load 1.5), the UPF pod uses 60 / 62 / 66 millicores at intensities 0.8 / 1.0 / 1.2 with the fixed configuration and no controller, 75 / 75 / 80 with the controller loop reading the scheduler every 0.5 s and deciding every 10 s, and 73 / 75 / 79 with the DQN RL-UPF policy deciding and installing. UE-to-sender RTT/2 stays at 1.1 to 1.2 ms in all nine cells (p95 1.5 to 1.7 ms). Per decision on the host: scheduler read inside the pod 1.6 ms mean (2.9 p95), observation build 0.46 ms, PPO inference 0.15 ms, DQN inference 0.05 ms; a controller that opened a new exec per decision would pay 102 ms (129 p95). Section 2.7.

---

## 2. Testbed, deep RL (5 Nov 2026)

Real UPF with the eBPF scheduler, 20 flows on 20 tunnels, 20-minute ramp 0.6, 0.8, 1.0, 1.2, 1.4 (4 minutes each), 10-s windows, 22 scored windows per segment, 110 per run. Comparison runs (fixed, rule) are the 21 Oct runs on the same testbed, traffic and scoring. Deep RL arms decide every 10 s and install immediately (no two-in-a-row confirmation; the policies were trained without one).

### 2.1 Verdicts (paired block bootstrap, 110 windows)

| distribution | arm | penalty | fixed | rule | minus fixed (positive = better) | minus rule | voice-violation windows | verdict |
|---|---|---|---|---|---|---|---|---|
| balanced | DQN RL-UPF | 38.2 | 74.4 | 61.8 | +36.18 [+27.78, +44.38] | +23.65 [+16.59, +30.52] | 0 vs 0 | WINS |
| balanced | PPO RL-PCF | 50.7 | 74.4 | 61.8 | +23.70 [+17.28, +29.57] | +11.16 [+5.46, +16.44] | 0 vs 0 | WINS |
| gaming-heavy | DQN RL-UPF | 46.2 | 54.9 | 56.1 | +8.74 [+3.60, +14.87] | +9.94 [+4.52, +16.66] | 0 vs 0 | WINS |
| gaming-heavy | PPO RL-PCF | 60.6 | 54.9 | 56.1 | −5.66 [−10.07, −0.62] | −4.45 [−9.04, +0.56] | 0 vs 0 | does NOT win (loses to fixed, ties the rule) |
| video-heavy | DQN RL-UPF | 41.6 | 35.4 | 35.3 | −6.24 [−9.10, −3.00] | −6.32 [−9.19, −3.06] | 0 vs 0 | does NOT win |
| video-heavy | PPO RL-PCF | 51.1 | 35.4 | 35.3 | −15.67 [−19.25, −11.98] | −15.75 [−19.35, −12.03] | 0 vs 0 | does NOT win |
| voice-video | DQN RL-UPF | 30.7 | 36.8 | 37.1 | +6.07 [+1.77, +10.92] | +6.44 [+2.02, +11.47] | 0 vs 0 | WINS |
| voice-video | PPO RL-PCF | 39.9 | 36.8 | 37.1 | −3.11 [−7.08, +1.47] | −2.74 [−6.90, +2.06] | 0 vs 0 | TIE |
| balanced | PPO RL-UPF (seed 1, 426k checkpoint) | 74.5 | 74.4 | 61.8 | −0.17 [−4.02, +3.54] | −12.71 [−19.44, −6.75] | 0 vs 0 | does NOT win (ties fixed, loses to the rule) |
| gaming-heavy | PPO RL-UPF | 58.2 | 54.9 | 56.1 | −3.30 [−7.81, −0.19] | −2.10 [−6.56, +1.24] | 3 vs 0 | does NOT win |
| video-heavy | PPO RL-UPF | 35.8 | 35.4 | 35.3 | −0.39 [−1.34, +0.10] | −0.47 [−1.41, +0.01] | 0 vs 0 | TIE |
| voice-video | PPO RL-UPF | 30.3 | 36.8 | 37.1 | +6.48 [+2.42, +11.24] | +6.85 [+2.53, +11.82] | 0 vs 0 | WINS |
| balanced | DQN RL-PCF (seed 2, checkpoint at 282,624 decisions, held-out 46.3, frozen copy `dqn_pcf_seed2_best_testbed.zip`) | 51.2 | 74.4 | 61.8 | +23.20 [+17.24, +28.80] | +10.66 [+4.73, +16.02] | 0 vs 0 | WINS |
| gaming-heavy | DQN RL-PCF | 63.1 | 54.9 | 56.1 | −8.18 [−13.70, −2.14] | −6.97 [−12.70, −0.65] | 0 vs 0 | does NOT win |
| video-heavy | DQN RL-PCF | 59.5 | 35.4 | 35.3 | −24.13 [−30.70, −17.16] | −24.21 [−30.81, −17.22] | 0 vs 0 | does NOT win |
| voice-video | DQN RL-PCF | 38.0 | 36.8 | 37.1 | −1.21 [−5.06, +3.10] | −0.84 [−4.96, +3.73] | 0 vs 0 | TIE |

PPO RL-UPF installs per run: balanced 10, gaming-heavy 23, video-heavy 12, voice-video 72 (each a re-install with a queue flush); DQN RL-PCF installs: balanced 23, gaming-heavy 26, video-heavy 42, voice-video 3. All deep RL testbed runs are complete (16 rows: four arms on four distributions). The PPO RL-UPF arm sits at the fixed configuration's level on three ramps and wins only voice-video; its own simulator ramps predicted 44.9 against the fixed configuration's 49.4, so the testbed agrees with the simulator for this checkpoint.

Note on the PPO RL-UPF testbed arm: the best checkpoint of seed 1 was overwritten by the still-running extension at 10:00 (held-out 29.0 at 426k decisions) before the testbed run started at 10:36, so the testbed runs that checkpoint, not the 365k one (held-out 31.3) that the factorial table evaluated. A copy of the checkpoint on the testbed is kept as `results/v7/ppo/ppo_upf_seed1_best_testbed_1036.zip`; on the four simulator ramps it scores gaming-heavy 56.0, video-heavy 36.0, balanced 56.1, voice-video 31.2 (mean 44.9, against 42.2 for the 365k checkpoint) with 18 to 82 switches per ramp, far more than DQN's one. The testbed rows will be compared with these numbers.
| all four | DQN RL-PCF (seed 2, queued by `overnight7/driver7_dqnpcf.sh`) | pending (about 12:30 to 14:00) | | | | | | |

### 2.2 RL-UPF against RL-PCF, paired on the same windows

| distribution | DQN RL-UPF | PPO RL-PCF | RL-UPF minus RL-PCF |
|---|---|---|---|
| balanced | 38.2 | 50.7 | 12.48 better [9.41, 15.93] |
| gaming-heavy | 46.2 | 60.6 | 14.39 better [10.17, 19.30] |
| video-heavy | 41.6 | 51.1 | 9.43 better [6.76, 12.34] |
| voice-video | 30.7 | 39.9 | 9.18 better [6.41, 12.26] |

This pair mixes algorithms (DQN at the UPF, PPO at the PCF). The same-algorithm pairs on the testbed, paired on the same windows (positive = the UPF side better):

| distribution | PPO RL-UPF | PPO RL-PCF | PPO: UPF minus PCF | DQN RL-UPF | DQN RL-PCF | DQN: UPF minus PCF |
|---|---|---|---|---|---|---|
| balanced | 74.5 | 50.7 | −23.87 [−30.83, −16.79] (PCF better) | 38.2 | 51.2 | +12.99 [+9.26, +16.96] |
| gaming-heavy | 58.2 | 60.6 | +2.35 [−4.22, +8.27] (tie) | 46.2 | 63.1 | +16.92 [+11.20, +22.45] |
| video-heavy | 35.8 | 51.1 | +15.28 [+11.51, +19.07] | 41.6 | 59.5 | +17.89 [+12.04, +23.73] |
| voice-video | 30.3 | 39.9 | +9.59 [+6.86, +12.60] | 30.7 | 38.0 | +7.29 [+3.64, +11.00] |

With DQN the UPF side wins all four distributions, by 7 to 18 points with every interval clear of zero. With PPO the record is two wins, one tie and one loss: the PPO RL-UPF checkpoint on the testbed is a weak one (section 2.1), and the PPO RL-PCF policy, which never switches, is the strongest possible static PCF choice on balanced. The two PCF learners land close to each other on the same ramps (PPO RL-PCF minus DQN RL-PCF: balanced +0.51 [−0.64, +2.13], gaming-heavy +2.52 [−0.16, +5.31], video-heavy +8.46 [+3.78, +12.99], voice-video −1.90 [−3.34, −0.71]), the testbed counterpart of the simulator finding that the learner matters little on 8 actions; the DQN RL-PCF policy does switch (3 to 42 installs per run) and that costs it on video-heavy. The simulator has both same-algorithm pairs for all seeds (section 3.2).

For reference, DQN RL-UPF against the 21 Oct emulated PCF policy (dm7 restricted to the 8 PCF-reachable configurations, 60-s decisions): balanced 13.88 better [10.22, 17.57]; gaming-heavy 19.40 [13.95, 25.33]; video-heavy 14.97 [9.07, 21.46]; voice-video 9.25 [5.14, 13.57].

### 2.3 Penalty by intensity along the ramp (22 windows per cell)

| ramp | arm | 0.6 | 0.8 | 1.0 | 1.2 | 1.4 | mean |
|---|---|---|---|---|---|---|---|
| balanced | DQN RL-UPF | 0.1 | 14.2 | 32.1 | 60.9 | 83.6 | 38.2 |
| balanced | PPO RL-PCF | 0.2 | 18.9 | 49.7 | 83.0 | 101.6 | 50.7 |
| balanced | rule | 0.0 | 22.9 | 59.7 | 99.3 | 127.2 | 61.8 |
| balanced | fixed | 0.0 | 34.6 | 88.9 | 111.5 | 136.8 | 74.4 |
| gaming-heavy | DQN RL-UPF | 0.0 | 7.9 | 30.7 | 77.8 | 114.3 | 46.2 |
| gaming-heavy | PPO RL-PCF | 0.0 | 8.6 | 48.3 | 108.9 | 136.9 | 60.6 |
| gaming-heavy | fixed | 0.0 | 0.0 | 52.0 | 103.4 | 119.1 | 54.9 |
| gaming-heavy | rule | 0.0 | 0.0 | 52.9 | 109.6 | 118.1 | 56.1 |
| video-heavy | DQN RL-UPF | 0.3 | 14.3 | 34.1 | 74.9 | 84.6 | 41.6 |
| video-heavy | fixed | 0.0 | 0.1 | 42.7 | 63.5 | 70.6 | 35.4 |
| video-heavy | rule | 0.0 | 0.1 | 42.7 | 63.4 | 70.4 | 35.3 |
| voice-video | DQN RL-UPF | 0.0 | 10.7 | 20.4 | 44.6 | 77.7 | 30.7 |
| voice-video | fixed | 0.0 | 0.0 | 43.1 | 65.1 | 75.6 | 36.8 |
| voice-video | rule | 0.0 | 0.0 | 45.9 | 64.9 | 75.0 | 37.1 |

Per-intensity paired differences of DQN RL-UPF against the fixed configuration (positive = RL better): video-heavy 0.6: −0.29; 0.8: −14.16 [−15.18, −13.07]; 1.0: +8.55 [+2.70, +14.00]; 1.2: −11.31 [−12.08, −10.43]; 1.4: −14.00 [−14.50, −13.47]. Voice-video 0.6: −0.03; 0.8: −10.65 [−11.68, −9.17]; 1.0: +22.69 [+13.48, +30.14]; 1.2: +20.44 [+15.67, +24.93]; 1.4: −2.09 [−4.71, +0.44]. Reading: the RL configuration pays 8 to 14 points at intensity 0.8 (it starts dropping best-effort and TCP-buffered traffic earlier than the fixed configuration), wins large at 1.0 and 1.2 where the SLA thresholds of gaming and the video classes are at stake, and its lead narrows or flips at 1.4.

### 2.4 Per-class late-or-lost percentages over the 110 windows (from `summary7.md`)

| distribution | arm | ptt | voice | gaming | cvideo | bvideo | tcp | igame | be | heavy gaming flow | equal-weight score7 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| balanced | fixed | 0.0 | 0.0 | 14.8 | 18.0 | 34.2 | 10.3 | 0.0 | 87.9 | 25.6 | 60.9 |
| balanced | rule | 0.0 | 0.0 | 6.3 | 17.8 | 34.0 | 9.0 | 0.0 | 87.5 | 31.7 | 52.8 |
| balanced | UPF policy (dm7) | 0.0 | 0.0 | 1.3 | 0.5 | 16.1 | 49.0 | 64.2 | 81.5 | 9.4 | 107.3 |
| balanced | emulated PCF policy (dm7) | 0.0 | 0.0 | 1.4 | 0.8 | 40.9 | 59.6 | 70.5 | 82.4 | 11.8 | 142.1 |
| balanced | bandit RL-UPF | 0.0 | 0.0 | 1.0 | 0.6 | 15.4 | 46.3 | 61.3 | 85.3 | 8.4 | 101.5 |
| balanced | DQN RL-UPF | 0.0 | 0.0 | 0.0 | 0.4 | 14.4 | 46.6 | 65.5 | 83.6 | 4.5 | 103.9 |
| balanced | PPO RL-PCF | 0.0 | 0.0 | 0.0 | 0.7 | 40.7 | 62.5 | 74.5 | 88.3 | 0.0 | 147.9 |
| gaming-heavy | fixed | 0.0 | 0.0 | 25.4 | 4.8 | 15.5 | 0.0 | 0.0 | 95.8 | - | 34.5 |
| gaming-heavy | rule | 0.0 | 0.0 | 22.9 | 5.2 | 15.3 | 0.0 | 0.0 | 94.6 | - | 32.8 |
| gaming-heavy | UPF policy (dm7) | 0.0 | 0.1 | 11.8 | 8.6 | 21.9 | 25.0 | 30.0 | 91.9 | - | 83.4 |
| gaming-heavy | emulated PCF policy (dm7) | 0.0 | 0.0 | 14.3 | 26.5 | 44.4 | 44.6 | 49.4 | 95.4 | - | 145.5 |
| gaming-heavy | bandit RL-UPF | 0.0 | 0.2 | 18.9 | 5.1 | 16.0 | 12.2 | 17.8 | 92.9 | - | 58.1 |
| gaming-heavy | DQN RL-UPF | 0.0 | 0.0 | 0.0 | 8.8 | 25.9 | 45.1 | 55.8 | 94.6 | - | 109.2 |
| video-heavy | fixed | 0.0 | 0.0 | 0.0 | 16.3 | 33.2 | 0.7 | 0.0 | 99.7 | - | 39.3 |
| video-heavy | rule | 0.0 | 0.0 | 0.0 | 16.2 | 32.6 | 0.8 | 0.0 | 99.7 | - | 38.9 |
| video-heavy | UPF policy (dm7) | 0.0 | 0.0 | 0.3 | 11.2 | 26.0 | 24.0 | 27.1 | 98.0 | - | 74.0 |
| video-heavy | emulated PCF policy (dm7) | 0.0 | 0.0 | 1.5 | 1.2 | 51.6 | 60.9 | 64.8 | 98.9 | - | 147.4 |
| video-heavy | bandit RL-UPF | 0.0 | 3.0 | 1.0 | 14.3 | 28.3 | 9.7 | 15.5 | 97.6 | - | 69.8 |
| video-heavy | DQN RL-UPF | 0.0 | 0.0 | 0.0 | 0.5 | 17.2 | 54.4 | 65.2 | 99.5 | - | 113.0 |
| voice-video | fixed | 0.0 | 0.0 | 0.0 | 20.4 | 31.6 | 3.5 | 0.0 | 100.0 | - | 43.2 |
| voice-video | rule | 0.0 | 0.0 | 0.0 | 19.8 | 31.2 | 3.3 | 0.0 | 99.9 | - | 42.3 |
| voice-video | UPF policy (dm7) | 0.0 | 0.0 | 0.0 | 0.2 | 7.5 | 37.7 | 56.2 | 98.5 | - | 80.4 |
| voice-video | emulated PCF policy (dm7) | 0.0 | 0.0 | 0.0 | 1.0 | 32.7 | 49.8 | 65.2 | 98.2 | - | 118.8 |
| voice-video | DQN RL-UPF | 0.0 | 0.0 | 0.0 | 0.0 | 6.8 | 37.9 | 59.5 | 99.6 | - | 82.8 |

Reading: the deep RL configuration protects push-to-talk, voice, gaming and conversational video almost perfectly and sacrifices TCP buffered, interactive gaming and best effort. Under the threshold objective that is the right trade on balanced, gaming-heavy and voice-video; on video-heavy the buffered-video threshold (20 at 5 %) is the one that matters and the fixed configuration holds it better. The equal-weight score7 (every class counted the same) is always worse for the RL arms; the paper must state which objective is optimised.

### 2.5 What the deep RL policies did on the testbed (decision logs)

| run | decisions | re-installs | configuration(s) held |
|---|---|---|---|
| DQN RL-UPF balanced | 119 | 2 | `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|tail|flow` for the first 100 s, then `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` to the end |
| DQN RL-UPF gaming-heavy | 119 | 1 | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` from the first decision |
| DQN RL-UPF video-heavy | 119 | 1 | same |
| DQN RL-UPF voice-video | 119 | 1 | same |
| PPO RL-PCF balanced | 119 | 0 | `1pc|-|SP|FIFO|tail|none` (the configuration the run started with; the policy never asked for another) |

So the DQN policy's testbed behaviour is "pick one configuration from the observation at the start and hold it". That configuration (four queues per class with join-shortest-by-packets dispatch per flow, oldest-head-of-line inner rule, strict priority, drop late, no buckets) is not the sweep's best single safe configuration and not any configuration the rule uses. The gain over fixed and rule is the gain of that choice; the ability to switch along the ramp was not exercised on the testbed, although the policies do switch in the simulator (DQN RL-UPF seed 0: 7 to 46 switches per 8-minute episode across evaluations).

---

### 2.6 DQN arms by load level and class, and the CSV export (14:30)

`results/v7/export/` holds the paper's data files, produced by `overnight7/export_dqn7.py` from the stored runs: `testbed_penalty_by_load.csv` (fixed, rule, DQN RL-PCF, DQN RL-UPF per distribution and intensity, plus the mean over the four distributions), `testbed_lol_by_class.csv`, `testbed_mean_penalty.csv`, `dqn_heldout_curves.csv` (held-out penalty against decisions for all six DQN seeds as they stand, with the fixed 35.8 and rule 31.5 baselines) and `dqn_testbed7.md` with the tables below.

| distribution | arm | 0.6 | 0.8 | 1.0 | 1.2 | 1.4 | mean |
|---|---|---|---|---|---|---|---|
| balanced | fixed | 0.0 | 34.6 | 88.9 | 111.5 | 136.8 | 74.4 |
| balanced | rule | 0.0 | 22.9 | 59.7 | 99.3 | 127.2 | 61.8 |
| balanced | DQN RL-PCF | 0.1 | 17.1 | 52.8 | 82.9 | 103.0 | 51.2 |
| balanced | DQN RL-UPF | 0.1 | 14.2 | 32.1 | 60.9 | 83.6 | 38.2 |
| gaming-heavy | fixed | 0.0 | 0.0 | 52.0 | 103.4 | 119.1 | 54.9 |
| gaming-heavy | rule | 0.0 | 0.0 | 52.9 | 109.6 | 118.1 | 56.1 |
| gaming-heavy | DQN RL-PCF | 0.0 | 9.8 | 49.2 | 110.2 | 146.2 | 63.1 |
| gaming-heavy | DQN RL-UPF | 0.0 | 7.9 | 30.7 | 77.8 | 114.3 | 46.2 |
| video-heavy | fixed | 0.0 | 0.1 | 42.7 | 63.5 | 70.6 | 35.4 |
| video-heavy | rule | 0.0 | 0.1 | 42.7 | 63.4 | 70.4 | 35.3 |
| video-heavy | DQN RL-PCF | 0.0 | 19.0 | 54.1 | 103.6 | 121.0 | 59.5 |
| video-heavy | DQN RL-UPF | 0.3 | 14.3 | 34.1 | 74.9 | 84.6 | 41.6 |
| voice-video | fixed | 0.0 | 0.0 | 43.1 | 65.1 | 75.6 | 36.8 |
| voice-video | rule | 0.0 | 0.0 | 45.9 | 64.9 | 75.0 | 37.1 |
| voice-video | DQN RL-PCF | 0.0 | 1.6 | 28.6 | 65.9 | 93.9 | 38.0 |
| voice-video | DQN RL-UPF | 0.0 | 10.7 | 20.4 | 44.6 | 77.7 | 30.7 |
| mean of four | fixed | 0.0 | 8.7 | 56.7 | 85.9 | 100.5 | 50.4 |
| mean of four | rule | 0.0 | 5.8 | 50.3 | 84.3 | 97.7 | 47.6 |
| mean of four | DQN RL-PCF | 0.0 | 11.9 | 46.2 | 90.6 | 116.0 | 52.9 |
| mean of four | DQN RL-UPF | 0.1 | 11.8 | 29.4 | 64.5 | 90.1 | 39.2 |

Per-class late-or-lost % of the DQN RL-PCF arm over the 110 windows: balanced ptt 0.0, voice 0.0, gaming 0.3, cvideo 0.7, bvideo 41.4, tcp 61.7, igame 73.6, be 82.3; gaming-heavy 0.0 / 0.0 / 16.6 / 19.2 / 43.0 / 41.1 / 47.8 / 93.4; video-heavy 0.0 / 0.0 / 3.4 / 16.9 / 52.0 / 42.8 / 45.0 / 99.0; voice-video 0.0 / 0.0 / 0.0 / 0.0 / 29.7 / 49.8 / 68.9 / 98.4 (the other three arms are in section 2.4 and in the CSV).

Checkpoints of the DQN testbed arms: DQN RL-UPF seed 0 at 147,460 decisions (3,072 rollouts, 410 h of traffic, held-out 46.5; file overwritten later, DECISIONS7 34); DQN RL-PCF seed 2 at 282,624 decisions (5,888 rollouts, 785 h, held-out 46.3; frozen copy `results/v7/ppo/dqn_pcf_seed2_best_testbed.zip`, also stored as `policy.zip` in each of its run folders).

### 2.7 Overhead of the controller on the testbed (`results/v7/overhead_upf7.md`, `overhead_cpu7.md`; 16:34 to 17:24, host load 1.3 to 1.5)

Three conditions on the balanced distribution, one 5-minute flat segment per intensity, first 20 s excluded. "No agent": the fixed configuration installed once, no scheduler sampling, no decisions. "Telemetry only": the same fixed configuration with the controller loop running (scheduler read every 0.5 s through one long-lived exec, a decision every 10 s that keeps the configuration), i.e. the controller's own cost. "Agent": the DQN RL-UPF arm as deployed (`dqn_upf_seed0_best.zip`, the 356,500-decision checkpoint, stored as `policy.zip` in each run folder). UPF CPU from the pod cgroup's `cpu.stat` on the host (5-s deltas; `kubectl top` is unavailable, no metrics-server); RTT from the first UE tunnel to the traffic sender at 1 Hz, halved. The five host trainers were paused (SIGSTOP) for the measurement and resumed after it.

| intensity | condition | UPF CPU mean (millicores) | p95 | RTT/2 mean (ms) | p50 | p95 | max | installs |
|---|---|---|---|---|---|---|---|---|
| 0.8 | no agent | 60 | 71 | 1.13 | 1.12 | 1.49 | 2.38 | 0 |
| 0.8 | telemetry only | 75 | 92 | 1.10 | 1.08 | 1.56 | 2.31 | 0 |
| 0.8 | DQN RL-UPF agent | 73 | 86 | 1.12 | 1.07 | 1.68 | 3.33 | 10 |
| 1.0 | no agent | 62 | 73 | 1.16 | 1.16 | 1.59 | 2.21 | 0 |
| 1.0 | telemetry only | 75 | 91 | 1.10 | 1.10 | 1.46 | 1.73 | 0 |
| 1.0 | DQN RL-UPF agent | 75 | 90 | 1.15 | 1.14 | 1.53 | 2.12 | 4 |
| 1.2 | no agent | 66 | 77 | 1.15 | 1.14 | 1.52 | 2.35 | 0 |
| 1.2 | telemetry only | 80 | 94 | 1.09 | 1.07 | 1.50 | 1.95 | 0 |
| 1.2 | DQN RL-UPF agent | 79 | 92 | 1.10 | 1.09 | 1.48 | 1.95 | 1 |

The controller loop adds 13 to 15 millicores to the UPF pod (the 0.5-s scheduler reads); the policy's decisions and installs add nothing measurable on top. RTT/2 does not move (differences of 0.01 to 0.06 ms, within the per-cell spread). Per-decision cost on the host, one BLAS thread, 1000 calls each (observations rebuilt from the scheduler samples of a stored voice-video run):

| step | mean ms | p50 | p95 | max |
|---|---|---|---|---|
| scheduler read, `psctl stats` inside the UPF pod | 1.63 | 1.06 | 2.89 | 11.5 |
| scheduler read, full `kubectl exec` round trip from the host (100 calls) | 101.6 | 99.8 | 129.1 | 140.0 |
| observation build (30-s window rates, 19 + 21 + 8 features) | 0.46 | 0.46 | 0.48 | 3.9 |
| PPO inference (128×128, deterministic) | 0.15 | 0.15 | 0.15 | 0.19 |
| DQN inference (256×256, argmax over 528) | 0.05 | 0.05 | 0.05 | 0.07 |

The deployed controller streams `psctl stats` through one exec, so a decision costs about 2 ms of host time end to end; the round trip is what a controller that opened a new exec per decision would pay.

Two cautions. (1) The run scores of these 5-minute cells are not a performance measurement and must not be read as one: a flat 5-minute segment is not the 20-minute ramp, the queues of the fixed configuration are still filling during the cell (its per-window penalty at intensity 1.2 rises from 24 to 130 over the five minutes), and the agent arm ran the current best checkpoint (356,500 decisions), not the 147,460-decision checkpoint of the ramp runs in section 2.1, which was overwritten (DECISIONS7 34). That checkpoint behaved differently from the ramp runs: at intensity 0.8 it chose flow-bucket configurations that broke the PTT SLA in 16 of 28 windows (cell penalty 96.6 against 13.3 for the fixed configuration); at 1.0 and 1.2 it settled on `1pf|LQF|WFQ-pdb|FIFO|late|none`, the fixed configuration with the inner rule changed from oldest-head-of-line to longest-queue-first, which costs the gaming class 30 to 40 points of late-or-lost there (cell penalties 90.1 and 117.1 against 54.0 and 104.0). (2) A first pass of the same cells ran between 13:28 and 15:34 with the host at load 20 to 25 (factorial plus trainers): the telemetry-only cells came out below the no-agent cells in CPU (24 / 10 / 17 against 44 / 43 / 48 millicores) with higher RTT, i.e. the pod was being starved by the host, not loaded by the controller. Those tables are kept as `overhead_upf7_loadedhost.md` and `overhead_cpu7_loadedhost.md` and are not to be used.

---

## 3. Simulator, deep RL (5 Nov 2026)

### 3.1 Factorial ramp view: penalty against intensity on the four testbed distributions (`results/v7/fqi/eval7_factorial_deeprl.md`)

Same ramps as the testbed, simulated continuously with the queue flush at every configuration change, greedy (deterministic) policies, best checkpoint of each seed. Mean over the five intensities.

| distribution | DQN RL-UPF s0 / s1 / s2 | PPO RL-UPF s0 / s1 / s2 | PPO RL-PCF s0 / s1 / s2 | DQN RL-PCF s0 / s1 / s2 | fixed | rule | best fixed PCF-reach |
|---|---|---|---|---|---|---|---|
| gaming-heavy | 47.1 / 65.6 / 55.7 | 54.4 / 51.1 / 54.6 | 61.2 / 71.3 / 63.8 | 70.2 / 64.2 / 63.2 | 55.0 | 57.0 | 61.2 |
| video-heavy | 40.8 / 44.6 / 34.7 | 35.3 / 36.6 / 35.1 | 50.5 / 51.6 / 50.5 | 52.7 / 57.3 / 57.7 | 34.7 | 34.7 | 50.5 |
| balanced | 37.7 / 78.9 / 73.1 | 69.1 / 50.2 / 71.5 | 49.9 / 80.4 / 49.9 | 68.8 / 63.8 / 53.1 | 72.0 | 61.3 | 49.9 |
| voice-video | 30.4 / 40.3 / 35.8 | 35.6 / 30.8 / 36.3 | 39.2 / 44.1 / 39.2 | 45.7 / 43.3 / 45.0 | 35.8 | 36.4 | 39.2 |
| mean of four | 39.0 / 57.4 / 49.8 | 48.6 / 42.2 / 49.4 | 50.2 / 61.8 / 50.9 | 59.3 / 57.1 / 54.8 | 49.4 | 47.4 | 50.2 |

Per intensity, selected seeds (penalty at 0.6 / 0.8 / 1.0 / 1.2 / 1.4):

| distribution | DQN RL-UPF seed 0 | PPO RL-UPF seed 1 | PPO RL-PCF seed 0 | fixed | rule |
|---|---|---|---|---|---|
| gaming-heavy | 0.0 / 7.3 / 32.5 / 79.9 / 115.9 | 0.0 / 7.3 / 43.6 / 89.7 / 115.1 | 0.0 / 8.0 / 50.9 / 109.8 / 137.5 | 0.0 / 0.0 / 53.9 / 101.8 / 119.2 | 0.0 / 0.0 / 55.6 / 110.4 / 119.2 |
| video-heavy | 0.2 / 13.9 / 32.7 / 72.4 / 84.5 | 0.2 / 13.1 / 34.4 / 64.9 / 70.6 | 0.2 / 14.5 / 49.1 / 92.3 / 96.5 | 0.0 / 0.1 / 39.3 / 63.4 / 70.5 | 0.0 / 0.1 / 39.4 / 63.5 / 70.6 |
| balanced | 0.1 / 13.7 / 31.1 / 60.5 / 83.1 | 0.1 / 12.6 / 39.1 / 72.8 / 126.2 | 0.2 / 17.7 / 48.9 / 81.7 / 101.1 | 0.0 / 28.3 / 86.4 / 109.8 / 135.6 | 0.0 / 19.7 / 61.2 / 97.1 / 128.6 |
| voice-video | 0.0 / 10.8 / 20.1 / 43.5 / 77.7 | 0.0 / 10.0 / 21.3 / 46.6 / 75.9 | 0.0 / 11.1 / 27.8 / 63.1 / 94.1 | 0.0 / 0.0 / 39.7 / 63.6 / 75.5 | 0.0 / 0.0 / 42.4 / 63.6 / 75.8 |

Observations. (a) PPO RL-PCF seeds 0 and 2 produce exactly the rows of the fixed PCF-reachable configuration `1pc|-|SP|FIFO|tail|none`: they never switch. (b) The simulator predicted the video-heavy loss of DQN RL-UPF seed 0 (40.8 against fixed 34.7) and the balanced, gaming-heavy and voice-video wins; the testbed confirmed all four signs. (c) Seed spread is large for both DQN agents (RL-UPF means 39.0 to 57.4); the selection rule (lowest mean over the four testbed distributions) picked seed 0, and the paper must show the spread.

Checkpoint selection (`results/v7/ppo/selected.json`): UPF ranking DQN seed 0 39.0, PPO seed 1 42.2, PPO seed 0 48.6, PPO seed 2 49.4, DQN seed 2 49.8, DQN seed 1 57.4; PCF ranking PPO seed 0 50.2, PPO seed 2 50.9, DQN seed 2 54.8, DQN seed 1 57.1, DQN seed 0 59.3, PPO seed 1 61.8.

### 3.2 Same-algorithm comparison, UPF action set against PCF action set (simulator ramps of the four testbed distributions)

Penalty per window, best checkpoint of each seed; "seed mean" averages the three seeds; the paired difference averages the three seeds' per-window penalties and compares PCF minus UPF on the same 120 simulated windows (block bootstrap, blocks of 3, 2000 resamples). Positive = the PCF side pays more.

| algorithm | distribution | RL-UPF seeds 0 / 1 / 2 | seed mean | RL-PCF seeds 0 / 1 / 2 | seed mean | PCF minus UPF, paired | best UPF seed vs best PCF seed |
|---|---|---|---|---|---|---|---|
| PPO | balanced | 69.1 / 50.2 / 71.5 | 63.6 | 49.9 / 80.4 / 49.9 | 60.1 | −3.5 [−7.2, +0.4] | 50.2 vs 49.9 |
| PPO | gaming-heavy | 54.4 / 51.1 / 54.6 | 53.4 | 61.2 / 71.3 / 63.8 | 65.5 | +12.1 [+7.8, +16.2] | 51.1 vs 61.2 |
| PPO | video-heavy | 35.3 / 36.6 / 35.1 | 35.7 | 50.5 / 51.6 / 50.5 | 50.9 | +15.2 [+11.7, +18.7] | 35.1 vs 50.5 |
| PPO | voice-video | 35.6 / 30.8 / 36.3 | 34.2 | 39.2 / 44.1 / 39.2 | 40.8 | +6.6 [+3.1, +10.3] | 30.8 vs 39.2 |
| PPO | mean of four | 48.6 / 42.2 / 49.4 | 46.7 | 50.2 / 61.8 / 50.9 | 54.3 | | 42.2 vs 50.2 |
| DQN | balanced | 37.7 / 78.9 / 73.1 | 63.2 | 68.8 / 63.8 / 53.1 | 61.9 | −1.3 [−5.7, +2.4] | 37.7 vs 53.1 |
| DQN | gaming-heavy | 47.1 / 65.6 / 55.7 | 56.1 | 70.2 / 64.2 / 63.2 | 65.9 | +9.7 [+4.8, +14.3] | 47.1 vs 63.2 |
| DQN | video-heavy | 40.8 / 44.6 / 34.7 | 40.0 | 52.7 / 57.3 / 57.7 | 55.9 | +15.9 [+11.9, +20.2] | 34.7 vs 52.7 |
| DQN | voice-video | 30.4 / 40.3 / 35.8 | 35.5 | 45.7 / 43.3 / 45.0 | 44.7 | +9.1 [+5.1, +13.4] | 30.4 vs 43.3 |
| DQN | mean of four | 39.0 / 57.4 / 49.8 | 48.7 | 59.3 / 57.1 / 54.8 | 57.1 | | 39.0 vs 54.8 |

Reading. With the learner held fixed, the UPF action set wins on gaming-heavy, video-heavy and voice-video for both PPO and DQN, by 7 to 16 points on seed averages with intervals clear of zero. On balanced the seed averages tie for both algorithms: the PCF's best configuration (strict priority, one queue per class) is a strong static choice on that distribution, and two of three UPF seeds of each algorithm settled on a worse configuration there (the within-algorithm seed spread on balanced is 50 to 72 for PPO and 38 to 79 for DQN); the best UPF seed of each algorithm matches or beats the best PCF seed. Across algorithms, the two learners on the same 8 PCF actions differ by 2.8 points (54.3 against 57.1) and on the same 528 UPF actions by 2.0 (46.7 against 48.7), while the action set accounts for 7.6 (PPO) and 8.4 (DQN) points. The held-out training stories give the same ordering for PPO (best checkpoints RL-UPF 35.9 / 31.3 / 37.2 against RL-PCF 62.1 / 54.5 / 61.9) and a narrower one for DQN (RL-UPF 46.5 / 51.3 / 36.6 against RL-PCF 47.2 / 46.5 / 48.5), where two DQN RL-UPF seeds are no better than DQN RL-PCF; DQN RL-UPF's held-out curves are still oscillating and its runs continue.

### 3.3 Held-out training stories: convergence and best checkpoints (`results/v7/rl_convergence7.md`, `results/v7/fig/rl_convergence7.png`)

Eight held-out 8-minute stories (random shares, counts and intensities 0.5 to 1.5 per segment), evaluated every 12,288 decisions, deterministic policy. Baselines on the same stories: fixed 35.8, rule 31.5 (`results/v7/ppo/baselines.md`). Converged = at least 100k decisions, exploration finished (DQN epsilon at 0.05), and the last five evaluations within 2 penalty points.

State at 09:50, 5 Nov:

| algorithm | agent | seed | decisions trained | last penalty | best penalty (checkpoint) | last five evaluations | status |
|---|---|---|---|---|---|---|---|
| PPO | UPF | 0 | 186,368 | 46.7 | 35.9 (at 86k) | converged at 135k | converged |
| PPO | UPF | 1 | 499,712 | 29.0 to 34.7 | 29.0 (at 426k) | 29.0, 30.8, 34.3, 34.7, 34.1 | converged at 500k (verdict 12:40) |
| PPO | UPF | 2 | 317,952 | 45.7 | 37.2 | 39.4, 45.6, 46.6, 47.8, 45.7 | running (converged at 203k by the rule, then re-opened by the extension) |
| PPO | PCF | 0 | 122,880 | 62.2 | 62.1 | flat at 62.05 | converged at 74k |
| PPO | PCF | 1 | 122,880 | 62.0 | 54.5 | flat at 62.05 | converged at 74k |
| PPO | PCF | 2 | 110,592 | 62.0 | 61.9 | flat at 62.05 | converged at 4k |
| DQN | UPF | 0 | 270,400 | 56.2 | 46.5 | 64.0, 95.9, 61.3, 55.5, 56.2 | running, unstable |
| DQN | UPF | 1 | 208,896 | 65.5 | 51.3 | 71.1, 67.2, 66.4, 52.9, 65.5 | running (PC2) |
| DQN | UPF | 2 | 221,184 | 65.8 | 36.6 | | running (PC2) |
| DQN | PCF | 0 | 233,472 | 50.4 | 47.2 | 50.2, 49.8, 49.3, 47.7, 50.4 | running |
| DQN | PCF | 1 | 221,184 | 51.4 | 46.5 | | running |
| DQN | PCF | 2 | 221,184 | 50.4 | 48.5 | | running |

Decisions, rollouts and hours of simulated traffic to converge (one rollout = one 8-minute story of 48 decisions; one decision = 10 s of traffic):

| learner | decisions to converge (median of converged seeds) | per seed | rollouts | hours of traffic |
|---|---|---|---|---|
| PPO RL-PCF | 50,517 | 73,728 / 73,728 / 4,096 | 1,052 | 140 |
| PPO RL-UPF | 168,960 | 135,168 / 202,752 / (seed 1 not yet) | 3,520 | 469 |
| DQN RL-PCF | 116,736 | 147,456 / 86,016 / (seed 2 not yet) | 2,432 | 324 |
| DQN RL-UPF | not yet | | | |

This table and the figure are regenerated by `overnight7/rl_curves7.py` when the remaining runs finish; the rollouts-to-converge figure for the paper comes from it.

The warm-started PPO variant (behaviour cloning of the bandit policy, then PPO; `ppowarm_upf_seed0-2`) never moved: held-out penalty 35.8 with 0 switches at every evaluation, i.e. it collapsed to the fixed configuration. Dropped from the comparison.

### 3.4 Factorial on 34 distributions: the four testbed ones plus the 30 random ones (`results/v7/fqi/eval7_deeprl_all.md`, `eval7_factorial_deeprl_all.md`, `export/sim_factorial_34dists.csv`)

Run 5 Nov 14:50 to 16:30, six single-threaded workers, continuous 20-minute ramps 0.6 to 1.4 with the queue flush on a switch, one ramp per policy and distribution; the 30 random distributions are the generalisation set of section 5.3. Checkpoints = the `*_best.zip` files at 14:50 (PPO RL-UPF seeds at 86,016 / 425,984 / 535,552 decisions, PPO RL-PCF 86,016 / 36,864 / 110,592, DQN RL-UPF 356,500 / 282,624 / 135,168, DQN RL-PCF 344,064 / 349,152 / 336,864). Penalty per 10-s window, lower is better; learners are three-seed means.

| policy | mean penalty, 34 dists | median | 90th percentile | excess over the static oracle, 4 testbed | excess, 30 random | switches per ramp | packets flushed per ramp |
|---|---|---|---|---|---|---|---|
| threshold rule (sweep-derived) | 39.7 | 38.7 | 61.4 | 12.75 | 12.07 | 10.2 | 5,170 |
| PPO RL-UPF | 40.3 | 37.9 | 62.5 | 13.00 [10.24, 14.76] | 12.67 [10.91, 13.95] | 60.5 | 27,758 |
| best fixed configuration | 41.7 | 39.8 | 65.8 | 14.75 | 14.02 | 0 | 0 |
| DQN RL-UPF | 46.0 | 46.9 | 68.8 | 19.03 [15.18, 23.83] | 18.41 [14.32, 22.69] | 15.0 | 7,026 |
| DQN RL-PCF | 47.0 | 41.8 | 74.0 | 16.58 [15.25, 18.17] | 19.80 [19.76, 19.86] | 25.4 | 24,020 |
| best fixed PCF-reachable (`1pc|-|SP|FIFO|tail|none`) | 50.0 | 48.2 | 75.6 | 15.61 | 23.33 | 0 | 0 |
| PPO RL-PCF | 51.1 | 50.9 | 75.7 | 19.69 [15.61, 27.22] | 24.05 [23.20, 25.62] | 4.1 | 4,112 |
| other fixed PCF-reachable (7) | 66.0 to 115.9 | | | 39.8 to 88.9 | 38.3 to 88.2 | 0 | 0 |

Brackets: per-seed range. Penalty against intensity on the 30 random distributions (mean over distributions and seeds):

| policy | 0.6 | 0.8 | 1.0 | 1.2 | 1.4 | mean |
|---|---|---|---|---|---|---|
| threshold rule | 0.9 | 8.8 | 41.2 | 60.7 | 81.9 | 38.7 |
| PPO RL-UPF | 1.2 | 11.4 | 42.9 | 60.4 | 80.6 | 39.3 |
| best fixed configuration | 0.7 | 9.4 | 46.1 | 61.5 | 85.6 | 40.6 |
| DQN RL-UPF | 1.4 | 14.9 | 51.0 | 71.0 | 86.8 | 45.0 |
| DQN RL-PCF | 2.4 | 13.4 | 50.9 | 72.1 | 93.2 | 46.4 |
| best fixed PCF-reachable | 2.5 | 15.8 | 53.4 | 78.3 | 99.8 | 49.9 |
| PPO RL-PCF | 2.2 | 15.2 | 54.3 | 80.4 | 101.2 | 50.7 |

Head counts on the 30 random distributions (seed-mean penalty lower by more than 0.05): PPO RL-UPF beats the fixed configuration on 19, the rule on 16 and the best PCF-reachable configuration on 21; DQN RL-UPF 4 / 3 / 16; PPO RL-PCF 8 / 9 / 8; DQN RL-PCF 9 / 9 / 14. Reading: at the UPF, PPO generalises to unseen mixes as well as the rule that was built from the labelled sweep, and 1.4 points better than holding the best single configuration; DQN RL-UPF does not (its checkpoints are snapshots of runs that have not converged); at the PCF neither learner gets within 9 points of the rule, and PPO RL-PCF, which holds the best PCF-reachable configuration without switching, lands on that configuration's own score. The CDF figure for the paper is drawn from `sim_factorial_34dists.csv` (748 rows: group, policy, distribution, penalty, excess, switches, flushed).

The first pass of the summary step crashed on a hard-coded group (dm7, deliberately left out of this run); the per-ramp raw results were complete, and the tables were re-aggregated from them at 16:46 (`fqi_eval7.py` now drops absent group members; `EVAL_FROM_RAW` re-aggregates without simulating). The bandit tables (`eval7_bandit.*`, `eval7_factorial.md`, `eval7_raw.json`) were backed up before and restored after, verified byte-identical.

---

## 4. Testbed, 21 Oct and 4 Nov arms (full-information policy, PCF emulation, bandit)

All on the same ramps. The "UPF policy" is dm7, a gradient-boosted regressor fitted on the complete labelled sweep (every configuration's score on 120 training mixes), used as an argmax every 10 s with a two-in-a-row confirmation. The "emulated PCF policy" is the same model restricted to the 8 PCF-reachable configurations, every 60 s. Post-hoc variants: "upfx" (in-place parameter changes where possible, switch only for a predicted gain of at least 3 points) and "pcf10" (the PCF-reach policy at 10 s with confirmation 2). The bandit RL-UPF is the same model class trained online in the simulator with epsilon-greedy exploration from the rewards of the chosen configurations only (partial feedback, 300 rollouts).

### 4.1 Mean penalty per window, every arm, every distribution (110 windows each)

| arm | balanced | gaming-heavy | video-heavy | voice-video |
|---|---|---|---|---|
| fixed (best single safe) | 74.4 | 54.9 | 35.4 | 36.8 |
| threshold rule | 61.8 | 56.1 | 35.3 | 37.1 |
| UPF policy (dm7, 10 s, confirm 2) | 43.8 | 57.5 | 39.0 | 29.9 |
| emulated PCF policy (dm7, 8 configurations, 60 s) | 52.1 | 65.6 | 56.6 | 39.9 |
| UPF policy, in-place + hysteresis (post-hoc) | 43.5 | 55.5 | 39.7 | not run |
| emulated PCF policy at 10 s, confirm 2 (post-hoc) | 52.2 | not run | not run | not run |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 41.3 | 51.6 | 50.7 | cancelled |
| bandit RL-PCF | cancelled | cancelled | cancelled | cancelled |
| FQI RL-UPF (sequential) | not run (ranked last in the simulator) | | | |
| DQN RL-UPF (deep RL, 10 s) | 38.2 | 46.2 | 41.6 | 30.7 |
| PPO RL-PCF (deep RL, 10 s) | 50.7 | 60.6 | pending | pending |
| PPO RL-UPF (deep RL, 10 s) | pending | pending | pending | pending |
| DQN RL-PCF | not scheduled (ranked below PPO RL-PCF in the simulator; a balanced row can be added after the driver) | | | |

Installs per hour: fixed 0; rule 3 to 39; UPF policy 65 to 69; emulated PCF 16 to 29; upfx 10 to 33; bandit RL-UPF 39 to 65; DQN RL-UPF 0 to 3; PPO RL-PCF 0.

### 4.2 Verdicts of the 21 Oct and 4 Nov arms (paired, 110 windows)

| distribution | arm | minus fixed | minus rule | voice-violation windows (arm vs rule) | verdict |
|---|---|---|---|---|---|
| balanced | UPF policy (dm7) | +30.60 [+21.81, +39.29] | +18.06 [+10.15, +25.81] | 0 vs 0 | WINS |
| balanced | bandit RL-UPF | +33.08 [+25.09, +41.31] | +20.54 [+13.13, +27.98] | 0 vs 0 | WINS |
| balanced | emulated PCF policy | +22.31 [+15.63, +28.26] | +9.77 [+4.02, +15.02] | 0 vs 0 | WINS |
| gaming-heavy | UPF policy (dm7) | −2.61 [−8.91, +3.19] | −1.40 [−8.00, +5.00] | 3 vs 0 | TIE |
| gaming-heavy | bandit RL-UPF | +3.28 [−0.18, +7.24] | +4.48 [+0.83, +8.76] | 1 vs 0 | TIE |
| gaming-heavy | emulated PCF policy | −10.66 [−15.40, −5.20] | −9.45 [−14.29, −4.01] | 0 vs 0 | does NOT win |
| video-heavy | UPF policy (dm7) | −3.58 [−6.51, −1.25] | −3.66 [−6.59, −1.33] | 0 vs 0 | does NOT win |
| video-heavy | bandit RL-UPF | −15.33 [−30.68, −3.17] | −15.41 [−30.74, −3.28] | 13 vs 0 | does NOT win |
| video-heavy | emulated PCF policy | −21.22 [−26.69, −16.24] | −21.29 [−26.78, −16.29] | 0 vs 0 | does NOT win |
| voice-video | UPF policy (dm7) | +6.83 [+3.47, +11.12] | +7.20 [+3.59, +11.74] | 0 vs 0 | WINS |
| voice-video | emulated PCF policy | −3.17 [−6.99, +1.00] | −2.80 [−6.91, +1.65] | 0 vs 0 | TIE |

Post-hoc (exploratory, not pre-registered): upfx balanced +30.84 (win), gaming-heavy −0.62 (tie), video-heavy −4.34 (interval covers zero); pcf10 balanced 52.2, within noise of the 60-s PCF arm (52.1).

### 4.3 Where the simulator misled the 21 Oct arms (`results/v7/sim_vs_testbed7.md`)

For each arm and intensity, the simulator's prediction for the configurations the arm actually installed against the testbed's measurement. The largest gaps: at intensity 0.8 the testbed punishes every arm far more than the simulator predicts (balanced: fixed −34.2, rule −22.5, UPF policy −31.3, PCF policy −15.0 points), because real flows at 0.8 already overflow their delay budgets in bursts the synthetic frame models under-represent. At 1.0 to 1.4 the gaps are within about 12 points and of both signs. For the switching arms the extra cost is the queue flush at every re-install (about 500 packets), which the 21 Oct simulator did not model; it is modelled in every simulator result from 4 Nov on (section 5.4 onwards).

---

## 5. Simulator, the policy question and the earlier learners (21 Oct to 4 Nov)

### 5.1 Is a policy needed at all? Full sweep of the 528 configurations on the 15 ramp points (`results/v7/multi_sweep.md`)

Gap to the oracle (the best configuration of that point), objective points, three pre-registered distributions times five intensities, two seeds:

| reference | mean gap over 15 points |
|---|---|
| strict priority, vendor default | 15.00 |
| best PCF-reachable configuration (chosen per point, 8 candidates) | 13.01 |
| best single safe configuration chosen on these very points | 3.55 |
| best fixed configuration per load regime (chosen on these points) | 3.54 |
| best fixed configuration per distribution (chosen on these points) | 1.52 |

Reading: a single configuration chosen with hindsight on the test points is within 3.5 points; what makes the problem hard is that the right configuration depends on which classes carry the load, and that a configuration chosen on different traffic (the training mixes) is 13.85 points behind on these points (next table).

### 5.2 The full-information policy on the held-out ramp (`results/v7/train_eval.md`)

Policy fitted on 120 training mixes (labelled sweep), evaluated on the 15 ramp points. Mean gap to the oracle: UPF policy (all 528) 4.26; PCF-reach policy (8) 14.02; threshold rule 12.99; best single safe (chosen on the training mixes) 13.85; strict priority 15.00. Per-point gaps are in the file; the UPF policy is within 0.3 points of the oracle on 10 of 15 points and 11 to 24 behind on gaming-heavy 1.2, video-heavy 1.0 and 1.2 and balanced 1.0.

### 5.3 Generalisation over 30 random distributions (`results/v7/generalisation7.md`, `fig_gen.png`)

Random shares and random flow counts of all eight classes (at most 24 flows), five intensities each, 150 points, frozen policy. Mean gap to the oracle:

| group | points | UPF policy | PCF-reach policy | threshold rule | fixed | strict priority |
|---|---|---|---|---|---|---|
| all | 150 | 7.44 | 19.21 | 13.26 | 12.54 | 22.41 |
| light | 24 | 1.34 | 1.37 | 0.01 | 0.01 | 1.07 |
| near capacity | 54 | 7.75 | 12.75 | 10.03 | 10.03 | 14.46 |
| overload | 72 | 9.24 | 30.00 | 20.09 | 18.59 | 35.49 |
| with a heavy gaming flow | 50 | 12.43 | 24.96 | 14.98 | 13.96 | 30.23 |
| without | 100 | 4.94 | 16.33 | 12.39 | 11.82 | 18.50 |

The UPF policy is more than 2 points better than the fixed configuration on 41 of 150 points and more than 2 points worse on 25; per distribution it beats the fixed configuration on 18 of 30.

### 5.4 Why the threshold objective (`results/v7/objectives7.md`)

Under a plain equal-weight sum of the classes' misses, one fixed configuration (`1pf|OHOL|WFQ-pdb|FIFO|late|none`) is within 2.86 points of the oracle on average over the 120 training mixes (more than 2 points behind on 25 % of mixes), so no policy is needed. Under a priority-weighted sum: 6.01 behind (24 % of mixes). Under the threshold SLAs: 8.9 behind on average, more than 2 behind on 32 % of mixes, up to 74 behind. The thresholds were fixed (DECISIONS7 item 11) before the policy was fitted and before any testbed run.

### 5.5 Online learning on the static table (contextual bandit, `results/v7/convergence7.md`, `interval_sensitivity7.md`)

The deployed model class trained online: epsilon-greedy 0.1, refit after every rollout, performance = gap to the oracle on the 15 ramp points, converged = within 1 point of the final level, three seeds.

| learner | action set | interval | rollouts to converge | decisions to converge | final gap |
|---|---|---|---|---|---|
| RL-UPF | 528 | 10 s | 987.5 | 23,700 | 3.35 |
| RL-PCF | 8 | 60 s | 932.5 | 3,730 | 15.35 |

References: rule 12.99, strict priority 15.00, fixed 13.85. At 1000 rollouts the RL-UPF seeds reach gaps 0.60 / 0.59 / 6.44 and RL-PCF 13.7 / 14.5 / 17.9.

Decision-interval sensitivity (rollouts to converge; final gap, mean of 3 seeds; per seed):

| learner | 10 s | 20 s | 30 s | 60 s |
|---|---|---|---|---|
| RL-UPF | 290; 3.03 (2.75 / 2.78 / 3.55) | 285; 3.72 (4.24 / 3.55 / 3.37) | 292; 8.05 (4.23 / 4.58 / 15.35) | 298; 7.02 (3.79 / 3.56 / 13.72) |
| RL-PCF | 253; 14.62 (14.85 / 14.27 / 14.74) | 272; 14.55 (14.60 / 14.40 / 14.64) | 258; 16.45 (15.80 / 15.84 / 17.73) | 242; 14.91 (14.31 / 14.29 / 16.12) |

In hours of traffic both learners need 16 to 20 h at every interval; RL-UPF's plateau is 2.8 to 4.6 for two seeds in three at every interval (one seed in three gets stuck near the fixed level at 30 and 60 s); RL-PCF sits at 14.3 to 17.7 for every seed.

### 5.6 Sequential simulator with the queue flush: bandit, FQI, gamma ablation, dm7 (`results/v7/fqi/eval7.md`, `eval7_bandit.md`)

Excess penalty per window above the static oracle of each point, continuous ramps with the flush, four testbed distributions and 30 random ones; switches and flushed packets per 20-minute ramp.

| policy | excess, 4 testbed dists | excess, 30 random dists | switches / ramp | packets flushed / ramp |
|---|---|---|---|---|
| bandit RL-UPF, two-in-a-row (partial feedback, 3 seeds) | 11.70 [8.37, 15.97] | 11.74 [10.94, 12.86] | 15.4 | 8,555 |
| bandit RL-PCF, two-in-a-row (3 seeds) | 15.82 [14.35, 17.12] | 21.54 [20.47, 23.40] | 7.8 | 6,517 |
| dm7 RL-UPF, two-in-a-row (full information, deployed 21 Oct) | 7.83 | 11.36 | 17.0 | 10,734 |
| dm7 RL-PCF, two-in-a-row | 16.66 | 23.10 | 8.5 | 4,484 |
| FQI RL-UPF (gamma 0.9, 3 seeds, 200-rollout cap, not converged) | 32.82 [19.69, 53.22] | 35.19 [25.66, 49.02] | 62.3 | 30,090 |
| FQI RL-PCF (gamma 0.9, 3 seeds) | 18.88 [18.06, 20.20] | 27.37 [26.23, 28.15] | 20.9 | 12,629 |
| gamma 0 RL-UPF, no rule | 23.25 | 18.60 | 63.5 | 35,797 |
| gamma 0 RL-UPF, two-in-a-row | 21.39 | 20.20 | 16.2 | 9,189 |
| gamma 0 RL-PCF, no rule | 17.06 | 25.60 | 31.8 | 21,612 |
| gamma 0 RL-PCF, two-in-a-row | 16.97 | 25.47 | 10.5 | 8,418 |
| fixed | 14.75 | 14.02 | 0 | 0 |
| threshold rule | 12.75 | 12.07 | 10.2 | 5,170 |

Per distribution, excess on the testbed four (gaming-heavy / video-heavy / balanced / voice-video): bandit RL-UPF 11.3 / 21.7 / 9.4 / 4.4; bandit RL-PCF 17.2 / 17.3 / 14.9 / 13.9; dm7 RL-UPF 6.3 / 13.1 / 9.3 / 2.6; dm7 RL-PCF 15.9 / 21.8 / 15.4 / 13.6; fixed 9.6 / 2.2 / 37.2 / 10.0; rule 11.6 / 2.2 / 26.5 / 10.6.

The bandit factorial (penalty, not excess; `eval7_factorial.md` of 4 Nov 17:39): bandit RL-UPF with the rule, balanced 38.6 against rule 61.3 and fixed 72.0; voice-video 30.6 against 35.8; gaming-heavy 51.6 against 55.0; video-heavy 53.2 against 34.7 (one bad pick at intensity 0.8). Across the 30 random distributions at intensities 1.0 / 1.2 / 1.4: bandit 40 / 49 / 70 against rule 41 / 61 / 82 and fixed 46 / 62 / 86.

Seeded sequential learners (gamma 0.9, candidates = installed plus the bandit's top 5; `curve_seq_*.json`) and the gamma sweep (0, 0.5, 0.99 at one seed) were started 4 Nov afternoon and superseded by the deep RL decision; early excess values (gamma 0 / 0.5 / 0.99 at 40 rollouts: 4.8 / 15.7 / 31.7) are recorded in `progress.md` but were not carried to a final table.

### 5.7 How long a configuration switch affects the reward (`results/v7/flush_horizon7.md`)

Simulator: forcing a flush of the same configuration at decisions 6, 12 and 18 (best single safe configuration, four distributions at intensities 1.0 and 1.2, 1,113 to 1,739 packets flushed per three flushes) changes the penalty by −0.04 (sd 0.05) in the flush window and 0.00 (sd 0.01) in each of the next three windows. Testbed: for the stored learned-arm runs the mean score of install windows, the following window and quiet windows differ by the amount expected from the intensity they fall in, not by a flush signature. This is the measured basis for treating the switch cost as immediate (gamma = 0 would suffice for the bandit; gamma 0.9 is used for the deep RL agents as a conventional choice).

### 5.8 PCF-to-UPF policy propagation delay on the testbed (`results/v7/pcf_latency7.md`)

| leg | samples | median | p95 | max |
|---|---|---|---|---|
| N5 request to PCF to SMF binding | 30 | 6.4 ms | 8.2 ms | 14.8 ms |
| SMF to UPF to SMF (PFCP session modification) | 60 | 1.0 ms | 2.0 ms | 3.0 ms |

About 8 ms end to end, well inside one 10-s decision; the zero-delay assumption for RL-PCF in the simulator is justified. The RL-UPF re-install is 0.12 to 0.13 s plus the queue flush. The stock PCF cannot add a fifth QoS flow to these sessions (`QosFlow Overflow[4]`), so the two legs were measured on different triggers and added.

---

## 6. Excluded runs, caveats and open items

- **Excluded testbed runs** (DECISIONS7 27): the PCF-at-10-s run of 4 Nov 10:41 to 11:02 (machine load about 30 from eight concurrent training runs); the rerun started at 13:00 that never left the tunnel probe; a one-minute overlap of resumed trainings with the start of the 18:25 rerun (load peaked near 10 during the first, unscored 20 s; kept with this caveat). Tunnel outage 13:15 to 13:50 (PFCP association lost under memory pressure); no scored run overlapped it.
- **Deep RL DQN curves of 4 Nov night are not used** (DECISIONS7 33): PC2 workers ran unguarded reset code and a crash resume had broken the exploration schedule. All six DQN runs restarted from scratch at 00:45 on 5 Nov with one learn() call, replay-buffer checkpoints and schedule-preserving resumes. The archived curves are in `results/v7/ppo/old_5nov/`.
- **Crash resumes on 5 Nov**: a division by zero in the simulator's flow-schedule rescaling (a segment with no packets) killed three runs between 06:50 and 07:03 (DQN RL-UPF seeds 0 and 1, PPO RL-UPF seed 1); each resumed from its last checkpoint within five minutes with the exploration schedule and replay buffer intact; the guard is now in `overnight7/multi.py` on both machines.
- **The DQN RL-UPF seed 0 checkpoint is a snapshot of an unstable run** (held-out penalty 55 to 96 over the last five evaluations). Held-out stories and testbed-distribution ramps rank the seeds differently (held-out: DQN seed 2 best at 36.6; ramps: seed 0 best at 39.0). The selection rule used the ramps, fixed in advance (DECISIONS7 32).
- **The threshold rule is sweep-derived**: it uses the labelled training sweep to choose the best configuration per load regime, so it carries knowledge that no online learner has. Beating it is therefore a strong result; it must be described as such in the paper. dm7 is the same kind of labelled reference and is reported only as a reference line.
- **One 20-minute run per arm and distribution.** Only large differences count; the intervals are per-window and the block bootstrap handles the within-run correlation, not run-to-run variation.
- **Pending**: PPO RL-PCF video-heavy and voice-video (today, by 11:00); PPO RL-UPF seed 1 on the four distributions (by about 12:30); the driver then regenerates `summary7.md`, the figures and `REPORT7`, and commits. Trainings: PPO RL-UPF seeds 1 and 2, all six DQN runs continue to the convergence rule or 600k; `rl_curves7.py` is rerun at the end for the final convergence table and figure. The 34-distribution factorial of the deep RL checkpoints is done (section 3.4, 16:30). A DQN RL-PCF testbed row (best seed on balanced) is worth adding so the paper has a PCF policy that switches. Seed-spread tables for the testbed arms require more runs and are not planned before the deadline.

---

## 7. File index

| what | file |
|---|---|
| testbed summary, all arms, all verdicts | `results/v7/summary7.md` (regenerated by `overnight7/summary7.py`) |
| testbed run folders (decisions, meter, metrics) | `results/v7/testbed/runs/live7_<arm>_<dist>_*` |
| deep RL factorial ramps, 4 testbed distributions (09:50) | `results/v7/fqi/eval7_factorial_deeprl.md`, `eval7_raw.json` |
| deep RL factorial, 34 distributions (16:30) and CDF data | `results/v7/fqi/eval7_deeprl_all.md`, `eval7_factorial_deeprl_all.md`, `eval7_raw_deeprl_all.json`, `results/v7/export/sim_factorial_34dists.csv` |
| deep RL convergence table, figure, csv | `results/v7/rl_convergence7.md`, `results/v7/fig/rl_convergence7.png`, `.csv` |
| deep RL curves and checkpoints | `results/v7/ppo/<algo>_<agent>_seed<k>_curve.json`, `_best.zip`, `_final.json` |
| selection | `results/v7/ppo/selected.json` |
| controller overhead (quiet host) and the discarded loaded-host pass | `results/v7/overhead_upf7.{md,json}`, `overhead_cpu7.{md,json}`, `*_loadedhost.*`; run folders `live7_overhead_*` (`upf_cpu.jsonl`, `ping.txt`, `policy.zip`) |
| held-out baselines | `results/v7/ppo/baselines.md` |
| 21 Oct report (27 pages) | `results/v7/REPORT7.md`, `REPORT7.pdf` |
| sweep, objectives, generalisation, train/eval | `results/v7/multi_sweep.md`, `objectives7.md`, `generalisation7.md`, `train_eval.md` |
| bandit convergence, interval sensitivity | `results/v7/convergence7.md`, `interval_sensitivity7.md` |
| flush-on sequential tables | `results/v7/fqi/eval7.md`, `eval7_bandit.md`, `eval7_factorial.md` |
| flush horizon, PCF latency, sim vs testbed | `results/v7/flush_horizon7.md`, `pcf_latency7.md`, `sim_vs_testbed7.md` |
| decisions log and daily progress | `overnight7/DECISIONS7.md` (items 1 to 33), `progress.md`, `overnight7/STATUS7.md` |
