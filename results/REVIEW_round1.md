# Review: "Scheduling stage: results summary (round 1)"

Reviewer role: SIGCOMM PC member. Inputs read: `5g_pipeline_next_steps.md` (spec), `results/SUMMARY.md`,
`results/REWARD.md`, `results/CODEBASE_MAP.md`, `results/tables/*.md`, `results/figures/*.png`,
`results/csv/*.csv|json`. I did not read any source code. Every number I quote below that is not in SUMMARY.md I
recomputed myself from the run-level CSVs (2000-resample percentile bootstrap over paired scenarios).

## 1. Summary of the submission

The package evaluates the queueing/scheduling stage of a 5G downlink pipeline (admission → per-class queues →
two-level scheduler → N3 bottleneck) in a 10 ms fluid simulator. It covers the spec's shared groundwork (G1–G7: shared
config, separate metrics, regime labels, train/held-out split, paired bootstrap harness, oracle, figures) and scheduling
tasks S1–S6:

* **S3:** queue count per class (Q1, K3, Q2) under outer strict priority, with split vs full buffer policies, plus an
  equal-memory control (`Q1/scaled`). Finding: queue count does not matter; buffer memory matters a little (< 2 %
  relative).
* **S4:** outer rules (SP, SP-G, SP + 10 % floor, WRR/WFQ with guarantee-derived weights, demand-weighted WFQ, FIFO).
  Finding: V > G > BE strict priority has the best worst-flow SLA; every alternative trades SLA for best-effort beyond ε.
* **S5:** 34-design sweep over 10 traffic models × 20 seeds, oracle match per model. Finding: `ADM-0|Q1|O-SP` matches
  the oracle in 59 % of scenarios, `ADM-0|Q1/scaled|O-SP` in 81 %; the two-colour bucket at CIR = residual never helps
  under SP.
* **S6:** fixed winner, no-starvation design, a simple rule (tuned on training seeds) and three PPO pipeline choosers
  (gated reward) on paired seen/unseen sets. Finding: one of three RL seeds passes the claim rule vs the fixed winner;
  the authors therefore (correctly) do not claim RL helps and conclude "fixed strict priority is sufficient on the tested
  traffic".

## 2. Strengths

* **Discipline about claims.** The authors apply a pre-declared claim rule (≥ 5 % relative, CI excludes 0, no SLA
  regression > ε, no held-out tuning) and in every case I checked they apply it correctly and conservatively (e.g. they
  decline to claim RL despite seed 0 passing). This is rare and welcome.
* **Paired design and CIs everywhere.** All designs and controllers run on identical scenarios; every table carries
  bootstrap CIs; relative percentages are given.
* **Good confound control in S3.** The `Q1/scaled` equal-memory control is exactly the right experiment and genuinely
  changes the story ("buffer memory, not queue count").
* **Honest difficulty check.** The paired seen/unseen construction (same flows/mix/ρ, only the BE shape swapped) is a
  clean fix for the old "unseen is easier" artefact, and the natural-draw composition explanation is convincing
  (`difficulty_natural.md`: oracle worst-flow SLA 86.2 seen vs 96.9 unseen, driven by only 3 models carrying held-out
  shapes).
* **Provenance.** Every CSV carries `config_hash`, `git_commit`, `git_dirty`, `source_hash`; SUMMARY cites CSV, config
  hash and script for every section.
* **Spec items 0.2 honoured.** CODEBASE_MAP documents that the "yellow tier" is *not* a plain bucket (it is a bucket
  with a lowest-priority overflow queue) and keeps it as a labelled legacy design instead of silently substituting.
* **Numbers reproduce.** All 14 numbers I recomputed match to the stated precision (Section "Verification" below), with
  two small rounding/labelling inconsistencies.

## 3. Weaknesses

1. **The S6 "fixed winner" is not the S5 winner.** S5 finds `ADM-0|Q1/scaled|O-SP` best (81 % oracle match;
   `no_starvation.md` even calls it "unconstrained fixed winner"), but the S6 menu contains only split-buffer designs,
   so S6 uses `ADM-0|Q1|O-SP` (59 % match in S5). The spec (§6.1) asks for "current best fixed scheduling pipeline (from
   S5)". Against `Q1/scaled` on unseen traffic, RL seed 0 gives best-effort **+1.64 [−0.39, 3.87] pp (+3.3 %)** — fails
   the claim rule on two counts — with worst-flow SLA **−0.97 [−1.97, −0.14] pp** (recomputed from `controllers.csv` +
   `fixed_unseen.csv`). The simple rule vs `Q1/scaled`: best-effort +1.38 [−0.48, 3.96] pp, worst-flow −4.16 pp. The
   S6 menu oracle (87.0 / 54.3) is also weaker than the full-design oracle on the same unseen scenarios (88.0 / 56.9).
2. **All adaptive headroom lives in the two "not fixable" models, where the lexicographic metric degenerates.** I
   stratified S6 unseen by model. RL seed 0's entire gain is in gaming-heavy smooth (+25.6 pp BE) and gaming-heavy
   bursty (+18.3 pp BE); over the other 8 models (160 scenarios) it is **−0.33 [−0.88, 0.44] pp BE**. Likewise the menu
   oracle's headroom over the fixed winner outside those two models is only **+0.43 [0.06, 1.07] pp BE (+0.8 %)**. In
   those models the worst flow is already failing (worst-flow SLA = 0 in 14 of 200 unseen fixed-winner runs, all
   gaming-heavy), so the ε-set admits FIFO and the oracle picks `ADM-0|Q2/split|O-FIFO` in 15 scenarios. What RL/oracle
   "gain" there is bought by degrading the gaming and voice flows further in ways the binary worst-flow metric does not
   see: in gaming-heavy smooth, RL s0 gaming queue loss 16.9 % vs 10.6 %, p95 12.7 vs 8.4 ms. The S6 conclusion is
   therefore really "there is essentially no headroom for pipeline switching on feasible traffic", which is a stronger
   and more useful statement than the one made, but it must be shown explicitly.
3. **Per-class SLA is missing from the S6 tables** (spec G2 requires voice and gaming separately). It matters: RL s0
   voice SLA 98.76 % and oracle 98.11 % vs 100 % for the fixed winner (`controllers_with_oracle.csv`); the worst-flow
   metric hides this because gaming is the worst flow.
4. **Seen and unseen are pooled in S3/S4/S5** (`fixed_designs.csv`: 167 seen + 33 unseen natural draws), against spec
   G4 ("always report seen and unseen separately"). It does not reverse any conclusion I checked, but magnitudes
   change, e.g. `Q1/scaled − Q1` best-effort +0.75 [0.40, 1.15] pp on seen vs +3.80 [2.93, 4.72] pp on unseen.
5. **Fluid model limits what S3/S4 can say.** WFQ ≡ WRR by construction; per-flow queues vs one FIFO differ at
   packet level in head-of-line blocking and per-flow delay, which a 10 ms fluid model cannot resolve. The negative
   S3 result ("queue count doesn't matter") and the S4 "real WFQ" task are therefore only partly answered.
6. **RL evidence is thin.** Three training seeds, two of which collapse onto (near-)fixed policies (s1: 179/200 runs
   use only `Q2/split|O-SP`; s2: 118/200 only `Q1|O-SP`). The training curves are flat after ~50 k steps and
   indistinguishable across seeds although the learned policies differ, which suggests a flat reward landscape. The gated
   reward gives zero best-effort signal whenever any flow misses its SLA (always true in infeasible scenarios), which
   plausibly explains the seed divergence; this is not discussed. The observation space of the agent is not documented
   in REWARD.md.
7. **Reproducibility gaps.** Every CSV has `git_dirty = True`, so commit `7503f817` does not reproduce the results. The
   S6 configs (`23c8786c2801` for controllers, `353a4077a6b7` for tuning) have no saved config file in `results/`
   (only `fixed_*.meta.json` exist), and no per-second series were saved for controller runs (`results/series/` has
   only the three fixed-design series), contrary to spec G2/§0.4.
8. **Weight derivation vs SLA definition.** Gaming flows send 12 Mbps against a 10 Mbps guarantee, and the loss target
   is 10 % of MBR-conforming traffic, so a flow that gets exactly its guarantee has 16.7 % loss and fails. WRR/WFQ with
   guarantee-derived weights therefore fail by construction (−70 pp). The authors partly note this and add `O-WFQ-D`,
   which still loses 29 pp; which SLA component (rate, delay, loss) fails for `O-WFQ-D` is not shown.
9. **Simple-rule baseline is weak and nearly degenerate.** On training traffic the threshold does not matter
   (`s6_tuning_rule.csv`: at floor 0.05, worst-flow 81.3–81.7 % across all five thresholds), so the tuning really only
   chooses the floor, and the smallest floor on the grid (0.05) already regresses SLA beyond ε. The rule is a one-way
   latch. An obvious stronger heuristic (e.g. "if gaming demand exceeds capacity, give best-effort the leftover") would
   likely reproduce RL seed 0's behaviour.
10. **Realism.** One flow per device; 576 B packets (gaming/video usually use ~1200–1400 B); buffers in packets; a
    single N3 bottleneck without radio-scheduler dynamics; simulator only. Acceptable for this round per spec, but it
    limits external validity.

## 4. Scores (1–5)

| criterion | score | comment |
|---|---|---|
| Novelty | 2 | Careful engineering study; "strict priority + one FIFO per class is enough" is a known result; no related-work positioning |
| Significance | 2 | Useful for the project; the general result (little headroom for adaptivity on feasible traffic) is not yet stated or shown cleanly |
| Technical soundness | 3 | Stats and pairing are correct; the S6 baseline mismatch and the degenerate-oracle issue weaken the main S6 conclusion |
| Evaluation rigor | 3 | Paired, CIs, 20 seeds, oracle, held-out split, equal-memory ablation: good. Missing: per-class SLA in S6, seen/unseen split in S3–S5, ≥5 RL seeds, stratification by feasibility, packet-level check. Workloads partly trace-based |
| Reproducibility | 3 | Hashes everywhere, but dirty tree, no S6 config file, no controller series |
| Clarity | 4 | Clear, well-organised, honest; a few inconsistencies (winner naming, two rounded match rates) |

## 5. Blocking issues

1. **S6 fixed baseline is not the S5 winner.** S6 compares against `ADM-0|Q1|O-SP` (59 % oracle match), while S5's
   best fixed design is `ADM-0|Q1/scaled|O-SP` (81 %), which is also missing from the S6 menu and oracle. Against it, RL
   seed 0 fails the claim rule on best-effort (+1.64 [−0.39, 3.87] pp, +3.3 %). *Resolved by:* rerunning S6 with the S5
   winner as "fixed winner" (and with the buffer policy, or at least `Q1/scaled`, in the RL/oracle menu), or an explicit,
   argued equal-memory constraint applied to both S5 and S6. Also make SUMMARY §4 ("spec winner candidate") consistent
   with `no_starvation.md` ("unconstrained fixed winner = Q1/scaled").
   **Fix (round 2):** S6 rerun with a 32-entry menu that includes the buffer policies (Q1/scaled, Q2/full). The fixed winner chosen on training traffic is now `ADM-0|Q1/scaled|O-SP` (84.5 % training match), the same design as the S5 winner; the oracle and all controllers can use it. SUMMARY §4 and §5 name the same winner. Evidence: `results/csv/controllers.csv` (config 23b1aba71796), `s6_choice.json`, `results/tables/s6_controllers.md`.

2. **Headroom and RL gain sit entirely in infeasible scenarios, where the worst-flow lexicographic oracle
   degenerates.** Outside the two gaming-heavy models the menu oracle beats the fixed winner by only +0.43 pp BE and RL
   s0 by −0.33 [−0.88, 0.44] pp; inside them the oracle picks FIFO and the gains come with higher gaming loss/delay that
   the binary metric does not register. *Resolved by:* reporting S5 oracle match and the S6 tables stratified into
   feasible vs infeasible scenarios (define feasibility, e.g. guaranteed demand ≤ C); adding a depth-of-violation
   metric for infeasible scenarios (gaming delivered rate / loss / p95 relative to target); and stating explicitly how
   the oracle and the claim rule treat scenarios where no design meets the SLA.
   **Fix (round 2):** Every scenario now carries `gbr_load` and `feasibility` (mean voice+gaming demand vs capacity; 161 feasible / 39 infeasible). Oracle match rates (`oracle_match*.csv`), per-design summaries, S3/S4 paired tables and all S6 tables are stratified into all / feasible / infeasible. New depth-of-violation metrics `gaming_delivery_ratio`, `voice_delivery_ratio`, `worst_flow_delivery_ratio`. SUMMARY §1 states how the oracle and claim rule treat infeasible scenarios, and §5 finding 3 reports that the feasible-scenario headroom of the oracle over the fixed winner is only +0.58 pp best-effort and that in infeasible scenarios the oracle's gain comes from giving up voice SLA (−8.8 pp).

3. **Per-class SLA missing from the S6 comparison** (spec G2). *Resolved by:* adding voice SLA % and gaming SLA %
   columns (with paired CIs vs the fixed winner) to both seen and unseen S6 tables; currently RL s0 and the oracle
   regress voice SLA (98.8 % / 98.1 % vs 100 %), which must be visible.
   **Fix (round 2):** S6 tables now report SLA voice %, SLA gaming %, worst-flow delivered/entitled % with CIs, and paired CIs vs the fixed winner for voice and gaming SLA (`s6_controllers.md`). The oracle's voice regression (98.3 % all, 91.2 % infeasible) is visible and discussed in SUMMARY §5–§6; all RL agents keep voice at 100 %.

4. **Seen and unseen traffic pooled in S3, S4 and S5** (spec G4). *Resolved by:* splitting the paired tables and oracle
   match rates into seen (167) and unseen (33) or, better, running S3–S5 on the paired seen/unseen sets already used in
   S6, and confirming the conclusions hold on both.
   **Fix (round 2):** S3–S5 rerun on the paired seen and unseen sets (`fixed_seen.csv` config bb992cd0c2d3, `fixed_unseen.csv` config 6f2e55873923) with `pl_analyze.py --tag seen/unseen`; SUMMARY §2 and §4 report both. Worst-flow SLA differences are identical in all sets; the leading design is the same (81.0 % seen / 80.5 % unseen match); one best-effort difference (Q1/scaled vs Q1) passes the claim rule only on unseen traffic and is reported as such.

5. **Reproducibility.** *Resolved by:* committing the code so `git_dirty = False`, re-running (or showing hash-identical
   output); saving `controllers.meta.json` / tuning config (hashes `23c8786c2801`, `353a4077a6b7`) next to the CSVs;
   saving per-second series for the controller runs; documenting the RL observation space and releasing the three
   checkpoints with their hashes.
   **Fix (round 2):** Committing is the repository owner's decision, so instead: frozen sources + trace files with SHA-256 (`results/code_snapshot/SHA256SUMS`), exact commands (`results/REPRODUCE.md`), identical `source_hash` a8aef76ce1e4 in every CSV, rerun of the round-1 sweep reproducing its numbers exactly, `controllers.meta.json` and a tuning config (`s6_choice.json` now holds the full CFG, grid and hash; tuning CSVs carry config_hash ca2d050664a5), per-second series for the controller runs (`results/series/controllers_series.csv.gz`), RL observation space documented (`REWARD.md`), checkpoint SHA-256 prefixes in `controllers.meta.json`. Remaining gap: the git commit itself.

6. **RL result rests on three training seeds with divergent behaviour.** *Resolved by:* ≥ 5 (preferably 10) training
   seeds, reporting the across-seed distribution (mean with CI that includes seed variance) against the (corrected)
   fixed winner on unseen traffic, and a short analysis of why seeds diverge (e.g. share of intervals with S < 1, where
   the gated reward carries no best-effort signal). If the conclusion stays "not robust", that statement is then
   supported; right now it is inferred from n = 3.
   **Fix (round 2):** 5 training seeds (0–4), pooled with a two-level bootstrap over training seeds and scenarios (`s6_controllers.md`, section 'RL agents pooled'); unseen: best-effort −0.67 [−2.00, 0.72] pp, worst-flow SLA +0.45 [−0.45, 1.22] pp vs the fixed winner, so 'RL does not improve on the fixed design' is now supported with seed variance in the CI. Divergence analysis: share of 5 s intervals with an SLA failure (reward without best-effort term): 16 % overall, 61–62 % in infeasible scenarios, 5.3–5.5 % in feasible ones (SUMMARY §5 finding 4).

7. **Fluid-model validity for the S3/S4 conclusions** (fixable within a simulator project). The fluid model cannot tell
   WFQ from WRR or capture per-flow head-of-line effects of Q1 vs Q2. *Resolved by:* a packet-level validation (a
   packet-level mode of the simulator or ns-3) for at least `Q1` vs `Q2/split` vs `Q2/full` under O-SP and for
   O-WRR vs O-WFQ, showing gaming p95/p99 and worst-flow SLA agree within the CIs, or reporting where they differ.
   **Fix (round 2):** Packet-level simulator `scripts/rl/pl_packet.py` (576-B packets, non-preemptive link, tail-drop FIFOs, per-packet RR, strict priority, DRR, SCFQ) replaying the fluid run's arrivals; 100 scenarios × 9 designs, two packet placements (`packet_validation_{random,even}.csv`, tables `packet_validation_*.md`). Result (SUMMARY §7): queue-count/buffer/outer-rule conclusions hold; periodic arrivals cause tail-drop lock-out that favours per-flow queues (+5.7 pp worst-flow SLA, fluid misses it); WFQ ≠ WRR at packet level (DRR with CIR weights: +20.9 pp gaming queue loss vs WFQ).

8. **(Not fixable within a simulator project; SIGCOMM-level only, outside this round's spec.)** No hardware/testbed
   validation of the recommended design, and no positioning against prior work on multi-class scheduling and learned
   schedulers. The spec defers hardware to later; for a SIGCOMM submission both would be required. *Resolved by:* a
   related-work section and a testbed confirmation of the headline S3/S4 conclusions.

   **Fix (round 2):** Not fixable within this simulator project; recorded in `results/BLOCKERS.md`.

## 6. Non-blocking suggestions

* Fix two small reporting inconsistencies: SUMMARY §4 lists `ADM-2P@1 / Q1 / O-SP` overall match as 21 %, but
  `oracle_match.csv` gives 22.5 (table says 22; 21 is the K3 rows). `LEGACY-OVF` is 75 in SUMMARY vs 74 in
  `oracle_match.md` (true value 74.5). Use one rounding rule.
* For `O-WFQ-D`, break the SLA failure down by component (rate / delay / loss) and class, and add a WFQ variant with
  weights from MBR, so readers can see whether the WFQ result is about the discipline or the SLA definition
  (guarantee 10 Mbps vs 12 Mbps offered and a 10 % loss target).
* Strengthen the simple rule: extend the floor grid below 0.05, allow switching back, and add a feasibility-triggered
  rule (give best-effort the leftover when guaranteed demand exceeds capacity). This is the natural baseline for what
  RL seed 0 learned.
* Report the per-model S6 differences in the main text (they are in `s6_per_model.md`, but the concentration in two
  models is the key finding).
* Gaming p95 delay rises by +8–9 ms (≈ +230–255 % relative) with Q2/full or Q1/scaled; it stays inside the 50 ms
  budget, but say so, and report p99.
* The pooled bootstrap weights all ten models equally; say so, and consider regime-stratified CIs. Many paired tests are
  reported without multiplicity correction; the 5 % relative threshold helps, but state it.
* Sensitivity to packet size (576 B), buffer sizing (gaming 128 packets ≈ 74 KB ≈ 49 ms at 12 Mbps, right at the 50 ms
  PDB), and one flow per device.
* `pareto_overload.png`: the Pareto line connects points 4 → 5 → 6 in a non-monotone order, and half the canvas is
  empty space from the legend layout. Fix both.
* `s6_pareto_*.png`: the RL s1/s2 labels overlap; add CI whiskers.

## Verification performed (SUMMARY numbers recomputed from run-level CSVs)

| # | SUMMARY claim | recomputed | source | config hash cited? | script cited? |
|---|---|---|---|---|---|
| 1 | fixed winner unseen: SLA mean 89.4, worst 85.9, BE 47.4, starv 18.2 | 89.38 / 85.89 / 47.45 / 18.22 | controllers.csv | yes (23c8786c2801) | pl_s6.py |
| 2 | RL s0 − fixed, unseen BE +4.13 [2.22, 6.11] (+8.7 %) | +4.13 [2.32, 6.13], +8.7 % | controllers.csv | yes | yes |
| 3 | RL s0 − fixed, starvation −4.54 (−24.9 %) | −4.54 [−6.39, −2.82], −24.9 % | controllers.csv | yes | yes |
| 4 | simple rule tuned − fixed, worst-flow −3.03 [−5.12, −1.27] | −3.03 [−5.13, −1.29] | controllers.csv | yes | yes |
| 5 | oracle unseen 87.0 / 54.3 / 9.3; recomputed from `fixed_unseen.csv` over the 16-design menu | 87.01 / 54.31 / 9.25 (both ways) | controllers_with_oracle.csv, fixed_unseen.csv | yes (6f2e55873923) | yes |
| 6 | S3 Q2/full − Q1 worst-flow +1.68 [0.48, 2.99]; gaming p95 +8.40 | +1.68 [0.42, 3.01]; +8.40 | fixed_designs.csv | yes (1f1df664e1e8) | pl_analyze.py |
| 7 | S3 Q2/full − Q1/scaled worst-flow +0.55 [−0.30, 1.38], BE −1.00 | +0.55 [−0.30, 1.33], −1.00 | fixed_designs.csv | yes | yes |
| 8 | S3 K3/split − Q1 worst-flow −2.00 [−4.19, −0.12] | −2.00 [−4.16, −0.09] | fixed_designs.csv | yes | yes |
| 9 | S4 O-SPF − O-SP worst −5.81, BE +5.26, starv −16.25 | −5.81 / +5.26 / −16.25 | fixed_designs.csv | yes | yes |
| 10 | S4 WRR −70.24; WFQ ≡ WRR; O-WFQ-D recovers 41 pp | −70.24; max abs diff 0.0; +41.36 [34.97, 48.36] | fixed_designs.csv | yes | yes |
| 11 | O-SP-G voice SLA 100 → 83.3 %; WRR gaming queue loss 12.6 vs 2.3 % | 100 → 83.34; 12.56 vs 2.27 | fixed_designs.csv (SUMMARY cites design_summary.csv) | yes | yes |
| 12 | ADM-2P@1 − ADM-0 under SP: BE −16.1 (−33 %), starv +6.5; under WRR SLA +38.6, BE −27.0 | −16.14 (−33.4 %), +6.48; +38.58, −27.03 | fixed_designs.csv | yes | yes |
| 13 | oracle match: Q1/O-SP 59 %, Q1/scaled 81 %, per-model rows | 59.0, 81.0, per-model identical | fixed_designs.csv → oracle_match.csv | yes | yes |
| 14 | difficulty: ρ 1.196 both, BE peak-to-mean 4.02 vs 2.04, CV 0.82 vs 0.42; natural oracle worst-flow 86.2 vs 96.9 | 1.196 / 4.02 vs 2.04 / 0.82 vs 0.42; 86.2 vs 96.9 | controllers.csv, oracle_per_scenario.csv | yes | yes |
| 15 | streaming Q1/scaled BE 60.5 → 65.4 (+8 %) | +4.93 [4.00, 5.88] pp, SLA Δ 0 | fixed_designs.csv | yes | yes |
| 16 | gaming-heavy best worst-flow 45 % (smooth) / 46 % (bursty, Q2/full) | 45.0 / 46.0 | fixed_designs.csv | yes | yes |

Discrepancies found: `ADM-2P@1|Q1|O-SP` overall match (SUMMARY 21 vs data 22.5) and `LEGACY-OVF` (75 vs 74 in the
table; data 74.5). Tuning used seeds 1000–1019, split "seen" only (`s6_tuning_*.csv`), so no held-out traffic was used
for tuning (claim-rule condition (d) is satisfied).

Claim-rule audit of the improvement claims in SUMMARY: (i) RL s0 vs `Q1|O-SP` passes the rule, but the authors
correctly do not generalise it; against the S5 winner it fails (Weakness 1). (ii) `Q1/scaled` streaming +8 % passes,
but is per-model only and should carry its CI in the text. (iii) `O-WFQ-D` vs `O-WRR` +41 pp passes, but only against
a baseline that is broken by construction. (iv) The token bucket under WRR (+38.6 pp SLA) passes as an SLA improvement.
No claim in SUMMARY violates the rule as stated. The problems are baseline choice and stratification, not rule
application.

Decision: weak reject
