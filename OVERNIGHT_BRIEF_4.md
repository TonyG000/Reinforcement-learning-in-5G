OVERNIGHT BRIEF 4 (Mon 19 Oct 2026, night). Consolidated: replaces brief 3 and its patch.

You are working unattended overnight on our research repo. Do not ask questions. If something is ambiguous, choose the most reasonable option, log it in overnight4/DECISIONS4.md, and continue.

NEXT STEPS, in order (time-boxes are guides; sweeps and training run in the background)
 1. Step 0, then T0 (30 min): orient, benchmark the simulator, write overnight4/PLAN4.md.
 2. T1 (about 2.5 h): pre-register, build generators and the surrogate, run the curriculum rounds, build the test sets, train every policy on TRAINING data only, then FREEZE (git tag).
 3. T2: launch the test sweeps in the background (priority T-A, T-W, T-B). Do not wait for them.
 4. While they run, in this order: T3 route 4 (learn from heuristic logs), T4 route 1 (RL on top of the rule), T5 route 3a (switching cost and persistence), T6 oracle validation on the grid.
 5. When the sweeps finish: T7 evaluate the frozen policies (W1, W2, route 2), T8 run the route 1, 3a and 4 experiments on the frozen tables.
 6. T9 route 3b multi-class (max 150 min). Start it as soon as step 4 leaves engineering time free.
 7. T10: reports, testbed protocols, SUMMARY4. Then the BACKLOG until 07:15.
 If behind schedule, cut in this order: T9, the DQN check in T5, T-B, curriculum rounds beyond 2, 1080-decision runs.

STEP 0
Create branch overnight-2026-10-20 from overnight-2026-10-19. If it already exists (brief 3 was started), switch to it, reuse finished outputs (overnight3/, FROZEN/, results/v3/) and do not redo finished work. If a freeze tag already exists, keep it and write the new routes into FROZEN/prereg_addendum.md BEFORE reading any test result. Save this whole message verbatim as OVERNIGHT_BRIEF_4.md in the repo root and commit. After any context loss re-read it, OVERNIGHT_BRIEF_2.md and OVERNIGHT_BRIEF.md from disk. Commit after every task. Update overnight4/STATUS4.md after every task and every 30 minutes (running, done, next).

RULES
- Simulator only. Never touch the live testbed.
- Never modify or delete earlier outputs. New work goes in overnight4/, results/v4/, FROZEN/, logs/.
- No invented numbers: every number in any file comes from a results file you generated; use \TODO{} otherwise. Do not write "first" or "novel". Call the method "reinforcement learning with a contextual-bandit formulation".
- Stop starting new work at 07:15 and finish the handoff by 08:00 Africa/Cairo (check with TZ=Africa/Cairo date).
- If a task fails 3 times, log it, skip it, move on. Long jobs: resumable shards on disk, nohup, logs in overnight4/logs/. While a job runs start the next independent task; never idle.
- Briefs 1 and 2 stay in force for the SLA core20 table, the score (lambda 20, sweep 0/5/20/100), the 528 setups, regimes by achieved voice+gaming load, the measured-style 8-number state, PCF-reach definitions and simulator conventions. Read them first. Everything below is new or replaces brief 3.
- FREEZE RULE: after the tag frozen-v4, nothing about test sets, metrics, criteria, hypotheses, baselines or their hyperparameters may change. Anything tuned is tuned on training mixes or training schedules only. Deviations go in overnight4/DEVIATIONS.md with the reason and are flagged in SUMMARY4.md.

CONTEXT
Selling point: when a 5G link fills up, the UPF's queueing setup decides which class loses and no fixed setup is right for every traffic mix; learning (reinforcement learning with a contextual-bandit formulation) chooses the setup inside an SLA-based constraint set.
What the files say so far (recompute; trust the files): the tuned rule R1 matches the oracle on the 12-cell grid (0.00) but is about 4 points off on the broad training mixes. The oracle always drops late, uses strict priority below about 0.9 of the link and guaranteed-rate WFQ above. PCF-reach reaches the oracle only with a drop-late default (23.3 points behind with drop-when-full). Online PPO under assumed gaps had no gain and cold start never converged within an hour. An 8-arm learner beat a 528-arm learner. The mask was a null result. By 144 training mixes kNN and the boosted classifier are both near 0.1.
Why these four routes: in networking papers RL wins when dynamics are hard to model or policies are workload-specific with no closed form, and the robust wins are hybrids on top of a classical controller (Orca, Bao, Fugu), learning in situ (Puffer), targeting where a rule is weak (Genet) and learning from heuristics' data (Sage). RL stays in every outcome below, but a claim that RL beats a baseline is allowed only if a pre-registered criterion is met on a frozen test. If a hypothesis fails, report it with the conditions tested.

PRE-REGISTRATION
Write FROZEN/prereg.md FIRST: copy the DATA, CRITERIA, ROUTES and OUTCOME TABLE sections of this brief verbatim, plus the metrics (gap = deployable-oracle score minus policy score, in score points; paired bootstrap over mixes or schedules, 2000 resamples, 95% CI). Commit. After T1 training and tuning are done and before any test sweep result is read, tag frozen-v4 and write FROZEN/manifest.md (generator seeds, model files, hyperparameters).

DATA
 Training pools: UNIFORM = the 48 run 1 mixes plus the 144 B3 mixes (192 mixes x 528 setups x 5 seeds; build any missing table), 200 noisy states per mix. CURRICULUM (route 2) = up to 80 extra mixes in 4 rounds of 20, max 90 min: each round draws 1,000 candidates from the T-A sampler, takes the 20 with the highest surrogate-predicted rule gap plus 5 random ones, sweeps them with the training protocol, refits the surrogate. Every learner is trained twice: on UNIFORM, and on UNIFORM+CURRICULUM with sample weights proportional to the best non-learned rule's gap (clipped at 5).
 Surrogate: gradient-boosted regressor from the 8-number state to the best non-learned rule's gap to the oracle, trained on training mixes only; report its rank correlation on held-out training mixes. (Genet picks environments where the current model is far behind a rule-based baseline; here the oracle is known, so we pick mixes where the best rule is far behind the oracle.)
 Test sets (no mix within 0.05 intensity and 3 pp split of any training, curriculum or other test mix: resample; record generator seeds):
 T-A broad, 150 mixes: total intensity 0.4 to 1.4; voice share 3 to 8%; gaming share 40 to 90%; best effort the rest (at least 5%); per-flow gaming rate U[1.8, 2.6] Mbit/s against a fixed 2.2 guarantee; a heavy flow (2x to 4x its guarantee) in 20% of mixes; 2 to 12 gaming flows; calls derived from voice load. At least 40 mixes each in light, near capacity, overload.
 T-B heterogeneous, 60 mixes: as T-A plus lognormal per-flow rates (sigma 0.3), frame sizes scaled U[0.5, 2.0], on/off voice, voice packet size from {160, 200, 286} bytes.
 T-W weak-rule candidates, 100 mixes: 5,000 candidates from the T-A sampler (own seed); take the 70 with the highest surrogate-predicted gap plus 30 uniform at random.
 Slice W (definition frozen): test mixes from T-A, T-B and T-W where the best non-learned baseline's gap, measured on seeds A only, is at least 1.0 point. All policies are scored on seeds B only (this avoids selection bias). Report the prevalence of W among T-A mixes separately.
 Grid: the 12 cells of brief 1.
 SCALE RULE: benchmark runs/s in T0. A test mix costs about 5,280 runs (10 seeds, 528 setups) or about 1,200 with successive halving (1 seed on all setups, keep the top 60 plus one per structure, then 9 more seeds; mark the oracle APPROXIMATE). If the projected total for T-A, T-W, T-B and the curriculum exceeds 4.5 h, use halving; if still over, scale all sets by one factor, never below T-A 80, T-W 50, T-B 30, curriculum 40.

POLICIES AND ORACLE
 Non-learned: best single safe setup; strict priority; shared queue; PCF-reach strict and generous, each with drop-when-full and drop-late defaults; rules R0 to R3 (brief 2); R4 = R1 plus per-flow features (heavy-flow flag -> per-flow bucket; voice-share-adjusted threshold theta = a - b*voice_share), parameters grid-searched on training mixes. "Best non-learned" = best by training score, evaluated once on test.
 Learned (full table): kNN, random forest, boosted classifier, boosted regressor (argmax inside the SLA-feasible set), MLP regressor, PPO (logit mask, sharpened warm start). Hybrid and log-trained policies: routes 1 and 4.
 Oracle: per test mix sweep all setups on seeds A (5) and seeds B (5 different). Oracle-A = best setup on A; scored on B it is the deployable oracle and all gaps are against it. Policies are scored on B with 100 noisy states per mix.

CRITERIA (frozen)
 Hardness, per test set T-A and T-B, computed on seeds B over hard-regime mixes (voice+gaming load >= 0.65): H1 best single safe setup (fixed over the set) has mean gap >= 2.0; H2 best non-learned rule has mean gap >= 1.0; H3 PCF-reach generous with the drop-late default has mean gap >= 1.0; H4 at least 4 distinct oracle structures (outer rule, drop rule, bucket, queue structure) each win in >= 10% of hard-regime mixes. Meeting all four = HARD, else EASY (an EASY set cannot support a learning claim).
 W1 (full distribution): on a HARD T-A, the best learned or hybrid policy beats the best non-learned baseline by >= 0.3 points in mean hard-regime gap, CI over mixes excludes 0.
 W1-W (slice only): the same on slice W; report it as a slice result with the prevalence of W.
 W2: a decision tree of depth <= 4 distilled from the best learned policy (CART on 20,000 noisy states labelled by the policy; report depths 3, 4, 5 and size) is within 0.3 points of that policy on test mixes.
 H-G (route 2): curriculum-trained learners beat uniform-trained ones by >= 0.2 on slice W and are no worse than 0.1 on the T-A hard regime.

ROUTE 1: RL on top of the rule, in situ with a sim-to-real gap
 - Base R* = best non-learned rule. Family F = setups in the oracle set for >= 5% of training mixes, plus R*'s picks and the best single safe setup (cap 12).
 - Hybrid agent: contextual Thompson sampling over F, per-arm Bayesian ridge on the 8 numbers, prior mean from the offline selector's predicted score, prior strength tuned on training schedules. Bootstrapping: install a non-R* arm only when its posterior probability of beating R*'s arm by margin m is >= 0.9. Safe fallback: after a voice violation or best-effort starvation in the last 3 decisions install R* for 6 decisions. Comparators: no fallback; LinUCB over F; PPO warm start (brief 2 M3); frozen R*; frozen selector.
 - Online environment: brief 2 section 3 (10 s decisions, feedback only for the installed setup, seed-level outcomes from the B seeds of the frozen test tables, lag option), two schedule sources: S1 the 12 grid cells x 30 decisions, S2 12 mixes drawn at random from the pooled test mixes x 30 decisions. Gap models (ASSUMED, label every figure): G1(d) every drop-late setup loses d points in near-capacity and overload mixes, d in {0.5, 1.0, 1.8, 3.0} (find the source of the earlier note that drop late is worth 0.5 to 1.8 points less on the testbed and cite it, or label UNSOURCED); G2(sigma) Gaussian bias per (setup, regime) fixed per session, sigma in {0.5, 1.0, 2.0}. Regret is always against the oracle under the true (gapped) scores.
 - 40 schedules x 3 learner seeds per method and gap level; H = 360 (and 1080 if time allows).
 - Output: break-even map = relative regret reduction of the hybrid vs the frozen rule and vs the frozen selector against gap size (panel per gap family and schedule source); the smallest gap g* where the hybrid reaches 30% with CI excluding 0; violations per 100 decisions; fallback triggers; decisions to epsilon (20-decision moving average of regret < 0.3). The measured testbed gap (when Tony's protocol gives one) is placed on this map later.
 - H-R1: at some gap size in the declared range the hybrid cuts cumulative regret vs the frozen rule by >= 30% (CI over schedules excludes 0) with violations per 100 decisions at most 0.5 above the frozen rule's, AND at no gap its regret exceeds 1.1x the frozen rule's (do no harm).
 - Write run_online.py (simulator backend now; a TestbedBackend with install(setup), read_counters(), score_window() as documented stubs) and overnight4/live_run_checklist.md for Tony.

ROUTE 2: aim RL where the rule is weak (Genet-style)
 - Slice W, curriculum and surrogate as in DATA. Evaluate every learner on T-A (full distribution), T-B and slice W. Always show T-A beside W: a result on W alone is a slice result and must be reported as one.
 - Hypotheses: H-G and W1-W (CRITERIA).

ROUTE 3a: sequential problem with switching cost
 - If the simulator can switch setups mid-run (queues flushed or migrated), implement it (max 90 min) and measure the transient late-or-lost cost for 12 setup pairs; otherwise kappa stays a parameter.
 - MDP: state = installed setup (one-hot) + the 8-number estimate; traffic = Markov-modulated sequence of mixes from the pooled test mixes with persistence p per decision (stay with probability p, else jump to a random mix); reward per decision = true score of the installed setup on the current mix minus kappa x [switched]; 360 decisions per schedule; kappa in {0, 0.5, 1, 2, 5}; p in {0.5, 0.9, 0.98}; 50 test schedules; training schedules from training mixes.
 - Policies: greedy argmax of the frozen selector; greedy with switching penalty (one-step lookahead from the offline table and p); hysteresis rule (dwell d, margin m) tuned on training schedules only; PPO (installed setup in the state, gamma 0.95, logit mask) trained on training schedules; DQN as a check.
 - Output: map over (kappa, p) of PPO minus the best non-learned policy (paired bootstrap 95% CI over schedules).
 - H-R2: in at least one (kappa, p) cell PPO beats the best non-learned policy by >= 0.1 points per decision, CI excludes 0. Report the region either way.
 - Write overnight4/switching_cost_protocol.md for Tony (6 setup pairs, 4 switches each, late-or-lost over the 60 s after each switch, about 1 h).

ROUTE 3b: multi-class (T9; max 150 min; if the simulator cannot take it, log exactly what is missing and skip)
 - Classes: voice 5QI 1; video 5QI 2 (GBR, priority 40, 150 ms PDB, 20 ms core share, 2 Mbit/s average flows); gaming 5QI 3; best effort 5QI 9. Add a non-GBR 5QI 6 class if time remains.
 - Setups: outer rule {strict priority in 5QI priority order, WFQ guaranteed-rate, WFQ with voice strict} x drop late on/off per class x bucket {none, per-flow}: up to about 50 setups.
 - Score: -(gaming + video late-or-lost %) - lambda x BE shortfall - 100 x [voice violation].
 - T-C: 60 test mixes (intensity 0.4 to 1.4; voice 3 to 8%, video 10 to 40%, gaming 20 to 60%, best effort the rest) and 60 training mixes, same oracle protocol.
 - Non-learned: best single safe; RM1 (strict priority below a total-load threshold, WFQ above, drop late for all); RM2 (RM1 with the video-gaming order chosen by share), tuned on training.
 - H-R3: no hand rule within 1.0 point of the oracle on T-C AND the best learned policy beats the best hand rule by >= 0.3 (CI excludes 0).

ROUTE 4: learn from the heuristics' logs, then fine-tune (Sage-style)
 - Logs: for every training mix, run sessions of the heuristic policies (R0 to R4, strict priority, best single safe, PCF-reach strict, nearest neighbour); a session picks one heuristic uniformly; with probability epsilon it picks a random setup from F instead. Record (noisy state, setup, score from one random seed, propensity). Grid: epsilon in {0, 0.05, 0.2}; N logged decisions in {1k, 10k, 100k}.
 - Learners that see only the logs: filtered behavior cloning (clone actions whose score is in the top quartile per regime); doubly robust off-policy contextual bandit (boosted outcome model; policy = argmax of the estimated value inside F); the same with bootstrapping toward R* where the predicted advantage is below its uncertainty. Reference: the full-table selector (upper bound).
 - Pipeline: the best log-trained policy is the prior of the route 1 hybrid (method M5 in the online runs).
 - Output: gap vs N and epsilon on the T-A hard regime and on slice W (data-efficiency curves); the pipeline's online regret.
 - H-R4: at epsilon 0.05 and N = 10k the log-trained policy is within 0.3 points of the full-table selector on the T-A hard regime AND at least 0.3 better than the best heuristic on slice W.

T6 ORACLE VALIDATION (on the 12 grid cells, while test sweeps run)
 V1 re-run all 528 setups on 10 NEW seeds; selection bias per cell = in-sample oracle score minus the out-of-sample score of the same setup. V2 oracle as a set: setups within 0.3 points of the best or not distinguishable by a one-sided paired bootstrap at 95%; report size and structure per cell. V3 sensitivity: lambda {0, 5, 20, 100}; budgets core20 vs legacy; best-effort floor {3, 5, 10}%; voice threshold {1, 2}%; which structures win. V4 analytic cross-check: paired drop-late vs drop-when-full for every (outer rule, bucket, queue structure) per cell; the strict-priority to WFQ switch against Eq. 3 with the measured burst effect; list every cell where the oracle contradicts the theory. V5 verdict: PASS if selection bias < 0.3 points in the hard cells and the oracle set's structure agrees across seeds A and B; otherwise FLAG with numbers.

T7 EVALUATION (frozen policies, frozen tables)
 Score every policy on T-A, T-B and slice W by regime: mean gap with bootstrap 95% CI, gaming pp gap, voice violations, best-effort starvation count. Compute H1 to H4 per set, W1, W1-W, W2, H-G. Report how well the surrogate's predicted rule gap tracks the actual one on T-W.

OUTCOME TABLE (frozen)
 W1 holds on a HARD T-A -> learned-policy paper: the RL-trained selector or the route 4 pipeline is the method, the distilled tree is the deployable version.
 W1 fails, but H-R1, H-R2, H-R3, H-R4 or W1-W holds -> RL-on-top-of-the-rule paper, restricted to the conditions where it holds (gap range, (kappa, p) region, slice with its prevalence, class set).
 Nothing holds -> RL-as-discovery plus measured negative results: RL must recover the structure of the best rule without being told it (setups chosen per regime vs the rule, W2 distillation), reported with the conditions tested.
 In every case the paper states the conditions tested and never says RL beats a baseline outside a frozen criterion.

T10 REPORTS AND HANDOFF
 results/v4/summary.md: per test set the H1 to H4 values and HARD/EASY; master table by regime for every policy with CIs; W1, W1-W, W2, H-G; V1 to V5; route outputs (break-even map, (kappa, p) map, data-efficiency curves, T-C). Testbed protocols (write only, never run): overnight4/testbed_validation_protocol.md for Tony (4 cells: one light, two near the knee, one overload; 10 setups per cell = top 3 of the oracle set, tuned rule pick, best single safe, PCF-reach strict with drop-when-full, strict priority, shared queue, two random; same packets, 5 minutes each; log gaming and voice late-or-lost and best-effort delivered) plus validate_testbed.py (per cell Spearman rank correlation between simulator seed-B scores and testbed scores, and the testbed gap of the simulator's oracle); the switching-cost protocol; live_run_checklist.md; overnight4/testbed_slots.md listing every slot Tony needs with durations.
 overnight4/SUMMARY4.md: the first 30 lines are V5, H1 to H4 per set, W1, W1-W, W2, H-G, H-R1 to H-R4 with numbers and a one-line plain verdict each, then the resulting paper outcome from the OUTCOME TABLE; then the three biggest problems, deviations, and questions for Aly and Tony. Also overnight4/FILES4.md indexing every output. Mark anything built on an unvalidated step UNVALIDATED.

BACKLOG (in order, until 07:15; never idle)
 1 PPO and selector learning curves vs number of training mixes, uniform vs curriculum. 2 Route 1 at H = 1080 and with lag on. 3 T-D: real traces (data-center traces if in the repo) scaled to target loads as a distribution-shift test. 4 Unit tests for the new generators, metrics, bootstrap, online environment and hybrid. 5 README with one command per table and figure. 6 Paper: update Related Work with the references below and add only verified facts.

REFERENCES TO ADD (references.bib; mark any field you cannot confirm TODO-verify, never guess)
 Keep earlier lists. Add: Mao, Netravali, Alizadeh, "Neural adaptive video streaming with Pensieve," SIGCOMM 2017. Mao, Schwarzkopf, Venkatakrishnan, Meng, Alizadeh, "Learning scheduling algorithms for data processing clusters," SIGCOMM 2019. Xia, Zhou, Yan, Jiang, "Genet: automatic curriculum generation for learning adaptation in networking," SIGCOMM 2022, pp. 397-413. Abbasloo, Yen, Chao, "Classic meets modern: a pragmatic learning-based congestion control for the Internet," SIGCOMM 2020. Yen, Abbasloo, Chao, "Computers can learn from the heuristic designs and master Internet congestion control," SIGCOMM 2023. Yan et al., "Learning in situ: a randomized experiment in video streaming," NSDI 2020. Oboe: auto-tuning video ABR algorithms to network conditions, SIGCOMM 2018 (authors TODO-verify). Marcus et al., "Bao: making learned query optimization practical," SIGMOD 2021. Mao et al., "Park: an open platform for learning-augmented computer systems," NeurIPS 2019. Meng et al., "Interpreting deep learning-based networking systems," SIGCOMM 2020, pp. 154-171. Bastani, Pu, Solar-Lezama, "Verifiable reinforcement learning via policy extraction," NeurIPS 2018.

KNOWN ISSUES
 - Testbed numbers disagree across notes (1.1 and 1.3 pp in the 14 Oct report; 1.9, 2.3 and 1.9 pp in a later note). Do not cite any testbed number; use \TODO.
 - The reality gap is assumed except for the drop-late discrepancy, which needs its source and was measured under the 50 ms budget, not 20 ms.
 - Online outcomes are seed-level, not 10 s windows. Switching cost is not measured.
 - The PCF-reachable set, vendor default and family F are our definitions unless the repo already has them.
