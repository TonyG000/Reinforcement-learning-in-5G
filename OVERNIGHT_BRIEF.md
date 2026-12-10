OVERNIGHT BRIEF (Sun 18 Oct 2026)

You are working unattended overnight on our research repo. Do not ask questions. If something is ambiguous, choose the most reasonable option, log it in overnight/DECISIONS.md, and continue.

STEP 0. Save this whole message verbatim as OVERNIGHT_BRIEF.md in the repo root, create branch overnight-2026-10-18, commit. Re-read OVERNIGHT_BRIEF.md from disk whenever you lose context. Commit after every task.

RULES
- Simulator only. Never run, modify, or touch the live UPF testbed.
- Never modify or delete existing results, reports, or legacy behavior. New work goes in overnight/, results/grid_sweep/, paper/.
- No invented numbers. Every number in any file must come from a results file you generated. Use \TODO{} otherwise.
- Do not write "first" or "novel" about our work.
- Write the handoff and stop by 07:00 Africa/Cairo (UTC+3). Check the clock with date.
- If a task fails 3 times, log the error in DECISIONS.md, skip it, move on. Never leave the repo broken.

1. MISSION
We are writing a paper for IEEE/IFIP NOMS 2027 (deadline 9 Nov 2026) with Prof. Noura Limam (Waterloo). Tonight's job: produce the evidence that decides which version of the paper we write, plus a paper skeleton. One table (T3) decides most of it and does not exist yet. We bring it to the weekly meeting on Wed 21 Oct.

2. NARRATIVE
Selling point: When a 5G link fills up, the UPF's queueing setup decides which class loses, and no fixed setup is right for every traffic mix. An agent picks the setup online from UPF counters, inside an SLA built from 3GPP and GSMA classes, and beats the best fixed setup on a real UPF.
Angle: a UPF-level agent reaches SLA scores that the standard PCF interface (5QI, GFBR, MFBR, ARP) cannot, and masking SLA-violating setups makes it cheap to train. The PCF appears only as a restricted action set ("PCF-reach"), not as a separate system.
Positioning: learned scheduler selection is not new (Comsa et al., TNSM 2018, in the RAN; Song et al., ToN 2022, bandits over schedulers), nor are shields or constrained RL in networks. What we can earn with data: learning the whole UPF queueing configuration (528 setups) under a 3GPP-grounded SLA with analytic delay bounds as the mask, a real-UPF test, and a measured comparison with what the PCF can reach.
Claims and kill criteria:
 C1 No fixed setup is right across traffic. Dead if the best single safe setup is within 0.3 pp of the oracle in near-capacity and overload cells.
 C2 The agent beats the best fixed setup, the closed-form rule, and nearest-neighbour lookup. Dead if the rule or lookup is within 0.3 pp of the agent; then the paper becomes the regime analysis plus the rule, and the agent moves to a follow-up.
 C3 UPF internals matter. Dead if PCF-reach setups are within 0.5 pp of the oracle near capacity; then the paper becomes per-mix choice of 3GPP-visible knobs.
 C4 (supporting) The SLA mask cuts SLA-violating training picks and speeds convergence. Report the shield override rate.
Not claimed: a general theory of all 528 setups, an operator-published 5G SLA, a PCF agent, delay-critical GBR classes, anything on the radio side.

3. SLA (single source of truth)
Class        | 5QI | Prio | Budget for N3 + UPF   | Target                         | Role
Voice        | 1   | 20   | 20 ms (of 100 ms PDB) | at most 1% late-or-lost        | hard: mask and flag
Gaming       | 3   | 30   | 20 ms (of 50 ms PDB)  | minimize late-or-lost          | objective; masked only when some setup can meet the bound
Best effort  | 9   | 90   | not scored            | at least 5% of link while backlogged | reward penalty lambda, never masked
Late-or-lost = dropped, undelivered, or delay above the budget. Link C = 20 Mbit/s, L = 1514 B.
Sources: 3GPP TS 23.501 Table 5.7.4-1 notes (static core-network PDB of 20 ms for 5QI 1 and 3: the delay between the UPF at N6 and the 5G-AN) and clause 5.7.3.4 (PDB is soft; 98% of packets within PDB for GBR flows not exceeding GFBR; that 98% is end-to-end, our 1% voice bound is a stricter choice of ours); GSMA NG.116 v10.0 (slice QoS attribute). AT&T Switched Ethernet SLA (Sept 2025: real time 5 ms, interactive 13 ms within a region) only as a sanity check that 20 ms is realistic. Vodafone SuperMobile (15 Mbps minimum) as precedent for a floor.
Profiles: core20 (primary): thresholds 20 ms for voice and gaming; drop-late uses the same. legacy: 100 ms voice, 50 ms gaming. In both, WFQ delay-budget weights stay 1/100 : 1/50 : 1/300.
Score per (setup, mix, seed), percentage points throughout:
 score = - gaming_late_or_lost_pct - lambda * max(0, 1 - BE_delivered / (0.05 * C)) - 100 * [voice_late_or_lost_pct > 1]
 default lambda = 20; sweep {0, 5, 20, 100}. The old score (-(voice+gaming misses) - 20 per gate failure + 0.4 * BE delivered fraction) stays available as legacy_score.

4. EXPERIMENT DESIGN
Grid (12 points): total intensity rho in {0.6, 0.8, 1.0, 1.2} (offered load / link) crossed with byte split voice/gaming/BE in {5/55/40, 5/75/20, 5/85/10}. Voice+gaming load per cell:
 5/55/40: 0.36 0.48 0.60 0.72
 5/75/20: 0.48 0.64 0.80 0.96
 5/85/10: 0.54 0.72 0.90 1.08
Regimes by voice+gaming load: light < 0.65 (6 cells), near capacity 0.65 to 0.95 (4 cells), overload > 0.95 (2 cells, past Eq. 3: lambda_g <= 0.95C - lambda_v). "Hard cells" = near capacity + overload (6 cells).
Derive counts, do not set them: calls = round(voice_load*C / 0.128 Mbit/s); gaming flows = round(gaming_load*C / 2.2 Mbit/s), each flow scaled to 2.2 Mbit/s average; best effort gets the rest through the existing generator. Report achieved loads.
Training distribution: 48 mixes sampled uniformly: rho in [0.4, 1.4], voice share [3%, 8%], gaming share [40%, 90%], best effort the remainder (resample if under 5%). Exclude any mix within 0.05 of a grid rho and 3 pp of its split. Same 8-number state as the current agent (measured-style estimates), same 528 actions. Keep the "one flow above its guarantee" case as a separate side test, outside the grid.
Policies, all scored with the same score and seeds:
 oracle; best single safe (best average score over the 12 points with no voice violation); PCF-reach strict (only what GFBR, MFBR, 5QI, ARP can set: outer rule in {strict priority via GFBR=0, WFQ guaranteed-rate weights} x bucket in {none, per-flow}, all else at vendor default; about 4 setups); PCF-reach generous (PCF can emulate other weight formulas via GFBR values: any outer rule x bucket in {none, per-flow}); nearest-neighbour lookup over the training mixes using the agent's state; closed-form rule (strict priority if lambda_v + lambda_g <= 0.95C, else WFQ guaranteed-rate weights; always drop late; 1 queue per class; per-flow bucket); strict priority; shared queue.
If the repo already defines the PCF-reachable set or vendor default, use that; otherwise default = 1 queue per class, drop when full.

5. TASKS, in order
T0 Orient (30 min). Write overnight/CODEBASE_MAP.md: simulator entry points, the 528-setup enumeration, scoring/reward code, shield/gate code, agent training script, controller loop, existing results and reports (read the 7 and 14 Oct reports and the meeting transcript if present). Benchmark simulator speed (runs/s/core); write time estimates for T3 to T6 in overnight/PLAN.md. Check cores, RAM, stable-baselines3, sb3-contrib.
T1 SLA scorer (45 min). One module (sla.py) with profiles core20 and legacy, the score above, lambda as a parameter, used by every policy. Regression test: under legacy with legacy_score on the OLD 12 test mixes, reproduce: best single safe +0.75 pp above the oracle on average (near capacity 2.04, overload 0.5, heavy flow 0.1, light 0); 7 Oct one-setting-for-all +13.6 pp; stored agent picks +0.20 pp. If you cannot match within 0.1 pp after 3 attempts, label every later result UNVALIDATED in SUMMARY.md and continue.
T2 Generator (45 min). Grid and training sampler as in section 4. Checks: achieved loads within 3% of target; grid points absent from training. Save data/grid_core20.json and print the derived table (calls, gaming flows, best-effort load per cell).
T3 Grid sweep (MUST FINISH, up to 2.5 h). All 528 setups x 12 grid points x 10 traffic seeds under core20. If the projected time exceeds 3 h, run seeds 1 to 5 first, write the outputs, then add seeds 6 to 10 in the background and refresh. If per-packet delays are logged, rescore the same raw runs under legacy. Save raw per-run CSVs in results/grid_sweep/. Produce:
 a) gap_table.md: rows = the policies in section 4; columns = light, near capacity, overload, average; values = gaming late-or-lost pp above the oracle, plus score gap, voice violations, best-effort starvation count.
 b) regime_map (png + csv): 3x4 grid; each cell shows the oracle's setup (outer rule, drop rule, queue structure) and the gap of best single safe, PCF-reach strict, rule, nearest neighbour. Include the script.
 c) lambda_sweep.md: how the oracle's pick and the best-single-safe gap change with lambda in {0, 5, 20, 100}, at the two overload cells and overall.
 d) eq3_check.md: per cell, is strict priority the oracle's outer rule below 0.95 and WFQ above?
 e) Gate verdicts G1 to G3 (section 6).
 Write the headline numbers to overnight/SUMMARY.md immediately, before T4.
T4 Training table (2 to 3 h, background; skip if G1 or G2 says stop). 48 training mixes x 528 setups x 5 seeds under core20: the mean-score table the reward reads, plus per-mix oracle. Use 3 seeds first if time is short.
T5 Agents (about 3 h). Same PPO as the current agent: stable-baselines3 PPO, MLP policy, 16 envs x 32 steps per update, batch 256, 8 epochs, lr 5e-4, entropy 0.01, gamma 1, 3000 updates (about 1.5M picks). One step = draw a training mix, observe the 8-number state, pick one setup, receive reward = (mean score of the pick) - (mean score of the best setup on that mix), at most 0. It is a contextual bandit. Three agents, 5 seeds each (3 seeds and 1500 updates if time is short):
 (1) PCF-reach: action mask limited to the PCF-reach generous set.
 (2) UPF unmasked: all 528, SLA only through the reward.
 (3) UPF masked: SLA mask at train and deploy time. Adapt the existing shield: voice always (Eq. 4 for strict priority, Eq. 6 for WFQ, at the 20 ms budget); gaming (Eq. 5 or Eq. 6) only when at least one setup meets the bound, otherwise the gaming term stays in the reward; best effort never masked.
 Equations (14 Oct report, section 5): Eq. 4: D_v(SP) <= (b_v + L)/C. Eq. 5: D_g(SP) <= (b_v + b_g(C - lambda_v) + L)/(C - lambda_v). Eq. 6: D_x(WFQ) <= b_x(R_x)/R_x + L/R_x + 2L/C, valid while lambda_x <= R_x, with R_x = w_x * C. Bursts b come from the traces. Use sb3-contrib MaskablePPO if installed, else a masking wrapper. Log per update: mean reward, entropy, picks that violate the voice or gaming bound, mask override rate.
T6 Agent evaluation (1 h). Greedy picks on the 12 grid points with measured-style state estimates. Per agent, mean and std over seeds: (i) updates and picks to plateau (first update after which the 50-update moving average of mean reward stays within 0.1 pp of its final value); (ii) training picks that violated the SLA; (iii) decision steps to settle after a traffic jump (emulate the controller: a decision every 10 s from a noisy estimate, install only after the same proposal twice in a row; start from the best setup of one grid point, jump to each other point, count steps until the installed setup equals the final stable pick); (iv) final gap to the oracle per regime. Also the deployment override rate: fraction of unmasked greedy picks the mask would change. Write agent_comparison.md.
T7 Paper skeleton (while jobs run, up to 1.5 h). See section 8.

6. GATES (compute mechanically; report the numbers in SUMMARY.md without spin)
 G1 Adaptation pays: best single safe gap >= 0.5 pp averaged over the hard cells. If not, skip T4 to T6, write the "no room for adaptation" report with the table, do T7.
 G2 Learning has room: closed-form rule gap >= 0.3 pp AND nearest-neighbour gap >= 0.3 pp over the hard cells. If not, skip T4 to T6, report "rule suffices", do T7.
 G3 UPF internals matter (stops nothing): PCF-reach strict gap in the near-capacity cells. At least 1.5 pp: the UPF angle stands. At most 0.5 pp: it does not. In between: inconclusive.
 After T6: G4 agent gap <= rule gap - 0.3 pp over the hard cells. G5 mask cuts SLA-violating training picks by at least 50% versus unmasked.

7. COMPUTE AND HANDOFF
Use all cores but one. Run long jobs in the background (nohup), log to overnight/logs/, make them resumable (shard results on disk, skip finished shards). While jobs run, work on the next independent task. By 07:00 write overnight/SUMMARY.md: the first 15 lines are the verdict (which gates passed or failed, with numbers), then the gap table, the three biggest problems, decisions made, and questions for Aly and Tony. Mark everything UNVALIDATED if T1's regression failed. Add overnight/FILES.md indexing every output.

8. PAPER SKELETON (T7)
Create paper/ (IEEEtran conference LaTeX; assume 8 pages, the NOMS limit still needs checking) with sections: 1 Introduction (problem, gap, selling point, contributions C1 to C3, results preview as \TODO); 2 Background and SLA (QoS flows and 5QI, the UPF scheduling pipeline and its 528 setups, the SLA table, what a PCF can and cannot set); 3 Why no fixed setup works (who loses under overload, Eqs. 1 to 3; delay bounds at 20 ms, Eqs. 4 to 8; drop-late dominance; per-flow bucket isolation; the regime map); 4 UPF agent (contextual bandit, state, actions, SLA score, mask, 10 s control loop with the two-in-a-row rule, PCF-reach agent); 5 Evaluation (setup, grid, baselines, regime map, agent vs best fixed vs rule vs PCF-reach, mask ablation and steps to plateau, lambda sweep, testbed as \TODO, threats to validity); 6 Related work; 7 Conclusion and future work (PCF/UPF hierarchy, delay-critical GBR, radio-side budget split). Also paper/evidence_map.md: each claim, the figure or table that supports it, the source file, status.
Build references.bib from these verified entries. Mark any field you cannot confirm as TODO-verify; never guess pages or authors.
 - RL scheduling in the 5G RAN: Comsa et al., "Towards 5G: A reinforcement learning-based scheduling solution for data traffic management," IEEE TNSM 15(4), 2018, pp. 1661-1675. Comsa, Trestian, Muntean, Ghinea, "5MART: A 5G SMART scheduling framework for optimizing QoS through reinforcement learning," IEEE TNSM 17(2), 2020, pp. 1110-1124. Gu et al., "Knowledge-assisted deep reinforcement learning in 5G scheduler design: from theoretical framework to implementation," IEEE JSAC 39(7), 2021, pp. 2014-2028.
 - Choosing among schedulers: Song, de Veciana, Shakkottai, "Meta-scheduling for the wireless downlink through learning with bandit feedback," IEEE/ACM ToN 30(2), Apr 2022.
 - Safety for RL in networks: Aumayr et al., "A safe reinforcement learning architecture for antenna tilt optimisation," IEEE PIMRC 2021, pp. 1148-1153. Alshiekh et al., "Safe reinforcement learning via shielding," AAAI 2018. NOMS 2023 best paper "Generalizable resource scaling of 5G slices using constrained reinforcement learning" (Waterloo; authors TODO).
 - Delay bounds: Parekh and Gallager, "A generalized processor sharing approach to flow control in integrated services networks: the single-node case," IEEE/ACM ToN 1(3), June 1993. Adamuz-Hinojosa et al., "A stochastic network calculus (SNC)-based model for planning B5G uRLLC RAN slices," IEEE TWC 2022.
 - User plane and standards: Alberro et al., "Towards sub-millisecond latency and guaranteed bit rates in 5G user plane," arXiv:2511.00196, 2025. 3GPP TR 23.700-84 (Rel-19), solution 31 (PCF as RL agent). 3GPP TS 23.501 (cite the official release). GSMA NG.116 v10.0 (Oct 2024). AT&T Switched Ethernet Service Guide, SLA section (effective 17 Sep 2025).
Style: plain, no em dashes, no claims of "first".

9. KNOWN ISSUES
 - Testbed numbers disagree across notes (lead of 1.1 and 1.3 pp in the 14 Oct report; 1.9, 2.3 and 1.9 pp in a later note). Do not cite testbed numbers anywhere; use \TODO.
 - The old reward's best-effort term (0.4 x delivered fraction) was small next to misses in percent, so best effort acted as a tie-break. The new score uses percentage points throughout.
 - 3GPP's 98% rule is end-to-end and applies to GBR flows within GFBR. Our 1% late-or-lost for voice at the core is stricter (1% core plus 1% radio gives 2% by a union bound); present that as our derivation.
 - The PCF-reachable set definition is ours unless the repo already has one.
