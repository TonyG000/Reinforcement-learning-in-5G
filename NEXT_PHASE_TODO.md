# Next Phase — To-Do for the 9 Sep 2026 meeting

Source: "RL-Based PCF Policy Control in 5G — Plan for the Next Experimental Phase" (6 Aug 2026)
plus "supporting documents" (RL-NSB, DeepCog, ColO-RAN). This file is the working checklist
for (A) corrections to that document and (B) the implementation, in the order it must happen.
Every item carries a "why" because every choice will be questioned.

> **Status 8 Sep 2026 (evening).** Document: `report/next_phase_plan_v2.{md,docx,pdf}` has all of A1–A12 applied
> (+ literature folded in as §3.4, "Spelled out" sentence removed, Appendix A change list, Appendix B ratio table).
> Code done: B1 (`sla.py`, `env.py`, `testbed_eval.py`, figure labels; `scripts/rl/test_sla_margin.py` passes, reproduces Table 5),
> B2 source (`open5gs-pcf-main` UPF: `dlIngressThroughput` = pre-QER ingress rate; `policy_server.py` parses it, `upf_tx` 11-dim obs;
> `build_deploy_v16.sh` written) — **build/import BLOCKED by disk pressure**, B3 (`--reps 5`, `ci95`, per-rep scores, run manifests),
> B4 (`scripts/rl/sweeps.py`, `testbed_eval.py --sweep A|B|C|D|E1|E2`), B6 (`baselines.HeuristicLadder` = PCF ladder; old one = `LegacyLadder`).
> **Blocked on the cluster:** B5 radio ceiling, B2 build/import, B9. Node has had the `disk-pressure` taint since 25 Aug
> (26 GB free of 383 GB; kubelet evicts below 10%). Largest candidates: `~/Downloads/SignLang/results/*/opt_state.pth` (3 × 4.7 GB) —
> user decision, nothing deleted.
>
> **Findings from the 8 Sep review (not in the 6 Aug plan):** (1) NWDAF confidence is NOT saturated under load in the
> old PCF logs (conf<=40 at cong 41-80) -> the ladder heuristic often does nothing; testbed manifests now log real (cong, conf).
> (2) The simulator's calibration (enforcement 0.85) predates the HTB hierarchy: it predicts static gaming >= GBR at EVERY Sweep A
> point and cong<=33 (heuristic never fires) -> recalibrate on 3 Sweep A points before retraining (B7a). (3) Provisioned BE MBR
> was unstated; rule added (B4b). Plan rev-2 carries all three.

---

## A. Document corrections (before the next version goes to the professor)

- [x] **A1. Queue wording (§1.3 last bullet, §4.2 implementation note, Table 6 row 2).**
  The tc HTB queue exists on the **testbed** UPF N3 only (`testbed_eval.set_tc`: root class at
  the scenario rate, GBR child with a 16-packet buffer, best-effort child with a 1500-packet
  buffer, classified by inner UE IP). The **simulator** has no queue; its delay is a formula of
  utilisation (`simulator.py` `_metrics`). Rewrite: "the testbed N3 is an HTB queue; the
  simulator uses a parametric delay model calibrated to it." Add to §4.2: Phase 2 requires a
  queue model in the simulator (item B12) before it can be trained.
  *Why:* sim-to-real training cannot learn a per-class-weight action in an environment with no
  classes and no queue. Also a factual error the professor can catch.

- [x] **A2. Define the baseline capacity (§1.2, Table 3 rows B, C, E1, E2).**
  §1.2 removes capacity from baseline B, yet four sweeps hold capacity "at baseline". Fix by
  naming an anchor C_B. Proposal: **C_B = 53 Mbps** (Sweep A's ρ = 1.2 point; GBR share 0.38).
  *Why:* congested enough for the policies to differ, guarantee comfortably feasible, and B/C/E1/E2
  then share a row with Sweep A. Alternative anchors: 64 Mbps (ρ = 1.0) or 46 Mbps (ρ = 1.4).

- [x] **A3. Add ρ and GBR share for every point of every sweep (Table 3).**
  With aggregate ≈ 64.1 Mbps and ΣGBR ≈ 20.06 Mbps:

  | Sweep A ρ | 0.8 | 0.9 | 1.0 | 1.1 | 1.2 | 1.3 | 1.4 |
  |---|---|---|---|---|---|---|---|
  | capacity (Mbps) | 80.1 | 71.2 | 64.1 | 58.3 | 53.4 | 49.3 | 45.8 |
  | GBR share | 0.25 | 0.28 | 0.31 | 0.34 | 0.38 | 0.41 | 0.44 |

  | Sweep D GBR share | 0.5 | 0.75 | 1.0 | 1.25 |
  |---|---|---|---|---|
  | capacity (Mbps) | 40.1 | 26.8 | 20.1 | 16.1 |
  | resulting ρ | 1.6 | 2.4 | 3.2 | 4.0 |

  Sweep C at C_B = 53 Mbps: gaming 1/2/3 → ρ 0.98 / 1.20 / 1.43, GBR share 0.19 / 0.38 / 0.56.
  Sweep B at C_B: ρ and GBR share constant at 1.20 / 0.38 for all four points (truly single-variable).
  *Why:* the plan's own rule is that a scenario is described by its two ratios; the table should show them.

- [x] **A4. Radio-ceiling caveat (§1.5).**
  The UERANSIM emulated radio has only been verified to carry ~60 Mbps. ρ = 0.8 / 0.9 need
  80 / 71 Mbps of N3 capacity with 64 Mbps offered. State: "ρ < 1 points are run on the testbed
  only if the measured radio ceiling exceeds the required capacity; otherwise they are
  simulator-only and labelled as such." Measurement is item B5.
  *Why:* §1.3 assumes N3 is the only bottleneck; if the radio binds, the point measures UERANSIM, not the policy.

- [x] **A5. "Seeds" wording (§1.2).**
  Testbed runs have no random seed; a run is an independent repetition. Seeds apply to simulator
  runs only. Say so.

- [x] **A6. One definition of "heuristic" (§2 / policies compared).**
  Real PCF ladder: triggers when NWDAF congestion > 40 (confidence > 40), steps 0.90 → 0.80 → 0.70.
  Simulator ladder today (`baselines.py HeuristicLadder`): triggers at 20, ×0.85 per step, floor 0.4.
  Decide: simulator ladder is changed to mirror the PCF ladder exactly (item B6). Document the one definition.

- [x] **A7. Sim vs testbed labelling (§2 metrics).**
  Every figure says whether it is simulator or testbed. Only testbed delay is "queueing delay";
  simulator delay is the calibrated formula. Add a sim-to-real gap figure per sweep.

- [x] **A8. Table 2 vs code consistency.**
  Code has voice GBR 128 kbps (`sla.py`) and voice PDB 150 ms in four files; old
  `EVAL_METHODOLOGY.md` says best-effort 5QI 7. Plan says 64 kbps, 100 ms, 5QI 9. Code follows
  the plan (item B1); `EVAL_METHODOLOGY.md` is rewritten (item B13).

- [x] **A9. Make §3.3 concrete.**
  State the implementation: margin = delivered ÷ min(transmission rate, target) computed over a
  2000 ms sliding window on 1-s iperf3 intervals; transmission rate observed at the UPF as
  pre-QER ingress rate per flow (new report field, item B2); simulator uses its offered load.

- [x] **A10. Phase 1 action with a variable flow count (§4.1).**
  Number of best-effort flows changes between runs. State the design: one shared per-flow policy
  applied to each best-effort flow with (its own observation + aggregate context), so the action
  dimension is fixed. Alternative (fixed max-dim vector with masking) rejected as brittle.

- [x] **A11. Which "scalar agent" (§4 last paragraph).**
  The current agent was trained on oversubscription [0.15, 0.75] ∪ [1.0, 1.8], which leaves
  ρ ∈ (1.0, 1.33) uncovered, and under the old margin. State that the scalar agent is
  **retrained** under the §3 margin on a continuous ρ × GBR-share distribution covering the A–D
  grid (item B7) before it is characterised on A–D.

- [x] **A12. Table 7 says "four choices" but lists two.** Add:
  3. Baseline capacity anchor C_B (proposal 53 Mbps).
  4. If the radio ceiling forces it, are ρ < 1 points acceptable as simulator-only?

---

## B. Implementation, in order (each has a "done when")

### Week 1 — foundations (nothing may be run before these)

- [x] **B1. Section 3 fix in code.**
  `scripts/rl/sla.py`: voice `pdb_ms` 150 → 100, `gbr_mbps` 0.128 → 0.064; `m_thr(thr, gbr, tx)`
  = clip(thr / min(tx, gbr)). `scripts/rl/env.py`: PDB 100; observation gains per-flow offered
  rate. `scripts/rl/testbed_eval.py`: `PDB_MS` voice 100; `score()` uses the new margin over a
  2000 ms window. `scripts/rl/make_report_figures.py`: labels 100 ms.
  *Done when:* a unit test reproduces Table 5 of the plan (active 9/12 → 0.9 both margins;
  idle 0.5/0.5 → old 0.05, new 1.0).
  *Why first:* changes what "correct" means for every later number; cannot be retrofitted.

- [~] **B2. UPF report gains a per-flow ingress (offered) rate.** (source + server done; image build/import blocked by disk)
  `open5gs-pcf-main/src/upf/encoder.c` adds `dlIngressThroughput` (pre-QER bytes/s) beside
  `dlAveThroughput`; rebuild image v16; `policy_server.py` parses it into the observation.
  *Done when:* an ON/OFF iperf3 gaming flow shows ingress toggling in the NWDAF data while
  `dlAveThroughput` tracks it.
  *Why:* delivered throughput alone cannot distinguish "throttled" from "went quiet" (§3.3).

- [x] **B3. Harness: 5 reps + 95 % CI + run manifest.**
  `testbed_eval.py`: `--reps` default 5; keep per-rep raw values in the JSON; mean, std,
  95 % CI (t, n = 5); error bars in figures. Each run writes a manifest: mix, ρ, GBR share,
  capacity, rep index, image tags, tc-verified flag, plan section that motivates it.
  *Done when:* a dry run produces `ci95` fields and a manifest.
  *Why:* §1.2 promises ≥ 5 runs with CIs; the professor asks "why this run" for every run.

- [x] **B4. Sweep config generator.**
  One function: (mix, ρ or GBR share) → capacity, per-UE rates, tc rate, and the two ratios.
  Used by both simulator and testbed so a point is the same object in both.
  *Done when:* it reproduces table A3 exactly.

- [ ] **B4b. Provision the best-effort MBR per point (NEW, from the 8 Sep review).**
  The heuristic/RL lever is a FRACTION of the provisioned BE MBR. With the current DB value (40 Mbps)
  and 20 Mbps sources the ladder's hardest step (0.70 -> 28 Mbps) never binds -> heuristic == static by
  construction. Rule adopted (plan rev-2 §1.2, Table 2, question 5): BE MBR = the flow's PEAK transmission
  rate at that point (20 M baseline; 40 M for B_1BE; ON-rate for E1). `sweeps.py` carries `be_mbr_mbps`;
  `testbed_eval.py` uses it for the effective-MBR / drop attribution and the manifest (`heuristic_can_bind`).
  STILL NEEDED: write the value into the subscriber DB before each point (NumberInt — never a bare number,
  see memory testbed-incident-ladn) + clean gNB-then-UE bounce so the new MBR binds; then set `sim`'s
  `nongbr_mbr_max` the same way (done in `to_sim_cfg`).
  *Done when:* a static run at B_1BE shows BE delivered ~40 M unshaped at the UPF and a heuristic run shows
  the QER binding at 0.7 x MBR.

- [ ] **B5. Radio-ceiling measurement.** (blocked: cluster under disk pressure)
  Baseline mix at full rates, tc removed, 3 reps, 60 s. Record delivered total.
  *Done when:* the number is in the manifest and A4's decision is made.

- [x] **B6. Heuristic mirrored.** `baselines.py HeuristicLadder` ← PCF ladder (40 / 0.9 / 0.8 / 0.7).
  *Done when:* sim and testbed heuristic produce the same applied-MBR trace on the same congestion trace.

### Week 2 — scalar agent on the grid

- [ ] **B7. Retrain the scalar agent** (`train_bc.py` / `train_agent.py`) on ρ ∈ [0.7, 1.6] ×
  GBR share ∈ [0.2, 1.3], new margin as reward, offered rate in observation.
  *Done when:* in the simulator it beats static and heuristic on the A grid and does **not**
  throttle at ρ < 1.

- [ ] **B8. Simulator sweeps A → D → B → C**, 5 seeds × 3 policies. First figures with CIs.
  *Why this order:* A and D are single-axis; B and C need the fragmented generator and co-variation reporting.

- [ ] **B9. Testbed sweeps, same grid**, 5 reps × 3 policies (≈ 270 runs, ~2 days machine time
  plus recovery). Sim-to-real gap figure per sweep.
  *Done when:* every cell passes the physical-consistency checks (util ≤ 1, RAN ≤ tc, reconciliation).

### Week 3 — burstiness

- [ ] **B10. ON/OFF traffic wrapper** (iperf3 loop, period 10 s, ON = duty × 10 s, per-interval
  JSON kept). E1 all policies; E2 static + heuristic, each run scored twice (old vs new margin).
  E2 RL only after B1 + B7.
  *Done when:* E2's old-vs-new gap ≈ (1 − duty cycle) on the static traces, as §1.9 predicts.

### Weeks 4–6 — action space

- [ ] **B11. Phase 1 per-flow throttle.** PCF issues per-session MBR from a per-flow policy
  (A10). Judged on Sweep B only: recovers the gaming guarantee where the scalar agent could not.

- [~] **B12. Simulator queue model** (fluid HTB: per-class backlog, rate / ceil / prio with
  borrowing, delay = backlog ÷ service, loss when backlog > buffer). Validate against testbed
  delays (5 ms protected, ~80 ms bufferbloat). Prerequisite for Phase 2.
  **Stage 1 done (13 Sep 2026):** `scripts/rl/htb_queue.py` (`HtbQueue`/`HtbConfig`, presets
  `"current"` = 4mbit/128pkt, `"june"` = 1mbit/16pkt); `simulator.py` gains `SimConfig.bottleneck
  ∈ {"legacy","htb"}` (default `"legacy"`, byte-for-byte unchanged — see
  `test_queue_model.py::test_legacy_unchanged` against a frozen pre-edit snapshot
  `test_data/legacy_episode.json`); `validate_queue.py` compares modelled vs measured
  delay/throughput/loss (`figures/fig_queue_validation.png`, `figures/queue_validation.json`)
  and a `--sweep A` smoke mode (`figures/fig_queue_sweepA_sim.png`) shows static breaking the
  50 ms gaming PDB at ρ ≥ 1.2 under the queue model — the behaviour the pre-HTB legacy
  calibration missed (see the 8 Sep review finding above). `testbed_eval.tc_stats` now also
  parses PER-CLASS (`gbr_*`/`be_*`) sent/dropped/overlimits and leaf-pfifo backlog, for the
  next campaign. **STILL NEEDED:** the tc profile used for the 30 Jun 2026
  `sla_compare_testbed/testbed_results.json` campaign is NOT confirmed (assumed `"june"`,
  1mbit/16pkt, from the ~73 ms starved-GBR anchor matching that arithmetic) — the definitive
  validation is the B7a re-measurement on the CURRENT testbed. Stage 2 (wire queue delay/loss
  into `env.py` obs/reward via `bottleneck="htb"`) and Stage 3 (Phase 2 action space: HTB
  rate/prio as agent actions) are designed but not yet implemented.

- [ ] **B13. Rewrite `EVAL_METHODOLOGY.md`** to the sweep methodology (ratios, baseline B,
  anchor C_B, new margin, one heuristic, sim vs testbed labelling).

---

## C. What to tell the professor (talking points)

1. We re-read the plan against the code and found one factual error (the simulator has no
   queue), one missing definition (baseline capacity), one physical risk (radio ceiling vs
   ρ < 1), and one under-specification (which heuristic, which scalar agent). All are fixed in
   the document and listed in section A.
2. Implementation starts with the Section 3 scoring fix because it changes every later number;
   then the harness (5 reps, CIs, manifests); then the pre-checks; only then the first sweep.
3. Every sweep runs in the simulator first, then on the testbed on the identical grid, with the
   gap reported. A and D first because they are single-axis.
4. Decisions we need from you: Table 7's two questions plus the anchor capacity and the
   simulator-only status of ρ < 1 points if the radio ceiling forces it.
5. Rough timeline: A–D results in ~2 weeks, E1/E2 in week 3, Phase 1 weeks 4–6. Estimates, not commitments.
