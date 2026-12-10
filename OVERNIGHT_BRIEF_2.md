OVERNIGHT BRIEF 2 (Mon 19 Oct 2026)

You are working unattended overnight on our research repo, continuing last night's run. Do not ask questions. If something is ambiguous, choose the most reasonable option, log it in overnight2/DECISIONS2.md, and continue.

NEXT STEPS, in order
 1. Step 0 below, then T0 orient.
 2. T1: one master metrics table and a corrected voice bound.
 3. T2: tuned rule baselines and stronger PCF-reach variants.
 4. T3: offline supervised selector (baseline and warm start).
 5. T4: the main job. Online RL under one-score feedback with a sim-to-real gap, logit mask, safe fallback, regret curves. Start its long runs as early as possible and let them run in the background while you do T2, T5 and T6.
 6. T5 figures, T6 paper updates.
 7. Then work through the BACKLOG in order until 08:00. Do not idle and do not stop early.

STEP 0
Create branch overnight-2026-10-19 from overnight-2026-10-18. Save this whole message verbatim as OVERNIGHT_BRIEF_2.md in the repo root and commit. Re-read OVERNIGHT_BRIEF_2.md and OVERNIGHT_BRIEF.md (run 1) from disk whenever you lose context. Commit after every task. Run 1's brief stays in force (SLA table, grid, score, policies, rules) except where this brief changes it.

RULES
- Simulator only. Never touch the live testbed.
- Never modify or delete run 1 outputs or legacy behavior. New work goes in overnight2/, results/master/, results/offline/, results/rules/, results/bounds/, results/online/, paper/.
- No invented numbers. Every number in any file must come from a results file you generated. Use \TODO{} otherwise.
- Do not write "first" or "novel" about our work. In the paper call the method "reinforcement learning with a contextual-bandit formulation".
- Stop everything and write the handoff by 08:00 Africa/Cairo (check with TZ=Africa/Cairo date).
- If a task fails 3 times, log it, skip it, move on. Never leave the repo broken. Make long jobs resumable.

1. CONTEXT
Selling point: When a 5G link fills up, the UPF's queueing setup decides which class loses, and no fixed setup is right for every traffic mix. An agent picks the setup online from UPF counters, inside a 3GPP/GSMA-based SLA, and beats the best fixed setup on a real UPF. Angle: a UPF-level agent reaches SLA scores that PCF-reachable settings cannot.
Run 1 results (recompute from files; if different, trust the files and log it): regression reproduced within 0.1 pp. Best single safe setup is 2.40 pp behind the oracle over the hard cells. Rule 1.14 and lookup 0.85 SLA-score gap, but the rule's gaming gap is negative because it starves best effort in 20 of 60 hard runs. PCF-reach is 6.72 pp behind near capacity and 49.6 pp in overload. Unmasked agent 0.66 +- 0.84 pp behind the oracle (3 of 5 seeds exact). The projection mask left raw picks unchanged and the masked agent was 0.6 pp worse. The oracle drops late in every cell and needs an aggregate class policer near 0.93 of the link. The voice bound under guaranteed-rate weights was too loose at 20 ms.
Decisions since run 1:
 a) The agent stays RL (a contextual bandit trained with PPO). Offline, with the full score table, the problem is full-information, so a supervised selector is the right offline baseline and the warm start. RL earns its place ONLINE: one-score feedback, about 360 decisions an hour, a sim-to-real gap, and the SLA limiting what may be tried. Tonight's main job tests exactly that.
 b) The shield becomes an SLA mask on the logits (pre-emptive shield): voice always; gaming only when at least one setup meets its bound; best effort never. Compute the mask from the observation (the estimate), never from the true mix. Basis: Alshiekh et al. 2018, Huang and Ontanon 2022.
 c) Judge policies on the SLA score (lambda sweep 0, 5, 20, 100) and always show gaming pp, best-effort starvation count and voice violations beside it.
 d) Label regimes by voice+gaming load against the 0.95 line (Eq. 3), not by total intensity. The main figure is the gain over the best fixed setup against voice+gaming load, one marker per cell, line at 0.95. Everything is at C = 20 Mbit/s and labeled so.
 e) Report PCF-reach in its strongest defensible form, not only with the vendor default drop-when-full.

2. TASKS
T0 Orient (20 min). Read overnight/SUMMARY.md, DECISIONS.md, CODEBASE_MAP.md, results/grid_sweep/*. Take the six open questions from SUMMARY.md, pick defaults, log them. Check scikit-learn, torch, stable-baselines3, sb3-contrib (pip install if missing; if no network, implement logit masking yourself: add a large negative number to masked logits before the softmax and use the masked distribution in the loss). Write overnight2/PLAN2.md with time estimates.

T1 Metrics and bounds (60 min).
 a) metrics.py, one definition for every number. Per (policy, cell): SLA score gap to the oracle for each lambda, gaming late-or-lost pp gap, voice violation flag, best-effort starvation flag (delivered below 5% of the link while backlogged), best-effort delivered Mbit/s. Aggregates: light, near capacity, overload, hard cells, all cells. Output results/master/master_table.md and .csv with ALL run 1 policies (oracle, best single safe, PCF-reach strict and generous, nearest neighbour, rule, strict priority, shared queue, unmasked agent, masked agent). Put agent and lookup on both metrics so the run 1 comparison (0.66 vs 0.85) is like for like.
 b) Voice bound fix. In Eq. 6 the L/R_x term uses the class's OWN maximum packet size; the 2L/C term stays 1514 B. Measure max packet size per class from the traces. Recompute the voice bound at the 20 ms budget under strict priority (Eq. 4) and WFQ for every cell. Write results/bounds/voice_bound.md: bound per cell and outer rule, and how many of the 528 setups the corrected voice check forbids per cell. Update the mask code. Keep the old check as legacy.

T2 Baselines (60 min; reuse the sweep tables, no new simulation).
 a) Rule family, tuned on the 48 training mixes (training table), then scored on the 12 grid cells. R0 existing rule. R1 strict priority below threshold theta, WFQ guaranteed-rate weights above, theta from 0.80 to 1.00 in steps of 0.01, drop late always. R2 strict priority plus the aggregate class policer on voice+gaming at phi*C (use the oracle's policer definition from run 1 outputs), phi from 0.85 to 1.00. R3 R2 with the better of strict priority and WFQ chosen by threshold. Also report each rule with parameters chosen on the grid (labeled optimistic).
 b) PCF-reach variants: strict (about 4 setups) and generous (weights emulated through GFBR), each with vendor-default drop-when-full and with drop-late default. Record the strongest defensible variant in DECISIONS2.md with the reasoning and use it as "PCF-reach" from here on.
 Verdict D1 (section 4).

T3 Offline selectors (45 min). State: the 8 numbers with the measured-style noise from run 1. Data: the training table (48 mixes x 528 x 5 seeds) with about 200 noisy states per mix. Models: kNN (run 1), MLP score regressor (predict the 528 mean scores, pick the argmax inside the SLA-feasible set), MLP classifier on the best setup, HistGradientBoosting classifier on the best setup. 5 seeds each. Evaluate on the 12 grid cells with 100 noisy states per cell, all metrics. Learning curve for 12, 24 and 48 training mixes. Save the best selector as the warm start. Verdict D2.

T4 Online RL experiments (main job, about 3 h; start long runs early).
 Spec in section 3. First a smoke test (H = 60, 2 schedules): check regret is computed on S_true, that at G0 the frozen selector has near-zero regret, and that its regret rises with the gap level. Then launch full runs. Verdicts D3 to D6. Write results/online/online_summary.md, regret curves (png and csv), decisions_to_epsilon.md, violations.md, ablations.md.

T5 Figures and tables (45 min). (i) Main figure: gain over best single safe setup against voice+gaming load, markers per policy (oracle, tuned rule, offline selector, online RL after 360 decisions, PCF-reach), line at 0.95, cells labeled. (ii) Updated regime map (3x4 grid, oracle family and gaps). (iii) Regret vs decisions, one panel per gap level. (iv) Decisions to within epsilon: UPF 528 vs masked vs PCF-reach, cold vs warm start. Scripts included and regenerable.

T6 Paper (45 min; run while T4 jobs run). Update paper/: reframe section 4 as offline selector plus online RL layer (SLA mask on logits, safe fallback, 10 s loop); section 5 with the new figures filled from results; related work with the references in section 7; threats to validity (assumed reality gap, seed-level outcomes instead of 10 s windows, switching cost not measured). Update paper/evidence_map.md. Testbed numbers stay \TODO.

3. ONLINE ENVIRONMENT SPEC (one agent, one environment)
Data: run 1 tables: grid (528 setups x 12 cells x 10 seeds) and training (528 x 48 x 5). S_sim(mix, setup, seed) is the core20 SLA score at lambda = 20 unless a lambda sweep is running.
Reality gap (an ASSUMPTION, flag it on every figure): the agent faces S_true = S_sim + gap. Levels: G0 none. G1(d): every drop-late setup loses d score points in near-capacity and overload cells, d in {0.5, 1.8} (run 1's testbed note said drop late is worth 0.5 to 1.8 points less than the simulator says; find the source file and cite it, or label it ASSUMED). G2(sigma): a Gaussian bias per (setup, regime), fixed per session, sigma in {0.5, 1.0} score points. The oracle, regret and "within epsilon" are ALWAYS computed on S_true.
Session: H decisions, one decision = one 10 s window. H = 360 (one hour) by default, also 1080. Schedule: the 12 grid cells, each held for 30 decisions (5 minutes), in a fresh random order per session. Training mixes are used only for the offline selector and warm starting.
Observation: the 8-number measured-style estimate of the current mix. Option lag=1: the first decision after a change sees the previous mix's estimate.
Action: one of 528 setups (or the PCF-reach subset), masked on the logits. Installed immediately. Switch penalty kappa subtracted from the observed reward: default 0, sensitivity 1.0 score point per switch (ASSUMED, flagged).
Feedback (bandit): r_t is S_true of the installed setup on a randomly drawn seed of the current cell. The agent never sees other setups' scores or the oracle. Running-mean reward normalization is allowed.
Safe fallback: baseline B = best single safe setup (variant: the tuned rule). If in the last 3 decisions the installed setup caused a voice violation or best-effort starvation, install B for the next 6 decisions, then resume. Log every trigger.
Methods, same environment, same H, same schedules:
 M1 frozen offline selector (no learning)
 M2 PPO cold start (MaskablePPO, 528 setups, random initialization)
 M3 PPO warm start (behavior cloning to the S_sim-oracle picks of the training mixes, then online PPO)  <- main method
 M4 M3 plus safe fallback
 M5 PCF-reach warm start (action set = T2b variant), otherwise as M3
 M6 LinUCB (disjoint, per-setup ridge on the 8 numbers, alpha in {0.1, 0.5, 1.0} chosen on a separate schedule, ridge prior fitted to the offline table)
 M7 epsilon-greedy on the offline selector's predicted scores (eps in {0.05, 0.1})
 Static references: best single safe, tuned rule, oracle.
PPO settings (adjust only if unstable, log changes): n_envs = 1 (decisions are the budget; never use parallel environments inside one agent), n_steps 30, n_epochs 4, batch 30, gamma 0 (decisions do not change the next observation; use 0.9 only in a switching-cost variant that puts the installed setup in the state). Cold start: lr 3e-4, entropy 0.01, clip 0.2. Warm start: lr 1e-4, entropy 0.001, clip 0.1. Run many independent agents in parallel processes for statistics.
Statistics: 20 random schedules x 3 learner seeds per method and gap level; mean, std, and a bootstrap 95% CI over schedules.
Metrics: cumulative regret over H decisions; average regret per regime; decisions until the 20-decision moving average of regret stays below 0.3 score points ("within epsilon"), overall and per cell; SLA violations during learning (voice violation, best-effort starvation) per 100 decisions; switches per hour; fallback triggers; mask override rate (share of greedy picks of the unmasked policy that the mask changes).
Ablations: mask on vs off (M3); warm vs cold (M2 vs M3); action set UPF 528 vs masked UPF vs PCF-reach (steps comparison); every gap level; kappa 0 vs 1.
Per-decision outcomes are seed-level outcomes of 5-minute runs, not 10 s windows. State that in the paper.

4. DECISION VERDICTS (compute mechanically, report numbers without spin)
 D1 Rule suffices offline? Best tuned rule vs best offline selector, SLA-score gap on hard cells. Within 0.3 score points: "rule suffices offline".
 D2 Offline learning adds anything? Best selector vs kNN. If the selector gap is not at least 0.2 below the kNN gap: "little".
 D3 Online value. At G1(1.8) and G2(1.0), H = 360: does M3 cut cumulative regret by at least 20% versus M1 and versus M6? Report decisions to epsilon. If not: "no online gain in simulation".
 D4 Cold-start cost. Does M2 reach epsilon within 360 and within 1080 decisions? If not: "cold start infeasible at this decision rate".
 D5 Steps vs action set. M5 vs M3: decisions to epsilon and final regret.
 D6 Mask. M3 with vs without the logit mask: violations per 100 decisions and regret. The mask claim stands only if violations fall by at least 50% at no worse regret.
 G3 from run 1 carries over, now with the T2b variants.

5. COMPUTE AND HANDOFF
Use all cores but one. Long jobs in the background (nohup), logs in overnight2/logs/, resumable shards on disk. While jobs run, work on the next independent task. At 07:30 stop starting new work and write overnight2/SUMMARY2.md: the first 20 lines are D1 to D6 with numbers and a one-line plain verdict each, then the master table, the main figure path, the three biggest problems, decisions made, and questions for Aly and Tony. Also overnight2/FILES2.md indexing every output. Mark anything built on an unvalidated step UNVALIDATED.

6. BACKLOG (when T0 to T6 are done, take these in order until 08:00; never idle)
 B1 Finer knee map: cells at voice+gaming load 0.70, 0.76, 0.82, 0.88, 0.92, 0.96, 1.00 with split 5/85/10 (best effort the rest), 10 seeds, all 528 setups (resumable shards). Plot the oracle's setup family and the gap of the best single safe setup against load. Goal: locate the knee.
 B2 Bound validation: for every (cell, setup) with strict priority or WFQ, compare the corrected analytic bounds (Eqs. 4 to 6) with the observed worst-case or 99th percentile delay of voice and gaming (log per-packet delays on a subset if not available). Report validity (bound at least observed) and tightness. Feeds the theory section.
 B3 Training-set size: build 96 and 144 training mixes (generator, sweep, table); plot selector and PPO gap vs number of mixes.
 B4 Robustness: scale gaming frame burst size and per-flow rate by plus and minus 20% and re-run the 12 cells with the oracle. Is the oracle's structure (drop late, policer, strict priority to WFQ switch) stable?
 B5 Link scale: C = 10 and 40 Mbit/s with proportional flows on the hard cells. Where does the knee move? Label as outside the main claim.
 B6 Reproducibility: README with one command per table and figure; unit tests for scorer, generator, mask and the online environment.
 B7 Paper prose: draft Related Work, SLA and Theory subsections from verified facts only.

7. REFERENCES TO ADD (references.bib; mark any field you cannot confirm as TODO-verify, never guess pages or authors)
 Keep run 1's list. Add:
 - Kerschke, Hoos, Neumann, Trautmann, "Automated algorithm selection: survey and perspectives," Evolutionary Computation, 2019 (arXiv:1811.11597).
 - Vannella, Jeong, Proutiere, "Off-policy learning for remote electrical tilt optimization," arXiv:2005.10577; Vannella, Proutiere, Jedra, Jeong, "Learning optimal antenna tilt control policies: a contextual linear bandit approach," arXiv:2201.02169 (venues TODO-verify).
 - Laroche, Trichelair, Tachet des Combes, "Safe policy improvement with baseline bootstrapping," ICML 2019.
 - Huang and Ontanon, "A closer look at invalid action masking in policy gradient algorithms," FLAIRS 35, 2022.
 - "OnSlicing: online end-to-end network slicing with reinforcement learning," ACM CoNEXT 2021 (authors TODO-verify).
 - Auer, Cesa-Bianchi, Fischer, "Finite-time analysis of the multiarmed bandit problem," Machine Learning 47, 2002, pp. 235-256; Lattimore and Szepesvari, Bandit Algorithms, Cambridge University Press, 2020.
 - Li, Chu, Langford, Schapire, LinUCB, WWW 2010 (TODO-verify); Sutton and Barto, Reinforcement Learning: An Introduction, 2nd ed. (TODO-verify).
 Use them for: offline selection (Kerschke), contextual bandits for network control and the reality gap (Vannella), baseline bootstrapping and fallback (SPIBB, OnSlicing), mask on logits (Alshiekh, Huang and Ontanon), exploration cost growing with the number of arms (Auer, Lattimore and Szepesvari).

8. KNOWN ISSUES
 - Testbed numbers disagree across notes (1.1 and 1.3 pp in the 14 Oct report; 1.9, 2.3 and 1.9 pp in a later note). Do not cite any testbed number; use \TODO.
 - The reality gap is assumed except for the drop-late discrepancy, which needs its source. Label every online figure with its gap level.
 - Online outcomes are seed-level, not 10 s windows. Switching cost is not measured.
 - The PCF-reachable set and vendor default are our definitions unless the repo already has them.
