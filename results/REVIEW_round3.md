# Review, round 3: scheduling stage of the 5G downlink pipeline (simulator study)

Reviewer inputs, and nothing else: the spec (`5g_pipeline_next_steps.md`); `results/SUMMARY.md` and the files it links (`REWARD.md`, `REPRODUCE.md`, `CODEBASE_MAP.md`, `BLOCKERS.md`, `tables/*.md`, `code_snapshot/GIT_STATUS.md`, `code_snapshot/SHA256SUMS`); `figures/*.png`; `slides/scheduling_results.pdf`; `csv/*`. I did not read any source code or any earlier review. I recomputed every number below from the run-level CSVs with my own paired percentile bootstrap (2000 resamples over scenarios, and a two-level seed × scenario bootstrap for pooled RL).

## 1. Summary of the submission

The package evaluates the queueing and scheduling stage (spec tasks S1–S6, plus the shared groundwork G1–G7) of a three-stage 5G downlink pipeline: admission, then queueing, then a two-level scheduler in front of the N3 bottleneck. It uses a 10 ms fluid simulator and a 576-byte packet-level model. The workload is 10 traffic models × 20 seeds = 200 scenarios, drawn three ways: natural draws, plus paired "seen" and "unseen" sets. The unseen set differs from the seen set only in the best-effort shape (Pareto or Amazon Prime).

Main claims:

- **S3.** At equal buffer memory, per-flow queues are never ≥ 5 % better than one FIFO per class. Splitting the class buffer is harmful under frame-bursty gaming. Whether more memory helps depends on packet timing.
- **S4.** Strict priority (V > G > BE) dominates on worst-flow SLA. WRR/WFQ with the spec's guarantee-derived weights collapse, because flows send above their guarantees.
- **S5.** "Token bucket off + one FIFO per class + strict priority" is the best fixed design at every memory budget: 79–92.5 % match with the equal-memory oracle, 91–98 % in feasible scenarios. The two-colour token bucket costs 16 pp of best-effort and gives no SLA benefit.
- **S6.** In feasible scenarios a 10 % best-effort floor cuts starvation by 36–79 % within ε. RL "shows no adaptive benefit", and a fixed design suffices.

The package states that all results are simulator results. It adds a multiplicity rule in this round: a finding must replicate on the seen and unseen sets, and, for RL, across all five training seeds.

## 2. Strengths

- **Strong reproducibility.** `sha256sum -c SHA256SUMS` passes for all 30 entries (sources, traces, five checkpoints). Every CSV carries `config_hash`, `source_hash = 140ab4605ca5`, git commit and dirty flag. `reproduction_check.csv` shows a bit-identical rerun of the 7 200-run sweep (max |diff| = 0.0 over 30 columns) and the 19 round-1 numbers reproduced to ≤ 0.005.
- **Numbers are accurate.** I recomputed 30+ numbers. Almost all match to the printed precision, including CIs within bootstrap noise (Section 7 below).
- **Clean protocol.**
  - Tuning and RL training use seeds ≥ 1000 and seen shapes only. I confirmed this: `s6_tuning_*.csv` has seeds ≥ 1000 and only the seen shapes (constant, onoff, Netflix, download).
  - Evaluation is paired across all controllers.
  - The oracle follows spec §1.5 / G6 exactly.
  - Separate metrics are reported, with no score column.
- **Honest scoping.** Feasibility stratification (161 / 39) shows where "SLA" is meaningless, and infeasible scenarios are separated. The difficulty check (G4) is done and explains the old "unseen looks easier" artifact.
- **The packet-level validation is a real contribution.** It shows the fluid model is adequate only for smooth arrivals, and that split buffers are catastrophic under frame-bursty gaming (−26 pp). This is a genuine, non-obvious, well-supported result.
- **Useful S4 diagnosis.** Guarantee-derived WRR/WFQ weights fail because demand exceeds the guarantees; demand weights recover 41 pp. This is a correct and useful diagnosis.
- **Spec terminology issues are handled well.** The legacy "yellow tier" is documented as token bucket + low-priority overflow, not a plain bucket, and kept only as a legacy reference.

## 3. Weaknesses

1. **The headline S6 null finding is not supported by the data.** RL seeds s2 and s4 improve markedly on the best fixed design in infeasible overload, on both sets, with no worst-flow regression. The SUMMARY reports only the worst-flow column of that comparison. See blocking issue 1.
2. **Several stated facts are wrong or incomplete.** They include a best-effort cost of −7.9 pp that does not exist, and an "every timing model" claim that omits the periodic timing where it fails. See blocking issue 2.
3. **The slides and the SUMMARY disagree on RL.** Slide 7 lists per-seed RL rows as "adaptive improvements that pass the claim rule". SUMMARY §5.2 says RL shows no adaptive benefit.
4. **The held-out split cannot test SLA generalization.** The unseen set changes only the best-effort shape. Under strict priority, best-effort cannot reach the priority classes. As a result, worst-flow SLA is identical on seen and unseen for every fixed design, and the oracle's worst-flow is 87.9 vs 87.9 by construction. The "unseen is not easier" argument therefore rests on a metric that cannot differ. The spec's "heavy-tailed Pareto bursty traffic" is only ever applied to best-effort, never to gaming.
5. **Fluid vs packet mismatch.** The fluid model is shown to be inadequate for bursty gaming (§7), yet the S5 oracle match rates, the S6 controller study and RL training are all fluid-only. The recommended default (Q1 + SP at 1x memory) changes at packet level under unpaced frames: Q1 2x gives +8.4 % worst-flow SLA and passes the claim rule. The SUMMARY does state this conditionality.
6. **The multiplicity rule was introduced after the results were seen** ("new in round 3"). Its "all five seeds" criterion is what removes the only positive RL result. A replication rule is sensible. But requiring every training seed to succeed tests whether the training procedure is reliable, not whether RL can reach an adaptive policy, and the SUMMARY conflates the two.
7. **The S6 fixed-winner baseline is not the recommended design.** The baseline is `Q1/scaled` (n× memory), while S5 recommends Q1 at 1x memory. There is also no fixed `ADM-0|Q2/full|O-SPF` run in the fixed sweep, although it is in the RL menu and is one of the two pipelines RL s2/s4 alternate between.
8. **The recommended default starves best-effort often.** The fixed winner starves best-effort in 19.2 % of seconds on unseen traffic. The S5 conclusion is stated at the design level and mostly hides this.
9. **Presentation gaps.**
   - The slide PDF is image-only (no text layer or fonts), so it cannot be searched.
   - RL labels in `s6_pareto_*.png` are clipped at the plot edge.
   - Pareto figures waste about half the canvas on an external legend.
   - Slide 7 is a truncated list of claims.

## 4. Scores (1–5)

| Criterion | Score | Comment |
|---|---|---|
| Novelty | 2 | Strict priority with a best-effort floor and per-class FIFOs is textbook. The main novelty is the careful fluid vs packet contrast. Positioning against prior work is missing (BLOCKERS B2). |
| Significance | 2 | Useful engineering guidance for this pipeline. Limited generality: simulator only, synthetic plus two trace families. |
| Technical soundness | 3 | Solid statistics and a correct oracle. However, the headline S6 null conclusion is contradicted by the package's own CSVs, and some stated numbers are wrong. |
| Evaluation rigor | 3 | Paired CIs, the oracle, ablations over queues, buffers and outer rules, 20 seeds, tuning on training seeds only: good. Held-out traffic that cannot perturb the SLA dimension, and fluid-only S5/S6 despite the demonstrated fluid inadequacy: weak. |
| Reproducibility | 5 | Snapshot plus checksums, config hashes, a deterministic rerun and exact commands. |
| Clarity | 3 | Dense but traceable. The slides and SUMMARY disagree on RL, and several statements are selectively reported. |

## 5. Blocking issues

1. **The S6 conclusion "RL shows no adaptive benefit / a fixed design suffices" (SUMMARY §5 findings 2 and 5, §8) is contradicted by the package's own data.** In the 34 infeasible-overload scenarios, compare RL seeds s2 and s4 with the best fixed design there, `ADM-0|Q2/full|O-SP` (`controllers_with_oracle.csv` vs `fixed_{seen,unseen}.csv`):
   - Worst-flow SLA is identical (+0.00 pp for s2, −0.10 / −0.25 pp for s4).
   - Voice is unchanged; mean gaming SLA is −0.5 pp.
   - Best-effort delivered rises by +12.9 pp [8.0, 18.0] for s2 and +9.4 pp [5.8, 13.6] for s4 on unseen (+12.9 / +7.4 on seen), from a base of 5.5–8.1 %.
   - Starved seconds fall by −35.8 pp [−50.4, −22.3] for s2 and −22.6 pp for s4 on unseen (−39.6 / −22.9 on seen).

   This passes every clause of the claim rule on both sets. These seeds do it by switching within an episode between `Q2/full|O-SP` and `Q2/full|O-SPF`, which is genuine time-varying adaptation. The SUMMARY quotes only the worst-flow column of this comparison ("+0.05, 0.00, 0.00, −1.62, −0.25 pp") and omits the best-effort and starvation columns. `s6_claims.csv` itself marks these rows IMPROVES on both sets. The correct negative statement is that RL training is unreliable (2 of 5 seeds find an adaptive policy, 3 do not), not that there is no adaptive benefit.

   Evidence that resolves it:
   - (a) Report these comparisons against the best fixed design per stratum.
   - (b) Evaluate a legitimate "RL with model selection" controller: pick one checkpoint per training run using training-seed traffic only, then test it on seeds 0–19 seen and unseen.
   - (c) Add fixed `ADM-0|Q2/full|O-SPF` and a non-learned SP↔SPF toggling rule on `Q2/full` as baselines. This shows whether the gain needs learning or only the toggle.
   - (d) Restate §5.5 and §8 to match.

   Fixable in the simulator; counts against this round.

   **Fix (round 4):** (a) New `results/csv/s6_vs_best_fixed.csv` compares every controller with the best fixed menu design of each stratum (chosen after the fact); (b) RL model selection on training traffic only (`pl_s6.py tune2`, `s6_tuning_toggle_rl.csv` config bf95ec41d4f6 → checkpoint seed 2), evaluated on seeds 0–19 seen and unseen; (c) fixed `ADM-0|Q2/full|O-SP`, fixed `ADM-0|Q2/full|O-SPF` and a non-learned reverting SP↔SPF toggle rule (on the fixed winner and on Q2/full, threshold tuned on training traffic) added as controllers (`controllers.csv` config 0ca51bc30cac); (d) SUMMARY §5 and §8 restated: in infeasible scenarios the model-selected RL beats the best fixed design by +10.2/+10.7 pp best-effort and −28/−32 pp starvation (unseen/seen) at +0.55 pp worst-flow SLA and unchanged voice, while the toggle rule loses 10.5 pp worst-flow SLA; only 2 of 5 seeds learn the policy (training reliability stated separately from capability); gaming p95 cost +38 ms reported.

2. **Correct the misstated numbers and claims.** Fixable in the simulator; counts against this round.
   - (a) §4 finding 2 states "best-effort −7.9 pp" for `Q2/full` vs `Q1/scaled` in infeasible overload. The CSVs give **+0.16 pp** (seen) and **+0.20 pp** (unseen). 7.87 % is Q1/scaled's absolute best-effort level.
   - (b) §2 finding 1 says per-flow queues are "never better … by ≥ 5 %, under every timing model". Under the package's own periodic ("even") timing, `Q2/full` − `Q1/scaled` at equal memory is **+5.8 pp [1.7, 10.6] (+7.2 %)**. `Q2/split` − Q1 at 1x is +5.7 pp [1.6, 10.5] (+7.2 %) (`packet_validation_even.csv`; gaming-heavy smooth +40 pp). This passes the claim rule. Either add the even column to the §2 table and qualify the finding ("except periodic arrivals, where per-flow queues avoid tail-drop lock-out"), or justify excluding that timing.
   - (c) §7.3 compares packet-level best-effort p95 on the 100 random-timing scenarios (1582 ms) with a fluid value from the 200-scenario set (441 ms). The paired fluid value in `packet_validation_random.csv` is **363 [290, 444] ms**.

   **Fix (round 4):** (a) §4.2 corrected: best-effort +0.20 [0.07, 0.40] pp unseen / +0.16 [0.06, 0.32] pp seen; (b) periodic ('even') column added to the §2 table and finding 1 qualified (per-flow queues win under periodic arrivals: +5.8 pp, +7.2 %, equal memory); (c) §7.3 now compares paired values from the same 100 scenarios in `packet_validation_random.csv`: packet 1582 [594, 3035] ms vs fluid 363 [286, 448] ms.

3. **Make the slides and SUMMARY consistent on the claim and multiplicity rules.** Slide 7 ("Adaptive improvements that pass the claim rule") lists RL seed s2 starvation −34.2 % and other per-seed rows, while the SUMMARY states RL shows no adaptive benefit. The slides must apply the same replication rule as the SUMMARY and state the per-seed infeasible-overload results from issue 1, or the SUMMARY must adopt the slides' view. Either way both documents must say the same thing. Fixable; counts against this round.

   **Fix (round 4):** Slides rebuilt from the same CSVs as SUMMARY: slide 7 lists only replicated claims (`s6_claims_replicated.csv`, seen AND unseen), slide 8 shows the infeasible-stratum comparison with the best fixed design including the per-seed RL rows and the model-selected checkpoint; the SUMMARY adopts the same view (RL helps in gaming overload; training unreliable).

4. **Traceability gaps against the "every number cites CSV, config hash, script" requirement.** Fixable; counts against this round.
   - The pooled-RL rows of the §5 claims table (gaming p95 −1.33, best-effort p95 −38.3) are in no CSV. `s6_claims.csv` has no pooled rows; the values exist only in `s6_controllers.md`. I reproduced them from `controllers_with_oracle.csv`, but they need a CSV of record.
   - §5 finding 4 (16 % / 61–63 % / 5.3–5.5 % of intervals) cites no CSV, hash or script.
   - §6 cites `design_summary.csv` with no config hash.
   - §5 finding 2 cites `fixed_unseen.csv` without its hash.

   Resolve by adding the pooled rows to `s6_claims.csv` (or a `s6_pooled.csv`) and citing CSV, hash and script at each of these numbers.

   **Fix (round 4):** Pooled RL rows now in `results/csv/s6_pooled.csv`, interval shares in `s6_intervals.csv` (both config 0ca51bc30cac, `pl_s6.py report`); §5 cites them with hash and script; §6 cites `design_summary.csv` config 0635a147319e and `controllers_with_oracle.csv` config 0ca51bc30cac; §4.2 cites `fixed_{seen,unseen}.csv` with hashes; all CSVs regenerated on one code version (source hash 0a07b39372b6).

**Not fixable within a simulator project, and not counted against this round's decision:**

- **(N1) Hardware / testbed confirmation** (BLOCKERS B1). The spec defers it (§8), so it does not count against this round.
- **(N2) Novelty and positioning against prior work** on multi-class scheduling and learned controllers (BLOCKERS B2). This would matter at a real SIGCOMM submission. The spec does not ask for it this round, so it does not count against this round.
- **Out of scope by the spec:** Q3 / three-colour marking (A4, S2-Q3), admission tasks A1–A3 (Dev A) and multi-agent work are correctly excluded and are not counted.

## 6. Non-blocking suggestions

1. **Make the held-out set able to test the SLA dimension.** Hold out a gaming shape as well (for example Pareto-burst gaming, or one of PSNow/Stadia), so that "unseen" can change worst-flow SLA. The current unseen set is invariant on that metric under SP.
2. **Rerun the S5 oracle match and the S6 comparison at packet level** under frame timing, for at least the bursty gaming models. The package's own §7 shows rankings change there.
3. **Use the recommended 1x Q1 + SP design (or report both) as the S6 "fixed winner".** Say explicitly that the recommended default starves best-effort in about 19 % of seconds.
4. **Pre-register the multiplicity rule, and separate its two questions:** can RL reach an adaptive policy (best seed selected on training traffic), and is training reliable (fraction of seeds).
5. **Report or tighten the oracle match tolerance.** The rule "best-effort within max(1 pp, 5 %)" is loose; report a sensitivity with 1 pp only.
6. **Fix the RL reward's blind spot.** When S < 1 (61–63 % of intervals in infeasible scenarios) the gated reward carries no best-effort signal, but the starvation penalty still does. This is likely why s2/s4 learned the SP↔SPF toggle. Document it in `REWARD.md` and consider a feasibility-aware gate.
7. **Presentation.** Give the slide PDF a text layer; unclip the RL labels in `s6_pareto_*.png`; tighten the Pareto figure layout; show the complete claims table on the slide or say that it is truncated.
8. **Check the no-starvation pick.** Relaxed winner `Q2/split|O-SPF` (80.18 %) vs `Q1|O-SPF` (80.08 %) is a tie within noise; say so.
9. **Evaluate the feasibility-keyed two-mode rule.** It is proposed as a hypothesis in §5.5. It is cheap to evaluate and would directly answer spec E3.5.

## 7. Numbers verified against run-level CSVs (recomputed)

Matches:

| # | Number in SUMMARY | Recomputed | Source |
|---|---|---|---|
| 1 | Feasible / infeasible 161 / 39; infeasible split 18 / 13 / 5 / 2 / 1 | Match | fixed_designs.csv |
| 2 | S3 fluid: Q2 split +0.21, K3 split −2.00, Q1 2x +0.60, Q1 n x +1.13, Q2 n x +1.68, equal memory +0.55 | Match (CIs within bootstrap noise) | fixed_designs.csv |
| 3 | S4: O-SPF −5.81 / +5.26 (+10.9 %) / −16.25; O-SP-G −4.61; WRR = WFQ −70.24 / +11.04; WFQ-D −28.88 / +4.11; FIFO −71.24 / +20.95 | Match | fixed_designs.csv |
| 4 | Token bucket 0.00 / −16.14 (−33 %) / +6.48 | Match | fixed_designs.csv |
| 5 | Q1 2x best-effort +1.94 (+4.0 %); unseen +2.33 (+4.9 %); Q1 n x unseen +2.49 (+5.2 %), seen +2.6 % | Match | fixed_designs / seen / unseen |
| 6 | Gaming p99 +2.16 [1.64, 2.71] (+57 %); gaming p95 +9.26 | Match | fixed_designs.csv |
| 7 | Infeasible overload (34): worst-flow +3.84 (+9.9 %), gaming +5.23 (+12.2 %) | Match | fixed_seen / unseen |
| 8 | Oracle match 71.0/81.4/28.2, 70.5, 59.0, 49.0, 22.5; 1x: 79.0/91.3, 78.0/85.7, 75.0/91.9 | Match (oracle recomputed from runs) | fixed_designs.csv |
| 9 | S6 unseen table: fixed winner, no-starvation, simple rule, oracle rows; RL seed ranges | Match | controllers_with_oracle.csv |
| 10 | Claims: no-starvation −3.69 (−78.8 %, −1.36 pp); tuned rule −1.68 (−35.9 %); spec rule −3.63 (−77.6 %) | Match | controllers_with_oracle.csv |
| 11 | Pooled RL: gaming p95 −1.33 [−2.91, −0.26] (−10.3 %); best-effort p95 −38.3 (−5.9 %); best-effort −0.67 [−1.99, 0.72]; starvation −1.68 [−5.19, 1.06] | Match (two-level bootstrap) | controllers_with_oracle.csv |
| 12 | RL seeds, infeasible overload: +2.2 to +3.9 pp worst-flow | Match | controllers_with_oracle.csv |
| 13 | Oracle headroom +0.58 (+1.0 %) feasible unseen, +0.48 seen; oracle voice −8.8 / −2.2 pp in infeasible | Match | controllers_with_oracle.csv |
| 14 | Q2/full − Q1/scaled delays: gaming p95 −0.86, best-effort p95 −63.8 | Match | fixed_unseen.csv |
| 15 | Packet level: frame unpaced −26.1 / −25.6 / +5.9 / +6.8 / +8.9 / +2.1; paced −11.6 / −7.5 / +1.3 / +1.9 / +3.9 / +2.0; random +0.1 / −2.9 / +1.1 / +1.7 / +0.5 | Match | packet_validation_*.csv |
| 16 | Difficulty: ρ 1.196 both sets, best-effort peak-to-mean 2.04 vs 4.02 | Match | fixed_seen / unseen |
| 17 | Reproduction check: all determinism rows 0.0 | Match | reproduction_check.csv |
| 18 | Tuning seeds ≥ 1000, seen shapes only | Match | s6_tuning_*.csv |

Mismatches:

- Best-effort "−7.9 pp" in infeasible overload: actually +0.16 / +0.20 pp.
- Fluid best-effort p95 "441 ms" paired with random timing: actually 363 ms.
- "Never ≥ 5 % under every timing model": false under even timing (+7.2 %).
- The RL "+0.05 … −0.25 pp vs Q2/full" line is correct for worst-flow SLA, but it omits the +12.9 / +9.4 pp best-effort and −36 / −23 pp starvation gains of s2 and s4.

Decision: weak reject
