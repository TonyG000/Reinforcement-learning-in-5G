# Everything done since 17 October 2026: runs, tests, results, decisions

*Tony Gerges, Ali Elaswad (AUC x UWaterloo); compiled 21 Oct 2026, 11:10 Africa/Cairo, from the summary and decision files of each run (overnight/SUMMARY.md, overnight2/SUMMARY2.md, overnight4/SUMMARY4.md, overnight6/STATUS6.md and DECISIONS6.md, overnight7/DECISIONS7.md and results/v7/). Nothing here is typed from memory; every number has a file behind it, named in each section. No commits exist for 17 Oct; the first work after that date is run 1 on 18 Oct.*

## 0. Timeline at a glance

| run | date (Cairo) | branch | where it ran | question | headline |
|---|---|---|---|---|---|
| 1 | 18 Oct 18:15 to 20:00 | overnight-2026-10-18 | simulator | Does adapting the UPF scheduler pay, and is there room for learning? (gates G1 to G5) | Adaptation pays (+2.4 gaming points for the best fixed setup over the hard cells); the learner reaches the oracle in 3 of 5 seeds; the projection mask teaches nothing. |
| 2 | 19 Oct 00:50 to 06:05 | overnight-2026-10-19 | simulator | Rules, offline selectors, online learning, mask (D1 to D6), backlog B1 to B6 | A two-threshold rule or the 8 PCF-reachable setups with a drop-late default reach the oracle on the grid; online learning shows no gain within an hour; the grid is too easy. |
| 4 | 19 Oct 19:40 to 20 Oct 07:02 | overnight-2026-10-20, tag frozen-v4 | simulator | Pre-registered routes 1 to 4 on harder, frozen test sets | Learning from heuristic logs with 5 % exploration is the best policy (1.45 points from the oracle on T-A hard); the curriculum helps every learner; the frozen rule was a weak baseline. |
| 6 | 20 Oct 13:45 to 23:05 | overnight-2026-10-20c | simulator (testbed phase never run) | Compressed testbed comparison with best effort unscored (score6) | Under score6 strict priority wins everywhere and every test set is EASY; Tony redirected the work before the testbed phase. |
| 7 | 20 Oct 23:36 to 21 Oct 10:55 | overnight-2026-10-20c | simulator and testbed | Eight classes with different SLAs, an intensity ramp, several distributions; RL-UPF vs RL-PCF vs heuristic vs fixed; convergence | Simulator: the policy is needed under threshold SLAs. Testbed, four distributions: the UPF policy wins two, ties one, loses one; the PCF-reach learner never wins. |

## 1. Run 1, 18 Oct: the grid sweep and the first gates

**Setting.** Simulator only. Three classes (voice, gaming, best effort), 528 scheduler setups (queue layout x inner rule x outer rule x drop rule x bucket placement), a 12-cell grid of traffic mixes (load 0.6 to 1.2 of the link, three voice/gaming/best-effort splits), 10 seeds per cell, 63 480 runs for the grid plus 126 960 for training and 10 580 for a side test. SLA score: minus gaming late-or-lost %, minus a penalty when best effort falls under 5 % of the link, minus 100 when voice exceeds 1 % late-or-lost (20 ms budgets for voice and gaming, the "core20" profile). Files: results/grid_sweep/, overnight/SUMMARY.md, overnight/DECISIONS.md (20 items).

**Tests and results (gates computed mechanically).**
- T1 regression against the 7 Oct testbed numbers: PASS (best single safe setup +0.75 / 2.04 / 0.51 / 0.14 / 0.00 across the five reference points, the 7 Oct one-setting-for-all +13.56, the agent +0.20; all within 0.1 of the brief).
- G1, adaptation pays: the best single safe setup is 2.40 gaming points behind the oracle over the six hard cells (overload 5.78, near capacity up to 2.28, light 0.00). PASS.
- G2, learning has room: a nearest-neighbour lookup is 1.15 gaming points behind over the hard cells; the closed-form rule is 0.63 points *ahead* on gaming but 1.14 behind on the SLA score because it starves best effort in 20 of its 60 hard-cell runs. PASS on the score, FAIL on gaming points.
- G3, UPF internals matter: the best setup a PCF can reach is 6.72 gaming points behind in the near-capacity cells and 49.6 behind in overload. PASS.
- G4, agent beats the rule: the unmasked UPF agent (PPO over 528 setups) is 0.66 ± 0.84 gaming points behind the oracle over the hard cells (score gap 0.54 ± 0.70); 3 of 5 training seeds hit the oracle exactly, 2 lose 1.3 and 2.0 points in overload. PASS on the score, FAIL on gaming points.
- G5, the SLA mask cuts violating picks: FAIL. The projection mask rewards the projected pick, so the policy never learns to avoid it (739k of 1.54M training picks violate the bound, against 33k unmasked); deployed, no pick of any agent violates the voice SLA.
- Price of the mask: masked agent 1.22 ± 0.01 points behind (stable across seeds) against 0.66 ± 0.84 unmasked.
- PCF-reach agent (8 setups): 19.1 gaming points behind over the hard cells.
- Steps to settle after a traffic jump (controller emulation): 2.0 to 2.1 decisions for every agent (the two-in-a-row minimum), never more than 4.
- Oracle structure: drop late in 12 of 12 cells; strict priority below about 0.92 of the link, guaranteed-rate weighted fair queueing above.
- Side test, one flow at 2x or 4x its guarantee: the oracle is strict priority with a queue per flow, drop late and a bucket per flow; the grid's best single safe setup is 8.4 / 10.9 points behind.
- Lambda sweep (best-effort penalty weight 0 / 5 / 20 / 100): at 0 strict priority is the oracle everywhere.
- Baselines: strict priority 0 voice violations, 24 best-effort starvations of 120 runs; shared queue 61 voice violations and 43.8 % gaming late-or-lost; the 7 Oct one-setting-for-all 27.4 points behind.

**Problems named at the time.** The rule beats the oracle on gaming by starving best effort (gates flip with the metric); the projection mask teaches nothing; two of five seeds miss in overload; four grid cells miss their target load by 3.6 to 8.7 %.

## 2. Run 2, 19 Oct: rules, offline selectors, online learning, backlog

**Setting.** Simulator only, same grid and SLA (core20, lambda 20). Files: results/master/, results/rules/, results/offline/, results/online/, results/bounds/, overnight2/SUMMARY2.md, overnight2/DECISIONS2.md (15 items), overnight2/README.md (one command per table and figure), overnight2/tests.py.

**Verdicts D1 to D6.**
- D1, a rule suffices offline: YES. The tuned rule R1 (strict priority below 0.91 of the link, guaranteed-rate weighted fair queueing above, drop late, no bucket) has a hard-cell score gap of 0.00; the best offline selector 0.00.
- D2, offline learning adds something over the lookup: YES (boosted-tree classifier 0.00 against kNN 0.58), nothing over the rule. Learning curve of the boosted classifier at 12 / 24 / 48 mixes: 0.53 / 0.93 / 0.00.
- D3, online value: NO gain in simulation. Over 360 decisions, warm-started PPO has 68 % more cumulative regret than the frozen selector at reality gap G1(1.8) and 19 % more at G2(1.0); LinUCB over 528 arms is worse still.
- D4, cold start: infeasible at this decision rate (cold PPO never reaches the tolerance within 360 decisions; 7 % of sessions within 1 080 at G1(1.8)).
- D5, action set: the 8-arm PCF-reach learner beats the 528-arm learner (cumulative regret 7.5 against 158 at no gap; 236 against 387 at G1(1.8)); on this grid the 8 PCF-reachable setups contain the oracle, so the smaller set costs nothing and explores less.
- D6, mask: null result. Violations per 100 decisions 8.12 masked against 8.14 unmasked; the warm-started policy never proposes a masked setup.
- G3 revisited: with a drop-when-full vendor default the PCF-reachable setups are 23.3 points behind the oracle in the hard cells; with a drop-late default the same 8 setups reach the oracle. The UPF angle reduces to one internal, the drop rule.
- Ablations: the safe fallback cuts best-effort starvation from 8.2 to 2.6 per 100 decisions at a regret cost of 74 points; epsilon-greedy on the selector is worse than the frozen selector at every gap.
- Corrected voice bound (T1b): with the class's own packet size the guaranteed-rate bound drops from 20 to 33 ms down to 11.5 to 17.6 ms, so no setup is forbidden by the voice check on the grid.

**Backlog.** B1 knee map: the oracle switches from strict priority to guaranteed-rate weighted fair queueing between 0.88 and 0.92 of the link; the tuned rule is within 0.06 points of the oracle at every load. B2 bound validation: Eqs. 4 to 6 valid in 96 of 96 voice and 36 of 36 gaming pairs. B3 training-set size: both selectors reach the oracle by 144 mixes. B4 robustness (per-flow rate x 0.8 and x 1.2): drop late in 24 of 24 cells; the rule stays at 0.00 in 22 of 24. B5 link scale (10 and 40 Mbit/s): the switch sits at the same place. B6 README and unit tests.

**Problems named at the time.** The grid is too easy for the question "does learning add anything" (the rule is 4.0 points off the oracle on the 48 training mixes but 0.00 on the grid); online learning shows no gain and a large sampling cost; the mask is a null result twice.

## 3. Run 4, 19 to 20 Oct: pre-registered routes on harder, frozen test sets

**Setting.** Simulator only. Pre-registration in FROZEN/prereg.md before any test sweep; trained policies, family F (12 setups), the rule R*, the surrogate and a manifest frozen at tag frozen-v4 (commit 677cd309) with nothing from the test sweeps read. Test sets T-A (150 mixes, random loads, voice share 3 to 8 %, flows off their guarantee, 20 % with a heavy flow), T-W (the slice where the rule is weak), T-B (60 mixes); oracles approximate (successive halving of seeds). Files: results/v4/ (summary.md holds every table), overnight4/SUMMARY4.md, DECISIONS4.md (23 items), DEVIATIONS.md, FILES4.md, README4.md.

**Verdict block (pre-registered criteria).**
1. V5 oracle validation: FLAG, selection bias up to 0.78 points in the overload grid cell (mean +0.15 over the hard cells).
2. T-A hardness: H1 4.45, H2 9.65, H3 3.37 pass; H4 fails (2 oracle structures with at least 10 % share) -> EASY by the letter.
3. T-B hardness: H1 5.14, H2 18.87, H3 5.74 pass; H4 fails -> EASY.
4. W1: the best learned policy (route 4 direct method, epsilon 0.05, 10 000 logged decisions) is 1.45 points behind the oracle on T-A hard against 3.37 for the best non-learned PCF-reach policy (difference +1.92, CI +1.43 to +2.43); FAIL only because T-A is EASY by H4.
5. W1 on slice W (294 mixes, 93 % of T-A): learned 0.96 against non-learned 1.81, difference +0.85 (CI +0.61 to +1.09): PASS.
6. W2 distillation of the learned policy into trees of depth 3 / 4 / 5: hard gap 5.19 / 13.18 / 10.30: FAIL.
7. H-G, curriculum against uniform training: improves 5 of 6 learners on the hard regime (for example PPO 7.00 -> 1.59 on T-A hard): PASS.
8. H-R1, route 1 hybrid (Thompson sampling over F, bootstrapped to the rule, safe fallback): at least 30 % regret reduction against the frozen rule at every synthetic reality gap on schedules S1 and S2: PASS (against a weak rule; level against the frozen selector up to G1(3.0)).
9. H-R2, route 3a switching MDP: PPO beats the best non-learned policy at switching cost p = 0.5 for kappa 0.5 to 5: PASS (PPO never switches).
10. H-R3, route 3b multi-class: NOT RUN (the simulator had three fixed class slots; this is what run 7 removed).
11. H-R4, route 4: learned from logs is 13.52 points better than the rule on W (CI 12.2 to 14.8): PASS; 11.16 behind the full-table selector on T-A hard.
12. Outcome table: an "RL on top of the rule" paper, restricted to the conditions where a route holds.
13. Surrogate: held-out Spearman 0.89 on 242 training mixes; on T-W predicted against actual rule gap Spearman 0.52.

**What held up.** Learning from heuristic logs with a little exploration is the best policy on both test sets (1.45 on T-A hard, 0.59 on T-W hard; without exploration 6.8 to 9.5 behind; more than 10 000 logs do not help). The curriculum helps every learner on the hard regime. T-W is HARD by all four criteria; the best fixed setup is 3 to 4.5 points behind the oracle on the hard regimes of both sets.

**Problems named at the time.** The frozen rule R* = R2 (strict priority plus class policer) was chosen on a curriculum selected to defeat threshold rules, so every "against the rule" pass is inflated; H4's structure definition splits ties among equivalent layouts; route 1's fallback and route 3a's PPO behave trivially. Deviations recorded in overnight4/DEVIATIONS.md (hybrid tuned on grid schedules; test sweeps started before the tag but not read; family F filled structure-first; PPO budget cut to 150 updates).

## 4. Run 6, 20 Oct: the compressed testbed comparison that was not run

**Setting.** Brief 6 asked for a compressed testbed comparison of four arms (best single safe fixed setup, dead band, UPF agent, emulated PCF agent) on 20-minute stories, scored with best effort as residual (score6: minus gaming late-or-lost %, minus 100 when voice exceeds 1 %, no best-effort floor). Files: results/v6/ (step0_rescore.md, deadband.json, family_v6.json, route4/dm_v6.pkl, pcf_ceiling.md, story_A.json, story_B.json, prereg6.md), overnight6/ (run_live6.py, analyse6.py, score6.py, deadband.py, family6.py, route4_v6.py, story6.py, pcf6.py, validate_testbed6.py, switch6.py, summary6.py, driver6.sh, DECISIONS6.md, STATUS6.md).

**What was found before the testbed (tables only, 13:45 to 13:55).**
- Under score6 strict priority with drop late beats the best guaranteed-rate setup on every one of the 242 training mixes (the knee is gone), so the dead band has no swap point; the best single safe setup is strict priority with one queue per flow, oldest head of line, drop late.
- Hardness under score6: H1 1.26 / 0.84 / 1.33 on T-A / T-W / T-B, all EASY; ties on the testbed were predicted.
- Route 4 direct method retrained under score6 (10 000 logged decisions): mean gap inside the 12-setup family 1.57 on 60 training mixes.
- PCF ceiling under score6: PCF-reach with a drop-late default within 0.34 of the oracle on T-A hard; drop-when-full 21.9 behind.
- Stories A and B picked by simulator hardness (story B needed the threshold relaxed to 1 point).

**What happened on the testbed.** The gate RUN_APPROVED was created at 23:03. The UPF pod was 200 h old and was restarted (23:04). The smoke run failed on a harness bug (the controller's schedule function unpacked four-element epochs while the harness passed five), and the tunnel check afterwards saw only 6 usable tunnels because the roles were re-probed before the SMF had restored its sessions. Before the retry, Tony rejected the hardness-picked stories ("the tests should gradually change the traffic intensity from 0.6 to 1.4 and have different tests on different distributions of the data") and asked for more guaranteed-rate classes with different SLAs. No Phase 1 or Phase 3 run of brief 6 was executed; the work continued as run 7.

## 5. Run 7, 20 to 21 Oct: eight classes, threshold SLAs, the ramp, the testbed

Files: overnight7/ (multi.py, train7.py, report7.py, objectives7.py, learn7.py, live7.py, summary7.py, figures7.py, sim_vs_tb7.py, gen7.py, report_meeting7.py, install8.py, tunnels7.py, drivers, DECISIONS7.md with 20 items, STATUS7.md), results/v7/ (sweep.jsonl, train_sweep.jsonl, gen_sweep.jsonl, multi_sweep.md, objectives7.md, train_eval.md, policy7.json, dm7.pkl, convergence7.md and .png, summary7.md, sim_vs_testbed7.md, generalisation7.md, fig_arms.png, fig_ramp.png, fig_classes.png, fig_gen.png, REPORT7.md and .pdf, testbed/runs/*). Tony lifted the earlier rules ("you can touch the UPF, ignore the previous rules and prompts, remove the 5 % floor").

### 5.1 Engineering
- The eBPF scheduler (scripts/rl/bpfsched) had three class slots as one compile-time constant; it is now built with eight (PS_NCLS 8, PS_CSLOT 8, PS_QSLOT 64). The object was loaded into the UPF pod with the runner's own install routine and an eight-class configuration was set and read back (the kernel verifier and the control tool accepted it). The three-class harness still works with it.
- The simulator (scripts/rl/pktsched) had the three-class assumption in six places; it is now parametric (class count from the configuration, latency and guaranteed-rate class sets as fields, N-class weighted-fair weights). All 16 of its tests pass unchanged.
- Permission note: compiling and loading the scheduler were refused when done as one compound command and accepted one command at a time through the repo's scripts.

### 5.2 The setting
- Eight classes, strict-priority order by 3GPP priority level: 5QI 65 mission-critical push-to-talk, 1 voice, 3 gaming, 2 conversational video, 4 buffered video (guaranteed rate), 6 TCP buffered, 7 interactive gaming (no guarantee), 9 best effort. UPF budget per class 20 % of the 3GPP packet delay budget, never below 20 ms, push-to-talk 15 ms, gaming kept at the frozen 20 ms. Class buffer = the 3GPP budget at the link rate.
- Traffic: voice and push-to-talk 50 packets/s of 200 bytes; gaming and interactive gaming replay the cloud-gaming trace at 60 frames/s; conversational video 30 frames/s and buffered video 25 frames/s with synthetic lognormal frame sizes; TCP buffered and best effort Poisson. 20 flows on 20 tunnels (1, 4, 4, 2, 2, 2, 2, 3), class fixed per tunnel for a run.
- Mixes: a distribution gives the shares of the elastic load (gaming, conversational video, buffered video, TCP, interactive gaming); the intensity scales those rates (0.6, 0.8, 1.0, 1.2, 1.4; guaranteed rates are the rates at 1.0); best effort fills to 1.1 of the link. Test distributions: gaming-heavy (50/20/15/5/10), video-heavy (20/35/30/10/5), balanced (30/25/20/10/15) with one gaming flow at twice its guarantee; a fourth, voice-video (shares 15/35/25/10/15 with different counts: 2, 6, 2, 3, 3, 2, 2, 3), added on 21 Oct morning at Tony's request.
- Bucket depths fitted on compliant flows at 0.8 of their guarantee (the first sweep had flows at exactly their guarantee, which needs an unbounded depth; it was discarded and rerun).

### 5.3 Objective: threshold SLAs (DECISIONS7 11)
Score of a window = minus the SLA penalties paid, minus 0.2 x the sum of the five QoS classes' late-or-lost % (tie-breaker). A class pays when its late-or-lost % exceeds its threshold: push-to-talk 100 at 1 %, voice 100 at 1 %, gaming 50 at 2 %, conversational video 30 at 3 %, buffered video 20 at 5 %, interactive gaming 10 at 5 %, TCP buffered 5 at 10 %. Best effort unscored, no floor. The equal-weight sum (score7) is reported beside it everywhere.

Why (results/v7/objectives7.md, 120 training mixes): under the equal-weight sum one fixed setup (weighted fair queueing with delay-budget weights, one queue per flow, drop late) is 2.9 points from the oracle on average and the per-regime rule gains nothing; under threshold SLAs the same setup is 8.9 behind on average, more than 2 behind on 32 % of mixes, up to 74 behind, and the rule does not close it. Fixed before the policy was fitted and before any testbed run.

### 5.4 Simulator: the ramp (results/v7/multi_sweep.md; 15 points x 528 setups x 2 seeds)
Mean gap to the oracle over the 15 points: strict priority with the vendor default 15.00; best PCF-reachable setup 13.01; best single safe setup chosen on these points 3.55; best fixed setup per load regime 3.54; best fixed setup per distribution 1.52. The oracle is strict priority (one queue per flow, drop late) at near-capacity and overload on gaming-heavy and balanced, and weighted fair queueing with delay-budget weights (four queues per class) on video-heavy: the right setup depends on the distribution, not on the intensity alone.

### 5.5 The policy (results/v7/train_eval.md, policy7.json)
Reinforcement learning with a contextual-bandit formulation: 120 random training mixes (random shares, random counts within 24 tunnels, intensity 0.5 to 1.5, a heavy flow in 35 %), every setup simulated on every mix (63 360 rows), a gradient-boosted regressor of the objective from the state (achieved QoS load, per-class loads and counts, heavy flag) and the setup's features, used as an argmax. UPF policy: all 528 setups, every 10 s, installed after the same proposal twice. Emulated PCF policy: the same model over the 8 PCF-reachable setups every 60 s. Threshold rule: best training setup per load regime. Best single safe: best training mean (`1pf|OHOL|WFQ-pdb|FIFO|late|none`). In-sample gap 0.33. Held-out ramp: UPF policy 4.26, PCF policy 14.02, rule 12.99, best single safe 13.85, strict priority 15.00.

### 5.5a The RL formulation, stated exactly (both learners; from overnight7/train7.py, multi.py, live7.py, learn7.py)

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

**Earlier runs used a different formulation** (runs 1, 2 and 4; three classes): state = 8 numbers (voice load, gaming load, best-effort load as fractions of the link, number of calls over 30, number of gaming flows over 8, number of best-effort flows over 6, largest gaming flow over the link, heavy flag); action = one of the same 528 setups (run 4 route 4 restricted it to a 12-setup family F; the PCF-reach agent to 8); reward = the three-class SLA score (minus gaming late-or-lost %, minus 20 x the best-effort shortfall under a 5 % floor, minus 100 when voice exceeds 1 %); learners = PPO with a behaviour-cloning warm start (runs 1, 2), LinUCB and Thompson sampling over F (run 4 route 1), a direct-method regressor trained on logged heuristic decisions with 5 % exploration (run 4 route 4, the run 4 winner).

### 5.6 Convergence (results/v7/convergence7.md and .png; Tony's request)
Online epsilon-greedy learning of the policy's own model on the training table; a rollout is one 4-minute segment on a random mix; 24 decision steps per rollout for RL-UPF (10 s), 4 for RL-PCF (60 s); 5 % observation noise, reward noise 0.5; evaluation on the held-out ramp after each refit; converged when within 1 point of the final level; three seeds.

| learner | actions | interval | rollouts to converge | steps to converge | final gap |
|---|---|---|---|---|---|
| RL-UPF | 528 | 10 s | 290 | 6 960 | 3.0 |
| RL-PCF | 8 | 60 s | 243 | 970 | 14.9 |

References without learning: threshold heuristic 13.0, best fixed 13.9, strict priority 15.0.

**Decision-interval sensitivity (results/v7/interval_sensitivity7.md; added 4 Nov at Tony's request).** Same experiment with both learners at 10, 20, 30 and 60 s (24, 12, 8, 4 decisions per 4-minute rollout), the same three seeds as the main result:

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

Reading, after checking the seeds: measured in traffic seen, both learners need about the same, 16 to 20 hours (240 to 300 rollouts), at every interval. For RL-UPF the typical plateau is 2.8 to 4.6 points at every interval; the means of 8.1 (30 s) and 7.0 (60 s) come from one seed in three that stayed near the fixed-setup level (15.4 and 13.7) while the other two sat at 3.6 to 4.6, so the difference between 30 and 60 s is seed noise, not an interval effect, and fewer decisions per rollout mainly raises the chance that a seed gets stuck. RL-PCF sits at 14.3 to 17.7 for every seed at every interval, no better than the fixed setups. All eight cells are means of three seeds, the same three as the main result; the per-seed values and the spread are in the table. The convergence criterion ("stays within 1 point of the final level") is evaluated every 5 rollouts against the mean of the last 20 %, so its rollout counts are coarse and sit late in the 300-rollout run.

### 5.7 Testbed (results/v7/summary7.md; 20-minute ramp per arm, 10-s windows, 20-s settle per segment excluded, paired block-bootstrap 95 % CIs)

| distribution | fixed | heuristic | RL-PCF | RL-UPF | RL-UPF minus fixed | minus heuristic | verdict |
|---|---|---|---|---|---|---|---|
| balanced (heavy flow) | -74.4 | -61.8 | -52.1 | -43.8 | +30.6 [+21.8, +39.3] | +18.1 [+10.2, +25.8] | UPF policy wins |
| voice-video (different counts) | -36.8 | -37.1 | -39.9 | -29.9 | +6.8 [+3.5, +11.1] | +7.2 [+3.6, +11.7] | UPF policy wins |
| gaming-heavy | -54.9 | -56.1 | -65.6 | -57.5 | -2.6 [-8.9, +3.2] | -1.4 [-8.0, +5.0] | tie |
| video-heavy | -35.4 | -35.3 | -56.6 | -39.0 | -3.6 [-6.5, -1.3] | -3.7 [-6.6, -1.3] | UPF policy loses |

No voice violation in any arm on balanced, voice-video or video-heavy; the UPF arm had 3 of 110 windows with a voice violation on gaming-heavy. The PCF-reach learner is the worst arm on every distribution.

Mechanism of the wins (balanced at intensity 1.0): the fixed setup shares the overload and pays the gaming (50), conversational video (30) and buffered video (20) penalties in most windows (gaming 11.6 %, conversational video 7.4 %, buffered video 25 % late-or-lost); the policy switches to strict priority with four queues per class and drop late, keeps gaming at 0.1 %, conversational video 0.5 %, buffered video 2.6 % and the heavy flow at 1.9 % (against 21.5 %), and pushes the overload onto interactive gaming (74 %) and TCP (34 %), whose penalties are 10 and 5. The gain is steady inside each overloaded segment (first 60 s after a step +34 / +54 / +51, rest of segment +56 / +46 / +54 at 1.0 / 1.2 / 1.4): structural, not a fast-reaction effect.

Mechanism of the tie and the loss (results/v7/sim_vs_testbed7.md): the fixed and rule arms score within about a point of what the simulator promised; the learned arms score 3 to 12 points worse than the simulator promised for the setups they installed, and they switched about 65 times per hour with every switch applied as a re-install that flushes the UPF's queues (about 500 packets each; 11 646 / 12 961 / 12 385 packets lost at switches on gaming-heavy / video-heavy / balanced against 2 772 / 1 627 / 6 359 for the rule). The policy also hopped between near-tied setups instead of settling on the simulator's own oracle.

Post-hoc variant (labelled exploratory; in-place changes when no class loses queues, switch only for a predicted gain of at least 3 points): balanced +30.84 [+22.30, +39.28] (same win), gaming-heavy -0.62 [-8.25, +6.98] (tie), video-heavy -4.34 [-11.46, +0.43] (no win); 0 to 1 re-installs per run instead of 20 to 22. Fewer switches did not change the verdicts, so on gaming-heavy and video-heavy the deficit is the policy's choices, not only the switching loss.

### 5.8 Generalisation over distributions (results/v7/generalisation7.md, fig_gen.png; 30 random distributions with random shares and random counts, 150 held-out ramp points, one seed)

| group | points | UPF policy | PCF-reach policy | threshold rule | best single safe | strict priority |
|---|---|---|---|---|---|---|
| all | 150 | 7.44 | 19.21 | 13.26 | 12.54 | 22.41 |
| light | 24 | 1.34 | 1.37 | 0.01 | 0.01 | 1.07 |
| near capacity | 54 | 7.75 | 12.75 | 10.03 | 10.03 | 14.46 |
| overload | 72 | 9.24 | 30.00 | 20.09 | 18.59 | 35.49 |
| with a heavy flow | 50 | 12.43 | 24.96 | 14.98 | 13.96 | 30.23 |
| without | 100 | 4.94 | 16.33 | 12.39 | 11.82 | 18.50 |

The policy is more than 2 points better than the best fixed setup on 41 of 150 points and more than 2 worse on 25; per distribution it beats the fixed setup on 18 of 30.

### 5.9 Testbed incidents recorded (DECISIONS7 12 to 14)
Roles file re-probed too early after the UPF restart (6 usable tunnels; re-probed: 24, tunnels 10 and 19 dead as always); PCF arm's first run discarded after 3 minutes for a window-length bug (60-s decisions compared with half the interval instead of the 30-s window) and the story restarted; an unrelated job of the same account held the load gate from 01:03 to 01:26 (no run was made under that load; Tony stopped it); the UPF pod has been up since 20 Oct 23:04 and should be restarted before the next campaign.

## 6. Reading across the five runs

- **What stands in every run:** drop late beats drop when full everywhere; which outer rule wins depends on the traffic (strict priority at light and moderate load or when the mix needs a victim class, weighted fair queueing with delay-budget weights when the load must be shared); a PCF that can only set a few knobs and leaves the drop rule at the vendor default is far behind; a PCF-reach learner never beats the UPF learner where the winning setup is outside its reach (runs 1, 7), and only matches it where the 8 setups contain the oracle (run 2).
- **Whether learning is needed depends on the objective and the traffic family:** on the three-class grid with a best-effort floor a two-threshold rule reaches the oracle (run 2); on harder random mixes the best fixed setup is 3 to 4.5 points behind and learning from logs recovers most of it (run 4); with best effort unscored strict priority wins everywhere and nothing is hard (run 6); with eight classes and threshold SLAs the right setup follows the distribution, which a load rule cannot capture, and the learned policy wins in the simulator by 5 to 10 points on average (run 7).
- **The testbed agrees with the simulator for fixed setups within about a point and disagrees for the learned arms** (run 7, section 5.7): the two confirmed costs are the re-install queue flush and the policy's hopping between near-tied setups. Two of four distributions show a clear, mechanistically explained win; one tie; one loss.
- **Online learning on the UPF within an hour has not shown a gain anywhere** (run 2 D3/D4; run 4 route 1 only against a weak rule); the deployable method is a policy trained in the simulator (from full tables or from heuristic logs with a little exploration) and frozen.
- **Null results to state, not hide:** the projection mask (runs 1, 2), tree distillation of the policy (run 4 W2), the switching MDP's PPO that never switches (run 4), the in-place switching variant (run 7).

## 7. Open questions for the meeting
1. Objective for the paper: threshold SLAs with stated penalties (run 7) or the equal-weight sum? The paper's claim about learning depends on it (section 5.3).
2. How to present the 2 wins / 1 tie / 1 loss on the testbed: as the main result with the switching-loss and transfer mechanisms, or run more distributions (each costs 1.6 h of testbed time; the simulator says 18 of 30 random distributions favour the policy)?
3. Should the deployed controller apply changes in place and with hysteresis (the post-hoc variant) as the method, with the pre-registered arm reported as the ablation?
4. Which earlier results survive the move to eight classes: the knee map, the bound validation and the log-trained policy were all three-class; the eight-class simulator can rerun them if the paper keeps them.

## 8. Where everything is
- Branches: overnight-2026-10-18 (run 1), overnight-2026-10-19 (run 2), overnight-2026-10-20 with tag frozen-v4 (run 4), overnight-2026-10-20c (runs 6 and 7; head 5bc1fd05 at the time of writing). 92 commits since 18 Oct 18:16.
- Briefs saved verbatim: OVERNIGHT_BRIEF.md, OVERNIGHT_BRIEF_2.md, OVERNIGHT_BRIEF_4.md (brief 6 in results/v6/prereg6.md).
- Summaries: overnight/SUMMARY.md, overnight2/SUMMARY2.md, overnight4/SUMMARY4.md (+ SUMMARY4_body.md), overnight6/STATUS6.md, results/v7/REPORT7.pdf (the meeting note, 27 pages).
- Decision logs: overnight/DECISIONS.md (20), overnight2/DECISIONS2.md (15), overnight4/DECISIONS4.md (23) and DEVIATIONS.md, overnight6/DECISIONS6.md (10), overnight7/DECISIONS7.md (20).
- Paper: paper/main.tex, main.pdf (filled through run 4; run 7 not yet written in).
