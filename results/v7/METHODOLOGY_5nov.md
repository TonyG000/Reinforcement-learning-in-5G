# Methodology of the multi-SLA scheduler study: how every number in RESULTS_ALL_5nov.md was produced

*State at 5 Nov 2026. Tony Gerges, Ali Elaswad. This file describes the system, the traffic, the objective, the simulator, the learners, the testbed protocol and the statistics. Every design decision is logged with its date in `overnight7/DECISIONS7.md` (items 1 to 33); this file is the narrative of those decisions. Numbers are quoted only where they are part of the method (sizes, budgets, hyper-parameters); the results are in `results/v7/RESULTS_ALL_5nov.md`.*

---

## 1. The system under study

### 1.1 Testbed

A 5G core (Open5GS) deployed on Kubernetes on one host, with UERANSIM providing the gNB and the user equipments. Each user equipment has one PDU session, which gives one GTP tunnel through the UPF; 30 tunnels are provisioned and 24 to 30 are usable at any time (the harness probes them before each campaign and uses 20). All traffic of the study is downlink: a sender on the data-network side pushes packets through the UPF to the user equipments, and a meter on the receiving side timestamps every packet. Delays are measured end to end from the sender's timestamp to the meter's; all pods and the sending host share one clock.

The UPF's downlink interface carries an eBPF packet scheduler (`scripts/rl/bpfsched/pktsched.bpf.c`, control tool `psctl`). The scheduler was generalised on 20 and 21 Oct from three to eight scheduler classes (`PS_NCLS 8`), one per 5QI of the flow table. It classifies packets by tunnel (each tunnel carries one flow of one class for the whole run), queues them according to the installed configuration, and exposes per-queue counters and queued bytes (`psctl stats qlen_b`) that the learned policies read as their observation. The scheduler sees the flow classes and guaranteed rates as the SMF would install them, and measures each flow's rate from its own counters over a 30-s sliding window.

A policy controller (`overnight7/live7.py`) runs on the host next to the pods. Every decision interval it reads the scheduler's counters, builds the observation, asks the policy for a configuration, and installs it when it differs from the running one. Installation is a re-install of the scheduler's configuration, which takes 0.12 to 0.13 s and flushes every queued packet (about 500 packets at the loads of the ramp); flushed packets count as lost in the window of the install. A post-hoc variant ("upfx") changes parameters in place where the queue layout allows it. All deep RL arms use the plain re-install.

### 1.2 The configuration space: 528 scheduler configurations

A configuration is a tuple of five choices; its name is written `layout|inner|outer|FIFO|drop|bucket`.

| choice | options | meaning |
|---|---|---|
| queue layout (8) | `1pc`; `1pf`; `4pc.RR-pkt`, `4pc.RR-flow`, `4pc.JSQP-pkt`, `4pc.JSQP-flow`, `4pc.JSQB-pkt`, `4pc.JSQB-flow` | one queue per class; one queue per flow; four queues per class with round-robin, join-shortest-by-packets or join-shortest-by-bytes dispatch, assigned per packet or per flow |
| inner rule (4) | `-`, `RR`, `LQF`, `OHOL` | how the queues inside a class are served: none (only for `1pc`), round robin, longest queue first, oldest head-of-line packet first |
| outer rule (4) | `SP`, `WFQ-gbr`, `WFQ-prio`, `WFQ-pdb` | how the eight classes share the link: strict priority in 3GPP priority order, or weighted fair queueing with weights from the guaranteed rates, from the 3GPP priority levels, or from the delay budgets |
| drop rule (2) | `tail`, `late` | drop when the queue is full, or drop a packet whose queueing delay has exceeded its class's budget |
| bucket placement (3) | `none`, `flow`, `class` | a two-colour single-rate token bucket per flow or per class at the guaranteed rate (a packet that finds no tokens is dropped at enqueue), or none |

`1pc` has no inner rule, so the count is 1 × 4 × 2 × 3 = 24 for `1pc` and 7 × 3 × 4 × 2 × 3 = 504 for the other layouts, 528 in total. The vendor default is strict priority with one queue per class and tail drop (`1pc|-|SP|FIFO|tail|none`).

**PCF-reachable subset (8 configurations).** A PCF acts on the UPF through the standard interfaces (N5 to the PCF, N7 to the SMF, N4 PFCP to the UPF): it can set QoS-flow priorities, guaranteed and maximum bit rates and, through the SMF, the per-flow rate policing. In scheduler terms it can choose the outer rule (strict priority or one of the three weighted-fair weightings) and whether per-flow buckets police the guaranteed rate; it cannot change the queue layout, the inner rule or the drop rule, which are data-path implementation choices of the UPF. The PCF-reachable set is therefore `1pc|-|{SP, WFQ-gbr, WFQ-prio, WFQ-pdb}|FIFO|tail|{none, flow}`. This is the basis of every RL-PCF arm: same learner, same observation, the action restricted to these 8.

### 1.3 Traffic classes, delay budgets and SLAs

| class | 5QI | 3GPP priority level | 3GPP packet delay budget | UPF delay budget | guaranteed rate | payload | traffic model |
|---|---|---|---|---|---|---|---|
| mission-critical push-to-talk (ptt) | 65 | 7 | 75 ms | 15 ms | yes | 200 B | 50 packets/s constant |
| voice | 1 | 20 | 100 ms | 20 ms | yes | 200 B | 50 packets/s constant |
| gaming | 3 | 30 | 50 ms | 20 ms | yes | 1300 B | cloud-gaming trace replay, 60 frames/s |
| conversational video (cvideo) | 2 | 40 | 150 ms | 30 ms | yes | 1300 B | synthetic frames, 30 frames/s, lognormal sizes (sigma 0.35) |
| buffered video (bvideo) | 4 | 50 | 300 ms | 60 ms | yes | 1300 B | synthetic frames, 25 frames/s, lognormal sizes (sigma 0.50) |
| TCP buffered (tcp) | 6 | 60 | 300 ms | 60 ms | no | 1300 B | Poisson (a UDP replay; there is no TCP state anywhere in the study) |
| interactive gaming (igame) | 7 | 70 | 100 ms | 20 ms | no | 1300 B | cloud-gaming trace replay, 60 frames/s |
| best effort (be) | 9 | 90 | 300 ms | 300 ms | no | 1300 B | Poisson, fills the link |

The UPF delay budget is 20 % of the 3GPP packet delay budget (the UPF's share of the end-to-end budget), never below 20 ms, with mission-critical voice at 15 ms. A packet is "late" when its UPF queueing delay exceeds its class's budget; "late-or-lost" is the percentage of a class's packets that were late or dropped in a window.

**Threshold SLAs (the objective, fixed 21 Oct 00:15 before any policy was fitted, DECISIONS7 item 11).** A class pays its penalty in every 10-s window in which its late-or-lost percentage exceeds its threshold:

| class | threshold | penalty |
|---|---|---|
| push-to-talk | 1 % | 100 |
| voice | 1 % | 100 |
| gaming | 2 % | 50 |
| conversational video | 3 % | 30 |
| buffered video | 5 % | 20 |
| interactive gaming | 5 % | 10 |
| TCP buffered | 10 % | 5 |

The window's penalty P is the sum of the penalties paid plus 0.2 times the sum of the five non-voice QoS classes' late-or-lost percentages (a tie-breaker that gives the learner gradient inside a threshold). Best effort is unscored and has no floor. The maximum penalty is 315 (all seven thresholds broken) plus the tie-breaker. The score used in every table is P per window, lower is better; the testbed summary prints −P. A second score, "score7", is the plain equal-weight sum of the five classes' late-or-lost percentages with voice hard at 1 %; it is reported beside the objective in every testbed table so the reader can see what the threshold objective trades away.

Why thresholds: under the equal-weight sum one fixed configuration is within 3 points of the best possible configuration on average over the training mixes, so no controller is needed for that objective (`results/v7/objectives7.md`). Under threshold SLAs the same configuration is 9 points behind on average and up to 74 behind, because at overload the scheduler must choose which classes to keep inside their thresholds and that depends on which classes carry the load. 3GPP gives packet-error targets, not penalties, so the penalty values are a stated design choice.

### 1.4 Mixes, distributions, intensities

A mix is a set of flows with their classes and rates. The testbed table has 20 flows: 1 push-to-talk, 4 voice, 4 gaming, 2 conversational video, 2 buffered video, 2 TCP buffered, 2 interactive gaming, 3 best effort. A distribution gives the shares of the elastic QoS load (everything except voice and push-to-talk, which are constant-rate) among the five elastic classes. The intensity rho is the QoS offered load divided by the link rate; the elastic rates are scaled so that the mix hits the intended rho, and the guaranteed rates are the per-flow rates at rho = 1.0, so above 1.0 every flow exceeds its guarantee. Best effort fills the link to 1.1 of its rate, never below 0.1.

| distribution | gaming | conversational video | buffered video | TCP buffered | interactive gaming | flow counts | heavy flow |
|---|---|---|---|---|---|---|---|
| gaming-heavy | 50 % | 20 % | 15 % | 5 % | 10 % | table | none |
| video-heavy | 20 % | 35 % | 30 % | 10 % | 5 % | table | none |
| balanced | 30 % | 25 % | 20 % | 10 % | 15 % | table | one gaming flow at 2 × its guarantee |
| voice-video (added 21 Oct 09:26) | 15 % | 35 % | 25 % | 10 % | 15 % | 2 ptt, 6 voice, 2 gaming, 3 + 3 video, 2 tcp, 2 igame, 3 be | none |

The first three were pre-registered before any testbed run; voice-video was added after the first results because its counts differ from the table. The ramp is rho = 0.6, 0.8, 1.0, 1.2, 1.4, four minutes each, in that order, with the flow set fixed for the run. Load regimes for the threshold rule are defined on the achieved QoS load: light below 0.65, near capacity up to 1.0, overload above.

For training and generalisation the study also draws random mixes: random shares (Dirichlet), random flow counts of all eight classes with at most 24 flows, random intensity, and a heavy gaming flow (1.8 to 3 × its guarantee) in about a third of the mixes.

---

## 2. The simulator

`scripts/rl/pktsched/` is a packet-level discrete-event simulator of the eBPF scheduler: the same five stages (bucket, dispatch, queues, inner rule, outer rule), the same delay budgets and drop rules, N classes. It replays the same traffic generators as the testbed sender. Its unit tests (16) pass for the three-class and eight-class settings. Token-bucket depths follow the convention of the earlier gaming sweep: the zero-loss depth of each compliant flow at 0.8 × its guaranteed rate plus 20 %, never below the largest frame (a flaw found on 20 Oct, where flows at exactly their guarantee needed an unbounded depth, was fixed before the sweeps were run).

**Static table (21 Oct).** Each (mix, configuration) pair is simulated as one 4-minute segment and scored; 528 configurations × 15 ramp points × 2 seeds (`results/v7/sweep.jsonl`) and 528 × 120 training mixes × 1 seed (`results/v7/train_sweep.jsonl`). This table is the "labelled" data: it gives every configuration's reward on every mix.

**Sequential environment with the queue flush (4 Nov, `overnight7/fqi_env.py`).** One continuous run over a whole ramp or story; a decision every 10 s; the queue contents, the installed configuration and the buckets carry over between decisions; a configuration change flushes every queued packet, counted as a miss of its class in that window, as on the testbed. This is the environment of every simulator result from 4 Nov on (FQI, bandit evaluation, flush horizon, deep RL). It was validated against the testbed's smoke run (strict priority, gaming-heavy 1.0 and 1.2: per-class misses within a few points) and, for the switching arms, by `results/v7/sim_vs_testbed7.md`, which compares the simulator's prediction for the configurations an arm installed with the testbed's measurement window by window.

**Known differences from the testbed.** At intensity 0.8 the testbed produces more late packets than the simulator for every arm (the synthetic frame models under-represent bursts); the UPF's re-install time and the control-plane delays are not simulated (the PCF-side delay was measured at about 8 ms end to end, `results/v7/pcf_latency7.md`, and is inside one decision).

---

## 3. Baselines and reference policies

- **Fixed (best single safe).** On the 120 training mixes, a configuration is "safe" when it never breaks the voice or push-to-talk thresholds on any mix. The fixed configuration is the safe one with the best mean score over the training mixes: `1pf|OHOL|WFQ-pdb|FIFO|late|none`. It is never changed during a run.
- **Threshold rule.** For each load regime (light, near capacity, overload) the safe configuration with the best mean score on the training mixes of that regime; at run time the controller measures the achieved QoS load every 10 s and installs the regime's configuration. Light: `4pc.RR-pkt|LQF|WFQ-pdb|FIFO|late|none`; near capacity: `1pc|-|WFQ-pdb|FIFO|late|none`; overload: `1pf|RR|WFQ-pdb|FIFO|late|none`. The rule is derived from the labelled sweep: it knows the best configuration of every regime, which no online learner is told. It is the strongest fair reference and must be described as sweep-derived.
- **Strict priority (vendor default).** `1pc|-|SP|FIFO|tail|none`, reported in the simulator tables.
- **Fixed PCF-reachable configurations.** Each of the 8 PCF-reachable configurations held for the whole ramp, reported in the factorial tables; the best of them is the ceiling of any non-switching PCF policy.
- **Oracle.** The best configuration of each (mix, intensity) point from the static table; used to express simulator results as "gap to the oracle" or "excess penalty". Not realisable.
- **dm7 (full-information policy, 21 Oct).** A gradient-boosted regressor (600 iterations) of the score from the 19-number state and the 21-number one-hot configuration features, fitted on all 63,360 rows of the labelled training sweep, used as an argmax over the safe configurations every 10 s with a two-in-a-row confirmation ("UPF policy") or over the 8 PCF-reachable configurations every 60 s ("emulated PCF policy"). This was the deployed policy of the 21 Oct campaign. It is supervised regression on exhaustive labels, not reinforcement learning, and from 4 Nov it is reported only as a reference line.
- **Bandit RL (4 Nov).** The same model class trained online in the simulator by epsilon-greedy trial and error (epsilon 0.1) from the rewards of the chosen configurations only (partial feedback), refit after every rollout; 300 rollouts (20 h of traffic) for the saved policies, 1000 for the convergence study. Deployed on the testbed with the same settings as dm7. Per Tony's direction of 4 Nov 20:45 it is not a comparison target for the paper; it stays as the one-step (gamma 0) ablation if reported.
- **FQI (4 Nov).** Fitted Q-iteration with gamma 0.9 on the sequential environment, gradient-boosted Q, batches of 10 rollouts, 200-rollout cap. It did not converge for RL-UPF (40 to 100 switches per ramp) and is reported only in the simulator tables.

---

## 4. The deep RL method (the paper's method)

### 4.1 Problem statement

The UPF (or the PCF, through the UPF) chooses a scheduler configuration every 10 s from measurements it can make itself, so as to minimise the SLA penalty of the following windows. There is no labelled reward table in a real network: the controller sees only the reward of the configuration it installed, and the state includes queue contents and the installed configuration, which depend on its own history. This is a Markov decision process with non-stationary traffic, and it is learned by reinforcement learning proper (DECISIONS7 item 29, 4 Nov 15:25).

### 4.2 Environment (`overnight7/rl_env7.py`, a Gymnasium environment over the sequential simulator)

- **Episode = a story** of 4 segments of 120 s, so 8 minutes and 48 decisions. Per episode: random shares of the five elastic classes (Dirichlet with concentration 2, 2, 2, 1, 1), random flow counts (push-to-talk 0 to 2, voice 2 to 6, gaming 1 to 5, conversational video 1 to 3, buffered video 1 to 3, TCP buffered 1 to 2, interactive gaming 1 to 3, best effort 3; at most 24 flows), a heavy gaming flow (1.8 to 3 × its guarantee) in 35 % of episodes that have at least two gaming flows; guaranteed rates fixed for the episode. Per segment: a random intensity uniform in 0.5 to 1.5. The simulator runs the episode as one continuous run: queue contents, the installed configuration and the flush at every change carry over between decisions. Episodes were 12 minutes in the first version (4 Nov 16:00) and shortened to 8 to fit memory (1.2 GB per environment at 12 minutes).
- **Observation (48 numbers).** The 19 traffic features of the policy state computed from the last window's measured rates (achieved QoS load; offered load of each of the eight classes over the link rate; number of flows of each class over 8; heavy-flow flag; largest gaming flow's rate over the link rate), the installed configuration as 21 one-hot features (8 layouts, 4 inner rules, 4 outer rules, 2 drop rules, 3 bucket placements), and queued bytes per class (8 numbers in units of 100 kB).
- **Action.** RL-UPF: MultiDiscrete([8, 4, 4, 2, 3]) = layout, inner, outer, drop, bucket; for the one-queue-per-class layout the inner choice is ignored, so the 768 combinations map onto the 528 configurations. RL-PCF: MultiDiscrete([4, 2]) = outer rule and flow buckets or none, with the PCF-reachable layout fixed.
- **Reward** of a decision = 1 − P/315 for the window that follows it, where P is the window's SLA penalty (so 1 is a clean window and 0 is every threshold broken). The reward is only the training signal; every reported score is P.
- **Discount** gamma = 0.9. The flush-horizon measurement (`results/v7/flush_horizon7.md`) shows that a switch's cost is confined to its own window, so a one-step return would also be defensible; 0.9 is a conventional choice that lets the agent value the state it leaves behind (queue contents, installed configuration).
- **Held-out stories.** Eight stories drawn with a fixed seed (9901) from the same generator, never used for training; every evaluation runs the deterministic policy on them and reports the mean penalty per window and the switches per episode. The fixed configuration and the threshold rule score 35.8 and 31.5 on them (`results/v7/ppo/baselines.md`).

### 4.3 Algorithms (stable-baselines3 2.9.0, Gymnasium 1.3.0, PyTorch 2.12 on CPU)

**PPO (`overnight7/ppo7.py`).** MlpPolicy with two hidden layers of 128, factorised categorical action head; n_steps 256 per environment, batch 512, 10 epochs per update, learning rate 3e-4, GAE lambda 0.95, entropy coefficient 0.01, clip range 0.2; 4 to 8 parallel environments in subprocesses; an evaluation on the held-out stories every 8 rollouts of the vector environment (12,288 decisions at 6 environments). Budget 300,000 decisions (833 hours of simulated traffic), extended where the convergence rule is not met.

**DQN (`overnight7/dqn7.py`).** A Discrete(528) (or Discrete(8) for RL-PCF) wrapper over the same environment; MlpPolicy with two hidden layers of 256; learning rate 3e-4; replay buffer 200,000 transitions; learning starts after 2,000; batch 256; one gradient step every 4 environment steps; target network updated every 2,000 steps; epsilon-greedy exploration from 1.0 to 0.05 over the first 30 % of the 300,000-decision budget (90,000 decisions), then 0.05; 2 to 5 parallel environments. One `learn()` call for the whole budget with an evaluation callback every 12,288 decisions (a first version learned in 12k chunks, which made stable-baselines finish exploration after 3.7k decisions; found and fixed 4 Nov 21:12, all runs restarted). Checkpoints include the replay buffer, and a crash resume continues the exploration schedule and the buffer with the run's own number of environments (DECISIONS7 item 33).

**Warm-started PPO** (behaviour cloning of the bandit policy, then PPO; `overnight7/ppo_warm7.py`): tried for RL-UPF, never moved from the cloned policy, dropped.

**Seeds.** Three seeds per algorithm per agent: PPO RL-UPF, PPO RL-PCF, DQN RL-UPF, DQN RL-PCF, 12 runs, so RL-UPF and RL-PCF have equal seed counts. Training ran on the host (up to about 26 environment workers, 1 to 1.2 GB each) and on a second machine (16 cores), with results synchronised back; every trainer runs with one BLAS thread.

### 4.4 Convergence rule and extension (`overnight7/rl_extend7.py`, DECISIONS7 items 30 and 33)

A run has converged when it has at least 100,000 decisions, its exploration has finished (DQN epsilon at 0.05), and its last five held-out evaluations (60,000 decisions) lie within 2 penalty points of each other. The "decisions to converge" of a run is the first evaluation after which the curve stays within 2 points of its final level (the mean of its last five evaluations). A run that has not converged at 300,000 decisions is extended in steps of 12,288 decisions until it converges or reaches 600,000. The best checkpoint of a run is the one with the lowest held-out penalty; it is the run's candidate policy. The convergence figure (`overnight7/rl_curves7.py`) plots held-out penalty against decisions, rollouts (48 decisions) and hours of traffic (10 s per decision), one line per seed, PPO against DQN and RL-UPF against RL-PCF, with the fixed configuration and the rule as flat lines and the convergence point marked.

### 4.5 Selection of the testbed policies (`overnight7/fqi_eval7.py`, `overnight7/pick_deeprl7.py`, DECISIONS7 item 32)

Each run's best checkpoint is evaluated in the sequential simulator on the four testbed distributions' ramps (0.6 to 1.4, 4 minutes per intensity, 10-s decisions, flush on, deterministic policy), giving the "factorial" view: penalty per window by distribution and intensity. The checkpoint with the lowest mean penalty over the four distributions goes to the testbed, one per agent (UPF, PCF); the second UPF algorithm's best checkpoint is run afterwards. Only runs that are mature (a convergence verdict, or at least 100,000 decisions with exploration finished) are candidates. The ranking was fixed in `results/v7/ppo/selected.json` before the testbed runs. Held-out stories and testbed-distribution ramps do not rank the seeds identically; the ramps were chosen because they are the testbed's traffic.

### 4.6 Testbed protocol for the deep RL arms (`overnight7/live7.py`, arms `ppo:`, `dqn:`, `ppopcf:`, `dqnpcf:`)

The controller loads the stable-baselines zip, builds the 48-number observation from the scheduler's counters (the 19 traffic features from the measured rates, the installed configuration, and per-class queued bytes from `psctl stats qlen_b`), queries the deterministic policy every 10 s and installs the chosen configuration immediately (confirmation 1, because the policies were trained without a two-in-a-row rule). Everything else is identical to the 21 Oct runs: same 20 flows on 20 tunnels, same ramp, same meter, same scoring. The fixed and rule runs of 21 Oct are the comparison runs; they are not rerun, because the testbed, the traffic generators and the scoring are unchanged and the UPF pod was restarted and the tunnels re-probed before each campaign.

---

## 5. The testbed ramp protocol and scoring (all campaigns)

- **Run.** 3 s of lead-in, then five 4-minute segments at rho 0.6, 0.8, 1.0, 1.2, 1.4 of one distribution; 20 minutes plus settle. The arms of a distribution were run in a seeded random order on 21 Oct ("story"); the 4 and 5 Nov arms were run one after another.
- **Windows.** 10-s windows aligned to the run start; the first 20 s of every segment are "settle" windows and are excluded; 22 scored windows per segment, 110 per run. Per window and class: packets sent, delivered, lost, late (delay above the class's UPF budget), late-or-lost percentage, delivered and offered rate.
- **Score.** P as defined in section 1.3 from the window's per-class late-or-lost percentages; score7 beside it; a "voice-violation window" is one in which push-to-talk or voice exceeded 1 %. Installs per window are counted from the decision log.
- **Comparison.** Learned arm against fixed and against rule, paired per window (same window index of the same distribution; the runs are different runs, so pairing removes the shared ramp structure, not run-specific noise). Difference = arm's score minus the reference's score, positive when the arm is better. Block bootstrap: blocks of 3 consecutive windows, 2000 resamples, 2.5 and 97.5 percentiles. Verdict: "WINS" when both intervals exclude zero in the arm's favour and the arm has no more voice-violation windows than the rule; "TIE" when either interval covers zero; "does NOT win" otherwise.
- **Exclusions.** Any run that overlapped a tunnel outage or a machine load above about 10 from other jobs is excluded and rerun; the exclusions are listed in DECISIONS7 item 27 and in `RESULTS_ALL_5nov.md` section 6. `summary7.py` takes the latest run per arm and distribution.
- **Smoke test.** Before each campaign a 3-minute fixed run checks the pipeline end to end (install, sender, meter, analysis) and compares its per-class misses with the simulator.

---

## 6. The simulator studies, in the order they were run

1. **Static sweep and the policy question (21 Oct).** 528 configurations × 15 ramp points × 2 seeds; oracle, strict priority, best PCF-reachable, best single safe and best per regime chosen on these very points, best per distribution. Purpose: to show that the right configuration depends on which classes carry the load and that the PCF-reachable set is far from the oracle (`results/v7/multi_sweep.md`).
2. **Objective comparison (21 Oct).** The same sweep scored under the equal-weight sum, a priority-weighted sum and the threshold SLAs, to show that only the threshold objective needs a controller (`results/v7/objectives7.md`).
3. **Full-information policy and its held-out evaluation (21 Oct).** 120 training mixes, dm7 fitted, evaluated on the 15 held-out ramp points (`results/v7/train_eval.md`), and on 30 random distributions × 5 intensities (`results/v7/generalisation7.md`).
4. **Convergence of online learning on the static table (21 Oct, 4 Nov).** The dm7 model class trained by epsilon-greedy from partial feedback on the training table; performance = gap to the oracle on the ramp points; converged = within 1 point of the final level; 3 seeds; decision intervals 10, 20, 30, 60 s; 300 and 1000 rollouts (`results/v7/convergence7.md`, `interval_sensitivity7.md`).
5. **Sequential environment with the flush (4 Nov).** FQI with gamma 0.9 and 0, the bandit-trained policies, dm7, fixed and rule evaluated on continuous ramps with the flush, four testbed and 30 random distributions, excess penalty above the oracle, switches and flushed packets per ramp (`results/v7/fqi/eval7.md`, `eval7_bandit.md`).
6. **Flush horizon (4 Nov).** Forced flushes of the same configuration at fixed decisions, penalty difference by window offset, to measure how far a switch's cost reaches (`results/v7/flush_horizon7.md`).
7. **Deep RL (4 to 5 Nov).** Sections 4.2 to 4.5.

---

## 7. Measurements that support assumptions

- **PCF-to-UPF propagation delay** (`results/v7/pcf_latency7.md`): N5 request to SMF binding, median 6.4 ms, p95 8.2 ms (30 samples); PFCP session modification round trip, median 1.0 ms, p95 2.0 ms (60 samples). The stock PCF cannot add a fifth QoS flow to the sessions, so the two legs were measured on different triggers and added. Consequence: an RL-PCF decision reaches the UPF within one decision interval, so the simulator models the PCF path with zero delay and the difference between RL-UPF and RL-PCF is only the action set (and, in the 21 Oct campaign, the 60-s interval; the post-hoc "pcf10" arm removed that difference).
- **Queue flush at a re-install**: about 500 packets at ramp loads; measured on the testbed from the decision logs; modelled in the sequential simulator.
- **Flush horizon**: a switch's cost is confined to its own window (section 6, item 6).
- **Simulator against testbed**: smoke run per-class misses within a few points; the per-arm, per-intensity comparison in `results/v7/sim_vs_testbed7.md`.

---

## 8. What is labelled and what is not (for honest framing)

| item | uses the labelled sweep? | how it should be described |
|---|---|---|
| fixed configuration | yes (chosen on the training sweep) | the best single configuration from an exhaustive offline sweep |
| threshold rule | yes (best configuration per regime from the training sweep) | a sweep-derived rule, the strongest non-learning reference |
| dm7 "UPF policy" and "emulated PCF policy" (21 Oct) | yes (regression on every configuration's reward) | a full-information reference, not RL |
| bandit RL-UPF / RL-PCF | no (epsilon-greedy from the chosen configurations' rewards, in the simulator) | one-step RL, an ablation |
| FQI | no | sequential RL, did not converge for the UPF |
| PPO, DQN RL-UPF / RL-PCF | no (the environment has no reward table; stories include queue contents and history) | deep RL proper, the paper's method |
| oracle | yes (by definition) | an unreachable ceiling for simulator tables only |

---

## 9. Limits stated in the method

- One 20-minute run per arm and distribution on the testbed; the intervals are per-window within one run.
- The policies are frozen on the testbed; no online learning on the real UPF.
- The PCF arm is emulated: the learner runs on the host with the PCF's action set; the testbed has no PCF-side learner. The PCF's control-plane delay was measured and is inside one decision.
- The rates are scaled along the ramp with the flow set fixed; above intensity 1.0 every flow exceeds its guarantee. The two video models are synthetic; TCP buffered is a UDP replay.
- The threshold SLAs and their penalties are a design choice; the equal-weight score is reported beside them.
- The deep RL policies installed one configuration at the start of each testbed ramp and held it; their within-ramp switching is observed only in the simulator.
- The selected DQN RL-UPF checkpoint comes from a run whose held-out penalty was still oscillating; the seed spread is reported.

---

## 10. Reproduction

```
python3 overnight7/multi.py sweep 2 && python3 overnight7/multi.py report        # static sweep and multi_sweep.md
python3 overnight7/train7.py mixes && python3 overnight7/train7.py sweep && python3 overnight7/train7.py fit
python3 overnight7/learn7.py 300                                                  # bandit convergence
python3 overnight7/ppo7.py upf 0 6 300000 ; python3 overnight7/dqn7.py upf 0 5 300000   # deep RL (per agent, seed, envs, budget)
bash overnight7/rl_finish7.sh <tags>                                              # convergence verdicts and extensions
python3 overnight7/rl_curves7.py                                                  # convergence table and figure
EVAL_ONLY="PPO,DQN,best single safe,threshold rule,fixed PCF-reach" EVAL_TESTBED_ONLY=1 python3 overnight7/fqi_eval7.py 8
python3 overnight7/pick_deeprl7.py                                                # selected.json
python3 overnight7/live7.py run dqn:results/v7/ppo/dqn_upf_seed0_best.zip balanced 1     # one testbed ramp
python3 overnight7/summary7.py && python3 overnight7/figures7.py                  # verdicts and figures
```

Scripts: `overnight7/multi.py` (classes, traffic, mixes, objective, sweep), `train7.py` (training mixes, dm7, rule, fixed), `learn7.py` (bandit convergence), `fqi_env.py` (sequential simulator), `fqi7.py` (FQI), `rl_env7.py` (deep RL environment), `ppo7.py`, `dqn7.py`, `rl_extend7.py`, `rl_finish7.sh`, `rl_curves7.py`, `fqi_eval7.py` (factorial evaluation), `pick_deeprl7.py`, `live7.py` (testbed harness), `summary7.py`, `figures7.py`, `report_meeting7.py`, `driver7_deeprl.sh`; scheduler `scripts/rl/bpfsched/`; simulator `scripts/rl/pktsched/`.
