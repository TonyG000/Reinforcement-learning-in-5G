# Review, round 8: scheduling-stage results package (simulator)

Reviewer role: SIGCOMM PC member. Inputs read: the spec (`5g_pipeline_next_steps.md`), `results/SUMMARY.md` and the
files it links (REWARD, REPRODUCE, PREREGISTRATION, CODEBASE_MAP, BLOCKERS, `code_snapshot/GIT_STATUS.md`,
`code_snapshot/SHA256SUMS`), `results/tables/*.md`, the CSV/JSON files, the figures and the 45-page slide PDF. I did not
read any source code or earlier review files.

## 1. Summary of the submission

The package evaluates the queueing and scheduling stage of a 5G downlink pipeline (voice / gaming / best-effort in
front of one N3 bottleneck) in a 10 ms fluid simulator, and checks the fluid results with a packet-level model. It
covers spec tasks G1-G7, S1-S6, the reward write-up and the slides. The main results are:

- **S3 (queues and buffer memory).** Under the fluid model and random packet timing, per-flow queues (Q2) are not
  ≥ 5 % better than one FIFO per class (Q1), either at 1x memory or at equal memory. Splitting a class buffer is
  harmful when gaming arrives as 60 fps frame bursts. Whether extra memory helps depends on the packet timing.
- **S4 (outer rules).** Strict priority V > G > BE gives the best worst-flow SLA. Every rule that gives best-effort
  more (SPF, WRR/WFQ with the spec's guarantee weights, demand weights, FIFO) costs more than 2 pp of worst-flow SLA. A
  two-colour token bucket never helps under strict priority.
- **S5 (sweep and oracle).** 36 designs × 200 scenarios, with oracle match rates per traffic model, per feasibility
  stratum and per memory budget. The recommended default is token bucket off + Q1 + SP at 1x memory. The package
  names the four models where this default does not hold.
- **S6 (adaptive controllers).** The protocol follows spec §6: the simple rule is tuned on training traffic, 5 PPO
  seeds are trained with a gated reward, and there is a 32-design menu and an oracle. There are two pre-registered
  confirmations on fresh seeds:
  - Seeds 20-59: H1-H4 confirmed, H5-H6 not.
  - Seeds 60-99: RL is necessary against the spec's simple rule in gaming overload (H8), not necessary against it in
    feasible scenarios (H9), and not necessary against an SLA-keyed floor rule tuned on training traffic (H7).
  - The RL gain in overload is openly framed as a trade-off: fewer in-profile gaming bytes and more gaming delay in
    exchange for more best-effort.

## 2. Strengths

1. **The numbers are reproducible and match the CSVs.** I recomputed 30+ numbers from run-level CSVs and all
   matched within bootstrap resampling noise; details are in the verification log below. `sha256sum -c` on the code
   snapshot passes for all 31 files. Every run-level CSV carries one `config_hash` and `source_hash = c3220b3b6080`.
   The determinism check shows a max absolute difference of 0.0 over 7200 runs.
2. **The statistics are unusually disciplined for a systems paper:**
   - scenarios are paired across all designs and controllers;
   - 20 seeds per model;
   - 95 % bootstrap CIs everywhere;
   - an explicit claim rule;
   - an exploratory → replicated → pre-registered pipeline, with the pre-registration JSON hashed and two fresh seed
     blocks (20-59, 60-99).
3. **Negative and null results are stated plainly:**
   - H5 and H6 fail;
   - "RL not necessary" against the SLA-keyed rule;
   - RL training succeeds in only 2 of 5 seeds;
   - the worst-flow metric is saturated in the infeasible stratum, so the RL gain is labelled a trade-off, not an
     improvement.
4. **The baselines are strong:**
   - the oracle over all 32 menu designs;
   - the best fixed design per stratum, chosen after the fact (which favours the baseline);
   - equal-memory controls (`Q1/scaled` vs `Q2/full`);
   - three non-learned adaptive rules (spec rule, tuned rule, toggle rule, SLA-keyed rule).
5. **The packet-level validation is informative.** It uses four packet timings, and replays the RL pipeline
   sequences at packet level against the best fixed design chosen within each timing. It shows which conclusions
   depend on timing (split buffers, the best fixed design in overload) and which do not (the S6 headline).
6. **Assumptions are written into the outputs:**
   - buffer policy, dispatch, one flow per device;
   - the frame model marked as an assumption;
   - the fluid under-estimate of best-effort delay;
   - the held-out split covering only best-effort shapes.
7. **The spec terms are handled correctly.** The codebase map finds that the legacy "yellow tier" is not a plain
   token bucket (it is a low-priority overflow). The package reports it separately as `LEGACY-OVF` and does not
   silently redefine it.

## 3. Weaknesses

1. **The worst-flow SLA metric is saturated in the stratum where adaptivity matters** (39/200 infeasible scenarios).
   - RL − `Q2/full|O-SP` worst-flow is exactly 0.00 at packet level under both frame timings, and +0.55 identically
     for several controllers in the fluid model.
   - As a result, the primary SLA guard of the claim rule cannot detect the real cost there: in-profile gaming
     −1.2 to −1.6 pp, and 18/39 scenarios with gaming p95 > 50 ms vs 0/39 for the best fixed design.
   - The authors acknowledge this, and add an in-profile guard, which passes only at the point estimate.
   - The consequence: H1/H2 are "confirmed" under the letter of the claim rule but are not an SLA-neutral
     improvement. The SUMMARY says so clearly, and I agree with that framing.
2. **The rule tested in H7 was chosen with a criterion designed after the round-7 results.**
   - The round-7 held-out result was that the (0.1, 0.1) setting failed step 1 on unseen evaluation seeds.
   - The new criterion is "match RL's worst-flow operating point"; the threshold and floor were then chosen on
     training traffic only.
   - This is a researcher degree of freedom informed by evaluation data. It is mitigated by the pre-registration on
     never-used seeds 60-99.
   - It does not violate rule (d) for any improvement claim, because H7 is a null finding (RL not necessary).
3. **The fluid model and the packet model disagree where it matters.**
   - Under frame timing, the fluid choice of best fixed design in overload (`Q2/split|O-SP`) collapses to 0-9 %
     worst-flow SLA at packet level.
   - The pre-registered H1 baseline therefore depends on the timing assumption. The packet replay covers this only
     partly: the "best fixed at packet level" is chosen from 8 fixed designs, not the 32-design menu.
   - The real packet timing of cloud gaming servers was not measured, as the authors state.
4. **RL training is unreliable.** Only 2 of 5 seeds learn the useful SP ↔ floor toggle. Pooled over seeds, the
   infeasible best-effort gain is +1.98 [−2.69, 7.32]. The authors attribute this to a reward blind spot (61 % of
   intervals in overload carry no best-effort term). This is reported, not fixed.
5. **The held-out split (as defined by the spec) changes only the best-effort shape.** Under SP it therefore cannot
   test SLA generalisation: worst-flow SLA of fixed designs is identical on seen and unseen. This is acknowledged
   (§5 Finding 6).
6. **The paired sets and the natural draws give opposite difficulty pictures.**
   - In the paired seen/unseen sets, the unseen set is not easier.
   - In the natural draws (`difficulty_natural.md`), the unseen subset is clearly easier: oracle worst-flow 96.7 % vs
     86.3 %, over only 33 scenarios from 3 models.
   - The SUMMARY only links that table and does not say so. Spec G4 asks for this to be stated explicitly, since it
     is the likely explanation of the old "unseen scores higher" anomaly.
7. **The slides and the SUMMARY disagree on one nuance.**
   - Slides 3 and 17 say the fluid model "UNDER-estimates" best-effort sojourn delay, quoting means (packet p95
     1582 ms vs fluid 363 ms). I verified these from `packet_validation_random.csv`.
   - The SUMMARY (§7.3) correctly reports that the median difference is +0.2 ms, 65 % of scenarios are positive, and
     the under-estimate is confined to a subset of long-starvation scenarios. The slide statement is a mean-driven
     generalisation.
8. **The 3x memory row of the equal-memory oracle table is uninformative.** It contains only two K3 designs, so
   "100 % match" is trivial. The 2x row contains only two designs. Both are footnoted, but the table still reads as
   evidence.
9. **Novelty is limited.** "Strict priority + one FIFO per class" is textbook DiffServ/EF practice. The adaptive
   result reduces to "turn on a best-effort floor when SLA misses occur". This is appropriate for an internal
   engineering round, but is not a research contribution by itself (see BLOCKERS B2).

## 4. Scores (1-5)

| criterion | score | comment |
|---|---|---|
| Novelty | 2 | Confirms textbook scheduling practice; the adaptive finding is a null result for RL. Not a round-8 criterion (BLOCKERS B2). |
| Significance | 3 | Useful, well-calibrated guidance for the pipeline design; it settles the spec's "is RL necessary" question on the tested traffic. |
| Technical soundness | 4 | Claims match the data and limitations are stated. Metric saturation and fluid-vs-packet disagreement limit the strength of the overload conclusions. |
| Evaluation rigor | 4 | Realistic traces plus synthetic shapes, oracle and strong non-learned baselines, CIs, ablations (memory, timing, weights), held-out traffic, and two pre-registered confirmations. Loses a point because the held-out split cannot test SLA generalisation and RL seed variance is large. |
| Reproducibility | 5 | Hashed code snapshot (verified), config hashes on every CSV, a deterministic rerun identical to 0.0, command table. |
| Clarity | 4 | Dense but precise; every number cites a CSV, config hash and script; slides define every term. Minor slide/summary mismatch (W7) and the unstated natural-draw difficulty result (W6). |

## 5. Blocking issues

Judged against spec §9 "Before the next meeting", within the scheduling owner's scope: codebase map, G1-G7, S1-S6,
the reward write-up and the slides. All of these are delivered and I could verify them. A1-A3 are Dev A's. Q3, the
three-colour bucket, hardware, safe RL and multi-agent work are deferred by the spec.

**Blocking issues that count against this round's decision:**

None

**Non-counting items (listed for completeness; they do not count against this round's decision):**

- (a) **Hardware / testbed confirmation of the recommended design and the S6 trade-off.** This cannot be fixed within
  a simulator project, and the spec defers it (§8). Resolving evidence: a testbed run of Q1+SP vs Q2 vs SPF on a
  subset of the traffic models with the G2 metrics (BLOCKERS B1).
- (b) **Positioning against prior work (novelty).** This cannot be fixed by any rerun and the spec does not ask for
  it this round. Resolving evidence: a related-work section covering DiffServ/CBQ/DRR/WFQ and learned schedulers,
  with a novelty statement (BLOCKERS B2).

## 6. Non-blocking suggestions

1. **State the natural-draw difficulty result in SUMMARY §5.E.** In the natural draws the unseen subset is easier
   (oracle worst-flow 96.7 vs 86.3 %, 33 scenarios from 3 models). This explains the old "unseen > seen" anomaly,
   which is why the paired sets were introduced.
2. **Align slides 3 and 17 with SUMMARY §7.3** on the best-effort delay under-estimate. Report the median (+0.2 ms)
   and the share of scenarios (65 %) next to the mean, or say "in long-starvation scenarios".
3. **Use an SLA guard that is not saturated in the infeasible stratum,** for example in-profile gaming delivery, or
   the gaming p95-over-budget scenario count, with a CI-based non-inferiority margin. Pre-register it as the primary
   guard there. H1 and H3 currently pass their 2 pp guards only at the point estimate.
4. **Choose the packet-level "best fixed design" from the full 32-design menu**, not 8 designs, so that the
   replay comparison is as strong as the fluid one.
5. **Fix the reward blind spot and report the success rate over more seeds (e.g. 10).** The candidate fix is a
   feasibility-aware gate. "Model-selected checkpoint" is currently one lucky seed out of five.
6. **Add a held-out gaming shape** (for example unseen PSNow/Stadia sessions, or a new frame-rate model) so the
   unseen set can test SLA generalisation, not only best-effort generalisation.
7. **Drop or grey out the 2x and 3x rows of the equal-memory oracle table,** or state in the row itself that the
   candidate set has only 2 designs.
8. **Evaluate the feasibility-keyed controller** that the conclusions name as the natural next step. It is the
   cheapest non-learned competitor.

## Verification log (numbers recomputed from run-level CSVs)

All recomputed values match the SUMMARY; CI endpoints differ only by bootstrap RNG (≤ 0.4 pp).

**`fixed_designs.csv`** (config `1c661c53cda3`):

| # | quantity | SUMMARY | recomputed |
|---|---|---|---|
| 1 | Q2 split − Q1, worst-flow SLA | +0.21 | +0.21 [−0.63, 1.07] |
| 2 | K3 split − Q1, worst-flow SLA | −2.00 | −2.00 |
| 3 | Q1 2x − Q1, worst-flow SLA | +0.60 | +0.60 |
| 4 | Q1 n x − Q1, worst-flow SLA | +1.13 | +1.13 |
| 5 | Q2 full − Q1, worst-flow SLA | +1.68 | +1.68 |
| 6 | Q2 n x − Q1 n x (equal memory), worst-flow SLA | +0.55 | +0.55 |
| 7 | O-SPF − SP, worst-flow / best-effort / starvation | −5.81 / +5.29 / −16.25 | −5.81 / +5.29 / −16.25 |
| 8 | O-WRR − SP, worst-flow / best-effort | −70.24 / +11.09 | −70.24 / +11.09 |
| 9 | O-FIFO − SP, best-effort | +21.02 | +21.02 |
| 10 | token bucket on − off, best-effort | −16.04 | −16.04 |
| 11 | O-WFQ-D − SP, worst-flow | −28.88 | −28.88 |
| 12 | O-SP-G − SP, worst-flow / voice SLA | −4.61 / 83.3 % | −4.61 / 83.3 % |
| 13 | Q1 2x − 1x, best-effort (natural / seen / unseen) | +1.92 / +2.01 / +2.43 | +1.92 / +2.01 / +2.43 |
| 14 | Q1 2x − 1x, gaming p99 | +2.16 ms | +2.16 ms |
| 15 | Q1 n x − 1x, gaming p95 | +9.26 ms | +9.26 ms |
| 16 | feasibility split; infeasible per model | 161 / 39; 18/13/5/2/1 | 161 / 39; 18/13/5/2/1 |

**`fixed_unseen.csv` / `fixed_seen.csv`:**

| # | quantity | SUMMARY | recomputed |
|---|---|---|---|
| 17 | Q1+SP starvation, unseen (all / feasible) | 18.2 / 4.2 % | 18.22 / 4.18 % |
| 18 | infeasible-overload Q2 full − Q1 scaled, n = 34: worst-flow / gaming SLA / best-effort unseen / best-effort seen | +3.84 / +5.23 / +0.20 / +0.16 | +3.84 / +5.23 / +0.20 / +0.16 |

**`oracle_match_by_memory_scenarios.csv` and `oracle_match.csv`:**

| # | quantity | SUMMARY | recomputed |
|---|---|---|---|
| 19 | per-model match for Q1 and Q2 split; ALL | Q1 79, Q2 split 78 | 79 / 78 |
| 20 | Q2 split − Q1 match rate | −1.0 [−6.0, 3.5] | −1.0 [−6, 4] |
| 21 | per-budget best design (1x / 2x / 3x / n x) | 79.0/91.3, 92.5/98.1, 100/100, 91.5/96.9 | same |
| 22 | Q1/scaled match, all 200 | 71.0 | 71.0 |

**`controllers_with_oracle.csv` + `menu_fixed.csv`:**

| # | quantity | SUMMARY | recomputed |
|---|---|---|---|
| 23 | unseen controller table (all 15 rows) | as printed | matches, e.g. RL s2 87.55 / 48.90 / 12.65 / 0.22; oracle 87.9 / 56.4 / 10.0 / voice 98.3 |
| 24 | best fixed design per stratum by the 6.5 rule | feasible `Q1/scaled|O-SPF`, infeasible `Q2/split|O-SP` | confirmed |
| 25 | table A, RL − best fixed (infeasible), unseen: worst-flow / best-effort / starvation / gaming p95 / in-profile | +0.55 / +8.44 (+67.6 %) / −28.41 / +38.32 / −1.50 | same |
| 25 | table A, seen: best-effort / in-profile | +9.86 / −2.17 | same |
| 26 | gaming p95 > 50 ms, RL vs best fixed (unseen / seen) | 18/39 vs 0; 16/39 vs 0 | same |
| 27 | oracle in infeasible scenarios: worst-flow / voice / best-effort / starvation | 49.3 / 91.2 / 45.6 / 39.8 | same |
| 28 | difficulty (paired sets): ρ / best-effort peak-to-mean seen / unseen / CV | 1.196 / 2.04 / 4.02 / 0.42 vs 0.82 | same |
| 29 | pooled seed mean, RL − fixed winner, best-effort (all / feasible / infeasible) | −0.81 / −1.48 / +1.98 | same |

**`controllers_confirm.csv`** (config `db081a8ef079`):

| # | quantity | SUMMARY | recomputed |
|---|---|---|---|
| 30 | H1-H6 differences, relative %, worst-flow diffs | as printed | all match, e.g. H1 seen +8.25 (+116.2 %), wf +1.15; H3 unseen −2.42 (−75.0 %), wf −1.34 |
| 31 | in-profile gaming, RL − best fixed (seen / unseen) | −1.63 / −1.21 | −1.63 / −1.21 |

**`s6_h7_runs.csv`** (config `36bee6d9a145`):

| # | quantity | SUMMARY | recomputed |
|---|---|---|---|
| 32 | H7 / H8 / H9 worst-flow and best-effort, seen and unseen, seeds 60-99 | as printed | all match, e.g. H8 unseen +31.41 / −12.70 |
| 33 | round-7 setting (0.1, 0.1): RL − rule worst-flow, unseen (evaluation / fresh) | +2.27 / +3.12 | +2.27 / +3.12 |

**`packet_validation_*.csv` and `packet_replay_*.csv`:**

| # | quantity | SUMMARY | recomputed |
|---|---|---|---|
| 34 | S3 packet table cells | as printed | all match, e.g. frame unpaced Q2 split −26.1 (−37.5 %); periodic equal-memory +5.8 (+7.2 %) |
| 35 | best-effort delay, packet − fluid | median +0.2, mean +1218, 65 % positive, n = 89 | same |
| 36 | packet replay, RL − best fixed at packet level (best-effort) | random +8.30, paced +9.36, frame +9.34, worst-flow 0.00 | same |

**`reproduction_check.csv`:** max absolute difference 0.0 for the determinism rows; 0.1201 overall (round-1 values).

**Code snapshot:** `sha256sum -c SHA256SUMS` passes for 31/31 files.

**Slides vs SUMMARY:** consistent on every table I compared (S3, S4, oracle match, unseen/seen controllers, H1-H9,
gaming cost, extra baselines, packet timing, difficulty, conclusions). The one exception is the best-effort-delay
wording (W7).

**Claim rule audit.** Every bolded or "confirmed" improvement passes (a) ≥ 5 % relative, (b) CI excluding 0, and (d)
no held-out tuning. For (c) (worst-flow not below −2 pp), each passes at the point estimate; H3's CI reaches −2.38 pp,
which is disclosed. Findings that fail the rule (Q2 vs Q1 at equal memory in the fluid model, H5, H6, pooled RL) are
reported as not passing. The null findings (H7, H9; no queue-count effect) are supported by the data.

Decision: accept
