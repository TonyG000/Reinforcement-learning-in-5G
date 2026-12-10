# Review, round 7: scheduling stage of a 5G downlink pipeline (simulator study)

Reviewer role: SIGCOMM PC member. Inputs read: the spec (`5g_pipeline_next_steps.md`), `results/SUMMARY.md` and the files
it links (REWARD, REPRODUCE, PREREGISTRATION, CODEBASE_MAP, BLOCKERS, `tables/*.md`, `code_snapshot/GIT_STATUS.md`,
`SHA256SUMS`), the figures, the 44-page slide PDF, and the CSV/JSON files in `results/csv/`. I did not read any source
code or any earlier review.

## 1. Summary of the submission

The package evaluates the queueing and scheduling stage (spec tasks S1–S6, plus the shared groundwork G1–G7) of a
three-stage downlink pipeline (admission, queueing, scheduler) that feeds one N3 bottleneck. The model is a 10 ms fluid
simulator, cross-checked with a packet-level simulator. It runs ten traffic models × 20 seeds (200 scenarios). The same
scenarios are run as natural draws and as paired "seen" and "unseen" sets, where only the best-effort shape changes to a
held-out one (Pareto or Amazon Prime). Metrics are the spec's separate metrics: worst-flow SLA, per-class SLA,
best-effort delivered, starvation, delay percentiles and losses. Results are reported with bootstrap CIs over scenarios.
The main findings are:

- **S3.** Under the fluid model, per-flow queues are not ≥ 5 % better than one FIFO per class at equal memory. At packet
  level the answer depends on packet timing. With 60 fps frame bursts, splitting the class buffer is strongly harmful
  (Q2 split −26.1 pp worst-flow SLA). With perfectly periodic arrivals, per-flow queues win (+5.8 pp).
- **S4.** Strict priority V > G > BE has the best worst-flow SLA. Every rule that gives best-effort more service costs
  more than 2 pp of worst-flow SLA. WRR/WFQ with the spec's guarantee-derived weights collapse (−70 pp), because voice
  and gaming send above their guarantees. The two-colour token bucket never helps under strict priority.
- **S5.** The recommended default is token bucket off + Q1 + SP at 1x memory: 79 % oracle match (91 % in feasible
  scenarios), with per-model exceptions listed. Gaming-overload scenarios favour per-flow queues.
- **S6.** RL (PPO over a 32-pipeline menu, gated reward) is compared with fixed designs, the spec's simple rule, a toggle
  rule, an SLA-keyed rule and the per-scenario oracle. Six hypotheses were pre-registered and tested on 400 fresh
  scenarios. H1 and H2 (RL beats the best fixed design on best-effort and starvation in infeasible scenarios) and H3 and
  H4 (a floor, fixed or rule-based, reduces starvation in feasible scenarios) are confirmed. H5 and H6 are not.
  The stated conclusion: "on the tested traffic the simple rule is sufficient; RL is not necessary."

## 2. Strengths

- **Nearly every number is traceable.** Every table names its CSV, config hash and script. All run-level CSVs carry
  `config_hash` and `source_hash = c3220b3b6080`. `sha256sum -c SHA256SUMS` in `code_snapshot/` passes (31/31 OK), and
  `s6_prereg.json` hashes to the value in PREREGISTRATION.md (`7d4e865d…`). An independent rerun of the 7200-run sweep
  is bit-identical (`reproduction_check.csv`, max |diff| 0.0 on every column).
- **I verified the numbers independently.** I recomputed 30+ numbers from the run-level CSVs and all of them match the
  SUMMARY (list below). CI endpoints differ only in the second decimal, as expected from bootstrap RNG.
- **The pre-registered confirmation is a real one.** The prereg JSON has timestamp 19:15 and the confirmation CSV
  21:56. The hypotheses, baselines and RL checkpoint were fixed on training traffic or seeds 0–19, and all six results
  are reported, including the two that failed (H5, H6).
- **The authors report against their own interest.** They report the in-profile gaming loss, the gaming p95 delay cost,
  that only 2 of 5 RL seeds work, that the worst-flow metric saturates in the infeasible stratum, that the fluid model
  under-estimates the best-effort delay tail, and that packet timing flips the buffer conclusions.
- **The oracle is a strong baseline.** It is computed over all 32 menu designs. Its infeasible-stratum limitation (it
  lets voice drop to 91 %) is stated explicitly.
- **The difficulty check is done properly.** The unseen set is burstier at the same ρ (best-effort CV 0.82 vs 0.42) and
  the oracle is equal on both sets, which answers the spec's "unseen looks easier" concern.
- **Scope is honest.** The package correctly says the spec's "yellow tier = plain token bucket" does not match the code
  (CODEBASE_MAP).

### Numbers verified from run-level CSVs (all match SUMMARY)

| # | SUMMARY claim | Recomputed | Source |
|---|---|---|---|
| 1 | Q2 split − Q1, worst-flow, fluid: +0.21 (+0.2 %) | +0.21 (+0.2 %) | fixed_designs.csv |
| 2 | K3 split − Q1: −2.00 | −2.00 | fixed_designs.csv |
| 3 | Q1 2x / Q1 n x / Q2 n x − Q1: +0.60 / +1.13 / +1.68 | +0.60 / +1.13 / +1.68 | fixed_designs.csv |
| 4 | Q2 n x − Q1 n x: +0.55 | +0.55 | fixed_designs.csv |
| 5 | O-SPF: −5.81 / +5.29 (+11.0 %) / −16.25 | identical | fixed_designs.csv |
| 6 | O-WRR: −70.24 / +11.09 / −16.13; O-FIFO −71.24 / +21.02 / −17.93; WFQ-D −28.88 / +4.10 / −14.67 | identical | fixed_designs.csv |
| 7 | Token bucket on: best-effort −16.04 (−33.3 %), starvation +6.48 | identical | fixed_designs.csv |
| 8 | Q1 2x gaming p99 +2.16 (+57.2 %) | +2.16 (+57.2 %) | fixed_designs.csv |
| 9 | Feasible 161/200; infeasible by model 18/13/5/2/1 | identical | fixed_designs.csv |
| 10 | O-SP-G voice SLA 83.3 % | 83.34 | fixed_designs.csv |
| 11 | Q1 2x best-effort gain: +1.92 natural, +2.43 unseen | identical | fixed_designs / fixed_unseen |
| 12 | Q1 + SP starvation, unseen: 18.2 %, feasible 4.2 % | 18.22 / 4.18 | fixed_unseen.csv |
| 13 | Q2/full − Q1/scaled, 34 infeasible overload: +3.84, gaming +5.23, best-effort +0.20 / +0.16 | identical | fixed_unseen / fixed_seen |
| 14 | Oracle match at 1x: Q1 79 %, per model (75, 85, 100, 100, 100, 90, 10, 35, 95, 100); Q2 split 78 % | identical | oracle_match_by_memory_scenarios.csv |
| 15 | Q2 split − Q1 match, paired: −1.0 [−6.0, 3.5] | −1.0 [−6.0, 4.0] | same |
| 16 | Best per memory budget: 79.0/91.3, 92.5/98.1, 100/100, 91.5/96.9 | identical | same |
| 17 | Oracle match, all 200: 71.0, 70.5, 67.0, 62.5, 58.5, 51.0 | identical | oracle_match.csv |
| 18 | Unseen controller table (fixed winner 87.0/49.0/19.2; RL 87.5/48.9/12.7/0.21; oracle 87.9/98.3/56.4/10.0; simple rule 84.0/51.6/6.7/0.81) | identical | controllers_with_oracle.csv |
| 19 | RL − best fixed, infeasible unseen: best-effort +8.44, starvation −28.41, gaming p95 +38.32, in-profile −1.50 | identical | controllers_with_oracle + menu_fixed |
| 20 | Gaming p95 > 50 ms: RL 18/39, 16/39; Q2/full 15/15; best fixed 0/0 | identical | same |
| 21 | Difficulty: ρ 1.196; best-effort peak-to-mean 2.04 / 4.02, CV 0.42 / 0.82; oracle best-effort 56.1 / 56.4 | identical | controllers_with_oracle.csv |
| 22 | Oracle, infeasible unseen: worst 49.3, voice 91.2, best-effort 45.6, starvation 39.8, p95 18.4 | identical | same |
| 23 | H1 +8.25 / +7.03; H2 −27.01 / −25.45; worst-flow +1.15 / +1.26 | identical | controllers_confirm.csv |
| 24 | H3 −2.10 / −2.42, worst-flow −1.56 (CI to −2.38) / −1.34; H4 −1.45 / −1.09 | identical | controllers_confirm.csv |
| 25 | H5 worst-flow −17.34 / −14.76; H6 +0.45 / −0.63 | identical | controllers_confirm.csv |
| 26 | In-profile gaming, fresh: −1.21 unseen, −1.63 seen | identical | controllers_confirm.csv |
| 27 | Packet replay RL − best fixed, unseen infeasible: random +8.30 (+65.7 %), frame +9.34, paced +9.36 | identical | packet_replay_*.csv |
| 28 | Packet S3: Q2 split −26.1 / −11.6 / +5.7 / +0.1; Q2 n x +8.9 / +3.9 / +7.2 / +1.7 | identical | packet_validation_*.csv |
| 29 | Best-effort p95, packet − fluid: median +0.2 ms, mean +1218, 65 % positive, n = 89 | identical | packet_validation_random.csv |
| 30 | Per-seed RL best-effort vs fixed winner, infeasible: seeds 2 and 4 positive | +9.6 / +6.8; s0 +0.2, s1 −4.1, s3 −2.6 | controllers_with_oracle.csv |

The slides match the SUMMARY numerically on every table I cross-checked: S3, S4, oracle match, both controller
tables, H1–H6, the gaming-cost table, the extra-baselines table and the packet replay.

## 3. Weaknesses

**W1. The headline S6 conclusion ("the simple rule is sufficient; RL is not necessary") is not supported by the data
under the spec's §6.5 decision rule.**

The package never compares RL head-to-head with the non-learned controllers in the one stratum where RL does something.
I computed those comparisons from the package's own CSVs: paired, infeasible stratum.

- **SLA-keyed rule − RL (`s6_extra_baselines.csv`).** On worst-flow SLA the rule is worse than RL by more than
  ε = 2 pp on unseen traffic, and the CI excludes 0:
  - evaluation seeds, unseen: −2.27 [−3.97, −0.86] pp
  - fresh seeds, unseen: −3.12 [−5.12, −1.40] pp
  - seen sets: −1.93 [−3.42, −0.77] and −2.16 [−3.85, −0.87] pp

  In return the rule gains +3.0 to +4.1 pp best-effort. Under §6.5 step 1 (keep controllers within ε of the best
  worst-flow SLA), the SLA-keyed rule is eliminated on unseen traffic, and RL remains.
- **The spec's simple rule − RL (`controllers_with_oracle.csv`).** RL is +14.86 [5.6, 24.8] pp better on worst-flow SLA
  than the tuned simple rule (unseen), with a best-effort difference whose CI includes 0: −2.22 [−5.26, 0.79]. Against
  the spec-default rule, RL is +21.5 pp better on worst-flow SLA. The spec's own simple rule is therefore clearly not
  sufficient in the infeasible stratum.
- **Against every fixed design within ε,** RL moves the front outward by more than the CI (H1 and H2, confirmed on
  fresh unseen traffic).

By spec §6.5.4 this is precisely the condition for "RL worth keeping" in that stratum. The SUMMARY instead reaches the
opposite conclusion by comparing each controller only to the best fixed design with point-estimate guards. It also
calls the SLA-keyed rule "the simple rule", conflating it with the spec's §6.1 rule. The stronger statement may still be
true. The package's own tuning grid (`s6_extra_tuning.csv`) contains SLA-keyed settings whose training-traffic
operating point is close to RL's: th = 0.5, fl = 0.1 gives worst-flow +0.01 pp and best-effort +11.7 pp. None of them
was evaluated, so the negative finding is untested rather than supported.

**W2. The SLA guard is saturated in the infeasible stratum, so it barely constrains H1 and H2.**

H1 and H2 pass the mandatory claim rule as written: worst-flow SLA is not lower. The authors themselves argue that the
metric is saturated there. On the metrics that do move, the costs are real:

- In-profile gaming (fresh): −1.21 [−1.94, −0.57] pp unseen and −1.63 [−2.58, −0.82] pp seen.
- 18 of 39 scenarios have gaming p95 above 50 ms, vs 0 of 39 for the best fixed design.

The package states this honestly and calls the result a trade-off. I accept H1 and H2 as passing the rule, but they are
not improvements at unchanged SLA, and the text should not present them as such anywhere (it mostly does not).

**W3. H3 non-inferiority holds only at the point estimate.**

H3's worst-flow change is −1.56 pp with a CI down to −2.38 pp. The in-profile guard for H1 is also point-estimate only.
Both follow the pre-registration and are disclosed, but the rule is weaker than a CI-based non-inferiority test.

**W4. The SLA-keyed-rule comparison is post hoc on confirmation seeds.**

The SLA-keyed rule and the fixed-floor baselines were added after the confirmation and were evaluated on the
confirmation seeds 20–59, so those seeds are no longer untouched. The "passes 3 of 4" table is exploratory and should
be labelled as such.

**W5. The held-out split cannot test SLA generalisation.**

The split varies only the best-effort shape, so under strict priority the worst-flow SLA of fixed designs is identical
on both sets. This is acknowledged, but it means "unseen" evidence tests only best-effort generalisation.

**W6. The fluid model and the packet level disagree exactly where the RL result lives.**

Under frame timing, the choice of best fixed design in the infeasible stratum flips: Q2/full vs Q2/split is +44 pp
worst-flow. The RL policy was trained closed-loop only in the fluid model and replayed open-loop at packet level. The
replay is a reasonable check, but the frame timing itself is an unmeasured assumption (the traces are 10 ms bins).

**W7. The "fixed winner" of S6 is not the recommended default of S5.**

The S6 fixed winner is `Q1/scaled` (n x memory). The S5 recommended default is `Q1` at 1x memory. The reader has to
work out why the S6 baseline has more memory than the recommended design.

**W8. Git does not identify the code.**

Git provenance is nominal: `scripts/rl/` is untracked and `git_dirty = True`, so the git commit column identifies
nothing. The snapshot plus SHA256SUMS mitigates this, and I verified it.

**W9. Slide and presentation defects.**

- On slide 11 ("Stronger non-learned baselines") the table runs past the slide and the source footer is printed over its
  last rows.
- The same slide's subtitle lists a "feasibility rule" that was never evaluated.
- Slide 5 defines a match as "within 5 % of the oracle's best-effort", while the SUMMARY uses max(1 pp, 5 %).
- Controller labels overlap in the S6 Pareto figure.
- Slide 18 repeats the unsupported "RL is not necessary" conclusion.

**W10. Per-model RL costs are only in backup.**

In feasible best-effort-heavy models, RL loses 3.3–3.8 pp best-effort vs the fixed winner (for example 64.7 → 60.9 and
71.9 → 68.3 %). In "gaming heavy hitter" it loses 3.5 pp worst-flow SLA (98.4 → 94.9). These appear only in backup
tables and are not discussed.

## 4. Scores (1–5)

| Criterion | Score | Comment |
|---|---|---|
| Novelty | 2 | Mostly careful re-evaluation of classical designs (SP, WFQ/DRR, per-flow queues) and an RL pipeline chooser; the novelty vs prior work is not stated (BLOCKERS B2). |
| Significance | 2 | Useful engineering guidance for this pipeline; general impact limited by the simulator-only setting and the traffic families. |
| Technical soundness | 3 | Metrics, pairing, bootstrap, pre-registration and packet validation are sound; the S6 conclusion misapplies the spec's own decision rule (W1). |
| Evaluation rigor | 4 | Realistic trace-driven workloads, 20 seeds per model, CIs everywhere, oracle and strong non-learned baselines, ablations (memory, buffer policy, timing), held-out traffic with a difficulty check, fresh-seed confirmation. Missing: a head-to-head RL vs best non-learned rule test. |
| Reproducibility | 5 | Deterministic rerun is identical; snapshot checksums verify; every number is tied to a CSV, config hash and script. |
| Clarity | 3 | Very dense SUMMARY; "simple rule" is used for two different rules; slide layout overflow; conclusion wording inconsistent with the data. |

## 5. Blocking issues

1. **The S6 conclusion "on the tested traffic the simple rule is sufficient; RL is not necessary" (SUMMARY §5 finding 5
   and slide 18) is not supported by the data under the spec's §6.5 decision rule.**
   - In the infeasible stratum, paired over the same scenarios, the tuned SLA-keyed rule is below RL on worst-flow SLA
     by more than ε on unseen traffic: −2.27 [−3.97, −0.86] pp (evaluation) and −3.12 [−5.12, −1.40] pp (fresh). Step 1
     of §6.5 therefore eliminates it.
   - The spec's §6.1 simple rule is 14.9 pp [5.6, 24.8] below RL on worst-flow SLA, with no significant best-effort
     advantage.
   - RL is the only controller within ε of the best worst-flow SLA that moves the front outward on unseen traffic
     (H1 and H2 confirmed).

   The text also calls the SLA-keyed rule "the simple rule", which conflates it with the spec's rule.

   **Evidence that would resolve it:**
   - (a) Add a paired RL − SLA-keyed rule and RL − spec simple rule table, per stratum and per set (evaluation and
     fresh, seen and unseen), with 95 % CIs, and apply the §6.5 steps explicitly.
   - (b) Either restate the conclusion to what the data show (for example: "in feasible scenarios a fixed floor or the
     simple rule is sufficient; in gaming-overload scenarios the RL checkpoint reaches an operating point, higher
     worst-flow SLA than any non-learned rule tested, that no tested non-learned controller reaches within ε; whether
     that trade-off is wanted is an operator choice, and RL training is unreliable"), or
   - (c) support the original conclusion. Select on training traffic only an SLA-keyed (or feasibility-keyed) rule
     setting whose worst-flow guard matches RL's operating point, for example worst-flow ≥ 0 pp vs the best fixed
     design; the tuning grid has candidates such as th = 0.5, fl = 0.1 or fl = 0.05. Then show on fresh unseen traffic
     that RL does not beat it by the claim rule.

   Fixable within this simulator round (CSV analysis plus at most one extra evaluation run). **Counts against this
   round.**

   **Fix (round 8):** (a) Paired RL − rule table per stratum and per set for the SLA-keyed rules and the spec simple rule, with 95 % CIs and the §6.5 steps applied explicitly (`s6_h7_tests.csv`, SUMMARY §5.G, slide 'Is RL necessary?'). (c) The comparison was pre-registered (`PREREGISTRATION.md` second section, `s6_prereg_h7.json` with sha256) and run on 400 brand-new scenarios (seeds 60–99) with an SLA-keyed rule selected on training traffic only for RL's worst-flow operating point (threshold 0.5, floor 0.10). Result: H7 — RL is NOT necessary against that rule in gaming overload (RL − rule worst-flow +0.25 / +0.54 pp, rule not eliminated in step 1; the rule delivers 1.4 / 2.7 pp more best-effort); H8 — RL IS necessary against the spec's simple rule in gaming overload (+31 / +36 pp worst-flow); H9 — RL not necessary against the spec's simple rule in feasible scenarios. (b) SUMMARY §5 finding 5 and the conclusions slide are restated accordingly: the spec's simple rule suffices only when feasible; in overload a different non-learned (SLA-keyed) rule is needed and suffices. The SLA-keyed rule is no longer called 'the simple rule'; the round-7 (0.1, 0.1) setting is shown to fail §6.5 step 1 (−2.27 / −3.12 pp) and its seeds 20–59 rows are labelled exploratory. Slide 11/12 overflow and the 'feasibility rule' mention fixed (not evaluated, stated).

Non-counting items (listed for completeness; they do not affect this round's decision):

- B1 (hardware/testbed confirmation) needs the testbed, and the spec defers hardware (§8). It cannot be fixed in a
  simulator project.
- B2 (novelty and positioning against prior work) is a property of the contribution, not of the evidence. The spec does
  not ask for it this round, and it cannot be fixed by reruns. It does count for an actual SIGCOMM submission.
- Q3 / three-colour (A4, A7), admission tasks A1–A3 (Dev A), safe RL and multi-agent work are deferred or out of scope
  by the spec.

## 6. Non-blocking suggestions

1. State H3's non-inferiority, and the in-profile guard of H1 and H2, as point-estimate only in every place those
   results are mentioned, including slide 18. Alternatively, add a CI-based non-inferiority analysis (for example, a
   one-sided 95 % lower bound ≥ −2 pp) as a secondary line.
2. Label the SLA-keyed-rule and fixed-floor evaluations on seeds 20–59 as exploratory: they were run after the
   confirmation. If a follow-up confirmation is wanted, pre-register it on new seeds (for example 60–99).
3. Explain in S6 why the fixed winner is `Q1/scaled` (n x memory) while S5 recommends `Q1` at 1x. Alternatively, add the
   1x design as a row of the S6 controller table.
4. Promote the per-model RL costs to the main text: the best-effort losses in best-effort-heavy models and the −3.5 pp
   worst-flow SLA in "gaming heavy hitter".
5. Add a held-out gaming shape (for example Stadia held out, or a different frame-rate model) so that the unseen set
   can test SLA generalisation (W5).
6. Fix slide 11: it overflows and the footer is printed over the table, and it mentions a feasibility rule that was not
   evaluated. Harmonise the oracle-match definition between slide 5 and the SUMMARY. De-clutter the labels in the S6
   Pareto figure.
7. Commit `scripts/rl/` so that the `git_commit` column identifies the code, or drop that column in favour of the
   snapshot hash.
8. Consider evaluating the feasibility-keyed controller that §5 finding 5 names as the natural next step. It is the
   most direct test of whether adaptivity needs learning here.
9. The per-second SLA pass/fail metric saturates in infeasible scenarios. Consider promoting a continuous per-flow
   metric (in-profile delivered ÷ entitled) to a formal guard for that stratum in the claim rule, and pre-registering
   it.

Decision: weak reject
