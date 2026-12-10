# Review, round 4: queueing and scheduling stage of the 5G downlink pipeline (simulator study)

Reviewer role: SIGCOMM PC member, no prior context on the project. Inputs read: the spec (`5g_pipeline_next_steps.md`),
`results/SUMMARY.md` and the files it links (REWARD, REPRODUCE, CODEBASE_MAP, BLOCKERS, `tables/*.md`,
`code_snapshot/GIT_STATUS.md`, `SHA256SUMS`), all figures, the slide PDF, and every CSV/JSON in `results/csv/`. No source
code and no earlier review files were read. All recomputation was done with pandas on the run-level CSVs, with a
2000-resample percentile bootstrap (seed 0), which reproduces the package's CIs exactly.

## 1. Summary of the submission

The package evaluates the queueing and scheduling stage of a three-stage 5G downlink pipeline (admission, queueing,
scheduler, then one N3 bottleneck) in a 10 ms fluid simulator, with a packet-level model as a cross-check. It covers ten
synthetic and trace-driven traffic models, 20 seeds each (200 scenarios), paired "seen" and "unseen" versions of the same
scenarios (best-effort shape swapped for the held-out Pareto or Amazon Prime shape), and separate metrics: worst-flow
SLA, per-class SLA, best-effort delivered, starvation, delays, losses and switches.

Main claims:
- **S3.** At equal memory, per-flow queues do not beat one FIFO per class by 5 % or more, except with perfectly periodic
  arrivals (tail-drop lock-out). Splitting a class buffer across queues hurts badly when gaming arrives in frame bursts.
  More memory helps the worst flow only under unpaced frame bursts.
- **S4.** Strict priority (SP) has the best worst-flow SLA. WRR/WFQ with the spec's guarantee weights collapses (about
  −70 pp), and demand weights recover part of that.
- **S5.** Token bucket off + Q1 + SP matches the equal-memory oracle in 79–92.5 % of scenarios (91–98 % in feasible
  ones). The two-colour bucket never helps under SP. In infeasible (gaming-overload) scenarios, per-flow queues help.
- **S6.** In feasible scenarios a best-effort floor (fixed, simple rule or toggle) cuts starvation by 36–80 % without
  learning. In the 39 infeasible scenarios one PPO checkpoint, selected on training traffic, beats the best fixed design
  by +10.2 pp best-effort (+74 %) and −28 pp starvation at unchanged worst-flow SLA. Only 2 of 5 training seeds learn
  this.

## 2. Strengths

- **The numbers are real and reproducible.** I recomputed more than 60 numbers from the run-level CSVs (table in the
  appendix). Every one matches to the printed precision, except two transcription slips (Blocking issue 2).
  - `sha256sum -c SHA256SUMS` passes for all 30 entries.
  - The CSVs' `source_hash` `0a07b39372b6…` equals the sha256 of the concatenated 10 core sources in the snapshot,
    which I recomputed.
  - The checkpoint hash prefixes in `controllers.meta.json` match `SHA256SUMS`.
  - `fixed_designs.csv` and `fixed_designs_rerun.csv` agree exactly: max abs diff 0.0 over 7 200 runs, which I checked
    myself.
- **Methodological hygiene is well above typical for this area.**
  - Designs and controllers are compared on paired seeds, and every statistic carries a paired-difference CI.
  - A claim rule is applied mechanically to 2 156 comparisons, with a replication filter.
  - Tuning uses only training seeds 1000–1019. Checkpoint selection is done on training traffic: `s6_choice.json`,
    `s6_tuning_toggle_rl.csv`. Seed 2 is clearly best there, at 19.7 % best-effort in infeasible training scenarios
    against 7.6–15.3 % for the others.
  - Held-out traffic is never used for tuning.
- **The package reports its own negative results.** Examples: training reliability (2/5 seeds), pooled RL showing no
  best-effort gain, the fluid model failing under frame timing, held-out traffic that cannot test SLA generalisation
  under SP, and the reward blind spot (`s6_intervals.csv`).
- **The packet-level validation is a genuine contribution.** The frame-burst and periodic lock-out results reverse
  fluid-model conclusions, and the package says so instead of hiding it.
- **Spec coverage for this round is complete for Dev B's scope:** codebase map, G1–G7, S1–S6, the reward write-up and
  slides with terms defined.

## 3. Weaknesses

- **W1. The baseline set used for "best fixed" and the S6 oracle is not the stated 32-design menu.**
  - I rebuilt the per-scenario oracle rows of `controllers_with_oracle.csv`. They are reproduced exactly (200/200 on
    best-effort and worst-flow SLA) by the 6.5 rule over the **20** menu designs present in `fixed_{seen,unseen}.csv`.
    Twelve menu designs are never run on the evaluation seeds: `Q1/scaled` and `Q2/full` with SPF, WRR and FIFO, for
    both admission settings.
  - Among the missing designs is `ADM-0|Q2/full|O-SPF`, one of the two designs the headline RL policy toggles between.
  - Consequence: the per-scenario oracle moves by at most 0.1 pp when the two available SPF runs from `controllers.csv`
    are added, but the **stratum "best fixed" is wrong in the feasible stratum** (Blocking issue 1).
- **W2. The headline rests on one checkpoint and one traffic model.**
  - The infeasible-stratum gain of the selected checkpoint comes mainly from "gaming-heavy, smooth" (18 of 39
    scenarios: +17.5 pp best-effort, −50.5 pp starvation vs best fixed). It is +4.6 pp in "gaming-heavy, bursty" and
    ≈ 0 in "gaming heavy hitter".
  - Averaged over the five training seeds, the infeasible best-effort gain vs best fixed is ≈ +1.4 pp. The per-seed
    values are −1.0, −5.7, +10.2, −4.0 and +7.2 (`s6_vs_best_fixed.csv`). No pooled infeasible-stratum CI is reported.
  - The stratum was identified after looking at round-3 data.
  - Seen/unseen "replication" is not independent evidence: same scenarios, identical priority traffic, and SLA columns
    identical by construction.
- **W3. The delay cost of the headline is understated.**
  - The SUMMARY says gaming p95 rises by +38 ms "to ≈ 47 ms, under the 50 ms budget on average".
  - In fact the model-selected RL has gaming p95 > 50 ms in **18 of 39** unseen infeasible scenarios (16/39 seen).
    The best fixed design has 0/39 such scenarios and a mean of 8.7 ms, so the RL increase is +439 %.
  - The SLA test uses *mean* delay per flow-second, so neither the claim rule's worst-flow guard nor the SLA columns can
    see this.
- **W4. The mechanism behind every S6 finding (the SP + 10 % best-effort floor, O-SPF) is never checked at packet
  level.**
  - The packet CSVs contain SP, WRR, WFQ and FIFO designs only, and no controllers.
  - The package itself concludes the fluid model is "adequate for smooth arrivals only".
- **W5. The gap to the oracle in the headline stratum is not reported.**
  - In infeasible unseen scenarios the per-scenario oracle reaches worst-flow 49.3 %, best-effort 45.8 %, starvation
    39.8 % and gaming p95 17.4 ms. The selected RL reaches 47.6 %, 24.0 %, 46.8 % and 47.0 ms.
  - The oracle gets there partly by sacrificing voice (voice SLA 91.2 %), which the worst-flow-only oracle rule allows.
  - "Beats every fixed design" is true only for one design per stratum, not per scenario, and the oracle rule has a
    voice-protection defect that should be stated.
- **W6. Text, slides and CSVs disagree in several places** (Blocking issue 2).
- **W7. Other weaknesses.**
  - Novelty is modest: SP + per-class FIFO + a best-effort floor is textbook, and the RL action is a two-state toggle
    on a pre-chosen pipeline.
  - All results are from a simulator.
  - Worst-flow SLA is heavily quantised: for example, 45.0 [25, 65] in gaming-heavy smooth.

## 4. Scores (1–5)

| Criterion | Score | Comment |
|---|---|---|
| Novelty | 2 | Careful re-evaluation of known mechanisms; the adaptive result is a narrow SP↔SPF toggle |
| Significance | 2 | Useful engineering guidance for this pipeline; the RL value is confined to one stratum, dominated by one model |
| Technical soundness | 3 | Statistics are sound and numbers reproduce; baseline-set bug (W1), fluid-only headline (W4), delay-SLA definition hides the cost (W3) |
| Evaluation rigor | 3 | Realistic workloads (traces + synthetic), paired CIs, held-out split, oracle, seeds reported. But the oracle and best-fixed use an incomplete menu, the stratum is post-hoc without a confirmatory run, the floor is not validated at packet level, and the held-out split cannot test SLA generalisation |
| Reproducibility | 4 | Snapshot + hashes verified, deterministic rerun verified; `scripts/rl/` still untracked in git, and analysis scripts are outside `source_hash` |
| Clarity | 3 | Dense but precise; several SUMMARY/slide/CSV inconsistencies; slide 10 is nearly empty; Pareto labels overlap |

## 5. Blocking issues

1. **The best-fixed and oracle baselines for S6 are computed over 20, not the stated 32, menu designs, which mislabels
   the feasible-stratum best fixed design.**
   - Evidence: `controllers_with_oracle.csv` oracle rows are reproduced exactly (200/200) by the 6.5 rule over the 20 menu
     designs in `fixed_{seen,unseen}.csv`. The missing designs include `Q2/full|O-SPF` and `Q1/scaled|O-SPF`, both of
     which were run as controllers.
   - Adding those runs, the 6.5 winner in the **feasible** stratum is `ADM-0|Q1/scaled|O-SPF` on both sets:
     - worst-flow 95.60 %, within 2 pp of 97.25 %;
     - best-effort 59.89 % against 58.98 % for the fixed winner;
     - starvation 0.99 % against 4.68 % (unseen).
   - It is not the fixed winner, as `s6_vs_best_fixed.csv` and SUMMARY §5A state ("In feasible scenarios (161) the best
     fixed design is the fixed winner itself"). That sentence also contradicts SUMMARY §5 finding 1 ("the 6.5 decision
     winner there is the no-starvation fixed design").
   - To resolve: run all 32 menu designs on evaluation seeds 0–19 for both sets, release that CSV, and recompute the
     oracle, `s6_vs_best_fixed.csv`, `s6_claims*.csv` and the affected text and slides. I expect the infeasible headline
     to survive; I checked it over the 22 available designs.
   - Fixable in the simulator; counts against this round.
   **Fix (round 5):** All 32 menu designs now run as fixed controllers on the evaluation scenarios (`menu_fixed.csv`, `pl_s6.py menu`); the oracle, `s6_vs_best_fixed.csv`, `s6_claims*.csv`, tables, SUMMARY and slides are recomputed from it. Feasible best fixed is now `ADM-0|Q1/scaled|O-SPF` (as the reviewer found); infeasible best fixed stays `ADM-0|Q2/split|O-SP`; the infeasible headline survives (+8.44 [5.22, 12.07] pp best-effort unseen).

2. **SUMMARY, slides and CSVs are inconsistent, including one wrong number in a headline table.** Each item to be
   corrected, with the text regenerated from the CSVs:
   - (a) SUMMARY §5 table B, infeasible RL row: worst-flow diff "+0.55 pp". `s6_claims_replicated.csv` and slide 7 give
     **+1.59 pp**; 0.55 is the value vs best fixed.
   - (b) The header says "1 386 controller comparisons". The CSV has 1 078 per set (2 156 rows), and §5B says 1 078.
   - (c) Slide 6 says RL "does not move the Pareto front outward over all scenarios". Slide 7 and SUMMARY §5B list the
     replicated all-200 improvement of −6.57 [−9.71, −3.63] pp starvation (−34 %) at +0.53 pp worst-flow. Under spec 6.5
     that is an outward move relative to the fixed designs, though not relative to the oracle. State one verdict and the
     reference it uses.
   - (d) Feasible "RL does not improve (no gain)" vs a replicated claim-passing starvation improvement (−0.30 pp,
     −6.4 %) that comes with −2.44 pp (−4.1 %) best-effort. Report it as a trade-off, not "no gain".
   - (e) §5 finding 6 quotes the natural-draw oracle as "96.9 vs 86.2 %". `difficulty_natural.md` and
     `oracle_per_scenario.csv` give 96.7 vs 86.3.
   - (f) SUMMARY says 25 slides; the PDF has 26 pages.
   - Fixable in the simulator package; counts against this round.
   **Fix (round 5):** SUMMARY.md is now generated by `scripts/rl/pl_summary.py` from the CSVs (no hand-typed numbers), which removes the class of transcription errors: (a) the +0.55/+1.59 mix-up and (e) the natural-draw oracle values are now read from the CSVs; (b) the comparison count is computed; (c) slide 6 states one verdict with its reference (fixed winner; H6) and the stratum slides; (d) feasible RL is reported as a trade-off with numbers (pooled rows); (f) slide count removed from SUMMARY. Slides regenerated from the same CSVs.

3. **The headline's delay cost is misreported and the SLA test cannot see it.**
   - Required: report per controller the number (and share) of infeasible scenarios with gaming p95 > 50 ms. For the
     selected RL this is 18/39 unseen and 16/39 seen; for `Q2/full|O-SP` it is 15/39; for the best fixed design
     `Q2/split|O-SP` it is 0/39 on both sets.
   - Replace "under the 50 ms budget on average" accordingly.
   - Add a sensitivity run in which the gaming flow-second SLA uses p95 (or per-packet PDB) delay instead of mean delay,
     and state whether the +10 pp best-effort claim still meets the worst-flow guard (claim rule c).
   - Fixable in the simulator; counts against this round.
   **Fix (round 5):** Per-controller counts of infeasible scenarios with gaming p95 > 50 ms in `s6_gaming_p95_over_budget.csv` and SUMMARY §5.A (model-selected RL 18/39 unseen, 16/39 seen; fixed Q2/full|O-SP 15/39; best fixed 0/39); the 'under the budget on average' wording removed. Sensitivity: every run now also reports the SLA metrics with the per-second byte-weighted p95 delay in the delay test (`sla_*_p95delay`); the headline's worst-flow guard is unchanged under it (+0.55 [−0.21, 1.45] pp).

4. **The headline mechanism is not validated at packet level.**
   - `packet_validation_*.csv` contain no O-SPF design and no adaptive controller. Yet every S6 finding (floor
     controllers in feasible scenarios, SP↔SPF toggling on `Q2/full` in infeasible ones) depends on the floor.
   - Required evidence:
     - packet-level runs (random and frame timing, with the ±2 pp equivalence test) of `Q2/full|O-SP`,
       `Q2/full|O-SPF` and `Q1/scaled|O-SPF`;
     - a replay of the selected RL checkpoint's per-interval pipeline sequence and of the toggle rule on the 39
       infeasible scenarios.
   - Fixable in the simulator; counts against this round.
   **Fix (round 5):** Packet model extended with the 10 % best-effort floor (credit-based) and SPF designs; the fluid runs' per-second pipeline sequences of the model-selected RL, the toggle rule and fixed designs are replayed at packet level on the infeasible scenarios (`pl_packet.py replay`, `packet_replay_{random,frame}.csv`). Against the best fixed design chosen within each packet timing, RL keeps worst-flow SLA and gains best-effort: random +8.30 [5.09, 11.90] pp unseen; frame (best fixed Q2/full|O-SP) +9.34 [5.91, 13.13] pp unseen with worst-flow +0.00 and gaming p95 +2.1 ms. Equivalence packet vs fluid for the replayed controllers under random timing (same tables).

5. **The robustness of the infeasible-stratum RL claim is not established.**
   - Required evidence:
     - (a) a confirmatory evaluation on fresh scenario seeds (for example 20–59) with the hypothesis, stratum,
       checkpoint and baseline fixed in advance. Seen/unseen replication reuses the same scenarios and cannot serve as
       replication.
     - (b) the two-level (seed × scenario) pooled CI for the infeasible stratum. The package reports it only for "all";
       my per-seed means give ≈ +1.4 pp best-effort vs best fixed.
     - (c) a per-traffic-model breakdown of the headline in SUMMARY. The gain is concentrated in "gaming-heavy, smooth".
     - (d) the infeasible-stratum oracle row in §5A (worst-flow 49.3, best-effort 45.8, starvation 39.8, voice 91.2,
       gaming p95 17.4 unseen), with a note that the worst-flow oracle rule lets voice fall.
   - Finding 2 must be worded as "one training-selected checkpoint", not "a learned adaptive policy".
   - All of this is fixable in the simulator and counts against this round. The claim itself currently passes the
     claim rule (+10.23 [6.15, 15.05] pp, +74 %, worst-flow +0.55 [−0.21, 1.45], no held-out tuning), so this is about
     scope and robustness, not rule violation.
   **Fix (round 5):** (a) Pre-registered confirmatory evaluation (`PREREGISTRATION.md`, `s6_prereg.json` with sha256, written before the run) on 400 fresh scenarios (seeds 20–59): H1 (RL best-effort vs best fixed, infeasible) +8.25/+7.03 pp and H2 (starvation) −27.0/−25.5 pp confirmed on both sets; H3/H4 confirmed; H5 (toggle rule) and H6 (RL overall) not confirmed, as predicted (`s6_confirm_tests.csv`). (b) Two-level pooled CI per stratum in `s6_pooled.csv` and SUMMARY §5.B (infeasible pooled best-effort +1.98 [−2.69, 7.32] pp, CI includes 0, stated). (c) Per-traffic-model headline in `s6_headline_by_model.csv` and SUMMARY §5.A (gain concentrated in gaming-heavy smooth/bursty). (d) Infeasible oracle row with the voice note added to §5.A. Finding 2 now says 'one training-selected RL checkpoint'.

6. **Not fixable in a simulator project, so these do not count against this round's decision:**
   - (a) hardware/testbed confirmation (`BLOCKERS.md` B1; the spec defers larger hardware tests to §8);
   - (b) novelty and positioning against prior work on multi-class scheduling and learned controllers (`BLOCKERS.md`
     B2). For a SIGCOMM submission this would count heavily. Under this round's spec it is out of scope.
   - Also out of scope by the spec: A1–A3 (Dev A), Q3 / three-colour (A4, later), safe RL and multi-agent work.

   **Fix (round 5):** Not fixable within a simulator package: `results/BLOCKERS.md` B1, B2.

## 6. Non-blocking suggestions

- **§8 "old claim" row.** The legacy mechanism behind the old "token bucket + Q1 + SP = 98 %" slide is `LEGACY-OVF`
  (overflow to a low-priority queue), not the plain two-colour bucket. It matches the oracle in 67.0 % of scenarios (77.6 %
  feasible; `oracle_match.csv`; slide 5 shows it). Say so in §8, rather than comparing only against ADM-2P (−16 pp
  best-effort).
- **Recommended default on held-out traffic.** "Q1 + SP at 1x" matches the 35-design oracle in only 17.0 % of unseen
  scenarios (49 % natural; `oracle_per_scenario_unseen.csv`). The equal-memory view (80 %) is the fairer framing, but
  the drop should be stated.
- **Feasibility-keyed lookup baseline.** A non-learned lookup keyed on feasibility, chosen by the 6.5 rule on
  `s6_tuning_fixed.csv`, selects `ADM-0|Q2/split|O-SP` for infeasible scenarios, the same as the best fixed design. So the
  RL checkpoint also beats that lookup; evaluate and report it formally. A per-traffic-model lookup is degenerate for
  gaming-heavy smooth (ties at 0 % best-effort).
- **§7.3 packet vs fluid best-effort p95.** It covers 89 of the 100 scenarios: 11 fully starved scenarios have no
  best-effort delay. State this; it is survivorship.
- **Oracle rule.** Consider a variant that also requires voice (and gaming) mean SLA within ε. The current worst-flow-only
  rule lets the oracle trade voice from 100 % to 91 % in infeasible scenarios.
- **Figures.** `s6_pareto_*.png` has overlapping or truncated RL labels and no CIs. Add an infeasible-stratum Pareto plot,
  since that is where the headline is. Slide 10 is almost empty, and slide 11's heatmap is unreadable at slide size.
- **Slides vs spec §6.4.** The slides carry only the unseen controller table. Add the seen table and the per-model
  controller tables (`s6_per_model.md`) to the backup slides, as §6.4 asks.
- **Code tracking.** Commit `scripts/rl/` (currently untracked) so the git commit, not only the snapshot, identifies the
  code. Extend `source_hash` to the analysis scripts (`pl_s6.py`, `pl_analyze.py`, `pl_packet.py`).
- **S5 finding 1 wording.** "At every memory budget the best design is Q1" holds for all/feasible scenarios at
  1x/2x/n x. At 3x only K3 exists (100 % trivially). In infeasible scenarios Q2 wins at 2x/n x (94.9/92.3 % vs 69.2 %).
- **Reward.** The documented blind spot (61 % of infeasible intervals give no best-effort signal) is the likely cause of
  2/5 seeds. A feasibility-aware gate is the obvious ablation for the next round.

## Appendix: numbers I verified from the CSVs (all match unless noted)

| # | SUMMARY claim | Recomputed | Source |
|---|---|---|---|
| 1 | Q2 split − Q1 worst-flow, fluid +0.21 [−0.63, 1.07] | +0.21 [−0.63, 1.07] | fixed_designs.csv |
| 2 | K3 split − Q1 −2.00 [−4.19, −0.12]; Q1 2x +0.60 [0.14, 1.24]; Q1 n x +1.13 [0.36, 2.14]; Q2 n x +1.68 [0.48, 2.99]; Q2 n x − Q1 n x +0.55 [−0.30, 1.38] | identical | fixed_designs.csv |
| 3 | Q1 2x gaming p99 +2.16 [1.62, 2.72] ms (+57 %); Q1 n x gaming p95 +9.3 ms | +2.16 [1.62, 2.72] on base 3.78 ms; +9.26 | fixed_designs.csv |
| 4 | S4 rows (SPF, SP-G, WRR = WFQ, WFQ-D, FIFO): all three columns | identical, e.g. SPF −5.81 [−8.95, −3.22] / +5.26 [3.81, 6.82] (+10.9 %) / −16.25 [−20.80, −11.80] | fixed_designs.csv |
| 5 | Token bucket under SP: 0.00 SLA, −16.1 pp best-effort (−33 %), +6.5 pp starvation; SP-G voice 83.3 % | −16.14 (−33.4 %), +6.48; 83.3 | fixed_designs.csv |
| 6 | Oracle match 71.0/81.4/28.2, 70.5/81.4/25.6, 59.0/64.6/35.9, 49.0/55.3/23.1, 22.5/23.0/20.5; unseen 67.0/77.0 | identical | oracle_per_scenario*.csv |
| 7 | Equal-memory match 79.0/91.3, 92.5/98.1, 91.5/96.9 | identical | oracle_match_by_memory.csv |
| 8 | Q1 2x best-effort +1.94 [1.50, 2.46] (+4.0 %), unseen +2.33 (+4.9 %); Q1 n x unseen +2.49 (+5.2 %), seen +2.6 % | identical | fixed_designs/unseen/seen.csv |
| 9 | Default starvation unseen 18.2 [13.5, 23.0] %, feasible 4.2 [2.1, 6.8] % | 18.22 [13.49, 22.97], 4.18 [2.14, 6.79] | fixed_unseen.csv |
| 10 | Infeasible overload (34): Q2/full − Q1/scaled +3.84 [1.61, 6.77] (+9.9 %), gaming +5.23 [2.93, 7.93], best-effort +0.20 / +0.16 | identical | fixed_unseen/seen.csv |
| 11 | Packet table, all 20 cells (random/even/paced/unpaced) incl. relative % | identical | packet_validation_*.csv |
| 12 | Packet vs fluid best-effort p95 1582 [594, 3035] vs 363 [286, 448] ms | identical (n = 89 non-NaN) | packet_validation_random.csv |
| 13 | WFQ − WRR gaming queue loss −20.9 pp, gaming p95 −48.9 ms | −20.9 [−25.1, −16.7], −48.9 | packet_validation_random.csv |
| 14 | S6 unseen controller table, all rows/columns | identical (e.g. RL-selected 87.5 / 89.4 / 50.2 / 12.7 / 0.21; oracle 87.9 / 98.3 / 56.9 / 10.1) | controllers_with_oracle.csv |
| 15 | §5A RL vs best fixed, infeasible unseen: +0.55 [−0.21, 1.45], +1.09 [0.34, 2.14], +10.23 [6.15, 15.05] (+74 %), −28.41 [−41.60, −16.43], +38.3 [33.4, 43.1]; seen +10.72 [6.38, 15.66], −32.25 | identical (recomputed from controllers.csv − fixed_unseen.csv, 39 pairs) | run-level CSVs |
| 16 | §5B infeasible RL best-effort +11.40 [7.16, 16.34] / starvation −32.44, worst-flow diff "+0.55" | best-effort and starvation identical; **worst-flow diff is +1.59** | s6_claims_replicated.csv |
| 17 | Pooled RL unseen: best-effort −0.67 [−2.04, 0.76], starvation −1.68 [−4.92, 1.14], gaming p95 −1.33 [−2.96, −0.25] (−10.3 %), best-effort p95 −38.3 [−65.2, −15.4] (−5.9 %) | identical | s6_pooled.csv |
| 18 | SLA-fail intervals 16.4 / 61.3 / 5.5 % | identical | s6_intervals.csv |
| 19 | Feasible RL vs best fixed: +0.27 pp, −2.44 [−2.83, −2.08] (−4.1 %) | identical, **but best fixed is misidentified (Blocking issue 1)** | s6_vs_best_fixed.csv |
| 20 | Difficulty: ρ 1.196 both, best-effort peak-to-mean 4.02 vs 2.04, oracle 87.9 vs 87.9 | identical | controllers_with_oracle.csv |
| 21 | Natural oracle "96.9 vs 86.2 %" | **96.7 vs 86.3** | oracle_per_scenario.csv |
| 22 | Reproduction: rerun max abs diff 0.0 over 7 200 runs | 0.0 (own merge of both CSVs) | fixed_designs{,_rerun}.csv |

Config hashes cited in SUMMARY match the `config_hash` columns of each cited CSV (`0635a147319e`, `0fb3bb47df23`,
`4008e070baf5`, `0ca51bc30cac`, packet `2a059fb1b049`/`f9ba8f436b7f`/`297b769b16fb`/`da22132f12be`, tuning
`ca2d050664a5`/`bf95ec41d4f6`). Every numbered result in SUMMARY names a CSV, a config hash and a script.

Decision: weak reject
