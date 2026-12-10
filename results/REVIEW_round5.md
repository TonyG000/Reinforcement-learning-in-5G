# Review, round 5: scheduling-stage results package (simulator)

Reviewer role: SIGCOMM PC member, no prior context. Inputs read: the spec (`5g_pipeline_next_steps.md`), `results/SUMMARY.md`
and the files it links (REWARD, REPRODUCE, PREREGISTRATION, CODEBASE_MAP, BLOCKERS, tables, code_snapshot GIT_STATUS and
SHA256SUMS), the figures, the slide PDF (all 27 pages) and the CSV/JSON files. No source code and no earlier review was read.

## 1. Summary of the submission

The package evaluates the queueing and scheduling stage of a 5G downlink pipeline (voice, gaming, best-effort classes in
front of a single N3 bottleneck) in a 10 ms fluid simulator, with a packet-level model used as a check. It covers spec tasks
S1 to S6 plus shared groundwork G1 to G7. The main findings are:

* **S3.** At equal memory, per-flow queues (Q2) are not at least 5 % better than one FIFO per class (Q1) in the fluid model.
  Splitting a class buffer across queues is harmful under 60 fps frame-burst arrivals. Whether more memory helps depends on
  the packet timing assumed.
* **S4.** Strict priority V > G > BE has the best worst-flow SLA. The spec's weighted round robin and weighted fair queueing
  with guarantee-derived weights fail badly (−70 pp worst-flow SLA). The two-colour bucket never helps under strict
  priority.
* **S5.** Token bucket off, Q1 and strict priority is the best fixed design at the 1x, 2x and n x memory budgets. It
  matches the oracle in 71 % of all scenarios, 81 % of feasible ones and 28 % of infeasible ones.
* **S6.** A pre-registered confirmation on 400 fresh scenarios gives three results:
  * H3 and H4: in feasible scenarios, a best-effort floor (fixed design or simple rule) reduces starvation.
  * H1 and H2: in infeasible (gaming-overload) scenarios, one RL checkpoint selected on training traffic gains best-effort
    (+7 to +8 pp) and cuts starvation (−25 to −27 pp) compared with the best fixed design, at no worst-flow SLA loss.
  * H6: over all scenarios, RL does not beat the fixed winner.

  RL training is unreliable: 2 of 5 seeds learn the useful behaviour, and the result pooled over seeds is null.

## 2. Strengths

* **The numbers reproduce.** I recomputed more than 25 numbers in SUMMARY.md from the run-level CSVs with my own paired
  bootstrap, and every point estimate matches:
  * S3 fluid column: Q2 1x +0.21, K3 1x −2.00, Q1 2x +0.60, Q1 n x +1.13, Q2 n x +1.68, Q2 n x − Q1 n x +0.55.
  * Gaming delay cost of memory: p99 +2.16 and p95 +9.26.
  * All seven S4 rows on all three metrics, for example O-SPF −5.81 / +5.29 / −16.25 and O-FIFO −71.24.
  * O-SP-G voice SLA 83.3 %.
  * Q1 2x best-effort gain: +1.92 natural, +2.01 seen, +2.43 unseen.
  * Starvation under Q1 + SP on unseen traffic: 18.2 % overall, 4.2 % in feasible scenarios.
  * S5 finding 2: +3.84, +5.23, +0.20 and +0.16.
  * Feasibility split 161 / 39, with the per-model infeasible counts.
  * Oracle match for 71.0 / 81.4 / 28.2 and the five other designs. I re-implemented the oracle independently.
  * Every row of the S6 unseen controller table (worst-flow, best-effort, starvation, voice and switches, with switches
    rounded from 0.215 and 3.145).
  * Table A for the model-selected RL on seen and unseen (+0.55, +8.44 / +9.86, −28.41 / −32.25, +38.32 ms), plus the
    18/39 and 16/39 gaming-p95 counts.
  * Per-model best-effort headline: 10.82, 0.00, 0.11, 4.21, 14.02.
  * Pooled infeasible result +1.98, with per-seed means 0.18 / −4.14 / 9.59 / −2.57 / 6.83.
  * Interval shares 16.4 / 5.5 / 61.3 %.
  * All 12 rows of the H1–H6 confirmation, including the worst-flow differences.
  * Packet-level S3 cells: −26.1, +5.8, +3.9, +8.9. Best-effort p95 1582 ms at packet level vs 363 ms fluid.
* **The rerun is deterministic.** The rerun of the fixed-design sweep is identical after aligning rows (0.0 difference on
  every numeric column). `sha256sum -c` passes for all 31 files in the code snapshot, including the traces and the five
  checkpoints. Every run-level CSV carries a single config hash and the same source hash `4e806fc6413f`.
* **Claims are disciplined.** The claim rule is applied consistently. Exploratory claims must replicate on both sets, and
  the S6 headline was pre-registered and confirmed on 400 fresh scenarios never used before. Negative results are reported
  as such: H5 and H6 fail, the pooled RL result is null, RL does not help in feasible scenarios, and training is unreliable.
* **Baselines are strong.** Every one of the 32 menu designs is run as a fixed controller, the per-scenario oracle is
  included, and the best fixed design is chosen per stratum after the fact. That choice favours the baseline. The simple
  rule and the toggle rule were tuned on training traffic only.
* **Assumptions and limitations are stated openly:**
  * the packet-timing sensitivity;
  * the fluid model's under-estimate of best-effort delay;
  * that the held-out set only tests the best-effort shape;
  * the reward's blind spot in infeasible scenarios;
  * the round-5 fix to the best-effort metric, including its size.
* **The spec's corrections have been carried out:** real WRR/WFQ weights, K3 isolated from the outer rule, both buffer
  policies, the old "yellow tier" documented as it actually is in the code, and no combined score anywhere.

## 3. Weaknesses

W1. **The RL headline hides a cost to the protected class.** I recomputed this from `controllers_confirm.csv` and
`controllers_with_oracle.csv`. SUMMARY's phrase "at unchanged worst-flow and voice SLA" is true for the binary per-second
metric, but in infeasible scenarios that metric is saturated: the worst flow already fails about 50 % of its seconds under
every design.

On the 61 fresh infeasible scenarios, the model-selected RL compared with the best fixed design (`Q2/split|O-SP`):
  * delivers less gaming traffic: −2.06 pp [−3.03, −1.14] on seen, −1.75 pp [−2.52, −1.02] on unseen;
  * has correspondingly more gaming queue loss: +2.07 pp seen, +1.76 pp unseen;
  * in the 26–27 scenarios where it actually switches to the floor, delivers **−4.5 to −5.4 pp less gaming traffic**;
  * has gaming p95 of +40.4 ms and +40.6 ms, with 27 and 28 of 61 scenarios above the 50 ms budget, against 0 for the
    baseline.

Against the equal-memory fixed design `Q2/full|O-SP` (seeds 0–19, infeasible), the gaming delivery cost persists:
−2.35 pp [−3.38, −1.42] unseen and −2.88 pp seen. Mean gaming SLA also falls, by −0.45 pp. So part of the best-effort gain
is paid for with gaming bytes. None of this appears in SUMMARY.md or the slides. Only the delay cost is reported, and only
relative to the 1x-memory baseline.

W2. **The fluid model is least reliable where the headline lives.** In `packet_replay_frame.md`, under unpaced frame
timing, `Q2/full|O-SP` minus the fluid-chosen best fixed design (`Q2/split|O-SP`) measures +44 pp worst-flow SLA and −69
to −74 pp best-effort at packet level. In the fluid model the same differences are +0.55 and −0.5 to −1.0. The identity
of the best fixed design therefore flips with packet timing. The RL gain survives against the best fixed design chosen
within each timing, which is good. But three limits remain:
  * the replay is open-loop: the fluid decision sequence is replayed, not re-decided on packet-level observations;
  * the paced-4 ms timing was not replayed;
  * SUMMARY §7.1 reports the disagreement only qualitatively ("not under frame timing").

The RL agent was trained in the fluid model, so its policy is tuned to the dynamics this check shows to be the most
fragile.

W3. **The result is about one checkpoint, not the method.** Only 2 of 5 training seeds learn the SP ↔ floor toggle. The
pooled infeasible best-effort result is +1.98 [−2.69, 7.32]. Checkpoint selection on training traffic happened to pick
seed 2, but there is no evidence of how reliable that selection is. This is disclosed honestly in finding 5.3, but the
slides say "Infeasible: the model-selected RL policy wins" without that qualifier.

W4. **H3 non-inferiority is only shown at the point estimate.** H3's worst-flow difference is −1.56 [−2.38, −0.84] on seen
and −1.34 [−2.04, −0.71] on unseen. The CI lower bound crosses the 2 pp epsilon. The pre-registered rule used the point
estimate, and I accept that the test was run as registered. But SUMMARY §5 finding 1 states "at < 2 pp worst-flow SLA",
which the CI does not support.

W5. **Spec-required items are missing or thin in the deliverables:**
  * no reward-formula backup slide (spec §6.3 and §9 ask for one explicitly);
  * no seen-traffic controller table or seen Pareto plot on the slides (spec §6.4 asks for both seen and unseen);
  * no per-traffic-model controller table in the slide backup;
  * the G4 difficulty check (seen vs unseen: best-effort peak-to-mean 2.04 vs 4.02, CV 0.42 vs 0.82, oracle SLA equal) is
    in `tables/difficulty_natural_*.md` but not in SUMMARY or the slides;
  * the S5.4 "SLA cost per model" of the no-starvation design is reduced to one sentence;
  * the slide "Packet-level check of the fluid model" is blank apart from three lines of text: no numbers, no best-effort
    delay under-estimate, no replay results.

W6. **Baselines in H1 use different memory budgets.** The RL uses n x memory (`Q2/full`), while the H1 baseline
`Q2/split` uses 1x. The gaming-delay cost is mostly a memory effect: the fixed winner, also at n x, has 16/39 scenarios
above 50 ms. The comparison at equal memory is more favourable to RL on best-effort, and it removes most of the delay
cost. It should be reported: I measure +9.4 pp best-effort and +2.4 ms gaming p95.

W7. **Seen and unseen are not independent replications for SLA metrics.** Seen and unseen are the same scenarios with
only the best-effort shape changed, and under strict priority the worst-flow values are identical on both sets. "Passes on
both sets" therefore does not replicate SLA findings independently. This is acknowledged in finding 5.6, but it weakens
the replication argument for S3–S5, which, unlike S6, have no fresh-seed confirmation.

W8. **Minor provenance and accuracy slips:**
  * §7.3 says "same 100 scenarios", but the best-effort p95 is defined in only 89 of them (11 NaN).
  * `difficulty_natural_seen.md` names `fixed_designs.csv` as its source but carries the seen-set hash `6f0d91c060bb`.
  * The feasibility counts in §1 cite no CSV.
  * The pre-registration is self-attested only: the file mtime is 19:15:17 and the confirmation run started at 19:16:48,
    with no git commit or external timestamp.
  * S5 recommends Q1 + SP at 1x memory as the default, while S6's "fixed winner" is Q1 at n x memory. The two
    recommendations should be reconciled explicitly.

## 4. Scores (1–5)

| criterion | score | note |
|---|---|---|
| Novelty | 2 | Strict priority, WFQ/DRR, per-flow vs per-class FIFO and RL chooser over a menu are well-known ingredients; the contribution is a careful empirical study |
| Significance | 2 | Mostly confirms that SP + one FIFO per class is hard to beat; the RL gain is confined to an infeasible stratum and one checkpoint |
| Technical soundness | 3 | Statistics and claim discipline are sound; the SLA metric is saturated where the headline lives (W1) and fluid fidelity is weakest there (W2) |
| Evaluation rigor | 4 | 10 traffic models including real traces; paired bootstrap CIs; the oracle and all 32 menu designs; ablations over memory, dispatch and packet timing; seen and unseen sets; a pre-registered fresh-seed confirmation. Held-out traffic varies only best-effort |
| Reproducibility | 4 | Config hashes on every CSV, a hash-verified code and checkpoint snapshot, a deterministic rerun and a step-by-step REPRODUCE. Code is not committed to git |
| Clarity | 3 | SUMMARY is dense but precise; the slides omit spec-required material and one slide is empty |

## 5. Blocking issues

1. **Disclose and analyse the gaming-traffic cost of the RL headline (W1).** Add gaming delivered % and gaming queue loss
   (with paired CIs) to Table A, to the H1/H2 rows of §5.C and to the "gaming overload" slide. Report both baselines: the
   best fixed design at 1x (`Q2/split|O-SP`) and at equal n x memory (`Q2/full|O-SP`). State the switched-scenario subset
   separately. Split the lost gaming bytes into in-profile (≤ 10 Mbps guarantee) and excess traffic. Explain why gaming run
   p95 > 50 ms in 27–28 of 61 scenarios does not show up in the per-second p95-delay SLA variant. Then reword the headline
   to match: either "at unchanged worst-flow SLA, at the cost of X pp gaming traffic (all above the guarantee)", or
   withdraw "unchanged SLA" if in-profile gaming bytes are lost.
   Evidence that resolves it: the new columns and rows computed from `controllers_confirm.csv` and
   `controllers_with_oracle.csv`/`menu_fixed.csv`, plus the reworded sentence. Fixable in the simulator; counts against
   this round.
   **Fix (round 6):** New metrics in every run (`pl_metrics.py`): gaming delivered split into in-profile (≤ 10 Mbps per flow-second) and excess bytes, gaming queue loss, share of gaming flow-seconds with p95 delay > 50 ms and of those failing only that test. Table D in SUMMARY §5 (`s6_gaming_cost.csv`, evaluation seeds; `s6_confirm_gaming_cost.csv`, fresh seeds 20–59) reports RL − baseline for both baselines (best fixed `Q2/split|O-SP` at 1x and equal-memory `Q2/full|O-SP`), over all infeasible scenarios and the switched subset. Result: RL **loses in-profile gaming bytes** (−1.21 to −1.86 pp overall, −3.1 to −4.4 pp where it uses the floor) and adds +35 to +77 pp gaming flow-seconds over 50 ms at p95; those seconds almost all fail the rate/loss test already (+0.3 to +1.3 pp 'only that test'), which is why the per-second SLA metric (mean or p95 variant) does not move. Following the reviewer's condition, 'unchanged SLA' is withdrawn: SUMMARY §5 finding 2 and the slides now state a trade-off (more best-effort, less gaming bytes and more gaming delay), not an improvement at unchanged SLA.

2. **Quantify the fluid vs packet disagreement in the infeasible stratum and complete the replay (W2).** State the
   magnitudes in SUMMARY §7: +44 pp worst-flow and −69 to −74 pp best-effort for `Q2/full` − `Q2/split` under frame timing.
   Say which S3/S5/S6 conclusions flip with timing. Also run the controller replay under the paced-4 ms timing, which is
   currently missing.
   Evidence that resolves it: a `packet_replay_frame_paced4ms.csv` and table, plus a paragraph listing the
   timing-dependent conclusions. A closed-loop packet-level RL evaluation is desirable but not blocking. Fixable in the
   simulator; counts against this round.
   **Fix (round 6):** SUMMARY §7.5 now states, computed from the CSVs, which conclusions depend on packet timing: S3 split-buffer and memory conclusions flip; in the infeasible stratum Q2/full − Q2/split is ≈ 0 in fluid/random but +35 pp (paced) / +44 pp (unpaced) worst-flow and −22 / −74 pp best-effort under frame timing; the S6 headline does not flip (RL vs the packet-level best fixed design: +8.30 / +9.36 / +9.34 pp best-effort for random / paced / unpaced). The paced-4 ms replay was run (`packet_replay_frame_paced4ms.csv`, table `packet_replay_frame_paced4ms.md`).

3. **Deliver the §9 slide items that are missing (W5).** Add:
   * a reward-formula backup slide (§6.3 and §9 ask for it explicitly; REWARD.md alone does not satisfy "backup slide");
   * the seen-traffic controller table and seen Pareto plot (§6.4);
   * the per-traffic-model controller table in backup (§6.4);
   * the G4 difficulty check in SUMMARY and on a slide (§3.4 and §6.4);
   * content for the empty "Packet-level check" slide: best-effort delay under-estimate, WFQ ≠ DRR, replay results;
   * the gaming-delay and gaming-byte costs on the gaming-overload slide.

   The slides must say what SUMMARY says. Two current mismatches:
   * The slides show an exploratory, unconfirmed "all: RL starvation −6.57 (−34 %)" as a replicated improvement next to
     the confirmed ones, while SUMMARY presents H6 (all-scenario RL) as not confirmed. Label it as exploratory or remove it.
   * The slides say "the model-selected RL policy wins" without the single-checkpoint caveat.

   Evidence that resolves it: the regenerated `scheduling_results.pdf`. Fixable; counts against this round.
   **Fix (round 6):** Slides regenerated (42): reward-formula backup slide; seen-traffic controller table; seen Pareto (already in backup) kept; per-traffic-model controller tables (10 backup slides); G4 difficulty check slide and SUMMARY §5.E; packet slide with the best-effort delay under-estimate, WFQ ≠ DRR and the replay table; gaming-overload slide with in-profile/excess gaming and delay columns and a gaming-cost slide; the exploratory slide is labelled 'not pre-registered' and no longer shows all-scenario RL rows; the single-checkpoint caveat is on the overload slides.

4. **Correct the H3 wording (W4).** Replace "at < 2 pp worst-flow SLA" with the actual estimate and CI: −1.3 to −1.6 pp,
   with the CI reaching −2.4 pp. Say that non-inferiority at 2 pp is shown only at the point estimate, as pre-registered.
   Evidence that resolves it: the corrected sentence in SUMMARY §5 finding 1 and on the confirmation slide. Fixable;
   counts against this round.

   **Fix (round 6):** SUMMARY §5 finding 1 and §5.C now state H3's worst-flow estimate (−1.56 / −1.34 pp) and CI (down to −2.38 pp), and that non-inferiority at 2 pp holds only at the point estimate, as pre-registered; the confirmation slide carries the same note.

Issues that **cannot be fixed within a simulator project**, and that **do not count against this round's decision** (the
spec defers them, BLOCKERS.md documents them):

* (a) hardware/testbed confirmation of the recommended design and of the RL gain (BLOCKERS B1; spec §8 defers larger
  hardware tests);
* (b) novelty and positioning against prior work on multi-class scheduling and learned schedulers (BLOCKERS B2). For a
  real SIGCOMM submission (b) would be decisive (novelty 2/5), but it is not a deliverable of this round;
* (c) Q3 / the three-colour bucket, safe RL and multi-agent work, which the spec defers;
* (d) admission tasks A1–A3, which belong to Dev A.

## 6. Non-blocking suggestions

* **RL reliability (W3).** Estimate how reliable checkpoint selection is: train 10 or more seeds, then bootstrap the
  select-on-training-traffic procedure and report how often it picks a checkpoint that passes H1. Also try the
  feasibility-aware gate that REWARD.md already names as the likely fix.
* **Feasibility-keyed controller.** Evaluate the simple controller SUMMARY §5.5 proposes: floor when feasible, the
  learned toggle only when infeasible. It is the natural non-learned competitor to the RL headline and may make RL
  unnecessary.
* **Held-out set.** Add a held-out gaming shape or gaming trace so that SLA generalisation is tested (W7). Consider a
  fresh-seed confirmation for the S3/S5 findings as well, for example S5 finding 2 (per-flow queues in gaming overload),
  which currently rests on 34 scenarios and did not go through the confirmation step.
* **Stronger non-inferiority test.** Use a CI-based non-inferiority test for the worst-flow SLA guard in future
  pre-registrations.
* **Record keeping.**
  * Commit `scripts/rl/` and the pre-registration to git before confirmatory runs, so the "fixed before the run" claim
    can be checked externally.
  * Fix the source line in `difficulty_natural_*.md`.
  * Cite the CSV behind the feasibility counts.
  * Say "89 scenarios with best-effort traffic" in §7.3.
* **Recommendation.** Reconcile the S5 default (Q1 + SP, 1x memory) with the S6 fixed winner (Q1 + SP, n x memory), and
  state the gaming-delay cost of n x memory next to the recommendation.
* **Slide 3 wording.** "More queues per class never improve the worst flow" is too strong: Q2 n x shows +1.7 [0.5, 3.0]
  pp. Say "not by ≥ 5 %".
* **Menu composition.** The O-WRR/O-WFQ rows at −70 pp mainly show that guarantee-derived weights are misconfigured when
  flows send above their guarantee. Consider moving the demand-weighted variant into the S6 menu instead.

Decision: weak accept
