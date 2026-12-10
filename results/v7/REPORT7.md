# Multi-SLA scheduler study: simulator evidence, convergence, and the testbed ramp (21 Oct 2026)

*Tony Gerges, Ali Elaswad; for the meeting with Dr Noura Limam. Every number is produced by the scripts under `overnight7/` from `results/v7/`; nothing is estimated by hand.*

## 0. Summary

- Setting: eight scheduler classes with their own delay budgets and threshold SLAs, 20 flows, an intensity ramp 0.6 to 1.4, three traffic distributions; four arms on the testbed: a fixed setup, a threshold heuristic on load, the learned UPF policy (all 528 setups), and the same learner restricted to what a PCF can reach.
- Simulator (held-out ramp, 528 setups x 2 seeds): the learned UPF policy is 4.3 points from the oracle on average; the best fixed setup 13.9, the heuristic 13.0, the PCF-reach policy 14.0, strict priority 15.0. The right setup depends on which classes carry the load, which a rule on load alone cannot capture.
- Convergence (online learning on the simulator table, 3 seeds): measured in traffic seen, both learners need about the same, 16 to 20 hours (240 to 300 four-minute rollouts), at every decision interval from 10 to 60 s; what differs is the plateau: RL-UPF reaches a gap of about 3 to 4.6 (two seeds in three at every interval; one seed in three gets stuck near the fixed-setup level when it decides every 30 or 60 s), RL-PCF stays at about 15 for every seed, no better than the fixed setups.
- Testbed (20-minute ramp per arm, paired per-window CIs): balanced: UPF policy minus fixed setup +30.60 [+21.81, +39.29] -> UPF policy WINS; balanced: bandit RL-UPF minus fixed +33.08 [+25.09, +41.31] -> bandit RL-UPF WINS; balanced: PPO RL-UPF minus fixed -0.17 [-4.02, +3.54] -> TIE (a confidence interval covers zero); balanced: DQN RL-UPF minus fixed +36.18 [+27.78, +44.38] -> DQN RL-UPF WINS; balanced: PCF policy minus fixed +22.31 [+15.63, +28.26] -> PCF policy WINS; balanced: PPO RL-PCF minus fixed +23.70 [+17.28, +29.57] -> PPO RL-PCF WINS; gaming-heavy: UPF policy minus fixed setup -2.61 [-8.91, +3.19] -> TIE (a confidence interval covers zero); gaming-heavy: bandit RL-UPF minus fixed +3.28 [-0.18, +7.24] -> TIE (a confidence interval covers zero); gaming-heavy: PPO RL-UPF minus fixed -3.30 [-7.81, -0.19] -> TIE (a confidence interval covers zero); gaming-heavy: DQN RL-UPF minus fixed +8.74 [+3.60, +14.87] -> DQN RL-UPF WINS; gaming-heavy: PCF policy minus fixed -10.66 [-15.40, -5.20] -> PCF policy does NOT win; gaming-heavy: PPO RL-PCF minus fixed -5.66 [-10.07, -0.62] -> TIE (a confidence interval covers zero); video-heavy: UPF policy minus fixed setup -3.58 [-6.51, -1.25] -> UPF policy does NOT win; video-heavy: bandit RL-UPF minus fixed -15.33 [-30.68, -3.17] -> bandit RL-UPF does NOT win; video-heavy: PPO RL-UPF minus fixed -0.39 [-1.34, +0.10] -> TIE (a confidence interval covers zero); video-heavy: DQN RL-UPF minus fixed -6.24 [-9.10, -3.00] -> DQN RL-UPF does NOT win; video-heavy: PCF policy minus fixed -21.22 [-26.69, -16.24] -> PCF policy does NOT win; video-heavy: PPO RL-PCF minus fixed -15.67 [-19.25, -11.98] -> PPO RL-PCF does NOT win; voice-video: UPF policy minus fixed setup +6.83 [+3.47, +11.12] -> UPF policy WINS; voice-video: PPO RL-UPF minus fixed +6.48 [+2.42, +11.24] -> PPO RL-UPF WINS; voice-video: DQN RL-UPF minus fixed +6.07 [+1.77, +10.92] -> DQN RL-UPF WINS; voice-video: PCF policy minus fixed -3.17 [-6.99, +1.00] -> TIE (a confidence interval covers zero); voice-video: PPO RL-PCF minus fixed -3.11 [-7.08, +1.47] -> TIE (a confidence interval covers zero).
- The cause of the tie and the loss is visible in the logs: the learned UPF arm changed setup about 65 times per hour and every change is applied as a re-install that flushes the UPF's queues (about 500 packets each), a cost the simulator does not model; it also hopped between near-tied setups. The post-hoc variant (in-place changes, switch only for a predicted gain of at least 3 points) tests this and is labelled exploratory wherever it appears.

## 1. What changed and why

- The earlier tests (three classes: voice, gaming, best effort; one guarantee per class) were easy: strict priority or one fixed weighted-fair setup was within a point or two of the best of the 528 scheduler setups at every load, so no policy could show a difference. Tony asked for a harder, more realistic setting: an intensity ramp from 0.6 to 1.4 of the link, several traffic distributions, and more guaranteed-rate flows with different SLAs.
- The UPF's eBPF scheduler and the simulator were generalised from three to eight scheduler classes, one per 5QI of the 20-flow table (5QI 65 mission-critical push-to-talk, 1 voice, 3 gaming, 2 conversational video, 4 buffered video, 6 TCP buffered, 7 interactive gaming, 9 best effort). The eight-class scheduler is loaded in the UPF pod; the three-class results stay valid (the simulator's 16 tests pass unchanged).
- Each class has its own delay budget at the UPF (20 % of the 3GPP packet delay budget, never below 20 ms; push-to-talk 15 ms) and its own SLA.

## 2. Objective: threshold SLAs

The score of a window is minus the SLA penalties incurred, minus 0.2 x the sum of the five QoS classes' late-or-lost percentages (a tie-breaker). A class pays its penalty when its late-or-lost percentage exceeds its threshold: push-to-talk 100 at 1 %, voice 100 at 1 %, gaming 50 at 2 %, conversational video 30 at 3 %, buffered video 20 at 5 %, interactive gaming 10 at 5 %, TCP buffered 5 at 10 %. Best effort is unscored (it gets what is left). There is no best-effort floor.

Why thresholds: under a plain equal-weight sum of the classes' misses, one fixed setup (weighted fair queueing with delay-budget weights, drop late) is within 2.9 points of the oracle on average over 120 random mixes, so a policy is not needed for that objective (results/v7/objectives7.md). Under threshold SLAs the same setup is 8.9 points behind on average, more than 2 points behind on 32 % of mixes and up to 74 behind, because at overload the scheduler must decide which classes to keep inside their thresholds and that depends on which classes carry the load. The thresholds were fixed before the policy was fitted and before any testbed run (overnight7/DECISIONS7.md, item 11).

## 3. Traffic: the ramp and three distributions

20 flows on 20 tunnels, classes fixed for the whole run (1 push-to-talk, 4 voice, 4 gaming, 2 conversational video, 2 buffered video, 2 TCP buffered, 2 interactive gaming, 3 best effort). A distribution gives the shares of the elastic QoS load: gaming-heavy (gaming 50 %, conversational video 20, buffered video 15, TCP 5, interactive gaming 10), video-heavy (20 / 35 / 30 / 10 / 5), balanced (30 / 25 / 20 / 10 / 15) with one gaming flow at twice its guarantee. The intensity (QoS offered load over the link rate) steps 0.6, 0.8, 1.0, 1.2, 1.4, four minutes each; guaranteed rates are the rates at intensity 1.0. Best effort fills the link to 1.1 (never below 0.1). Voice and push-to-talk are 50 packets/s of 200 bytes; gaming and interactive gaming replay the cloud-gaming trace at 60 frames/s; the two video classes use synthetic frame-size models (30 and 25 frames/s, lognormal sizes); TCP buffered and best effort are Poisson.

## 4. Simulator: is a policy needed? (results/v7/multi_sweep.md)

All 528 setups on every ramp point, two seeds. Gap to the oracle in objective points (0 = as good as the best setup):

| distribution | rho | achieved | regime | oracle | oracle value | strict priority default | best PCF-reach (8) | best single safe | best per regime | best per distribution |
|---|---|---|---|---|---|---|---|---|---|---|
| balanced | 0.6 | 0.70 | near capacity | `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` | 0.00 | 0.07 | 0.00 | 0.06 | 0.06 | 0.06 |
| balanced | 0.8 | 0.89 | near capacity | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` | -0.32 | 13.65 | 0.66 | 11.58 | 11.58 | 11.58 |
| balanced | 1.0 | 1.07 | overload | `1pc|-|SP|FIFO|late|none` | -21.86 | 16.04 | 16.04 | 0.00 | 0.00 | 0.00 |
| balanced | 1.2 | 1.26 | overload | `1pf|OHOL|SP|FIFO|late|none` | -56.86 | 25.44 | 25.44 | 0.01 | 0.01 | 0.00 |
| balanced | 1.4 | 1.44 | overload | `1pf|RR|SP|FIFO|late|none` | -94.94 | 13.17 | 13.17 | 0.19 | 0.19 | 0.19 |
| gaming-heavy | 0.6 | 0.60 | light | `4pc.JSQB-pkt|LQF|WFQ-prio|FIFO|late|class` | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| gaming-heavy | 0.8 | 0.80 | near capacity | `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|class` | -0.00 | 0.52 | 0.00 | 0.44 | 0.44 | 0.49 |
| gaming-heavy | 1.0 | 1.00 | near capacity | `1pf|RR|SP|FIFO|late|none` | -21.90 | 19.90 | 19.90 | 0.02 | 0.02 | 0.00 |
| gaming-heavy | 1.2 | 1.20 | overload | `1pf|RR|SP|FIFO|late|none` | -86.84 | 34.65 | 34.65 | 0.30 | 0.30 | 0.00 |
| gaming-heavy | 1.4 | 1.40 | overload | `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|none` | -118.30 | 20.30 | 20.30 | 2.22 | 2.22 | 2.08 |
| video-heavy | 0.6 | 0.60 | light | `4pc.JSQB-pkt|LQF|WFQ-gbr|FIFO|late|class` | 0.00 | 0.11 | 0.00 | 0.12 | 0.00 | 0.00 |
| video-heavy | 0.8 | 0.80 | near capacity | `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|class` | -0.08 | 12.51 | 0.08 | 12.21 | 12.21 | 0.00 |
| video-heavy | 1.0 | 1.00 | near capacity | `1pf|RR|SP|FIFO|late|none` | -30.49 | 11.55 | 11.55 | 0.09 | 0.09 | 8.45 |
| video-heavy | 1.2 | 1.20 | overload | `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|none` | -62.78 | 30.92 | 27.22 | 11.38 | 11.38 | 0.00 |
| video-heavy | 1.4 | 1.40 | overload | `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|late|none` | -69.10 | 26.14 | 26.14 | 14.58 | 14.58 | 0.00 |

Mean gap over the 15 points: strict priority with the vendor default 15.00; best PCF-reachable setup 13.01; best single safe setup chosen on these very points 3.55; best fixed setup per load regime 3.54; best fixed setup per distribution 1.52. Reading: the right setup depends on the distribution (which classes carry the load), not on the intensity alone; a rule on load cannot capture it, a policy that reads the per-class loads can.

## 4b. Generalisation over 30 random distributions of the eight classes (simulator, held out; results/v7/generalisation7.md)

Random shares of the elastic load and random flow counts of all eight classes (at most 24 flows), five intensities each, frozen policy. Mean gap to the oracle:

| group | points | UPF policy (all setups) | PCF-reach policy | threshold rule | best single safe (fixed) | strict priority |
|---|---|---|---|---|---|---|
| all points | 150 | 7.44 | 19.21 | 13.26 | 12.54 | 22.41 |
| light | 24 | 1.34 | 1.37 | 0.01 | 0.01 | 1.07 |
| near capacity | 54 | 7.75 | 12.75 | 10.03 | 10.03 | 14.46 |
| overload | 72 | 9.24 | 30.00 | 20.09 | 18.59 | 35.49 |
| with a heavy gaming flow | 50 | 12.43 | 24.96 | 14.98 | 13.96 | 30.23 |
| without | 100 | 4.94 | 16.33 | 12.39 | 11.82 | 18.50 |
|---|---|---|---|---|---|---|---|---|

Points where the UPF policy is more than 2 points better than the best single safe setup: 41 of 150; more than 2 points worse: 25. Per distribution (mean over its 5 intensities) the policy beats the fixed setup on 18 of 30 distributions.

![generalisation](fig_gen.png)

## 5. The policy and its simulator evaluation (results/v7/train_eval.md)

Reinforcement learning with a contextual-bandit formulation: 120 random training mixes (shares, counts, intensity 0.5 to 1.5, heavy flow in 35 %), every setup simulated on every mix (full feedback), a gradient-boosted regressor of the objective from the state (achieved QoS load, per-class loads and flow counts, heavy flag) and the setup's features, used as an argmax. UPF policy: argmax over all 528 setups every 10 s, installed after the same proposal twice. Emulated PCF policy: the same model restricted to the 8 setups a PCF can reach (one queue per class, drop when full, strict priority or weighted fair queueing with three weight rules, with or without flow buckets) every 60 s. Threshold rule: the best training setup per load regime. Best single safe: the setup with the best mean on the training mixes. The ramp points are held out.

| point | regime | oracle | policy (UPF, all safe setups) | policy (PCF-reach 8) | threshold rule | best single safe | strict priority |
|---|---|---|---|---|---|---|---|
| gaming-heavy-r0.6 | light | `1pc|-|SP|FIFO|tail|none` | 0.00 (`4pc.RR-flow|RR|WFQ-prio|FIFO|tail|none`) | 0.00 | 0.00 | 0.00 | 0.00 |
| gaming-heavy-r0.8 | near capacity | `1pc|-|WFQ-pdb|FIFO|tail|none` | 0.00 (`4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|none`) | 0.52 | 0.00 | 0.00 | 0.52 |
| gaming-heavy-r1.0 | near capacity | `1pf|RR|SP|FIFO|late|none` | 0.02 (`4pc.JSQP-pkt|OHOL|SP|FIFO|late|none`) | 19.90 | 30.22 | 30.22 | 19.90 |
| gaming-heavy-r1.2 | overload | `1pf|RR|SP|FIFO|late|none` | 23.67 (`4pc.RR-flow|RR|WFQ-pdb|FIFO|late|none`) | 34.65 | 23.67 | 8.45 | 34.65 |
| gaming-heavy-r1.4 | overload | `1pc|-|WFQ-pdb|FIFO|late|none` | 2.25 (`1pf|OHOL|SP|FIFO|late|none`) | 20.30 | 0.28 | 0.00 | 20.30 |
| video-heavy-r0.6 | light | `1pc|-|WFQ-pdb|FIFO|tail|none` | 0.12 (`4pc.RR-pkt|LQF|SP|FIFO|late|flow`) | 0.00 | 0.00 | 0.00 | 0.11 |
| video-heavy-r0.8 | near capacity | `1pc|-|WFQ-pdb|FIFO|late|none` | 0.00 (`4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|class`) | 0.08 | 0.00 | 0.00 | 12.51 |
| video-heavy-r1.0 | near capacity | `1pf|RR|SP|FIFO|late|none` | 11.04 (`4pc.RR-flow|RR|SP|FIFO|tail|none`) | 11.55 | 8.45 | 8.45 | 11.55 |
| video-heavy-r1.2 | overload | `1pc|-|WFQ-pdb|FIFO|late|none` | 10.88 (`4pc.RR-flow|RR|SP|FIFO|late|none`) | 30.92 | 0.07 | 0.00 | 30.92 |
| video-heavy-r1.4 | overload | `1pc|-|WFQ-pdb|FIFO|late|none` | 0.11 (`4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none`) | 26.14 | 0.16 | 0.00 | 26.14 |
| balanced-r0.6 | near capacity | `1pc|-|WFQ-prio|FIFO|tail|none` | 0.00 (`4pc.RR-flow|RR|WFQ-gbr|FIFO|late|flow`) | 0.00 | 0.00 | 0.00 | 0.07 |
| balanced-r0.8 | near capacity | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` | 0.08 (`4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|none`) | 11.57 | 0.08 | 0.08 | 13.65 |
| balanced-r1.0 | overload | `1pc|-|SP|FIFO|late|none` | 15.38 (`4pc.RR-flow|RR|SP|FIFO|tail|none`) | 16.04 | 35.23 | 60.74 | 16.04 |
| balanced-r1.2 | overload | `1pf|OHOL|SP|FIFO|late|none` | 0.01 (`4pc.RR-pkt|OHOL|SP|FIFO|late|none`) | 25.44 | 60.94 | 61.87 | 25.44 |
| balanced-r1.4 | overload | `1pf|RR|SP|FIFO|late|none` | 0.27 (`4pc.RR-pkt|LQF|SP|FIFO|late|none`) | 13.17 | 35.81 | 37.97 | 13.17 |

Mean gap to the oracle on the ramp: UPF policy 4.26; PCF policy 14.02; threshold rule 12.99; best single safe 13.85; strict priority 15.00. Best single safe setup: `1pf|OHOL|WFQ-pdb|FIFO|late|none`.

## 5a. The RL formulation, stated exactly (both learners)

**Shared by RL-UPF and RL-PCF.**
- *State* (19 numbers, computed from what the UPF knows: the flow counts per class from the SMF's rules and the per-flow rates measured from the scheduler's own counters over the last 30 s): the achieved QoS load (offered load of the seven non-best-effort classes divided by the link rate); the offered load of each of the eight classes divided by the link rate (8 numbers); the number of flows of each class divided by 8 (8 numbers); a heavy-flow flag (1 when the largest gaming flow exceeds 1.8 x the median of the others); the largest gaming flow's rate divided by the link rate.
- *Action* = one scheduler setup, written as a 21-number one-hot description: queue layout (8 options: one queue per class, one queue per flow, four queues per class with round-robin / join-shortest-by-packets / join-shortest-by-bytes dispatch, each per packet or per flow), inner rule (none, round robin, longest queue first, oldest head of line), outer rule (strict priority, weighted fair queueing with guaranteed-rate, priority-level or delay-budget weights), drop rule (drop when full, drop late), bucket placement (none, per flow, per class).
- *Reward* of a decision = the objective of the window that follows it: minus the SLA penalties paid in that window (push-to-talk 100 if its late-or-lost % exceeds 1, voice 100 at 1 %, gaming 50 at 2 %, conversational video 30 at 3 %, buffered video 20 at 5 %, interactive gaming 10 at 5 %, TCP buffered 5 at 10 %), minus 0.2 x the sum of the five QoS classes' late-or-lost percentages. Zero is the best possible reward. Best effort earns nothing and costs nothing.
- *Learner*: a value model Q(state, action) = gradient-boosted regression trees on the 19 + 21 inputs; the policy is the argmax of Q over the allowed actions (contextual bandit: one decision, one reward, no state transition is modelled). For the frozen testbed policy the model was fitted on full feedback (every action's reward on 120 training mixes, 63 360 rows). For the convergence curves the same model was trained online: epsilon-greedy with epsilon 0.1, a refit after every rollout (every fifth after rollout 20), observation noise 5 %, reward noise 0.5.

**What differs between the two.**

| | RL-UPF | RL-PCF (emulated) |
|---|---|---|
| allowed actions | all 528 setups (every combination above) | the 8 a PCF can reach through the standard interface: one queue per class, drop when full, strict priority or weighted fair queueing with one of the three weight rules, with or without per-flow buckets |
| decision interval | every 10 s, installed after the same proposal twice (20 s) | every 60 s, installed at once (an assumption: a PCF acts over a control interface, not in the data path) |
| steps per 4-minute rollout | 24 | 4 |
| who runs it | the UPF itself, on its own counters | the same model, run on the UPF with the PCF's restricted action set and interval (the testbed has no PCF-side learner; this emulation gives the PCF the benefit of the same state) |

## 6. Convergence: rollouts and steps (results/v7/convergence7.md)

Online learning on the training table: a rollout is one 4-minute segment on a random training mix; the learner decides every 10 s (UPF, 24 steps per rollout) or every 60 s (PCF, 4 steps), sees the state with 5 % measurement noise, gets the objective of its choice with noise, epsilon-greedy 0.1, refit after every rollout (every 5th after rollout 20). Performance is the gap to the oracle on the held-out ramp points. Converged = the gap stays within 1 point of its final level. Three seeds.

| learner | action set | decision interval | rollouts to converge | steps to converge | final gap to oracle (ramp points) |
|---|---|---|---|---|---|
| RL-UPF | 528 setups | 10 s | 987.5 | 23700.0 | 3.35 |
| RL-PCF | 8 setups | 60 s | 932.5 | 3730.0 | 15.35 |

References without learning: threshold heuristic 12.99; strict priority (vendor default) 15.00; best single safe (fixed) 13.85.

![convergence](convergence7.png)

Reading: in hours of traffic both learners converge alike; the PCF policy's plateau is no better than the fixed setups because the setups that win on the ramp (one queue per flow, drop late, four queues per class) are outside a PCF's reach; the UPF policy reaches a gap of about 3 points.

Decision-interval sensitivity (results/v7/interval_sensitivity7.md): both learners at 10, 20, 30 and 60 s, three seeds each.

| learner | interval | decisions per rollout | rollouts to converge (mean of 3 seeds) | hours of traffic | final gap: mean of 3 seeds | per seed | spread (max - min) |
|---|---|---|---|---|---|---|---|
| RL-UPF | 10 s | 24 | 290 | 19.3 | 3.03 | 2.75 / 2.78 / 3.55 | 0.81 |
| RL-UPF | 20 s | 12 | 285 | 19.0 | 3.72 | 4.24 / 3.55 / 3.37 | 0.87 |
| RL-UPF | 30 s | 8 | 292 | 19.4 | 8.05 | 4.23 / 4.58 / 15.35 | 11.12 |
| RL-UPF | 60 s | 4 | 298 | 19.8 | 7.02 | 3.79 / 3.56 / 13.72 | 10.16 |
| RL-PCF | 10 s | 24 | 253 | 16.9 | 14.62 | 14.85 / 14.27 / 14.74 | 0.58 |
| RL-PCF | 20 s | 12 | 272 | 18.2 | 14.55 | 14.60 / 14.40 / 14.64 | 0.23 |
| RL-PCF | 30 s | 8 | 258 | 17.2 | 16.45 | 15.80 / 15.84 / 17.73 | 1.93 |
| RL-PCF | 60 s | 4 | 242 | 16.2 | 14.91 | 14.31 / 14.29 / 16.12 | 1.83 |

The interval does not change the hours of traffic needed (16 to 20 h for both). RL-UPF's typical plateau is 2.8 to 4.6 points at every interval; the higher means at 30 and 60 s come from one seed in three that stayed near the fixed-setup level, so fewer decisions per rollout mainly raises the chance that a seed gets stuck. RL-PCF sits at 14.3 to 17.7 for every seed at every interval. The per-seed values are in results/v7/interval_sensitivity7.md.

## 7. Testbed ramp (results/v7/summary7.md)

- figures not drawn: KeyError('ppo')

### balanced

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 110 | -74.37 | -60.93 | 0 % | 0.0 | 0.0 | 14.8 | 18.0 | 34.2 | 10.3 | 0.0 | 87.9 | 25.6 | 0 |
| threshold rule (best setup per regime) | 110 | -61.83 | -52.79 | 0 % | 0.0 | 0.0 | 6.3 | 17.8 | 34.0 | 9.0 | 0.0 | 87.5 | 31.7 | 39 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 110 | -43.77 | -107.27 | 0 % | 0.0 | 0.0 | 1.3 | 0.5 | 16.1 | 49.0 | 64.2 | 81.5 | 9.4 | 69 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 110 | -52.06 | -142.12 | 0 % | 0.0 | 0.0 | 1.4 | 0.8 | 40.9 | 59.6 | 70.5 | 82.4 | 11.8 | 23 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 110 | -43.53 | -109.23 | 0 % | 0.0 | 0.0 | 1.0 | 0.5 | 18.1 | 50.0 | 63.5 | 83.7 | 7.7 | 33 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | 110 | -52.17 | -144.28 | 0 % | 0.0 | 0.0 | 0.7 | 0.8 | 40.9 | 62.0 | 70.9 | 83.3 | 12.7 | 39 |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 110 | -41.29 | -101.46 | 0 % | 0.0 | 0.0 | 1.0 | 0.6 | 15.4 | 46.3 | 61.3 | 85.3 | 8.4 | 39 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 110 | -74.54 | -59.06 | 0 % | 0.0 | 0.0 | 14.2 | 17.8 | 33.8 | 9.2 | 0.0 | 80.4 | 36.7 | 33 |
| DQN RL-UPF (deep RL, 10 s) | 110 | -38.18 | -103.88 | 0 % | 0.0 | 0.0 | 0.0 | 0.4 | 14.4 | 46.6 | 65.5 | 83.6 | 4.5 | 3 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 110 | -50.67 | -147.87 | 0 % | 0.0 | 0.0 | 0.0 | 0.7 | 40.7 | 62.5 | 74.5 | 88.3 | 0.0 | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

| arm | vs fixed | vs rule |
|---|---|---|
| threshold rule (best setup per regime) | +12.54 [+7.36, +18.57] (n 110) | +0.00 [+0.00, +0.00] (n 110) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | +30.60 [+21.81, +39.29] (n 110) | +18.06 [+10.15, +25.81] (n 110) |
| emulated PCF policy (8 PCF-reach setups, 60 s) | +22.31 [+15.63, +28.26] (n 110) | +9.77 [+4.02, +15.02] (n 110) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | +30.84 [+22.30, +39.28] (n 110) | +18.30 [+11.11, +25.44] (n 110) |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | +22.19 [+15.51, +28.12] (n 110) | +9.66 [+4.01, +15.08] (n 110) |
| FQI RL-UPF (sequential, installed at once; post-hoc) | n/a | n/a |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | +33.08 [+25.09, +41.31] (n 110) | +20.54 [+13.13, +27.98] (n 110) |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | n/a | n/a |
| PPO RL-UPF (deep RL, 10 s) | -0.17 [-4.02, +3.54] (n 110) | -12.71 [-19.44, -6.75] (n 110) |
| DQN RL-UPF (deep RL, 10 s) | +36.18 [+27.78, +44.38] (n 110) | +23.65 [+16.59, +30.52] (n 110) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | +23.70 [+17.28, +29.57] (n 110) | +11.16 [+5.46, +16.44] (n 110) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | n/a | n/a |

*rho 0.6*

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -0.00 | -0.00 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 78.8 | 0.0 | 0 |
| threshold rule (best setup per regime) | 22 | -0.01 | -0.03 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 78.7 | 0.0 | 82 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -0.05 | -0.25 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.3 | 75.0 | 29.8 | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -0.03 | -0.14 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 77.4 | 18.5 | 49 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -0.04 | -0.18 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.2 | 75.5 | 31.8 | 49 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | 22 | -0.03 | -0.14 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 75.5 | 35.2 | 115 |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -0.00 | -0.02 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 77.3 | 36.0 | 49 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -0.00 | -0.01 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 73.4 | 39.6 | 98 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -0.10 | -0.50 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.6 | 69.9 | 22.7 | 16 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -0.18 | -0.90 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 1.0 | 79.5 | 0.0 | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

*rho 0.8*

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -34.61 | -9.40 | 0 % | 0.0 | 0.0 | 7.0 | 0.1 | 3.6 | 0.0 | 0.0 | 88.6 | 2.0 | 0 |
| threshold rule (best setup per regime) | 22 | -22.93 | -7.83 | 0 % | 0.0 | 0.0 | 4.7 | 0.3 | 3.5 | 0.0 | 0.0 | 88.4 | 3.9 | 33 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -32.99 | -14.93 | 0 % | 0.0 | 0.0 | 7.3 | 0.2 | 3.6 | 0.0 | 3.6 | 68.9 | 15.7 | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -25.46 | -31.84 | 0 % | 0.0 | 0.0 | 5.8 | 0.0 | 0.9 | 0.4 | 25.0 | 67.6 | 32.2 | 33 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -27.83 | -18.71 | 0 % | 0.0 | 0.0 | 6.2 | 0.1 | 2.2 | 0.3 | 9.6 | 77.4 | 7.3 | 33 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | 22 | -21.16 | -30.80 | 0 % | 0.0 | 0.0 | 3.3 | 0.0 | 0.1 | 0.6 | 27.7 | 75.3 | 26.9 | 49 |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -22.26 | -15.86 | 0 % | 0.0 | 0.0 | 3.9 | 0.1 | 2.1 | 0.2 | 9.5 | 80.7 | 5.1 | 33 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -23.93 | -6.03 | 0 % | 0.0 | 0.0 | 4.7 | 0.1 | 2.4 | 0.0 | 0.0 | 66.5 | 30.9 | 16 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -14.22 | -25.64 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.8 | 25.2 | 88.2 | 0.0 | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -18.88 | -45.53 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 1.6 | 45.1 | 88.6 | 0.0 | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

*rho 1.0*

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -88.93 | -44.64 | 0 % | 0.0 | 0.0 | 12.9 | 7.4 | 25.5 | 0.2 | 0.0 | 98.5 | 26.9 | 0 |
| threshold rule (best setup per regime) | 22 | -59.75 | -35.09 | 0 % | 0.0 | 0.0 | 2.6 | 7.6 | 24.9 | 0.3 | 0.0 | 96.0 | 34.8 | 82 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -38.86 | -111.35 | 0 % | 0.0 | 0.0 | 0.1 | 0.5 | 2.7 | 34.2 | 72.5 | 97.4 | 1.9 | 82 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -48.83 | -130.50 | 0 % | 0.0 | 0.0 | 2.1 | 0.6 | 6.3 | 38.6 | 81.1 | 98.3 | 8.7 | 33 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -35.85 | -100.85 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 1.9 | 33.2 | 62.6 | 97.1 | 0.0 | 33 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | 22 | -55.13 | -142.68 | 0 % | 0.0 | 0.0 | 0.6 | 0.9 | 7.1 | 50.4 | 80.8 | 98.2 | 1.9 | 33 |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -39.67 | -89.26 | 0 % | 0.0 | 0.0 | 1.6 | 1.0 | 4.5 | 24.1 | 54.0 | 96.9 | 1.8 | 49 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -94.91 | -45.02 | 0 % | 0.0 | 0.0 | 13.5 | 7.5 | 25.1 | 0.2 | 0.0 | 98.4 | 22.8 | 16 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -32.11 | -91.21 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 1.4 | 24.9 | 61.7 | 95.4 | 0.0 | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -49.71 | -145.12 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 6.3 | 52.5 | 84.1 | 99.2 | 0.0 | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

*rho 1.2*

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -111.53 | -91.72 | 0 % | 0.0 | 0.0 | 8.9 | 24.2 | 49.6 | 9.7 | 0.0 | 100.0 | 58.5 | 0 |
| threshold rule (best setup per regime) | 22 | -99.25 | -87.16 | 0 % | 0.0 | 0.0 | 5.8 | 24.0 | 49.1 | 9.0 | 0.0 | 100.0 | 52.7 | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -63.43 | -173.95 | 0 % | 0.0 | 0.0 | 0.0 | 0.2 | 15.2 | 64.0 | 95.5 | 99.9 | 0.0 | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -83.00 | -249.11 | 0 % | 0.0 | 0.0 | 0.0 | 0.2 | 52.7 | 96.7 | 100.0 | 100.0 | 0.0 | 0 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -67.05 | -187.52 | 0 % | 0.0 | 0.0 | 0.0 | 0.3 | 21.9 | 68.7 | 96.8 | 100.0 | 0.0 | 16 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | 22 | -82.95 | -248.86 | 0 % | 0.0 | 0.0 | 0.0 | 0.2 | 52.6 | 96.6 | 100.0 | 100.0 | 0.0 | 0 |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -60.94 | -166.09 | 0 % | 0.0 | 0.0 | 0.0 | 0.2 | 11.8 | 60.4 | 94.8 | 100.0 | 0.1 | 49 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -118.29 | -91.45 | 0 % | 0.0 | 0.0 | 10.2 | 23.7 | 49.2 | 8.8 | 0.0 | 100.0 | 51.7 | 0 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -60.94 | -166.08 | 0 % | 0.0 | 0.0 | 0.0 | 0.3 | 11.7 | 60.3 | 95.0 | 100.0 | 0.0 | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -82.96 | -248.90 | 0 % | 0.0 | 0.0 | 0.0 | 0.3 | 52.8 | 96.4 | 100.0 | 100.0 | 0.0 | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

*rho 1.4*

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -136.78 | -158.90 | 0 % | 0.0 | 0.0 | 33.6 | 38.7 | 60.1 | 27.8 | 0.0 | 100.0 | 39.9 | 0 |
| threshold rule (best setup per regime) | 22 | -127.22 | -133.84 | 0 % | 0.0 | 0.0 | 13.5 | 37.7 | 60.1 | 23.7 | 0.0 | 100.0 | 65.2 | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -83.54 | -235.89 | 0 % | 0.0 | 0.0 | 0.0 | 1.3 | 41.0 | 94.0 | 99.6 | 100.0 | 0.0 | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -102.98 | -299.00 | 0 % | 0.0 | 0.0 | 0.0 | 2.2 | 96.8 | 100.0 | 100.0 | 100.0 | 0.0 | 0 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -86.87 | -238.89 | 0 % | 0.0 | 0.0 | 0.0 | 1.6 | 43.6 | 94.0 | 99.7 | 100.0 | 0.0 | 33 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | 22 | -101.60 | -298.92 | 0 % | 0.0 | 0.0 | 0.0 | 2.2 | 96.7 | 100.0 | 100.0 | 100.0 | 0.0 | 0 |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -83.58 | -236.08 | 0 % | 0.0 | 0.0 | 0.0 | 1.1 | 40.9 | 94.3 | 99.7 | 100.0 | 0.0 | 16 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -135.55 | -152.76 | 0 % | 0.0 | 0.0 | 31.5 | 38.0 | 59.9 | 24.7 | 0.1 | 99.9 | 38.5 | 33 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -83.55 | -235.95 | 0 % | 0.0 | 0.0 | 0.0 | 1.1 | 40.7 | 94.4 | 99.7 | 100.0 | 0.0 | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -101.60 | -298.90 | 0 % | 0.0 | 0.0 | 0.0 | 2.1 | 96.7 | 100.0 | 100.0 | 100.0 | 0.0 | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

### gaming-heavy

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 110 | -54.89 | -34.47 | 0 % | 0.0 | 0.0 | 25.4 | 4.8 | 15.5 | 0.0 | 0.0 | 95.8 | - | 0 |
| threshold rule (best setup per regime) | 110 | -56.10 | -32.77 | 0 % | 0.0 | 0.0 | 22.9 | 5.2 | 15.3 | 0.0 | 0.0 | 94.6 | - | 16 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 110 | -57.50 | -83.40 | 3 % | 0.0 | 0.1 | 11.8 | 8.6 | 21.9 | 25.0 | 30.0 | 91.9 | - | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 110 | -65.55 | -145.50 | 0 % | 0.0 | 0.0 | 14.3 | 26.5 | 44.4 | 44.6 | 49.4 | 95.4 | - | 29 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 110 | -55.51 | -81.64 | 3 % | 0.1 | 0.1 | 11.7 | 7.5 | 21.1 | 22.8 | 30.0 | 94.8 | - | 23 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 110 | -51.62 | -58.08 | 1 % | 0.0 | 0.2 | 18.9 | 5.1 | 16.0 | 12.2 | 17.8 | 92.9 | - | 49 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 110 | -58.20 | -36.89 | 3 % | 0.0 | 0.7 | 24.7 | 5.0 | 15.4 | 0.0 | 0.1 | 89.8 | - | 75 |
| DQN RL-UPF (deep RL, 10 s) | 110 | -46.16 | -109.19 | 0 % | 0.0 | 0.0 | 0.0 | 8.8 | 25.9 | 45.1 | 55.8 | 94.6 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 110 | -60.55 | -152.51 | 0 % | 0.0 | 0.0 | 0.2 | 21.5 | 44.0 | 58.9 | 62.9 | 96.1 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

| arm | vs fixed | vs rule |
|---|---|---|
| threshold rule (best setup per regime) | -1.21 [-2.99, +0.09] (n 110) | +0.00 [+0.00, +0.00] (n 110) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | -2.61 [-8.91, +3.19] (n 110) | -1.40 [-8.00, +5.00] (n 110) |
| emulated PCF policy (8 PCF-reach setups, 60 s) | -10.66 [-15.40, -5.20] (n 110) | -9.45 [-14.29, -4.01] (n 110) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | -0.62 [-8.25, +6.98] (n 110) | +0.59 [-7.32, +8.42] (n 110) |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | n/a | n/a |
| FQI RL-UPF (sequential, installed at once; post-hoc) | n/a | n/a |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | +3.28 [-0.18, +7.24] (n 110) | +4.48 [+0.83, +8.76] (n 110) |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | n/a | n/a |
| PPO RL-UPF (deep RL, 10 s) | -3.30 [-7.81, -0.19] (n 110) | -2.10 [-6.56, +1.24] (n 110) |
| DQN RL-UPF (deep RL, 10 s) | +8.74 [+3.60, +14.87] (n 110) | +9.94 [+4.52, +16.66] (n 110) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | -5.66 [-10.07, -0.62] (n 110) | -4.45 [-9.04, +0.56] (n 110) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | n/a | n/a |

*rho 0.6*

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | 0.00 | 0.00 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | 0.00 | 0.00 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -0.01 | -0.03 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 94.3 | - | 82 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -0.01 | -0.03 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 98.7 | - | 49 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | 0.00 | 0.00 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -0.00 | -0.02 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 96.9 | - | 65 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -0.02 | -0.09 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 90.3 | - | 213 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -0.01 | -0.04 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 98.6 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -0.01 | -0.04 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

*rho 0.8*

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -0.00 | -0.02 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 92.2 | - | 0 |
| threshold rule (best setup per regime) | 22 | -0.01 | -0.03 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 89.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -13.13 | -6.56 | 0 % | 0.0 | 0.0 | 1.0 | 0.0 | 0.0 | 0.0 | 5.7 | 91.6 | - | 49 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -12.77 | -7.04 | 0 % | 0.0 | 0.0 | 0.9 | 0.0 | 0.0 | 0.0 | 6.3 | 92.3 | - | 33 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -3.81 | -3.16 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 3.2 | 92.2 | - | 16 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -4.56 | -4.61 | 5 % | 0.0 | 1.2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 90.7 | - | 33 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -14.23 | -14.33 | 14 % | 0.0 | 3.4 | 0.0 | 0.0 | 0.1 | 0.0 | 0.6 | 86.6 | - | 131 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -7.91 | -7.72 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 8.1 | 91.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -8.64 | -9.09 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 9.6 | 92.4 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

*rho 1.0*

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -52.02 | -19.18 | 0 % | 0.0 | 0.0 | 17.8 | 0.6 | 2.7 | 0.0 | 0.0 | 77.5 | - | 0 |
| threshold rule (best setup per regime) | 22 | -52.86 | -18.87 | 0 % | 0.0 | 0.0 | 16.6 | 0.8 | 3.2 | 0.0 | 0.0 | 73.8 | - | 82 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -44.75 | -97.61 | 0 % | 0.0 | 0.0 | 1.1 | 0.2 | 7.1 | 36.0 | 49.7 | 76.1 | - | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -61.09 | -125.88 | 0 % | 0.0 | 0.0 | 4.5 | 0.8 | 10.7 | 47.9 | 58.2 | 78.7 | - | 33 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -30.71 | -79.69 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 1.8 | 24.5 | 51.6 | 75.7 | - | 0 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -32.76 | -77.41 | 0 % | 0.0 | 0.0 | 0.8 | 0.1 | 1.8 | 23.3 | 48.7 | 72.1 | - | 49 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -51.90 | -18.61 | 0 % | 0.0 | 0.0 | 17.0 | 0.6 | 2.8 | 0.0 | 0.0 | 77.4 | - | 0 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -30.72 | -79.76 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 1.7 | 24.4 | 51.7 | 74.4 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -48.26 | -131.06 | 0 % | 0.0 | 0.0 | 0.0 | 0.1 | 8.5 | 54.9 | 66.2 | 80.2 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

*rho 1.2*

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -103.39 | -57.83 | 0 % | 0.0 | 0.0 | 35.0 | 4.1 | 20.8 | 0.0 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | -109.56 | -54.63 | 0 % | 0.0 | 0.0 | 30.7 | 5.4 | 20.5 | 0.0 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -100.56 | -127.81 | 0 % | 0.0 | 0.0 | 16.1 | 5.3 | 29.3 | 34.8 | 40.4 | 91.1 | - | 49 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -108.94 | -278.79 | 0 % | 0.0 | 0.0 | 0.0 | 19.2 | 75.1 | 86.9 | 98.4 | 100.0 | - | 0 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -109.79 | -137.60 | 5 % | 0.2 | 0.1 | 16.1 | 5.5 | 29.5 | 35.0 | 40.5 | 91.2 | - | 49 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -101.23 | -85.67 | 0 % | 0.0 | 0.0 | 28.9 | 4.0 | 23.3 | 14.8 | 14.4 | 99.8 | - | 33 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -106.03 | -57.45 | 0 % | 0.0 | 0.0 | 33.8 | 5.4 | 20.3 | 0.0 | 0.0 | 99.6 | - | 33 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -77.79 | -188.94 | 0 % | 0.0 | 0.0 | 0.0 | 2.5 | 32.4 | 68.9 | 87.1 | 100.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -108.93 | -278.73 | 0 % | 0.0 | 0.0 | 0.0 | 19.2 | 75.1 | 86.8 | 98.4 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

*rho 1.4*

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -119.06 | -95.28 | 0 % | 0.0 | 0.0 | 50.0 | 13.2 | 36.2 | 0.0 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | -118.06 | -90.31 | 0 % | 0.0 | 0.0 | 45.3 | 13.4 | 35.3 | 0.0 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -129.05 | -185.00 | 14 % | 0.0 | 0.3 | 27.9 | 26.4 | 49.0 | 32.8 | 39.0 | 97.7 | - | 82 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -144.97 | -315.73 | 0 % | 0.0 | 0.0 | 48.4 | 78.6 | 88.3 | 49.1 | 54.4 | 99.9 | - | 33 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -133.23 | -187.73 | 9 % | 0.3 | 0.3 | 29.0 | 22.1 | 49.8 | 33.1 | 39.2 | 99.5 | - | 49 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -119.54 | -122.68 | 0 % | 0.0 | 0.0 | 43.5 | 14.9 | 36.6 | 13.8 | 19.8 | 93.6 | - | 65 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -118.79 | -93.97 | 0 % | 0.0 | 0.0 | 48.9 | 13.0 | 36.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -114.35 | -269.48 | 0 % | 0.0 | 0.0 | 0.1 | 29.5 | 64.4 | 82.9 | 94.1 | 100.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -136.91 | -343.65 | 0 % | 0.0 | 0.0 | 0.6 | 60.8 | 88.3 | 94.6 | 99.6 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

### video-heavy

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 110 | -35.40 | -39.28 | 0 % | 0.0 | 0.0 | 0.0 | 16.3 | 33.2 | 0.7 | 0.0 | 99.7 | - | 0 |
| threshold rule (best setup per regime) | 110 | -35.32 | -38.89 | 0 % | 0.0 | 0.0 | 0.0 | 16.2 | 32.6 | 0.8 | 0.0 | 99.7 | - | 3 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 110 | -38.98 | -73.99 | 0 % | 0.0 | 0.0 | 0.3 | 11.2 | 26.0 | 24.0 | 27.1 | 98.0 | - | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 110 | -56.62 | -147.40 | 0 % | 0.0 | 0.0 | 1.5 | 1.2 | 51.6 | 60.9 | 64.8 | 98.9 | - | 16 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 110 | -39.74 | -48.02 | 2 % | 0.1 | 0.1 | 0.1 | 15.9 | 32.0 | 3.5 | 3.9 | 99.6 | - | 10 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 110 | -50.73 | -69.79 | 12 % | 0.0 | 3.0 | 1.0 | 14.3 | 28.3 | 9.7 | 15.5 | 97.6 | - | 65 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 110 | -35.79 | -38.96 | 0 % | 0.0 | 0.0 | 0.1 | 16.0 | 32.9 | 0.7 | 0.0 | 97.9 | - | 39 |
| DQN RL-UPF (deep RL, 10 s) | 110 | -41.64 | -112.98 | 0 % | 0.0 | 0.0 | 0.0 | 0.5 | 17.2 | 54.4 | 65.2 | 99.5 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 110 | -51.08 | -153.79 | 0 % | 0.0 | 0.0 | 0.0 | 0.5 | 51.7 | 64.1 | 69.4 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

| arm | vs fixed | vs rule |
|---|---|---|
| threshold rule (best setup per regime) | +0.08 [+0.05, +0.11] (n 110) | +0.00 [+0.00, +0.00] (n 110) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | -3.58 [-6.51, -1.25] (n 110) | -3.66 [-6.59, -1.33] (n 110) |
| emulated PCF policy (8 PCF-reach setups, 60 s) | -21.22 [-26.69, -16.24] (n 110) | -21.29 [-26.78, -16.29] (n 110) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | -4.34 [-11.46, +0.43] (n 110) | -4.42 [-11.55, +0.35] (n 110) |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | n/a | n/a |
| FQI RL-UPF (sequential, installed at once; post-hoc) | n/a | n/a |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | -15.33 [-30.68, -3.17] (n 110) | -15.41 [-30.74, -3.28] (n 110) |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | n/a | n/a |
| PPO RL-UPF (deep RL, 10 s) | -0.39 [-1.34, +0.10] (n 110) | -0.47 [-1.41, +0.01] (n 110) |
| DQN RL-UPF (deep RL, 10 s) | -6.24 [-9.10, -3.00] (n 110) | -6.32 [-9.19, -3.06] (n 110) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | -15.67 [-19.25, -11.98] (n 110) | -15.75 [-19.35, -12.03] (n 110) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | n/a | n/a |

*rho 0.6*

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -0.01 | -0.05 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | -0.01 | -0.05 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -0.33 | -1.66 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 1.6 | 98.0 | - | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -0.01 | -0.06 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 99.5 | - | 16 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -0.01 | -0.04 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -0.01 | -0.06 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 98.6 | - | 33 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -0.01 | -0.05 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -0.30 | -1.51 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 1.5 | 100.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -0.30 | -1.52 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 1.5 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

*rho 0.8*

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -0.15 | -0.73 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.7 | 0.0 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | -0.14 | -0.72 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.7 | 0.0 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -6.11 | -3.26 | 0 % | 0.0 | 0.0 | 1.5 | 0.0 | 0.6 | 0.0 | 1.5 | 98.0 | - | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -11.97 | -14.41 | 0 % | 0.0 | 0.0 | 0.0 | 1.8 | 3.2 | 0.3 | 8.8 | 98.3 | - | 49 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -0.15 | -0.74 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.7 | 0.0 | 0.0 | 100.0 | - | 0 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -71.38 | -54.64 | 50 % | 0.0 | 12.5 | 4.8 | 0.1 | 0.4 | 0.2 | 0.0 | 97.3 | - | 65 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -2.49 | -1.07 | 0 % | 0.0 | 0.0 | 0.3 | 0.1 | 0.8 | 0.0 | 0.0 | 93.8 | - | 147 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -14.30 | -21.50 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 0.5 | 20.9 | 100.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -14.89 | -24.47 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 0.7 | 23.7 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

*rho 1.0*

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -42.69 | -24.81 | 0 % | 0.0 | 0.0 | 0.0 | 5.6 | 19.2 | 0.0 | 0.0 | 96.4 | - | 0 |
| threshold rule (best setup per regime) | 22 | -42.65 | -24.63 | 0 % | 0.0 | 0.0 | 0.0 | 5.9 | 18.8 | 0.0 | 0.0 | 96.6 | - | 16 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -44.43 | -83.50 | 0 % | 0.0 | 0.0 | 0.1 | 2.5 | 13.1 | 26.4 | 38.1 | 94.7 | - | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -82.42 | -129.12 | 0 % | 0.0 | 0.0 | 7.5 | 1.9 | 6.0 | 41.2 | 72.8 | 95.3 | - | 16 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -51.92 | -47.08 | 5 % | 0.2 | 0.2 | 0.2 | 4.8 | 16.1 | 5.7 | 9.5 | 96.1 | - | 33 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -46.13 | -99.98 | 9 % | 0.0 | 2.3 | 0.9 | 0.3 | 2.3 | 26.0 | 60.3 | 90.3 | - | 49 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -42.66 | -24.64 | 0 % | 0.0 | 0.0 | 0.0 | 5.6 | 19.0 | 0.0 | 0.0 | 96.1 | - | 0 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -34.14 | -94.54 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 1.9 | 27.2 | 64.7 | 95.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -51.67 | -150.38 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 10.3 | 56.7 | 83.3 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

*rho 1.2*

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -63.54 | -67.70 | 0 % | 0.0 | 0.1 | 0.0 | 18.7 | 48.9 | 0.1 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | -63.40 | -67.01 | 0 % | 0.0 | 0.0 | 0.0 | 19.4 | 47.6 | 0.1 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -72.02 | -164.64 | 0 % | 0.0 | 0.0 | 0.0 | 4.8 | 24.5 | 63.9 | 72.8 | 99.8 | - | 115 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -93.45 | -292.26 | 0 % | 0.0 | 0.1 | 0.0 | 0.8 | 91.5 | 100.0 | 100.0 | 100.0 | - | 0 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -75.90 | -88.61 | 5 % | 0.2 | 0.2 | 0.2 | 17.8 | 45.8 | 6.9 | 9.0 | 99.7 | - | 16 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -64.82 | -84.35 | 0 % | 0.0 | 0.1 | 0.0 | 16.9 | 43.8 | 10.5 | 14.0 | 99.3 | - | 82 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -63.41 | -67.03 | 0 % | 0.0 | 0.0 | 0.0 | 18.5 | 48.5 | 0.1 | 0.0 | 100.0 | - | 0 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -74.85 | -199.26 | 0 % | 0.0 | 0.1 | 0.0 | 1.0 | 14.3 | 85.3 | 98.7 | 100.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -93.29 | -291.45 | 0 % | 0.0 | 0.1 | 0.0 | 1.0 | 90.6 | 100.0 | 100.0 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

*rho 1.4*

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -70.62 | -103.12 | 0 % | 0.0 | 0.0 | 0.0 | 38.1 | 62.5 | 2.5 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | -70.41 | -102.04 | 0 % | 0.0 | 0.0 | 0.0 | 37.1 | 62.2 | 2.8 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -72.01 | -116.87 | 0 % | 0.0 | 0.0 | 0.0 | 34.2 | 62.2 | 11.3 | 7.6 | 99.9 | - | 16 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -95.23 | -301.16 | 0 % | 0.0 | 0.0 | 0.0 | 1.2 | 100.0 | 100.0 | 100.0 | 100.0 | - | 0 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | 22 | -70.73 | -103.64 | 0 % | 0.0 | 0.0 | 0.0 | 38.1 | 63.2 | 2.4 | 0.0 | 100.0 | - | 0 |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | 22 | -71.30 | -109.90 | 0 % | 0.0 | 0.0 | 0.0 | 36.4 | 61.8 | 7.0 | 3.6 | 99.5 | - | 98 |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -70.40 | -102.01 | 0 % | 0.0 | 0.0 | 0.0 | 37.3 | 62.2 | 2.5 | 0.0 | 99.8 | - | 49 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -84.62 | -248.11 | 0 % | 0.0 | 0.0 | 0.0 | 0.9 | 47.8 | 99.4 | 99.9 | 100.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -95.22 | -301.11 | 0 % | 0.0 | 0.0 | 0.0 | 1.1 | 100.0 | 100.0 | 100.0 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

### voice-video

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 110 | -36.77 | -43.15 | 0 % | 0.0 | 0.0 | 0.0 | 20.4 | 31.6 | 3.5 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 110 | -37.14 | -42.27 | 0 % | 0.0 | 0.0 | 0.0 | 19.8 | 31.2 | 3.3 | 0.0 | 99.9 | - | 23 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 110 | -29.93 | -80.35 | 0 % | 0.0 | 0.0 | 0.0 | 0.2 | 7.5 | 37.7 | 56.2 | 98.5 | - | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 110 | -39.94 | -118.79 | 0 % | 0.0 | 0.0 | 0.0 | 1.0 | 32.7 | 49.8 | 65.2 | 98.2 | - | 20 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | not run | | | |  |  |  |  |  |  |  |  |  | |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 110 | -30.29 | -63.72 | 0 % | 0.0 | 0.0 | 0.0 | 12.6 | 17.6 | 15.4 | 32.6 | 89.1 | - | 236 |
| DQN RL-UPF (deep RL, 10 s) | 110 | -30.69 | -82.79 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 6.8 | 37.9 | 59.5 | 99.6 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 110 | -39.88 | -119.39 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 29.7 | 49.8 | 70.3 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

| arm | vs fixed | vs rule |
|---|---|---|
| threshold rule (best setup per regime) | -0.37 [-1.22, +0.22] (n 110) | +0.00 [+0.00, +0.00] (n 110) |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | +6.83 [+3.47, +11.12] (n 110) | +7.20 [+3.59, +11.74] (n 110) |
| emulated PCF policy (8 PCF-reach setups, 60 s) | -3.17 [-6.99, +1.00] (n 110) | -2.80 [-6.91, +1.65] (n 110) |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | n/a | n/a |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | n/a | n/a |
| FQI RL-UPF (sequential, installed at once; post-hoc) | n/a | n/a |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | n/a | n/a |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | n/a | n/a |
| PPO RL-UPF (deep RL, 10 s) | +6.48 [+2.42, +11.24] (n 110) | +6.85 [+2.53, +11.82] (n 110) |
| DQN RL-UPF (deep RL, 10 s) | +6.07 [+1.77, +10.92] (n 110) | +6.44 [+2.02, +11.47] (n 110) |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | -3.11 [-7.08, +1.47] (n 110) | -2.74 [-6.90, +2.06] (n 110) |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | n/a | n/a |

*rho 0.6*

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | 0.00 | 0.00 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | 0.00 | 0.00 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -0.00 | -0.02 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 97.9 | - | 49 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -0.00 | -0.00 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 99.1 | - | 33 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | not run | | | |  |  |  |  |  |  |  |  |  | |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -0.03 | -0.15 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 0.0 | 0.0 | 85.9 | - | 360 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -0.03 | -0.14 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 100.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -0.02 | -0.12 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

*rho 0.8*

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -0.00 | -0.01 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | -0.00 | -0.01 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -1.12 | -1.05 | 0 % | 0.0 | 0.0 | 0.0 | 0.2 | 0.0 | 0.0 | 0.9 | 98.0 | - | 82 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -3.37 | -3.19 | 0 % | 0.0 | 0.0 | 0.0 | 0.3 | 0.1 | 0.0 | 3.1 | 94.9 | - | 49 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | not run | | | |  |  |  |  |  |  |  |  |  | |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -8.96 | -8.43 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 0.1 | 8.6 | 86.3 | - | 344 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -10.66 | -7.83 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 8.0 | 100.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -11.01 | -9.61 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 9.8 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

*rho 1.0*

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -43.12 | -22.43 | 0 % | 0.0 | 0.0 | 0.0 | 4.8 | 17.7 | 0.0 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | -45.86 | -22.47 | 0 % | 0.0 | 0.0 | 0.0 | 5.3 | 17.2 | 0.0 | 0.0 | 99.0 | - | 115 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -25.50 | -47.96 | 0 % | 0.0 | 0.0 | 0.0 | 0.7 | 2.9 | 1.6 | 40.7 | 99.6 | - | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -36.45 | -95.90 | 0 % | 0.0 | 0.0 | 0.0 | 4.6 | 14.5 | 2.4 | 71.8 | 100.0 | - | 16 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | not run | | | |  |  |  |  |  |  |  |  |  | |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -20.32 | -51.60 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 | 1.8 | 49.8 | 92.5 | - | 115 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -20.44 | -52.18 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 1.5 | 50.6 | 95.6 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -28.56 | -92.81 | 0 % | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 2.4 | 92.2 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

*rho 1.2*

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -65.06 | -75.28 | 0 % | 0.0 | 0.0 | 0.0 | 27.2 | 47.2 | 1.0 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | -64.86 | -74.31 | 0 % | 0.0 | 0.0 | 0.0 | 26.5 | 46.7 | 1.3 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -45.34 | -139.22 | 0 % | 0.0 | 0.0 | 0.0 | 0.1 | 2.4 | 46.8 | 90.0 | 99.9 | - | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -65.97 | -200.31 | 0 % | 0.0 | 0.0 | 0.0 | 0.1 | 14.7 | 85.5 | 100.0 | 100.0 | - | 0 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | not run | | | |  |  |  |  |  |  |  |  |  | |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -46.37 | -136.42 | 0 % | 0.0 | 0.0 | 0.0 | 1.9 | 4.9 | 43.7 | 85.1 | 99.8 | - | 213 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -44.61 | -140.11 | 0 % | 0.0 | 0.0 | 0.0 | 0.1 | 2.0 | 47.5 | 90.6 | 100.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -65.91 | -200.00 | 0 % | 0.0 | 0.0 | 0.0 | 0.1 | 14.4 | 85.5 | 100.0 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

*rho 1.4*

| arm | windows | mean score (objective) | mean score7 (equal sum) | voice-violation windows | ptt lol % | voice lol % | gaming lol % | cvideo lol % | bvideo lol % | tcp lol % | igame lol % | be lol % | gaming_heavy lol % | installs/h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| best single safe (fixed) | 22 | -75.65 | -118.02 | 0 % | 0.1 | 0.0 | 0.0 | 46.2 | 60.4 | 11.4 | 0.0 | 100.0 | - | 0 |
| threshold rule (best setup per regime) | 22 | -74.96 | -114.57 | 0 % | 0.1 | 0.0 | 0.0 | 44.4 | 59.8 | 10.4 | 0.0 | 100.0 | - | 0 |
| UPF policy (argmax over safe setups, 10 s, confirm 2) | 22 | -77.70 | -213.50 | 0 % | 0.1 | 0.0 | 0.0 | 0.1 | 22.9 | 90.9 | 99.7 | 100.0 | - | 65 |
| emulated PCF policy (8 PCF-reach setups, 60 s) | 22 | -93.91 | -294.57 | 0 % | 0.1 | 0.0 | 0.0 | 0.1 | 94.5 | 100.0 | 100.0 | 100.0 | - | 0 |
| UPF policy, in-place switching + 3-point hysteresis (post-hoc, exploratory) | not run | | | |  |  |  |  |  |  |  |  |  | |
| emulated PCF policy at 10 s, confirm 2 (post-hoc: same interval as the UPF arm) | not run | | | |  |  |  |  |  |  |  |  |  | |
| FQI RL-UPF (sequential, installed at once; post-hoc) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-UPF (partial feedback, 10 s, confirm 2) | not run | | | |  |  |  |  |  |  |  |  |  | |
| bandit RL-PCF (partial feedback, 8 PCF-reach setups, 60 s) | not run | | | |  |  |  |  |  |  |  |  |  | |
| PPO RL-UPF (deep RL, 10 s) | 22 | -75.76 | -121.99 | 0 % | 0.0 | 0.0 | 0.0 | 43.4 | 58.8 | 15.5 | 3.4 | 99.5 | - | 147 |
| DQN RL-UPF (deep RL, 10 s) | 22 | -77.74 | -213.68 | 0 % | 0.0 | 0.0 | 0.0 | 0.1 | 22.8 | 91.1 | 99.8 | 100.0 | - | 0 |
| PPO RL-PCF (deep RL, 8 configurations, 10 s) | 22 | -93.88 | -294.41 | 0 % | 0.0 | 0.0 | 0.0 | 0.1 | 94.3 | 100.0 | 100.0 | 100.0 | - | 0 |
| DQN RL-PCF (deep RL, 8 configurations, 10 s) | not run | | | |  |  |  |  |  |  |  |  |  | |

## 7b. Where the simulator misleads (results/v7/sim_vs_testbed7.md)

For each arm and intensity: the simulator's objective of the setups the arm had installed (weighted by their share of the windows), the testbed's mean objective of the same windows, and the difference. A negative gap means the testbed punished the arm's choices more than the simulator predicted; the learned arms switch setups, and every re-install flushes the scheduler's queues on the UPF (not modelled in the simulator).

| distribution | rho | arm | installed setups (share) | sim | testbed | gap | simulator oracle |
|---|---|---|---|---|---|---|---|
| balanced | 0.6 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | 0.0 | -0.0 | -0.0 | `1pc|-|WFQ-prio|FIFO|tail|none` 0.0 |
| balanced | 0.8 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -0.4 | -34.6 | -34.2 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.3 |
| balanced | 1.0 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -82.6 | -88.9 | -6.3 | `1pc|-|SP|FIFO|late|none` -21.9 |
| balanced | 1.2 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -118.7 | -111.5 | +7.2 | `1pf|OHOL|SP|FIFO|late|none` -56.9 |
| balanced | 1.4 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -132.9 | -136.8 | -3.9 | `1pf|RR|SP|FIFO|late|none` -94.9 |
| balanced | 0.6 | threshold rule | `1pc|-|WFQ-pdb|FIFO|late|none` 59 %, `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 41 % | 0.0 | -0.0 | -0.0 | `1pc|-|WFQ-prio|FIFO|tail|none` 0.0 |
| balanced | 0.8 | threshold rule | `1pc|-|WFQ-pdb|FIFO|late|none` 86 %, `1pf|RR|WFQ-pdb|FIFO|late|none` 14 % | -0.4 | -22.9 | -22.5 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.3 |
| balanced | 1.0 | threshold rule | `1pf|RR|WFQ-pdb|FIFO|late|none` 73 %, `1pc|-|WFQ-pdb|FIFO|late|none` 27 % | -64.0 | -59.7 | +4.3 | `1pc|-|SP|FIFO|late|none` -21.9 |
| balanced | 1.2 | threshold rule | `1pf|RR|WFQ-pdb|FIFO|late|none` 100 % | -117.8 | -99.3 | +18.6 | `1pf|OHOL|SP|FIFO|late|none` -56.9 |
| balanced | 1.4 | threshold rule | `1pf|RR|WFQ-pdb|FIFO|late|none` 100 % | -130.8 | -127.2 | +3.5 | `1pf|RR|SP|FIFO|late|none` -94.9 |
| balanced | 0.6 | UPF policy | `4pc.RR-flow|RR|WFQ-gbr|FIFO|tail|flow` 45 %, `4pc.JSQP-pkt|OHOL|WFQ-gbr|FIFO|late|flow` 32 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 14 % | 0.0 | -0.1 | -0.1 | `1pc|-|WFQ-prio|FIFO|tail|none` 0.0 |
| balanced | 0.8 | UPF policy | `1pc|-|WFQ-pdb|FIFO|late|none` 45 %, `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|flow` 18 %, `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|tail|flow` 14 % | -1.7 | -33.0 | -31.3 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.3 |
| balanced | 1.0 | UPF policy | `4pc.JSQP-pkt|OHOL|SP|FIFO|late|none` 36 %, `4pc.RR-flow|OHOL|SP|FIFO|tail|flow` 23 %, `4pc.RR-flow|RR|SP|FIFO|tail|none` 14 % | -38.7 | -38.9 | -0.2 | `1pc|-|SP|FIFO|late|none` -21.9 |
| balanced | 1.2 | UPF policy | `4pc.RR-pkt|LQF|SP|FIFO|late|none` 59 %, `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 23 %, `4pc.JSQP-pkt|OHOL|SP|FIFO|late|none` 9 % | -59.2 | -63.4 | -4.2 | `1pf|OHOL|SP|FIFO|late|none` -56.9 |
| balanced | 1.4 | UPF policy | `1pf|OHOL|SP|FIFO|late|none` 45 %, `4pc.RR-pkt|LQF|SP|FIFO|late|none` 27 %, `4pc.RR-pkt|RR|SP|FIFO|late|none` 14 % | -95.1 | -83.5 | +11.6 | `1pf|RR|SP|FIFO|late|none` -94.9 |
| balanced | 0.6 | emulated PCF policy | `1pc|-|WFQ-gbr|FIFO|tail|flow` 55 %, `1pc|-|WFQ-pdb|FIFO|tail|none` 27 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 18 % | 0.0 | -0.0 | -0.0 | `1pc|-|WFQ-prio|FIFO|tail|none` 0.0 |
| balanced | 0.8 | emulated PCF policy | `1pc|-|SP|FIFO|tail|flow` 55 %, `1pc|-|SP|FIFO|tail|none` 27 %, `1pc|-|WFQ-pdb|FIFO|tail|flow` 18 % | -10.5 | -25.5 | -15.0 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.3 |
| balanced | 1.0 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 73 %, `1pc|-|SP|FIFO|tail|flow` 27 % | -48.8 | -48.8 | -0.1 | `1pc|-|SP|FIFO|late|none` -21.9 |
| balanced | 1.2 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 100 % | -82.3 | -83.0 | -0.7 | `1pf|OHOL|SP|FIFO|late|none` -56.9 |
| balanced | 1.4 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 100 % | -108.1 | -103.0 | +5.1 | `1pf|RR|SP|FIFO|late|none` -94.9 |
| balanced | 0.6 | UPF policy, in-place switching + 3-point hysteresis | `4pc.RR-flow|RR|WFQ-gbr|FIFO|tail|flow` 55 %, `4pc.JSQP-pkt|OHOL|WFQ-gbr|FIFO|late|flow` 32 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 14 % | 0.0 | -0.0 | -0.0 | `1pc|-|WFQ-prio|FIFO|tail|none` 0.0 |
| balanced | 0.8 | UPF policy, in-place switching + 3-point hysteresis | `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|none` 64 %, `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 23 %, `4pc.RR-flow|RR|WFQ-gbr|FIFO|tail|flow` 14 % | -5.2 | -27.8 | -22.6 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.3 |
| balanced | 1.0 | UPF policy, in-place switching + 3-point hysteresis | `4pc.JSQP-pkt|OHOL|SP|FIFO|late|none` 50 %, `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 36 %, `4pc.JSQP-pkt|OHOL|SP|FIFO|tail|none` 14 % | -24.0 | -35.9 | -11.8 | `1pc|-|SP|FIFO|late|none` -21.9 |
| balanced | 1.2 | UPF policy, in-place switching + 3-point hysteresis | `4pc.JSQP-pkt|OHOL|SP|FIFO|late|none` 68 %, `4pc.RR-flow|RR|SP|FIFO|tail|none` 32 % | -64.9 | -67.0 | -2.2 | `1pf|OHOL|SP|FIFO|late|none` -56.9 |
| balanced | 1.4 | UPF policy, in-place switching + 3-point hysteresis | `4pc.RR-pkt|LQF|SP|FIFO|late|none` 73 %, `1pf|RR|SP|FIFO|late|none` 23 %, `4pc.RR-flow|RR|SP|FIFO|tail|none` 5 % | -95.7 | -86.9 | +8.9 | `1pf|RR|SP|FIFO|late|none` -94.9 |
| balanced | 0.6 | emulated PCF policy at 10 s, confirm 2 | `1pc|-|WFQ-gbr|FIFO|tail|flow` 32 %, `1pc|-|WFQ-pdb|FIFO|tail|flow` 32 %, `1pc|-|WFQ-pdb|FIFO|tail|none` 23 % | -0.0 | -0.0 | -0.0 | `1pc|-|WFQ-prio|FIFO|tail|none` 0.0 |
| balanced | 0.8 | emulated PCF policy at 10 s, confirm 2 | `1pc|-|SP|FIFO|tail|flow` 64 %, `1pc|-|SP|FIFO|tail|none` 36 % | -12.6 | -21.2 | -8.5 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.3 |
| balanced | 1.0 | emulated PCF policy at 10 s, confirm 2 | `1pc|-|SP|FIFO|tail|none` 64 %, `1pc|-|SP|FIFO|tail|flow` 36 % | -52.4 | -55.1 | -2.7 | `1pc|-|SP|FIFO|late|none` -21.9 |
| balanced | 1.2 | emulated PCF policy at 10 s, confirm 2 | `1pc|-|SP|FIFO|tail|none` 100 % | -82.3 | -83.0 | -0.7 | `1pf|OHOL|SP|FIFO|late|none` -56.9 |
| balanced | 1.4 | emulated PCF policy at 10 s, confirm 2 | `1pc|-|SP|FIFO|tail|none` 100 % | -108.1 | -101.6 | +6.5 | `1pf|RR|SP|FIFO|late|none` -94.9 |
| balanced | 0.6 | bandit RL-UPF | `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|flow` 73 %, `1pf|OHOL|WFQ-pdb|FIFO|late|class` 23 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 5 % | -0.0 | -0.0 | +0.0 | `1pc|-|WFQ-prio|FIFO|tail|none` 0.0 |
| balanced | 0.8 | bandit RL-UPF | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 64 %, `1pf|OHOL|SP|FIFO|late|none` 27 %, `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|flow` 9 % | -3.5 | -22.3 | -18.7 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.3 |
| balanced | 1.0 | bandit RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 50 %, `1pf|OHOL|SP|FIFO|late|none` 41 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 9 % | -27.4 | -39.7 | -12.3 | `1pc|-|SP|FIFO|late|none` -21.9 |
| balanced | 1.2 | bandit RL-UPF | `1pf|OHOL|SP|FIFO|late|none` 64 %, `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 36 % | -56.9 | -60.9 | -4.1 | `1pf|OHOL|SP|FIFO|late|none` -56.9 |
| balanced | 1.4 | bandit RL-UPF | `4pc.JSQP-pkt|OHOL|SP|FIFO|late|none` 95 %, `1pf|OHOL|SP|FIFO|late|none` 5 % | -95.1 | -83.6 | +11.6 | `1pf|RR|SP|FIFO|late|none` -94.9 |
| balanced | 0.6 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` 77 %, `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 18 %, `1pf|RR|WFQ-pdb|FIFO|late|flow` 5 % | 0.0 | -0.0 | -0.0 | `1pc|-|WFQ-prio|FIFO|tail|none` 0.0 |
| balanced | 0.8 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` 68 %, `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 32 % | -0.3 | -23.9 | -23.6 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.3 |
| balanced | 1.0 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 82 %, `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` 18 % | -86.7 | -94.9 | -8.2 | `1pc|-|SP|FIFO|late|none` -21.9 |
| balanced | 1.2 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 100 % | -118.8 | -118.3 | +0.5 | `1pf|OHOL|SP|FIFO|late|none` -56.9 |
| balanced | 1.4 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 91 %, `1pf|RR|WFQ-pdb|FIFO|late|none` 5 %, `4pc.RR-pkt|RR|WFQ-pdb|FIFO|late|none` 5 % | -132.9 | -135.6 | -2.7 | `1pf|RR|SP|FIFO|late|none` -94.9 |
| balanced | 0.6 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 59 %, `4pc.JSQB-flow|OHOL|WFQ-pdb|FIFO|tail|flow` 41 % | -0.0 | -0.1 | -0.1 | `1pc|-|WFQ-prio|FIFO|tail|none` 0.0 |
| balanced | 0.8 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -11.9 | -14.2 | -2.3 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.3 |
| balanced | 1.0 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -21.9 | -32.1 | -10.2 | `1pc|-|SP|FIFO|late|none` -21.9 |
| balanced | 1.2 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -56.9 | -60.9 | -4.1 | `1pf|OHOL|SP|FIFO|late|none` -56.9 |
| balanced | 1.4 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -95.2 | -83.6 | +11.6 | `1pf|RR|SP|FIFO|late|none` -94.9 |
| balanced | 0.6 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -0.1 | -0.2 | -0.1 | `1pc|-|WFQ-prio|FIFO|tail|none` 0.0 |
| balanced | 0.8 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -14.0 | -18.9 | -4.9 | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` -0.3 |
| balanced | 1.0 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -37.9 | -49.7 | -11.8 | `1pc|-|SP|FIFO|late|none` -21.9 |
| balanced | 1.2 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -82.3 | -83.0 | -0.7 | `1pf|OHOL|SP|FIFO|late|none` -56.9 |
| balanced | 1.4 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -108.1 | -101.6 | +6.5 | `1pf|RR|SP|FIFO|late|none` -94.9 |
| gaming-heavy | 0.6 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | 0.0 | 0.0 | +0.0 | `1pc|-|SP|FIFO|tail|none` 0.0 |
| gaming-heavy | 0.8 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -0.0 | -0.0 | -0.0 | `1pc|-|WFQ-pdb|FIFO|tail|none` -0.0 |
| gaming-heavy | 1.0 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -52.1 | -52.0 | +0.1 | `1pf|RR|SP|FIFO|late|none` -21.9 |
| gaming-heavy | 1.2 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -95.3 | -103.4 | -8.1 | `1pf|RR|SP|FIFO|late|none` -86.8 |
| gaming-heavy | 1.4 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -118.3 | -119.1 | -0.8 | `1pc|-|WFQ-pdb|FIFO|late|none` -118.3 |
| gaming-heavy | 0.6 | threshold rule | `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 100 % | 0.0 | 0.0 | +0.0 | `1pc|-|SP|FIFO|tail|none` 0.0 |
| gaming-heavy | 0.8 | threshold rule | `1pc|-|WFQ-pdb|FIFO|late|none` 100 % | -0.0 | -0.0 | -0.0 | `1pc|-|WFQ-pdb|FIFO|tail|none` -0.0 |
| gaming-heavy | 1.0 | threshold rule | `1pc|-|WFQ-pdb|FIFO|late|none` 59 %, `1pf|RR|WFQ-pdb|FIFO|late|none` 41 % | -52.2 | -52.9 | -0.6 | `1pf|RR|SP|FIFO|late|none` -21.9 |
| gaming-heavy | 1.2 | threshold rule | `1pf|RR|WFQ-pdb|FIFO|late|none` 100 % | -110.5 | -109.6 | +0.9 | `1pf|RR|SP|FIFO|late|none` -86.8 |
| gaming-heavy | 1.4 | threshold rule | `1pf|RR|WFQ-pdb|FIFO|late|none` 100 % | -118.6 | -118.1 | +0.5 | `1pc|-|WFQ-pdb|FIFO|late|none` -118.3 |
| gaming-heavy | 0.6 | UPF policy | `4pc.RR-flow|RR|WFQ-pdb|FIFO|tail|none` 32 %, `4pc.RR-flow|RR|WFQ-gbr|FIFO|tail|none` 27 %, `4pc.RR-flow|RR|WFQ-prio|FIFO|tail|none` 23 % | 0.0 | -0.0 | -0.0 | `1pc|-|SP|FIFO|tail|none` 0.0 |
| gaming-heavy | 0.8 | UPF policy | `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 55 %, `4pc.RR-flow|RR|WFQ-pdb|FIFO|tail|none` 23 %, `4pc.JSQP-flow|LQF|WFQ-prio|FIFO|tail|flow` 18 % | -10.2 | -13.1 | -3.0 | `1pc|-|WFQ-pdb|FIFO|tail|none` -0.0 |
| gaming-heavy | 1.0 | UPF policy | `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 32 %, `4pc.RR-flow|RR|SP|FIFO|tail|none` 27 %, `1pf|OHOL|SP|FIFO|late|none` 23 % | -32.6 | -44.7 | -12.2 | `1pf|RR|SP|FIFO|late|none` -21.9 |
| gaming-heavy | 1.2 | UPF policy | `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` 45 %, `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 36 %, `1pf|OHOL|SP|FIFO|late|none` 9 % | -98.1 | -100.6 | -2.5 | `1pf|RR|SP|FIFO|late|none` -86.8 |
| gaming-heavy | 1.4 | UPF policy | `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|class` 27 %, `1pf|OHOL|SP|FIFO|late|none` 23 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 23 % | -119.7 | -129.0 | -9.4 | `1pc|-|WFQ-pdb|FIFO|late|none` -118.3 |
| gaming-heavy | 0.6 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 55 %, `1pc|-|WFQ-prio|FIFO|tail|flow` 27 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 18 % | 0.0 | -0.0 | -0.0 | `1pc|-|SP|FIFO|tail|none` 0.0 |
| gaming-heavy | 0.8 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 55 %, `1pc|-|WFQ-pdb|FIFO|tail|none` 27 %, `1pc|-|WFQ-prio|FIFO|tail|flow` 18 % | -10.2 | -12.8 | -2.6 | `1pc|-|WFQ-pdb|FIFO|tail|none` -0.0 |
| gaming-heavy | 1.0 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 55 %, `1pc|-|SP|FIFO|tail|flow` 27 %, `1pc|-|WFQ-pdb|FIFO|tail|none` 18 % | -54.6 | -61.1 | -6.5 | `1pf|RR|SP|FIFO|late|none` -21.9 |
| gaming-heavy | 1.2 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 100 % | -121.5 | -108.9 | +12.6 | `1pf|RR|SP|FIFO|late|none` -86.8 |
| gaming-heavy | 1.4 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 55 %, `1pc|-|WFQ-pdb|FIFO|tail|none` 45 % | -148.2 | -145.0 | +3.2 | `1pc|-|WFQ-pdb|FIFO|late|none` -118.3 |
| gaming-heavy | 0.6 | UPF policy, in-place switching + 3-point hysteresis | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | 0.0 | 0.0 | +0.0 | `1pc|-|SP|FIFO|tail|none` 0.0 |
| gaming-heavy | 0.8 | UPF policy, in-place switching + 3-point hysteresis | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 59 %, `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 41 % | -0.2 | -3.8 | -3.6 | `1pc|-|WFQ-pdb|FIFO|tail|none` -0.0 |
| gaming-heavy | 1.0 | UPF policy, in-place switching + 3-point hysteresis | `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 100 % | -21.9 | -30.7 | -8.8 | `1pf|RR|SP|FIFO|late|none` -21.9 |
| gaming-heavy | 1.2 | UPF policy, in-place switching + 3-point hysteresis | `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 45 %, `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` 45 %, `4pc.JSQB-flow|OHOL|WFQ-prio|FIFO|late|none` 9 % | -98.1 | -109.8 | -11.7 | `1pf|RR|SP|FIFO|late|none` -86.8 |
| gaming-heavy | 1.4 | UPF policy, in-place switching + 3-point hysteresis | `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 36 %, `1pf|OHOL|SP|FIFO|late|none` 36 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 23 % | -119.4 | -133.2 | -13.8 | `1pc|-|WFQ-pdb|FIFO|late|none` -118.3 |
| gaming-heavy | 0.6 | bandit RL-UPF | `1pf|OHOL|WFQ-pdb|FIFO|late|class` 41 %, `1pf|OHOL|WFQ-pdb|FIFO|late|flow` 32 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 27 % | 0.0 | -0.0 | -0.0 | `1pc|-|SP|FIFO|tail|none` 0.0 |
| gaming-heavy | 0.8 | bandit RL-UPF | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 86 %, `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|flow` 9 %, `1pf|OHOL|WFQ-pdb|FIFO|late|class` 5 % | -0.0 | -4.6 | -4.6 | `1pc|-|WFQ-pdb|FIFO|tail|none` -0.0 |
| gaming-heavy | 1.0 | bandit RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 77 %, `1pf|OHOL|SP|FIFO|late|none` 14 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 9 % | -24.7 | -32.8 | -8.1 | `1pf|RR|SP|FIFO|late|none` -21.9 |
| gaming-heavy | 1.2 | bandit RL-UPF | `4pc.JSQP-flow|OHOL|WFQ-pdb|FIFO|late|none` 82 %, `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 18 % | -93.8 | -101.2 | -7.4 | `1pf|RR|SP|FIFO|late|none` -86.8 |
| gaming-heavy | 1.4 | bandit RL-UPF | `4pc.JSQP-flow|OHOL|WFQ-pdb|FIFO|late|none` 68 %, `4pc.JSQB-flow|LQF|SP|FIFO|late|none` 18 %, `4pc.JSQP-flow|OHOL|WFQ-prio|FIFO|late|none` 14 % | -120.2 | -119.5 | +0.7 | `1pc|-|WFQ-pdb|FIFO|late|none` -118.3 |
| gaming-heavy | 0.6 | PPO RL-UPF | `1pc|-|WFQ-prio|FIFO|tail|flow` 32 %, `1pc|-|WFQ-gbr|FIFO|tail|flow` 14 %, `1pc|-|WFQ-gbr|FIFO|late|flow` 9 % | -0.0 | -0.0 | -0.0 | `1pc|-|SP|FIFO|tail|none` 0.0 |
| gaming-heavy | 0.8 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 68 %, `4pc.JSQB-flow|RR|SP|FIFO|tail|class` 5 %, `4pc.JSQB-flow|OHOL|SP|FIFO|late|none` 5 % | -1.5 | -14.2 | -12.7 | `1pc|-|WFQ-pdb|FIFO|tail|none` -0.0 |
| gaming-heavy | 1.0 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 100 % | -52.2 | -51.9 | +0.2 | `1pf|RR|SP|FIFO|late|none` -21.9 |
| gaming-heavy | 1.2 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 91 %, `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` 9 % | -96.9 | -106.0 | -9.1 | `1pf|RR|SP|FIFO|late|none` -86.8 |
| gaming-heavy | 1.4 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 100 % | -118.4 | -118.8 | -0.4 | `1pc|-|WFQ-pdb|FIFO|late|none` -118.3 |
| gaming-heavy | 0.6 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | 0.0 | -0.0 | -0.0 | `1pc|-|SP|FIFO|tail|none` 0.0 |
| gaming-heavy | 0.8 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -0.4 | -7.9 | -7.5 | `1pc|-|WFQ-pdb|FIFO|tail|none` -0.0 |
| gaming-heavy | 1.0 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -21.9 | -30.7 | -8.8 | `1pf|RR|SP|FIFO|late|none` -21.9 |
| gaming-heavy | 1.2 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -87.2 | -77.8 | +9.4 | `1pf|RR|SP|FIFO|late|none` -86.8 |
| gaming-heavy | 1.4 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -120.5 | -114.3 | +6.2 | `1pc|-|WFQ-pdb|FIFO|late|none` -118.3 |
| gaming-heavy | 0.6 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | 0.0 | -0.0 | -0.0 | `1pc|-|SP|FIFO|tail|none` 0.0 |
| gaming-heavy | 0.8 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -0.5 | -8.6 | -8.1 | `1pc|-|WFQ-pdb|FIFO|tail|none` -0.0 |
| gaming-heavy | 1.0 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -41.8 | -48.3 | -6.5 | `1pf|RR|SP|FIFO|late|none` -21.9 |
| gaming-heavy | 1.2 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -121.5 | -108.9 | +12.6 | `1pf|RR|SP|FIFO|late|none` -86.8 |
| gaming-heavy | 1.4 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -138.6 | -136.9 | +1.7 | `1pc|-|WFQ-pdb|FIFO|late|none` -118.3 |
| video-heavy | 0.6 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | 0.0 | -0.0 | -0.0 | `1pc|-|WFQ-pdb|FIFO|tail|none` 0.0 |
| video-heavy | 0.8 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -0.1 | -0.1 | -0.1 | `1pc|-|WFQ-pdb|FIFO|late|none` -0.1 |
| video-heavy | 1.0 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -38.9 | -42.7 | -3.8 | `1pf|RR|SP|FIFO|late|none` -30.5 |
| video-heavy | 1.2 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -62.8 | -63.5 | -0.8 | `1pc|-|WFQ-pdb|FIFO|late|none` -62.8 |
| video-heavy | 1.4 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -69.1 | -70.6 | -1.5 | `1pc|-|WFQ-pdb|FIFO|late|none` -69.1 |
| video-heavy | 0.6 | threshold rule | `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 100 % | 0.0 | -0.0 | -0.0 | `1pc|-|WFQ-pdb|FIFO|tail|none` 0.0 |
| video-heavy | 0.8 | threshold rule | `1pc|-|WFQ-pdb|FIFO|late|none` 100 % | -0.1 | -0.1 | -0.1 | `1pc|-|WFQ-pdb|FIFO|late|none` -0.1 |
| video-heavy | 1.0 | threshold rule | `1pc|-|WFQ-pdb|FIFO|late|none` 64 %, `1pf|RR|WFQ-pdb|FIFO|late|none` 36 % | -39.0 | -42.7 | -3.6 | `1pf|RR|SP|FIFO|late|none` -30.5 |
| video-heavy | 1.2 | threshold rule | `1pf|RR|WFQ-pdb|FIFO|late|none` 100 % | -62.9 | -63.4 | -0.5 | `1pc|-|WFQ-pdb|FIFO|late|none` -62.8 |
| video-heavy | 1.4 | threshold rule | `1pf|RR|WFQ-pdb|FIFO|late|none` 100 % | -69.3 | -70.4 | -1.1 | `1pc|-|WFQ-pdb|FIFO|late|none` -69.1 |
| video-heavy | 0.6 | UPF policy | `4pc.RR-pkt|LQF|SP|FIFO|late|flow` 50 %, `4pc.RR-pkt|LQF|SP|FIFO|late|none` 41 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 9 % | -0.1 | -0.3 | -0.2 | `1pc|-|WFQ-pdb|FIFO|tail|none` 0.0 |
| video-heavy | 0.8 | UPF policy | `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 50 %, `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|flow` 23 %, `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|flow` 18 % | -1.2 | -6.1 | -4.9 | `1pc|-|WFQ-pdb|FIFO|late|none` -0.1 |
| video-heavy | 1.0 | UPF policy | `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 36 %, `4pc.RR-flow|RR|SP|FIFO|tail|none` 23 %, `4pc.RR-flow|OHOL|SP|FIFO|late|flow` 18 % | -40.7 | -44.4 | -3.7 | `1pf|RR|SP|FIFO|late|none` -30.5 |
| video-heavy | 1.2 | UPF policy | `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 55 %, `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|none` 18 %, `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 9 % | -71.0 | -72.0 | -1.0 | `1pc|-|WFQ-pdb|FIFO|late|none` -62.8 |
| video-heavy | 1.4 | UPF policy | `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 91 %, `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 9 % | -70.5 | -72.0 | -1.5 | `1pc|-|WFQ-pdb|FIFO|late|none` -69.1 |
| video-heavy | 0.6 | emulated PCF policy | `1pc|-|WFQ-prio|FIFO|tail|none` 82 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 18 % | -0.0 | -0.0 | -0.0 | `1pc|-|WFQ-pdb|FIFO|tail|none` 0.0 |
| video-heavy | 0.8 | emulated PCF policy | `1pc|-|WFQ-pdb|FIFO|tail|flow` 27 %, `1pc|-|WFQ-pdb|FIFO|tail|none` 27 %, `1pc|-|SP|FIFO|tail|none` 27 % | -13.1 | -12.0 | +1.1 | `1pc|-|WFQ-pdb|FIFO|late|none` -0.1 |
| video-heavy | 1.0 | emulated PCF policy | `1pc|-|SP|FIFO|tail|flow` 73 %, `1pc|-|SP|FIFO|tail|none` 27 % | -57.3 | -82.4 | -25.1 | `1pf|RR|SP|FIFO|late|none` -30.5 |
| video-heavy | 1.2 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 100 % | -93.7 | -93.5 | +0.3 | `1pc|-|WFQ-pdb|FIFO|late|none` -62.8 |
| video-heavy | 1.4 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 100 % | -95.2 | -95.2 | +0.0 | `1pc|-|WFQ-pdb|FIFO|late|none` -69.1 |
| video-heavy | 0.6 | UPF policy, in-place switching + 3-point hysteresis | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | 0.0 | -0.0 | -0.0 | `1pc|-|WFQ-pdb|FIFO|tail|none` 0.0 |
| video-heavy | 0.8 | UPF policy, in-place switching + 3-point hysteresis | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | -0.1 | -0.1 | -0.1 | `1pc|-|WFQ-pdb|FIFO|late|none` -0.1 |
| video-heavy | 1.0 | UPF policy, in-place switching + 3-point hysteresis | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 77 %, `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 14 %, `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|none` 9 % | -37.8 | -51.9 | -14.1 | `1pf|RR|SP|FIFO|late|none` -30.5 |
| video-heavy | 1.2 | UPF policy, in-place switching + 3-point hysteresis | `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 91 %, `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 9 % | -63.9 | -75.9 | -12.0 | `1pc|-|WFQ-pdb|FIFO|late|none` -62.8 |
| video-heavy | 1.4 | UPF policy, in-place switching + 3-point hysteresis | `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 100 % | -69.2 | -70.7 | -1.5 | `1pc|-|WFQ-pdb|FIFO|late|none` -69.1 |
| video-heavy | 0.6 | bandit RL-UPF | `1pf|OHOL|WFQ-pdb|FIFO|late|class` 91 %, `4pc.JSQP-pkt|OHOL|WFQ-pdb|FIFO|late|flow` 9 % | 0.0 | -0.0 | -0.0 | `1pc|-|WFQ-pdb|FIFO|tail|none` 0.0 |
| video-heavy | 0.8 | bandit RL-UPF | `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|flow` 41 %, `1pf|OHOL|WFQ-pdb|FIFO|late|class` 36 %, `1pf|LQF|WFQ-gbr|FIFO|late|class` 14 % | -0.1 | -71.4 | -71.3 | `1pc|-|WFQ-pdb|FIFO|late|none` -0.1 |
| video-heavy | 1.0 | bandit RL-UPF | `4pc.JSQB-pkt|OHOL|SP|FIFO|late|none` 73 %, `4pc.JSQP-pkt|OHOL|SP|FIFO|late|none` 18 %, `1pf|OHOL|WFQ-pdb|FIFO|late|class` 9 % | -35.9 | -46.1 | -10.2 | `1pf|RR|SP|FIFO|late|none` -30.5 |
| video-heavy | 1.2 | bandit RL-UPF | `1pc|-|WFQ-pdb|FIFO|late|none` 45 %, `4pc.JSQB-pkt|LQF|WFQ-pdb|FIFO|late|none` 32 %, `4pc.JSQB-pkt|OHOL|SP|FIFO|late|none` 14 % | -64.4 | -64.8 | -0.5 | `1pc|-|WFQ-pdb|FIFO|late|none` -62.8 |
| video-heavy | 1.4 | bandit RL-UPF | `1pc|-|WFQ-pdb|FIFO|late|none` 41 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 18 %, `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 18 % | -69.8 | -71.3 | -1.5 | `1pc|-|WFQ-pdb|FIFO|late|none` -69.1 |
| video-heavy | 0.6 | PPO RL-UPF | `4pc.RR-pkt|RR|WFQ-pdb|FIFO|late|none` 100 % | 0.0 | -0.0 | -0.0 | `1pc|-|WFQ-pdb|FIFO|tail|none` 0.0 |
| video-heavy | 0.8 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 59 %, `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|flow` 27 %, `1pc|-|WFQ-pdb|FIFO|late|none` 5 % | -0.1 | -2.5 | -2.4 | `1pc|-|WFQ-pdb|FIFO|late|none` -0.1 |
| video-heavy | 1.0 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 100 % | -38.9 | -42.7 | -3.7 | `1pf|RR|SP|FIFO|late|none` -30.5 |
| video-heavy | 1.2 | PPO RL-UPF | `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 100 % | -62.8 | -63.4 | -0.6 | `1pc|-|WFQ-pdb|FIFO|late|none` -62.8 |
| video-heavy | 1.4 | PPO RL-UPF | `4pc.RR-pkt|RR|WFQ-pdb|FIFO|late|none` 55 %, `4pc.JSQP-pkt|RR|WFQ-pdb|FIFO|late|none` 36 %, `1pf|RR|WFQ-pdb|FIFO|late|none` 9 % | -69.1 | -70.4 | -1.3 | `1pc|-|WFQ-pdb|FIFO|late|none` -69.1 |
| video-heavy | 0.6 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -0.1 | -0.3 | -0.2 | `1pc|-|WFQ-pdb|FIFO|tail|none` 0.0 |
| video-heavy | 0.8 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -12.3 | -14.3 | -2.0 | `1pc|-|WFQ-pdb|FIFO|late|none` -0.1 |
| video-heavy | 1.0 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -30.6 | -34.1 | -3.5 | `1pf|RR|SP|FIFO|late|none` -30.5 |
| video-heavy | 1.2 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -74.2 | -74.9 | -0.6 | `1pc|-|WFQ-pdb|FIFO|late|none` -62.8 |
| video-heavy | 1.4 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | -83.7 | -84.6 | -0.9 | `1pc|-|WFQ-pdb|FIFO|late|none` -69.1 |
| video-heavy | 0.6 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -0.1 | -0.3 | -0.2 | `1pc|-|WFQ-pdb|FIFO|tail|none` 0.0 |
| video-heavy | 0.8 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -12.6 | -14.9 | -2.3 | `1pc|-|WFQ-pdb|FIFO|late|none` -0.1 |
| video-heavy | 1.0 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -42.0 | -51.7 | -9.6 | `1pf|RR|SP|FIFO|late|none` -30.5 |
| video-heavy | 1.2 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -93.7 | -93.3 | +0.4 | `1pc|-|WFQ-pdb|FIFO|late|none` -62.8 |
| video-heavy | 1.4 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | -95.2 | -95.2 | +0.0 | `1pc|-|WFQ-pdb|FIFO|late|none` -69.1 |
| voice-video | 0.6 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | nan | 0.0 | +nan | `None` nan |
| voice-video | 0.8 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | nan | -0.0 | +nan | `None` nan |
| voice-video | 1.0 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | nan | -43.1 | +nan | `None` nan |
| voice-video | 1.2 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | nan | -65.1 | +nan | `None` nan |
| voice-video | 1.4 | best single safe | `1pf|OHOL|WFQ-pdb|FIFO|late|none` 100 % | nan | -75.6 | +nan | `None` nan |
| voice-video | 0.6 | threshold rule | `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 100 % | nan | 0.0 | +nan | `None` nan |
| voice-video | 0.8 | threshold rule | `1pc|-|WFQ-pdb|FIFO|late|none` 100 % | nan | -0.0 | +nan | `None` nan |
| voice-video | 1.0 | threshold rule | `1pc|-|WFQ-pdb|FIFO|late|none` 50 %, `1pf|RR|WFQ-pdb|FIFO|late|none` 50 % | nan | -45.9 | +nan | `None` nan |
| voice-video | 1.2 | threshold rule | `1pf|RR|WFQ-pdb|FIFO|late|none` 100 % | nan | -64.9 | +nan | `None` nan |
| voice-video | 1.4 | threshold rule | `1pf|RR|WFQ-pdb|FIFO|late|none` 100 % | nan | -75.0 | +nan | `None` nan |
| voice-video | 0.6 | UPF policy | `4pc.RR-flow|LQF|WFQ-pdb|FIFO|tail|flow` 36 %, `4pc.RR-flow|OHOL|WFQ-prio|FIFO|tail|class` 27 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 18 % | nan | -0.0 | +nan | `None` nan |
| voice-video | 0.8 | UPF policy | `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 55 %, `4pc.RR-pkt|OHOL|WFQ-pdb|FIFO|late|flow` 27 %, `4pc.RR-flow|OHOL|WFQ-prio|FIFO|tail|class` 9 % | nan | -1.1 | +nan | `None` nan |
| voice-video | 1.0 | UPF policy | `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 41 %, `4pc.JSQB-flow|RR|SP|FIFO|late|none` 32 %, `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none` 18 % | nan | -25.5 | +nan | `None` nan |
| voice-video | 1.2 | UPF policy | `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 55 %, `4pc.JSQB-flow|RR|SP|FIFO|late|none` 45 % | nan | -45.3 | +nan | `None` nan |
| voice-video | 1.4 | UPF policy | `4pc.RR-pkt|OHOL|SP|FIFO|late|none` 68 %, `4pc.RR-pkt|LQF|SP|FIFO|late|none` 32 % | nan | -77.7 | +nan | `None` nan |
| voice-video | 0.6 | emulated PCF policy | `1pc|-|WFQ-prio|FIFO|tail|none` 55 %, `1pc|-|WFQ-prio|FIFO|tail|flow` 27 %, `1pf|OHOL|WFQ-pdb|FIFO|late|none` 18 % | nan | -0.0 | +nan | `None` nan |
| voice-video | 0.8 | emulated PCF policy | `1pc|-|WFQ-pdb|FIFO|tail|flow` 55 %, `1pc|-|SP|FIFO|tail|none` 27 %, `1pc|-|WFQ-prio|FIFO|tail|flow` 18 % | nan | -3.4 | +nan | `None` nan |
| voice-video | 1.0 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 82 %, `1pc|-|WFQ-pdb|FIFO|tail|flow` 18 % | nan | -36.5 | +nan | `None` nan |
| voice-video | 1.2 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 100 % | nan | -66.0 | +nan | `None` nan |
| voice-video | 1.4 | emulated PCF policy | `1pc|-|SP|FIFO|tail|none` 100 % | nan | -93.9 | +nan | `None` nan |
| voice-video | 0.6 | PPO RL-UPF | `1pc|-|WFQ-gbr|FIFO|late|flow` 45 %, `1pf|RR|WFQ-gbr|FIFO|tail|flow` 41 %, `4pc.JSQP-flow|LQF|WFQ-gbr|FIFO|late|none` 5 % | nan | -0.0 | +nan | `None` nan |
| voice-video | 0.8 | PPO RL-UPF | `4pc.JSQB-flow|OHOL|SP|FIFO|late|flow` 9 %, `4pc.JSQB-flow|RR|SP|FIFO|late|none` 9 %, `4pc.JSQB-flow|OHOL|SP|FIFO|late|none` 9 % | nan | -9.0 | +nan | `None` nan |
| voice-video | 1.0 | PPO RL-UPF | `4pc.JSQB-flow|RR|SP|FIFO|late|none` 86 %, `4pc.JSQB-flow|OHOL|SP|FIFO|late|none` 14 % | nan | -20.3 | +nan | `None` nan |
| voice-video | 1.2 | PPO RL-UPF | `4pc.JSQB-flow|RR|SP|FIFO|late|none` 36 %, `4pc.RR-pkt|RR|SP|FIFO|late|none` 36 %, `4pc.JSQB-flow|OHOL|SP|FIFO|late|none` 23 % | nan | -46.4 | +nan | `None` nan |
| voice-video | 1.4 | PPO RL-UPF | `4pc.RR-pkt|RR|WFQ-pdb|FIFO|late|none` 64 %, `1pf|RR|WFQ-pdb|FIFO|late|none` 27 %, `4pc.JSQB-flow|RR|WFQ-pdb|FIFO|late|none` 5 % | nan | -75.8 | +nan | `None` nan |
| voice-video | 0.6 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | nan | -0.0 | +nan | `None` nan |
| voice-video | 0.8 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | nan | -10.7 | +nan | `None` nan |
| voice-video | 1.0 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | nan | -20.4 | +nan | `None` nan |
| voice-video | 1.2 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | nan | -44.6 | +nan | `None` nan |
| voice-video | 1.4 | DQN RL-UPF | `4pc.JSQP-flow|OHOL|SP|FIFO|late|none` 100 % | nan | -77.7 | +nan | `None` nan |
| voice-video | 0.6 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | nan | -0.0 | +nan | `None` nan |
| voice-video | 0.8 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | nan | -11.0 | +nan | `None` nan |
| voice-video | 1.0 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | nan | -28.6 | +nan | `None` nan |
| voice-video | 1.2 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | nan | -65.9 | +nan | `None` nan |
| voice-video | 1.4 | PPO RL-PCF | `1pc|-|SP|FIFO|tail|none` 100 % | nan | -93.9 | +nan | `None` nan |

## 8. Limits

- One 20-minute run per arm and distribution: only large differences count; paired per-window confidence intervals (block bootstrap) are given. Frozen policy, no online learning on the testbed; the PCF arm is emulated on the UPF with the same model and a 60-s decision interval (an assumption).
- The threshold SLAs are a stated design choice (3GPP gives packet-error targets, not penalties); the equal-weight score is reported beside the objective in every table.
- The rates are scaled along the ramp with the flow set fixed; above intensity 1.0 every flow exceeds its guarantee. The two video models are synthetic; TCP buffered is a UDP replay.
- The simulator's per-class misses matched the testbed on the smoke run (strict priority, gaming-heavy 1.0 and 1.2) within a few points, but the harness applies every setup change of the learned arms as a re-install that flushes the UPF's queues (about 500 packets each); the UPF policy switched about 65 times per hour. This cost is absent from the simulator and is the first explanation of the learned arms' deficit; the post-hoc variant with in-place switching and a 3-point hysteresis tests it.

## 9. Files

`overnight7/multi.py` (classes, traffic, mixes, objective, sweep), `train7.py` (training mixes, policy, rule), `report7.py`, `objectives7.md`, `learn7.py` (convergence), `live7.py` (testbed harness, eight classes), `summary7.py`, `driver7.sh`, `DECISIONS7.md`, `STATUS7.md`; scheduler `scripts/rl/bpfsched/pktsched_shared.h` (PS_NCLS 8); simulator `scripts/rl/pktsched/` (N classes).
