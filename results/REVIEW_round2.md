# Review, round 2: Scheduling stage of a 5G downlink pipeline (simulator study)

Reviewer role: SIGCOMM PC member. Inputs read: `5g_pipeline_next_steps.md` (spec), `results/SUMMARY.md`, `REWARD.md`,
`REPRODUCE.md`, `CODEBASE_MAP.md`, `BLOCKERS.md`, `results/tables/*.md`, `results/figures/*.png`, `results/csv/*`.
Source code was not read. All recomputations below were done by me in pandas from the run-level CSVs, with my own
percentile bootstrap (2000 resamples, paired over (traffic model, seed)). My CI endpoints differ from the authors' by
at most about 0.2 pp, which is bootstrap noise.

## 1. Summary of the submission

The package studies the queueing and scheduling stage of a three-stage 5G downlink pipeline (admission, queueing,
scheduling in front of the N3 bottleneck) in a 10 ms fluid simulator. It checks the fluid model against a packet-level
model. The stated goals are the scheduling-owner tasks S1–S6 and the shared G1–G7 of the spec. The workload has 10
traffic models × 20 seeds = 200 scenarios, plus paired "seen" and "unseen" sets that differ only in the best-effort
time shape. The metrics are kept separate: worst-flow SLA, per-class SLA, best-effort delivered, starvation, delay,
and loss split by admission vs queue. There is a per-scenario oracle, and all comparisons are paired with bootstrap
CIs.

Main claims:
- (S3) Adding queues per class never helps under strict priority. Only the buffer memory matters.
- (S4) Strict priority V > G > BE has the best worst-flow SLA. WRR/WFQ with the spec's CIR-derived weights
  collapse (−70 pp).
- (S5) The fixed winner is token bucket off + one FIFO per class with an n_flows× pooled buffer + strict priority.
  It matches the oracle in 81 % of all scenarios and 93 % of feasible ones. The two-colour token bucket costs 16 pp
  of best-effort for no SLA gain.
- (S6) Neither PPO (5 training seeds) nor the tuned simple rule improves on the fixed winner. The per-scenario oracle
  has little headroom in feasible scenarios.
- (§7) The fluid conclusions hold at packet level with randomised packet placement. They do not all hold with
  periodic placement.

## 2. Strengths

- **The numbers reproduce.** Every number I recomputed from the run-level CSVs matches SUMMARY.md to the stated
  precision (table below; 25 values). The CSVs carry `config_hash`, `source_hash`, `git_commit` and `git_dirty` on
  every row, and each SUMMARY section names its CSV, config hash and script.
- **The evaluation is disciplined.**
  - Metrics are separate and there is no combined score.
  - Comparisons are paired, with CIs.
  - Feasible and infeasible scenarios are stratified (gbr_load ≤ 1), so results no longer average over scenarios
    where no design can meet the SLA.
  - Worst-flow delivered/entitled bytes is reported as a depth-of-violation metric.
  - RL is pooled across 5 training seeds with a two-level bootstrap.
  - Tuning and training use only seeds ≥ 1000 on the seen split, which avoids held-out contamination.
- **The confound behind the old "3 queues RR = 87 %" result is removed.** K3 and Q2 are now tested under strict
  priority with both buffer policies, plus an equal-memory control (Q1/scaled vs Q2/full). This control is the most
  informative experiment in the package.
- **The difficulty check (G4) is done properly.** The paired seen/unseen sets have identical ρ (1.196). Unseen is
  burstier (best-effort peak-to-mean 4.02 vs 2.04), and the oracle scores the same on both. This explains the old
  "unseen scores higher" artefact as a composition effect of the natural draws.
- **The packet-level validation is honest.** It reports where the fluid model is wrong: WFQ ≠ DRR at packet level,
  and tail-drop lock-out under periodic arrivals.
- **Negative results are stated as negative results.** The reward is documented, and the codebase map records where
  the code contradicts the spec (the "yellow tier" is an overflow queue, not a plain token bucket).

### Numbers verified (recomputed by me from run-level CSVs)

| # | SUMMARY claim | Source CSV | Recomputed | OK |
|---|---|---|---|---|
| 1 | 161 feasible / 39 infeasible | fixed_designs.csv | 161 / 39 | yes |
| 2 | K3/split − Q1 worst-flow SLA, all: −2.00 [−4.19, −0.12] (−2.3 %) | fixed_designs.csv | −2.00 [−4.19, −0.12], −2.3 % | yes |
| 3 | Q2/full − Q1 worst-flow, all: +1.68 [0.48, 2.99] | fixed_designs.csv | +1.68 [0.45, 2.93] | yes |
| 4 | Q1/scaled − Q1 best-effort, unseen: +2.49 [2.04, 2.92] (+5.2 %) | fixed_unseen.csv | +2.49 [2.04, 2.89], +5.2 % | yes |
| 5 | Q2/full − Q1/scaled best-effort unseen −1.95 (−3.9 %); worst-flow +0.55 | fixed_unseen / fixed_designs | −1.95 (−3.9 %); +0.55 | yes |
| 6 | O-SPF − O-SP: −5.81 SLA, +5.26 BE (+10.9 %), −16.25 starvation | fixed_designs.csv | −5.81 / +5.26 (10.9 %) / −16.25 | yes |
| 7 | O-WRR = O-WFQ in fluid: −70.24 SLA, +11.04 BE | fixed_designs.csv | identical, −70.24 / +11.04 | yes |
| 8 | O-WFQ-D −28.88; O-FIFO −71.24 / +20.95; O-SP-G voice SLA 83.3 % | fixed_designs.csv | −28.88; −71.24 / +20.95; 83.34 | yes |
| 9 | ADM-2P@1 − ADM-0 under O-SP: 0.00 SLA, −16.1 BE (−33 %), +6.5 starvation; under WRR +38.6 / −27.0 | fixed_designs.csv | 0.00 / −16.14 (−33.4 %) / +6.48; +38.58 / −27.03 | yes |
| 10 | Oracle match, fixed winner 81.0 / 93.2 / 30.8; Q2/full 69.5 / 75.2 / 46.2; Q1 59.0 / 67.1 / 25.6; LEGACY 74.5 / 87.0 / 23.1; ADM-2P 22.5 / 23.0 / 20.5 | fixed_designs.csv (my own oracle implementation of the stated rule) | identical, also per-model row (80, 85, 100, 100, 100, 95, 20, 35, 95, 100) | yes |
| 11 | Unseen match of fixed winner 80.5 % (92.5 % feasible) | fixed_unseen.csv | 80.5 / 92.5 | yes |
| 12 | BE streaming 60.5 vs 65.4 %; gaming p95 +8–10 ms | fixed_designs.csv | 60.47 vs 65.41; +9.26 (Q1/scaled), +8.40 (Q2/full) | yes |
| 13 | No-starvation: Q2/split/O-SPF 1.6 %; vs winner −6.8 SLA, −17.1 starvation, +3.5 BE, gaming-heavy smooth −35 | fixed_designs.csv | 1.63; −6.84 / −17.11 / +3.50; −35.0 | yes |
| 14 | S6 unseen table (fixed winner 87.0 / 49.9 / 19.2; oracle 87.9 / 56.9 / 10.1, voice 98.3; tuned rule 84.0 / 53.9 / 6.7; RL ranges) | controllers_with_oracle.csv | identical | yes |
| 15 | Tuned rule − winner, unseen all: −3.03, +3.93 (+7.9 %), −12.53; feasible −0.55, +0.37, −1.68 | controllers_with_oracle.csv | −3.03 / +3.93 / −12.53; −0.55 / +0.37 / −1.68 | yes |
| 16 | Oracle − winner, infeasible: +3.35 SLA, +33.16 BE, voice −8.76 | controllers_with_oracle.csv | +3.35 / +33.16 / −8.76 (worst-flow delivered −8.68) | yes |
| 17 | RL pooled − winner, unseen: worst-flow +0.45 [−0.45, 1.22], gaming +0.85, BE −0.67 [−2.00, 0.72], starvation −1.68 | controllers_with_oracle.csv (two-level bootstrap) | +0.45 [−0.46, 1.21], +0.85 [0.37, 1.44], −0.67 [−2.01, 0.71], −1.68 [−5.19, 1.06] | yes |
| 18 | Best RL seed (s4) BE +1.28 [0.44, 2.20], +2.6 % | controllers_with_oracle.csv | +1.28 [0.47, 2.20], 2.57 % | yes |
| 19 | 16 % of intervals fail SLA under winner and every agent | controllers_with_oracle.csv `intervals_sla_fail` | 16.3–16.7 % | yes |
| 20 | Seen vs unseen differ ≤ 1.3 pp in every SLA column | controllers_with_oracle.csv | max 1.31 pp | yes |
| 21 | Difficulty: ρ 1.196, BE peak-to-mean 4.02 vs 2.04, CV 0.82 vs 0.42, oracle 87.9 / 87.9 | controllers_with_oracle.csv | identical | yes |
| 22 | Packet (random): Q2/full − Q1/scaled +0.50 [−1.27, 1.98] (fluid +0.42); Q1/scaled − Q1 +1.22 / +1.23 | packet_validation_random.csv | +0.50 [−1.23, 1.98] / +0.42; +1.22 / +1.23 | yes |
| 23 | Packet: WFQ − WRR gaming queue loss −20.9, gaming p95 −48.9 ms, BE −6.0; WFQ − SP −75.9 | packet_validation_random.csv | −20.93 / −48.87 / −6.04 / −75.89 | yes |
| 24 | Even placement, gaming-heavy smooth: Q1's worst gaming flow 0 % while class mean 83 % | packet_validation_even.csv | 0.00 / 82.94 | yes |
| 25 | Infeasible worst-flow delivered/entitled 88.6 % (fixed winner) | fixed_designs.csv | 88.63 | yes |

One number is attributed to the wrong comparison. §7.2 says "in gaming-heavy smooth … Q2 is then +5.7 [1.6, 10.4] pp
better than Q1". The value +5.68 [1.61, 10.44] is Q2/split − Q1 **pooled over all 100 packet scenarios**. In
gaming-heavy smooth alone, the packet-level Q2 − Q1 difference is **+40 pp [10, 70]** (my recomputation), much larger
than the text says. See Blocking issue 2.

## 3. Weaknesses

1. **The S6 conclusion is drawn from the all-scenario row. The feasible row, where the question is meaningful,
   contradicts it on starvation.** In the 161 feasible scenarios on unseen traffic, the tuned simple rule vs the
   fixed winner:
   - starvation **−1.68 pp [−3.12, −0.50]**, which is −36 % relative;
   - worst-flow SLA −0.55 pp, inside ε = 2 pp;
   - best-effort +0.37 pp [0.12, 0.69];
   - it was tuned on training traffic only.

   This passes all four parts of the claim rule for the starvation metric. The spec-default rule and the
   no-starvation fixed design cut starvation by 3.6–3.7 pp (−78 %) at −1.3 to −1.4 pp worst-flow SLA (point estimate
   inside ε) and +0.9 pp best-effort. Under the spec 6.5 decision rule (SLA within ε, then best-effort, then
   starvation), these floor designs, not the fixed winner, win the feasible stratum on both seen and unseen traffic.
   SUMMARY §5 findings 1, 3 and 5 omit this:
   - Finding 3 ("little headroom") cites only the oracle's +0.58 pp best-effort in feasible scenarios. It leaves out
     the oracle's −1.82 pp (−39 %) starvation headroom, whose CI excludes 0.
   - "Neither RL nor the simple rule moves the Pareto front outward on unseen traffic" is therefore not supported in
     the feasible stratum.

   This is selective reporting of strata, not a numerical error.
2. **The S3 null result depends on an arrival-timing assumption the authors did not settle.** With random placement,
   packet and fluid models agree. With periodic (even) placement:
   - Q2/split − Q1 worst-flow is +5.7 pp pooled and +40 pp in gaming-heavy smooth;
   - Q2/full − Q1/scaled is +5.8 [1.7, 10.6] pp, which would pass the claim rule;
   - K3/split − Q1 flips sign (fluid −3.0, packet +1.15).

   The agreement test in `packet_validation_even.md` labels that sign flip "yes" because both CIs include 0. That test
   has no power. Cloud-gaming downlink is frame-periodic (60 fps bursts), so periodic arrivals are not a corner case.
   The spec says PSNow/Stadia captures exist; packet timings from those captures would decide which placement is
   realistic. Until then, "no number of queues per class improves on one queue per class" is not established.
3. **The recommended design wins on memory and has an unmeasured delay cost.**
   - `Q1/scaled` gives each class n_flows × its buffer. The S5 oracle compares it with designs that have 1/n_flows of
     that memory, so its 81 % match rate (vs 59 % for Q1) is mostly a memory effect. The authors say this themselves
     in S3.
   - Best-effort delay is not measured at all. With the pooled buffer the best-effort queue holds up to 0.06–0.44 s of
     traffic at full link rate. Under strict priority best-effort drains at the residual rate, so real best-effort
     sojourn can be several times that. A SIGCOMM audience will read this as bufferbloat.
   - Gaming p95 rises from 3.6 to 12.9 ms (+255 %).
   - The pooled gaming buffer takes up to 103 ms to drain at full link rate, above the 50 ms budget. The SLA uses the
     per-second *mean* delay, which hides this tail.
4. **The RL controller hardly adapts.** In 478 of 1000 unseen RL runs the agent never leaves `ADM-0|Q2/full|O-SP`
   (`pipelines_used`). Most of the rest alternate between Q2/full and Q1/scaled. Episodes are 65 s long, which is 12
   decisions. The training curves plateau at about −10 because the SLA penalty dominates. The authors document the
   reward's lack of signal in infeasible intervals (finding 4). "RL = fixed winner within noise" is therefore mainly
   "RL ≈ a different fixed design (Q2/full)". The null result is valid for this agent and reward. It says little
   about adaptivity in general, and the authors word it carefully.
5. **The simple rule is weaker than the spec's description.** The spec says "switch", but the rule switches **for
   good** and never reverts. A reversible rule with hysteresis is the obvious stronger baseline.
6. **The WRR/WFQ collapse follows largely from the parameter choices.**
   - Voice is offered at 0.12 Mbps per flow against a 0.064 Mbps guarantee, and gaming at 12 vs 10 Mbps, so weights
     equal to the guarantees must under-serve them.
   - The spec's open question 2 (per-flow vs aggregate voice rate) is still unresolved.
   - WFQ-D recovers 41 pp but is still −29 pp, and the package gives no mechanistic explanation of the remaining
     gap. Without one, "strict priority beats WFQ" may reflect how the guarantees were set rather than a
     scheduling property.
7. **Reproducibility gaps.**
   - `code_snapshot/SHA256SUMS` lists `traces/be_traces.json` and `traces/gaming_traces.json`. Neither file is in the
     snapshot: `sha256sum -c` fails on both. SUMMARY claims the snapshot "incl. the trace files".
   - The RL checkpoints are recorded only by SHA prefix.
   - The work tree is uncommitted (`git_dirty = True` on every row).
   - The statement "re-running the round-1 sweep reproduced every round-1 number exactly" has no CSV behind it.
8. **The findings are not new relative to prior work.** That strict priority with per-class FIFOs protects
   guaranteed classes, that per-flow queues protect against synchronised tail-drop lock-out, and that DRR quanta
   matter are all textbook results (CBQ/DiffServ, DRR/SCFQ, the lock-out literature). The package has no related-work
   positioning (acknowledged in BLOCKERS B2). **This cannot be fixed by more simulation.**
9. **There is no hardware or testbed confirmation** (BLOCKERS B1). The spec defers it (§8), but a SIGCOMM paper would
   need it. **This cannot be fixed within a simulator project.**
10. **Minor points.**
    - The oracle match tolerance max(1 pp, 5 %) is generous, and match rates are not tested for sensitivity to it.
    - There is no multiple-comparison correction across the many paired tests.
    - The S5.4 no-starvation table omits `Q1/scaled|O-SPF` and `Q2/full|O-SPF`, although S6 then uses
      `Q1/scaled|O-SPF` as "no-starvation fixed".
    - `controllers.csv` lacks the spec's G5 `admission_config / queue_config / inner_rule / outer_rule` columns for
      the pipelines used.
    - The S6 Pareto figure truncates the RL labels.
    - `pareto_*.png` wastes about 40 % of its width on empty space.
    - §6 and §5 finding 6 cite `.md` tables instead of CSVs.

## 4. Scores (1–5)

| Criterion | Score | Comment |
|---|---|---|
| Novelty | 1 | Confirms known scheduling results in a specific simulator; no positioning |
| Significance | 2 | Useful internal design guidance; conclusions not yet robust to arrival timing or delay cost |
| Technical soundness | 3 | Numbers correct and paired; stratum-selective conclusion in S6; S3 null result rests on a placement assumption; best-effort delay unmeasured |
| Evaluation rigor | 3 | 200 paired scenarios, CIs, oracle, seen/unseen, feasibility strata, 5 RL seeds, packet cross-check; weak simple-rule baseline, no BE delay, no memory-matched oracle, synthetic periodicity unresolved |
| Reproducibility | 3 | Hashes on every row, commands documented; traces missing from snapshot, checkpoints not archived, tree uncommitted |
| Clarity | 4 | Clear tables and naming, every term defined; one misattributed number (§7.2), truncated figure labels |

## 5. Blocking issues

1. **S6 conclusions ignore the feasible stratum, where the claim rule is met.** In the 161 feasible scenarios on
   unseen traffic, the tuned simple rule reduces starvation by −1.68 pp [−3.12, −0.50] (−36 %) at −0.55 pp worst-flow
   SLA and +0.37 pp best-effort, tuned on training traffic only. The per-scenario oracle shows −1.82 pp (−39 %)
   starvation headroom. Under the spec 6.5 decision rule, the 10 %-floor designs beat the fixed winner in that
   stratum on both seen and unseen traffic. SUMMARY §5 findings 1, 3 and 5 are therefore not supported as written.
   *Evidence that resolves it:*
   - Apply the claim rule and the 6.5 decision rule to every metric (including starvation) **per stratum**
     (feasible / infeasible) and per regime, in one table taken from `controllers_with_oracle.csv`.
   - State the winning controller or design per stratum.
   - Rewrite findings 1, 3 and 5 so that they either accept the feasible-stratum starvation improvement or give a
     pre-registered reason (for example a minimum absolute effect) for not counting it.

   (Fixable in the simulator: analysis only.)
   **Fix (round 3):** New per-set × stratum (all/feasible/infeasible) × regime claim-rule table for every controller and metric incl. starvation and delays (`results/csv/s6_claims.csv`, 1 386 verdicts; IMPROVES rows in `s6_controllers.md`) and the spec 6.5 decision-rule winner per stratum. SUMMARY §5 now states: in feasible scenarios all three floor-based controllers reduce starvation by 36–79 % at < 1.4 pp worst-flow SLA (passes the rule, replicates on seen and unseen) and the 6.5 winner there is the no-starvation fixed design; findings 1, 3, 5 rewritten accordingly. A replication rule (seen and unseen; all RL seeds or pooled) was added because of the 1 386 comparisons.

2. **The S3 null result ("more queues per class never help") is not robust to packet timing.** With periodic
   placement, packet-level Q2 − Q1 worst-flow SLA is +5.7 pp pooled and +40 pp [10, 70] in gaming-heavy smooth.
   Q2/full − Q1/scaled is +5.8 [1.7, 10.6] pp, which would pass the claim rule. The agreement test calls a fluid/packet
   sign flip (K3/split −3.0 vs +1.15) "agreement". §7.2 also misattributes the pooled +5.7 to gaming-heavy smooth.
   *Evidence that resolves it:*
   - Drive the packet-level model with packet timings taken from the PSNow/Stadia captures, or failing that a
     frame-periodic gaming source with measured jitter.
   - Rerun S3 (Q1, Q2/split, Q2/full, Q1/scaled, K3) at packet level on all 200 scenarios, per traffic model, with
     paired CIs.
   - Replace the "both CIs include 0" agreement test with an equivalence test against a stated margin (for example
     ±2 pp).
   - Restate S3 finding 1 according to the result.

   (Fixable in the simulator.)
   **Fix (round 3):** Packet model driven by frame-periodic gaming (60 fps bursts, 2 ms jitter, voice every 20 ms), unpaced and paced over 4 ms, on all 200 scenarios with memory designs added (`packet_validation_frame.csv` config 50c46c6ba792, `packet_validation_frame_paced4ms.csv` config 297b769b16fb); per-model S3 tables and an equivalence test (±2 pp on the fluid–packet discrepancy) replace the sign test (§2 and §3 of each `packet_validation_*.md`). S3 restated in SUMMARY §2: at equal memory per-flow queues are never ≥ 5 % better (all timings); split buffers are much worse under frame bursts (−7.5 to −26 pp); memory helps only under frame bursts. The +5.7 pp attribution error is corrected (§7.2 now cites the per-model lock-out, not the pooled number). Real PSNow/Stadia packet timestamps are not available (10 ms bins), stated as an assumption.

3. **The recommended design is chosen without its delay cost and at unequal memory.** Best-effort delay is not
   measured. The fixed winner has n_flows× buffer memory: up to 0.44 s of best-effort buffer at full link rate, and
   gaming p95 3.6 → 12.9 ms.
   *Evidence that resolves it:*
   - Report best-effort delay p50/p95/p99 (queue sojourn), and gaming p99, for Q1, Q1/scaled and Q2/full, per
     traffic model. This can be computed from the stored series or by adding a column.
   - Rerun the S5 oracle and match rates either at equal total memory for every design, or with memory as an
     explicit swept dimension (1×, 2×, n×).
   - Re-state the "fixed winner" only if it still wins once best-effort delay is part of the decision (at minimum
     reported alongside it).

   (Fixable in the simulator.)
   **Fix (round 3):** Best-effort p50/p95/p99 and gaming p99 added to every run (`pl_metrics.py`); memory swept as an explicit dimension (1x, 2x, 3x, n x; new designs Q1/x2, Q2/x2; column `memory_budget`); oracle recomputed at equal memory (`oracle_match_by_memory.csv`): at every budget Q1 + SP leads (91–98 % of feasible). The recommendation is restated as Q1 + SP at 1x memory, with the memory/delay trade-off reported (SUMMARY §2.4, §4.1). Packet level shows the fluid model under-estimates best-effort sojourn delay (§7.3).

4. **The frozen snapshot does not reproduce the results.** `results/code_snapshot/SHA256SUMS` lists
   `traces/be_traces.json` and `traces/gaming_traces.json`, but the files are absent (`sha256sum -c` fails for both),
   contrary to SUMMARY's statement. The RL checkpoints are not archived, and the round-1 reproduction claim has no
   CSV.
   *Evidence that resolves it:*
   - Add the traces, or their exact source path plus hash, to the snapshot and make `sha256sum -c` pass.
   - Archive `ppo_chooser_s0..4.zip` with full SHA-256.
   - Add the round-1 vs round-2 reproduction diff as a CSV.
   - Commit the work tree, or record the diff against `7503f817`.

   (Fixable.)
   **Fix (round 3):** Traces and all five checkpoints copied into `results/code_snapshot/` with full SHA-256 (`sha256sum -c SHA256SUMS`: 30/30 OK); `GIT_STATUS.md` documents that `scripts/rl/` is untracked (so the diff vs 7503f817 is the whole directory); `results/csv/reproduction_check.csv`: independent rerun identical (max diff 0.0) and 19 round-1 values reproduced within 0.005.

5. **One spec §9 "before the next meeting" deliverable is missing: the slides** ("every term defined on the slide,
   no aggregate scores, per-model tables in backup"). SUMMARY §9 says the slides are not produced.
   *Evidence that resolves it:* the slide deck generated from the CSVs and tables. This is a spec-completeness item,
   not a scientific one. (Fixable.)
   **Fix (round 3):** Slides generated from the CSVs: `results/slides/scheduling_results.pptx` and `.pdf` (25 slides; terms defined on slide 2; no aggregate scores; per-model tables in backup), script `scripts/rl/pl_slides.py`.

6. **[Cannot be fixed within a simulator project; deferred by the spec §8/§9, so it does not count against this
   round's decision.]** Hardware/testbed confirmation of the headline design (SP + one FIFO per class) against Q2,
   O-SPF and WFQ on the Open5GS/UERANSIM testbed.
   **Fix (round 3):** Not fixable within a simulator package: `results/BLOCKERS.md` B1.

7. **[Cannot be fixed within a simulator project: novelty vs prior work; does not count against this round's
   decision.]** Positioning against class-based and fair-queueing scheduling literature (CBQ/DiffServ PHBs, DRR/SCFQ,
   tail-drop lock-out, learned schedulers), and a statement of what is new beyond confirming known results in this
   setting.

   **Fix (round 3):** Not fixable within a simulator package: `results/BLOCKERS.md` B2.

## 6. Non-blocking suggestions

- Strengthen the simple-rule baseline with a reversible variant (hysteresis, reverting to strict priority when
  best-effort recovers), tuned on training traffic.
- Explain the RL agent's near-constant choice of `Q2/full|O-SP`. Report the action distribution per traffic model and
  test longer episodes (more than 12 decisions). Consider a reward that stays informative in infeasible intervals, for
  example gated per flow rather than per interval, or constrained PPO as the spec's "later" item.
- Test WRR/WFQ with offered rates at or below the guarantees, or with weights from MBR. Resolve spec open question 2
  (voice 64 kbps per flow vs about 0.1 Mbps aggregate) before generalising "SP beats WFQ".
- Test oracle match rates for sensitivity to the best-effort tolerance (for example 0.5 pp / 1 pp / 5 %) and to ε.
- Use a delay SLA on p95 per flow-second as well as the mean, at least as a sensitivity check. Gaming's 50 ms budget
  concerns tail delay.
- Add `Q1/scaled|O-SPF` and `Q2/full|O-SPF` to the S5.4 no-starvation table so that S5.4 and S6 use the same
  candidate set.
- Add the G5 pipeline columns to `controllers.csv`. Fix the truncated labels in `s6_pareto_*.png` and the empty
  panel area in `pareto_*.png`.
- Cite CSVs, not `.md` tables, for §5 finding 6 and §6. Consider a Holm correction, or at least a note on the number
  of paired tests.
- Report per-regime S6 tables (light / near-capacity / overload), as G3 requires every result to carry a regime.

## 7. Decision

Decision: weak reject
