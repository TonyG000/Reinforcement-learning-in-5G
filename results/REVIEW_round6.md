# Review, round 6: Scheduling stage of a 5G downlink pipeline (simulator study)

Reviewer role: SIGCOMM PC member. Inputs read: the spec (`5g_pipeline_next_steps.md`), `results/SUMMARY.md` and the
files it links (REWARD, REPRODUCE, PREREGISTRATION, CODEBASE_MAP, BLOCKERS, `tables/*.md`, `code_snapshot/GIT_STATUS.md`,
`SHA256SUMS`), all figures, the 42-page slide PDF, and the CSV/JSON files in `results/csv/`. I did not read any source
code or earlier review.

## 1. Summary of the submission

The package evaluates the queueing and scheduling stage of a three-stage 5G downlink pipeline (admission, queueing,
scheduler, N3 bottleneck) in a 10 ms fluid simulator, with a packet-level model used to check it. It covers spec
tasks G1–G7 and S1–S6. The runs span 10 traffic models × 20 seeds (200 scenarios). There are natural draws plus
paired "seen" and "unseen" sets, where the unseen set replaces the best-effort shape with Pareto bursts or Amazon Prime
traces. The results are:

* **S3 (queues per class).** At equal memory, per-flow queues are not ≥ 5 % better than one FIFO per class in the
  fluid model or under random or frame packet timing. They are better only under perfectly periodic arrivals, where a
  shared tail-drop queue locks out one flow. Splitting a class buffer across queues is harmful when gaming arrives in
  60 fps frame bursts.
* **S4 (outer rules).** Strict priority V > G > BE has the highest worst-flow SLA. Every rule that gives best-effort
  more share (10 % floor, WRR/WFQ with guarantee-derived weights, FIFO) costs more than 2 pp of worst-flow SLA. The
  two-colour token bucket never helps under strict priority.
* **S5 (sweep).** Token bucket off + one FIFO per class + strict priority is the best fixed design at the 1x, 2x and
  n x memory budgets. Per-flow queues do better in gaming-overload (infeasible) scenarios.
* **S6 (adaptive controllers).** In feasible scenarios a best-effort floor (fixed or the simple rule) cuts
  starvation, and RL adds nothing. In infeasible scenarios one training-selected PPO checkpoint trades gaming bytes and
  gaming delay for best-effort. It gets +7–8 pp best-effort and about −26 pp starvation against the best fixed design,
  with no loss in the per-second worst-flow pass rate (that metric is saturated in this stratum). This was confirmed
  on 400 fresh, pre-registered scenarios (H1–H4 confirmed, H5–H6 not). Only 2 of 5 RL training seeds learn this
  behaviour.
* A packet-level replay shows the S6 headline holds under all three packet timings. The S3 conclusions flip under
  frame timing.

## 2. Strengths

1. **Numbers check out.** I recomputed 25+ SUMMARY numbers from the run-level CSVs with my own paired bootstraps. All
   point estimates match exactly, and all CIs match within bootstrap noise (≤ 0.4 pp). Details are in the list at the
   end of this section.
2. **The pre-registered confirmation is done properly.** Hypotheses, baselines, the checkpoint and the claim rule were
   fixed before the run. Evaluation used fresh seeds 20–59 on both sets. Negative outcomes (H5, H6) are reported. The
   exploratory claims are separated from the confirmatory ones and require replication on both sets.
3. **The framing is honest.** The package says the RL gain in the infeasible stratum is a trade-off, not an
   improvement at unchanged SLA. It shows the cost in in-profile gaming bytes (−1.21 [−1.91, −0.55] pp fresh/unseen,
   which I reproduced) and in gaming p95 delay. It also points out that the pass/fail SLA metric is saturated there.
   Few submissions volunteer this.
4. **Baselines and design are strong.** The package has an oracle over all 32 menu designs, a best fixed design per
   stratum chosen after the fact, and an equal-memory baseline (`Q2/full|O-SP`). There are two non-learned rules, the
   spec-default and tuned simple rule, and per-seed RL rows alongside a two-level pooled bootstrap. Comparisons are
   paired, and the feasibility stratification is informative.
5. **Model validity is checked.** The packet-level model and the open-loop replay show which conclusions depend on
   packet timing. The package reports where the fluid model is wrong (S3 under frame timing, the best-effort delay
   estimate).
6. **Reproducibility is good.** `sha256sum -c SHA256SUMS` passes for every file (0 failures). Every run-level CSV
   carries `source_hash = 18fd205eda29` and a config hash. A deterministic rerun matches with a maximum difference of
   0.0 over 37 columns and 7200 runs (`reproduction_check.csv`).
7. **The difficulty check (G4) is sound.** The unseen set has the same ρ (1.196), is burstier (best-effort
   peak-to-mean 4.02 vs 2.04), and the oracle does equally well on both sets (87.9 %). Unseen is not easier.

Numbers I verified (mine vs SUMMARY, all matching):

* feasibility 161/39 and its per-model breakdown
* S3 fluid Q2 1x +0.21, K3 −2.00, Q1 2x +0.60, Q1 n x +1.13, Q2 n x +1.68, equal-memory +0.55
* S4 O-SPF −5.81 / +5.29 / −16.25; O-WRR −70.24 / +11.09; O-FIFO −71.24 / +21.02; O-WFQ-D −28.88; token bucket
  −16.04 best-effort / +6.48 starvation; O-SP-G voice 83.3 %
* §2.4 delay cost: gaming p99 +2.16, p95 +9.26
* Q1 2x best-effort +1.92
* Q1 unseen starvation 18.2 % (4.2 % feasible)
* S5 finding 2: +3.84 / +5.23 / +0.20 (n = 34)
* oracle match 71.0 / 70.5 / 67.0 / 62.5 / 58.5 / 51.0, and 79.0 at 1x (after excluding LEGACY from the oracle
  candidate set, see W8)
* the whole unseen controller table; per-seed ranges 87.2–87.6 / 46.5–50.0 / 12.7–21.1
* table A: RL +8.44 / −28.41 / +38.32 ms; toggle −10.46 / +10.08; seed s1 −5.29
* gaming p95 > 50 ms counts 18/16 vs 0
* H1–H6 on both sets from `controllers_confirm.csv`, including the worst-flow differences (+1.15/+1.26, −1.56/−1.34,
  −17.34/−14.76) and H3's worst-flow CI lower bound −2.38
* table D fresh unseen: gaming −1.75, in-profile −1.21, queue loss +1.76, p95 flow-seconds +36.12, only-that-test +1.29
* difficulty table
* packet S3 cells under all four timings
* §7.5(ii) infeasible Q2/full − Q2/split under all timings
* §7.5(iii) replay: random +8.30, frame +9.34, paced +9.36, and the packet-level best fixed designs
* reproduction 0.0 / 0.120
* `s6_intervals` 16.4 / 61.3 / 5.5 %

## 3. Weaknesses

W1. **The claim that no non-learned rule reaches the RL trade-off is broader than the evidence.** SUMMARY §5 finding 2
and conclusion 5 say the RL trade-off is one "that no fixed design or non-learned rule reaches without a larger SLA
loss". The model-selected RL mostly behaves as fixed `Q2/full|O-SP`: 181 of 200 unseen scenarios show only that
pipeline in `pipelines_used`. In the rest it toggles to the 10 % floor. Only two non-learned rules were tried, both
keyed on the best-effort worst second, and fixed floors were tested only at 10 % (5 % inside the simple rule). The
obvious non-learned rival was not evaluated: enable the floor when the guaranteed classes already miss their SLA or
when the scenario is infeasible. The package itself calls this "the natural next step (not evaluated)". A fixed
`Q2/full|O-SPF` at a small floor (1–3 %) was not evaluated either. Until one of these is tested, the statement must be
limited to "the two tested rules and the 32 menu designs".

W2. **The worst-flow SLA guard does nothing in the infeasible stratum.** There the per-second worst-flow pass rate is
about 47 % under every SP design and does not move. The claim rule's condition (c) is therefore trivially met. The
authors say so and add byte and delay metrics, which is good. Even so, under a guard defined on in-profile gaming
delivery, H1 would still pass (−1.21 pp is within 2 pp). That check should be written down as the decisive one
instead of left for the reader to infer.

W3. **RL is fragile.** 2 of 5 seeds learn the behaviour. Pooled over seeds, the infeasible best-effort effect is
+1.98 [−2.69, 7.32], and H6 fails. The confirmed headline rests on one checkpoint picked on training traffic. With 5
seeds the reliability of that selection cannot be judged. The authors state this, but it limits how much the result
means.

W4. **Packet timing decides several S3 conclusions, and the timing used is assumed.** The 60 fps frame model is not
measured (the traces are 10 ms bins). Under frame timing, `Q2/split|O-SP` drops to 0.09 % worst-flow at packet
level. The conclusions depend on a 128-packet gaming buffer and on the frame burst size. The package presents this as
a sensitivity, which is acceptable, but S3's practical recommendation stays open.

W5. **The best-effort delay claim (§7.3) rests on a mean that outliers drive.** The "1582 vs 363 ms" figure is the
mean of per-run p95 values. The medians are 208 vs 205 ms. There are 11 NaN runs, so n = 89, not "the same 100
scenarios". "The fluid model under-estimates sojourn time" holds only in the tail of scenarios.

W6. **Spec S5.3 is only partly met.** The spec asks to restate the Q1+SP conclusion "only if it still holds per
model, and list the models where it does not". In `oracle_match_by_memory.csv` (1x), Q1+SP matches the oracle in
only 10 % of gaming-heavy bursty scenarios and 35 % of gaming-heavy smooth ones, and is not the best design in
balanced bursty or balanced smooth. SUMMARY §4 gives the recommendation and the "gaming-overload favours per-flow
queues" finding, but never lists these models. At the 1x budget, Q1+SP (79.0) and Q2/split (78.0) are also tied, with
no CI on match rates.

W7. **The slides have no conclusions or recommended-pipeline slide.** The spec (§2.2, "revisit after S6") asks for
one. Slide 3 says "more queues per class never improve the worst flow", but Q2 n x vs Q1 1x is +1.7 [0.5, 3.0]: the
CI excludes 0, the effect is just under 5 %. The accurate wording is "never by ≥ 5 %". Otherwise the slides match the
SUMMARY for every number I cross-checked (S3, S4, oracle match, controller tables, H1–H6, cost table, replay,
difficulty).

W8. **Small documentation and traceability gaps.**
* The oracle excludes `LEGACY-OVF` from its candidate set but still scores it for match. The SUMMARY does not say so;
  I had to reverse-engineer it to reproduce 71.0.
* The paced-4 ms replay (`packet_replay_frame_paced4ms.csv`, config `16bec391fcf3`) is used in §7.5(iii), but its
  config hash is not cited and REPRODUCE.md lists no command for it.
* The SUMMARY unseen table leaves out the spec-default simple rule (the spec's own §6.1 controller) and the toggle
  rule on the fixed winner. Both are in the CSV and the slides.
* Per-model rows with n = 1–2 (`s6_headline_by_model`) carry degenerate CIs and should be marked as uninformative.

W9. **Novelty is low for a research venue (not fixable in a simulator; does not count against this round).** Strict
priority with one FIFO per class beating WFQ/FIFO for guaranteed classes is textbook. The RL controller picks from a
small menu. There is no related-work positioning (BLOCKERS B2).

W10. **Validation is simulator-only (not fixable in a simulator; deferred by spec §8; does not count against this
round).**

W11. **Code is not committed.** `scripts/rl/` is untracked, so the git commit in every CSV does not contain the
code. The SHA-256 snapshot is an adequate substitute for integrity, but spec §0.4 intends a commit.

## 4. Scores (1–5)

| Criterion | Score | Comment |
|---|---|---|
| Novelty | 2 | Mostly well-known scheduling results. The contribution is careful measurement, not a new mechanism. |
| Significance | 3 | A clear, useful negative/qualified answer for the project ("RL not needed when feasible; a reward-chosen trade-off when not"). Limited beyond it. |
| Technical soundness | 4 | Numbers reproduce. Claim rule and pre-registration are applied correctly. The metric's saturation is acknowledged. W1/W2 remain. |
| Evaluation rigor | 4 | Realistic trace mix, oracle, strong fixed baselines, paired CIs, seen/unseen, ablations over memory, timing and weights, fresh-seed confirmation. Missing: a feasibility-keyed rule baseline, and a held-out gaming shape. |
| Reproducibility | 4 | Hash-verified snapshot, deterministic rerun, per-step commands. Minus: code not in git, paced replay command missing. |
| Clarity | 4 | Dense but precise. Every table names its CSV, config and script. Slides need a conclusions slide and one wording fix. |

## 5. Blocking issues

1. **Limit the scope of, or test, the claim that "no fixed design or non-learned rule" reaches the RL trade-off
   (SUMMARY §5 finding 2 and conclusion 5, slide 8).** Evidence that resolves it, either of:
   (a) Rewrite the claim to "no design in the 32-entry menu and neither tested rule (simple rule, toggle rule)".
   (b) Evaluate on seeds 0–19 and 20–59, seen and unseen, infeasible stratum, against the best fixed design, and
   report whether each passes the claim rule on best-effort with the in-profile-gaming and worst-flow guards:
   * a non-learned feasibility- or SLA-keyed rule on `Q2/full` (floor on when the previous interval had a
     guaranteed-class SLA miss, or when mean guaranteed demand exceeds capacity), with its threshold tuned on seeds
     1000–1019 seen only;
   * fixed `ADM-0|Q2/full|O-SPF` at floors {1, 2, 5} %.

   Simulator-fixable; counts against this round.
   **Fix (round 7):** Both (a) and (b). New non-learned baselines (`pl_sim.SlaKeyedRule`, `FeasibilityRule`; `pl_s6.py extra`): SLA-keyed rule on Q2/full with (threshold, floor) tuned on seeds 1000–1019 seen only under worst-flow and in-profile guards (picked th = 0.1, floor = 0.10); feasibility-keyed rule (no setting met the guards in training, reported); fixed Q2/full|O-SPF at floors 1, 2, 5 %. Evaluated on seeds 0–19 and 20–59, seen and unseen, infeasible stratum, vs the best fixed design (`s6_extra_tests.csv`, SUMMARY §5.F, slide). Result: the SLA-keyed rule reaches the same trade-off as RL with more best-effort (+11.2 to +13.0 pp vs RL +7.0 to +9.9) at a somewhat larger SLA cost (worst-flow −1.0 to −1.9, in-profile −1.6 to −2.3); both pass the guarded claim rule on 3 of 4 combinations. SUMMARY findings 2 and 5 and the slides are rewritten accordingly: on the tested traffic the simple rule is sufficient and RL is not necessary, in either stratum; the claim is scoped to the 32-entry menu and the tested rules.

2. **State the decisive SLA guard for the infeasible headline explicitly.** Add to §5.C or §5.D, and to slide 9 or
   10, a line saying that H1/H2 pass with the guard applied to in-profile gaming delivery (≥ −2 pp):
   −1.21 [−1.91, −0.55] unseen and −1.63 [−2.53, −0.78] seen, point estimates within 2 pp. Also say that the
   worst-flow guard is uninformative in this stratum. Note that the seen CI extends past −2 pp, so state it as
   point-estimate non-inferiority, as done for H3. Simulator-fixable (text only); counts against this round.
   **Fix (round 7):** SUMMARY §5 ('Decisive SLA guard for H1/H2') and the gaming-cost slide now state that in the infeasible stratum the worst-flow guard is uninformative and that, with the in-profile gaming guard, H1/H2 pass at the point estimate only (−1.21 [−1.94, −0.57] unseen, −1.63 [−2.58, −0.82] seen), point-estimate non-inferiority as for H3. The §5.F table also shows RL failing the in-profile guard on the evaluation-seed seen set (−2.17).

3. **Complete spec S5.3: list the traffic models where the recommended default (token bucket off, Q1, SP, 1x) does
   not hold.** Evidence: a per-model table in SUMMARY §4 from `oracle_match_by_memory.csv` (1x) naming gaming-heavy
   bursty (10 %), gaming-heavy smooth (35 %), and balanced bursty and balanced smooth (not the best design). Give
   bootstrap CIs on match rates, or state that the 79.0 vs 78.0 lead over `Q2/split|O-SP` at 1x is a tie.
   Simulator-fixable; counts against this round.
   **Fix (round 7):** Per-traffic-model oracle-match table at 1x memory with bootstrap CIs in SUMMARY §4 (`oracle_match_by_memory_scenarios.csv`, new per-scenario flags from `pl_analyze.py`), a paired tie test (Q2 split − Q1: −1.0 [−6.0, 3.5] pp, a tie), the note on LEGACY-OVF (scored, not a candidate), and the list of models where the default does not hold (balanced bursty, balanced smooth, gaming-heavy bursty 10 %, gaming-heavy smooth 35 %).

4. **Add a conclusions / recommended-pipeline slide to the main deck and fix slide 3's wording** (spec §2.2
   "Recommended pipeline — revisit after S6"; §9 slides). Evidence: one slide stating:
   * the default design, with the models and strata where it fails;
   * the feasible-stratum recommendation (floor / simple rule, H3/H4);
   * the infeasible-stratum trade-off and its gaming cost;
   * "RL not necessary when feasible", with limits.

   Change "more queues per class never improve the worst flow" to "never by ≥ 5 %". Counts against this round.
   **Fix (round 7):** Recommended-pipeline / conclusions slide added to the main deck (default design with the models where it fails; feasible-stratum floor recommendation with H3/H4 and H3's CI; infeasible trade-off with its gaming cost and the non-learned rule reaching it; RL not necessary on the tested traffic; limits). Slide 3 now says 'never improve the worst flow by ≥ 5 %'.

5. **Correct the best-effort delay claim (§7.3, slide 15).** Evidence: report median and mean of per-run p95 with the
   actual n (89 non-NaN runs, not 100), and reword to "under-estimates the tail in a subset of scenarios", or show a
   per-scenario paired difference with CI. Counts against this round (a stated finding not supported as worded).

   **Fix (round 7):** §7.3 and the packet slide now report the per-scenario paired difference packet − fluid of Q1 best-effort p95 with the actual n (89 of 100 scenarios with best-effort served in both): median +0.2 ms, mean +1218 ms [240, 2591], 65 % positive, worded as 'under-estimates the best-effort delay tail in a subset of scenarios'.

Not blocking for this round's decision (listed for completeness):
* Hardware / testbed confirmation (BLOCKERS B1). Cannot be fixed within a simulator project; deferred by spec §8.
* Novelty and related-work positioning (W9, BLOCKERS B2). Cannot be fixed by new evidence.
* Q3, the three-colour bucket, safe RL and multi-agent work are deferred by the spec. A1–A3 belong to Dev A.

## 6. Non-blocking suggestions

1. Cite config `16bec391fcf3` for the paced-4 ms replay in §7 and add its command to REPRODUCE.md.
2. State in §1 that `LEGACY-OVF` is scored for oracle match but excluded from the oracle candidate set.
3. Put the spec-default simple rule row into the SUMMARY unseen table (it is the spec §6.1 controller).
4. Train more RL seeds (≥ 10), or report how often training-traffic model selection picks a checkpoint that passes H1
   (for example, leave-one-seed-out selection). This turns the "unreliable" remark into a number.
5. Add a held-out gaming shape (for example, a Stadia trace withheld from training) so SLA generalisation can be
   tested (conclusion 6).
6. Take the gaming packet timing from a public cloud-gaming pcap to settle the S3 frame-timing sensitivity (W4).
7. Mark per-model rows with n < 5 as "too few scenarios" rather than printing [0.00, 0.00] CIs.
8. Commit `scripts/rl/` so the `git_commit` column points to code that produced the CSVs. Store the pre-registration
   in git (or with a timestamped hash) before the confirmation run, so the ordering can be checked independently.
9. Consider a continuous gaming-service metric (for example, delivered/entitled or in-profile loss) as a second
   worst-flow guard in the claim rule for infeasible scenarios, where pass/fail per second saturates.

Decision: weak accept
