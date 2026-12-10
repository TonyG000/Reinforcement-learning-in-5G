# Queueing theory: simulator and testbed (14 Oct 2026)

Related: [[Queueing theory vs simulator — experiments E1–E7]] · [[Continuous live run — results 14 Oct 2026]] · [[Status 14 Oct 2026 — adaptive agent and continuous live run]] · [[Packet scheduler — glossary]]

**What the user asked:** "run the theory stuff on the testbed and also somehow link it to the parallel work, when the simulator finishes".

**Each check has three numbers:**
- the prediction of queueing theory;
- the simulator;
- the real testbed (the real UPF scheduler on the 20 Mbit/s N3 link, with packets measured at the phones).

## 1. How it was done
- **Same scenarios, same configurations, same seeds (1–2) as the simulator part, on the real UPF.** That is 88 runs of 35 s each, 06:06–07:20.
  - Scripts: `scripts/rl/qtheory/testbed_theory.py`.
  - Results: `results/pktsched/qtheory/testbed/` (`tb_theory.csv`, `testbed_theory_results.json`).
- **Frozen before the first run** (`predictions_testbed.json`, saved 03:04 on 14 Oct, three hours before the first testbed run):
  - the SHA-256 fingerprints of the theory predictions and of every simulator table used;
  - the pass criteria for the testbed.
  - The run step refuses to start without this file. Nothing was tuned, and no scheduler logic was changed.
- **Testbed delay** = one-way delay minus the flow's own minimum. The constant path and the clock offset cancel. Because it is measured at the phone, it also contains the radio simulator's jitter and the packet's own transmission, which the simulator does not have.
- **Rates are on the wire** (payload plus the 86-byte tunnel header), as the task asks. This overrides the usual rule of the reports.
- **Two fixes to the analysis step, both after the runs; neither changes a prediction or a criterion:**
  1. it did not register the scenarios before rebuilding their packet schedules (a crash);
  2. the runner's table keeps only the mean, 95th and 99th percentile of delay, so the maximum delay E3 needs is now taken from the per-packet records.
- **Not on the testbed (stated, not approximated):**
  - E2 needs an arbitrary best-effort weight, which the real scheduler's configuration names cannot express;
  - E4 and E5 need rescaled video frames, but the testbed replays the study's own traffic only.
- **Configurations, named in full:**
  - **Strict priority, 1 queue per class:** strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket.
  - **WFQ, 1 queue per class:** weighted fair queueing with weights from the guaranteed rates; otherwise the same.
  - **Recommended setup (as the task defines it):** 4 queues per class, dispatch round robin per flow, inner rule oldest head of line; arrival order; drop when full; token bucket per flow. Run with either outer rule.

## 2. Scorecard (the frozen testbed criteria)

| check | prediction | simulator | testbed | verdict on the testbed |
|---|---|---|---|---|
| E1, testbed against simulator, delivered gaming rate | agree within 0.2 Mbit/s | – | the largest difference is 0.001 Mbit/s, at all 12 points | **PASS** |
| E1, A1 conservation: gaming + best-effort ≤ link − voice (+0.05) | ≤ 19.59 Mbit/s | never above | above it at 4 of 12 points, by at most 0.085 Mbit/s | **FAIL by the criterion; an accounting effect, see 3.1** |
| E1, A2 fluid shares (30-s average) | within 0.2 Mbit/s | 9 of 17 overall fail | 4 of 12 points within 0.2; the worst error is 0.77 Mbit/s | **FAIL** (as in the simulator) |
| E1, the 1-second-window model (frozen before any testbed run, so a real prediction here) | within 0.2 Mbit/s | within 0.14 (post hoc) | 8 of 12 points within 0.2, all within 0.28 | **partial** |
| E3, delay bound (A4), maximum gaming delay ≤ bound | 0 violations | 0 in 160 runs | **2 violations in 28 runs** (by 0.12 and 0.26 ms, both at gaming 0.7, strict priority, seed 1) | **FAIL by the strict criterion; size equals the testbed's measurement floor, see 3.2** |
| E3, tightness where the bound is under 50 ms | – | 0.91–0.99 | 0.90–1.03 | – |
| E7, voice mean wait against Cobham's formula | ratio 0.5–2 | 0.96–0.99 | 3.5–3.7 | **FAIL, see 3.3** |
| E7, gaming mean wait against the batch-corrected formula | ratio 0.5–2 | 0.69–1.12 | 0.64–1.00 | **PASS** |
| E7, gaming loss against M/M/1/K | within ×2 | fails below load 1.05 | within ×2 only at loads 1.05 and 1.10 (1.30, 0.94); fails at 0.90 (845×), 0.95 (10×) and 1.00 (2.5×) | **FAIL at 3 of 5** (as in the simulator) |
| E6 (iii), compliant flows hurt next to the heavy flow | the task says 7 / 1 / 0 | 0–4 / 0–2 / 0–2 | 0–4 / 0–3 / 0–2; equal to the simulator in 18 of 24 runs | **FAIL against the task's 7 and 1; the testbed agrees with the simulator** |

**Summary.**
- **The testbed agrees with the simulator wherever the simulator agrees with itself.** Delivered rates match to 0.001 Mbit/s. Gaming losses and misses match within 0.0–0.7 pp in all 32 E3 runs. The flow-by-flow damage next to a heavy flow matches in 18 of 24 runs.
- **So the theory verdicts do not change on the testbed:**
  - the fluid model and M/M/1/K fail for the same reasons as in the simulator (traces swing second to second; frames arrive in bursts);
  - the batch-corrected gaming formula holds;
  - the shared queue hurts far fewer compliant flows than the task's 7.
- **New on the testbed: a constant extra delay of about 0.7 ms.** It explains two of the failures (sections 3.2 and 3.3) and is the same offset found in the live run.

## 3. The failures explained

### 3.1 E1 conservation (A1)
- **What happened.** At 4 points the testbed's delivered gaming plus best-effort is 0.025–0.085 Mbit/s above "link minus voice".
- **Why.** On the testbed a packet is counted in the 30-s window by the time it was **sent**, because the phone cannot see when the UPF transmitted it. Packets sent just before the window closes, and queued, are delivered after it. The simulator's conservation check counted transmissions inside the window instead (`e1_rates.py` uses the `_tx` columns). Counted by send time, the simulator would show the same excess: its delivered gaming rate equals the testbed's to 0.001 Mbit/s.
- **The same accounting also shifts the testbed's A2 and 1-second-model errors** by up to about 0.1 Mbit/s. They compare the delivered rate counted by send time.
- **Not a violation of conservation.** The excess is under 0.5 % of the link, and an accounting effect. The criterion was frozen as written and is reported as failed.

### 3.2 E3 delay bound
- **What happened.** Two runs exceed the bound by 0.12 and 0.26 ms (bound 8.44 ms).
- **Why: the measurement point.** The testbed measures delay at the phone, so it includes the radio simulator's jitter and the packet's transmission time. The bound covers only the time in the scheduler.
- **The voice measurements show the size of this floor.** At every load, the testbed's mean voice delay is 0.67–0.73 ms above the simulator's. This is constant with load, so it is not queueing.
- **Both excesses are smaller than that floor.** The criterion said no allowance would be added, so both are reported as violations.
- **Everywhere else, 26 of 28 runs, the bound holds**, and where it is under 50 ms it is tight: 0.90–1.03 of the measured maximum.

### 3.3 Cobham for voice
- **What happened.** The testbed's mean voice wait is 0.93–0.99 ms, against Cobham's 0.265 ms and the simulator's 0.26 ms.
- **Why.** The difference (0.67–0.73 ms) is the same at loads 0.7, 0.8, 0.88 and 0.9, while Cobham's own term hardly changes. It is the measurement floor of 3.2, not a queueing effect. Without it, the testbed's voice wait would match Cobham as the simulator does.
- **Not corrected after the fact.**

### 3.4 Same cause as the live-run gap
- **The live run's gap is this offset.** The gap investigation ([[Continuous live run — results 14 Oct 2026]], section 5) found that drop-late configurations look 1–2 pp better in the simulator than on the testbed. A fixed offset of 0.60–0.68 ms reproduces it.
- **Two independent measurements give the same number:** about 0.6–0.7 ms, from the voice floor here and from the late deliveries there.
- **What it is:** the real link adds this to every packet (transmission plus path jitter), and the simulator leaves it out.
- **The consequence is one rule for the simulator.** Compare against the budget with this offset added, or keep a margin of about 1 ms. Then drop-late configurations no longer look slightly better than they are.

## 4. The link to the agent and the live run
- **The live periods on the theory map** (`results/pktsched/qtheory/link_live.json`, figure in [[Continuous live run — results 14 Oct 2026]], section 6):
  - each of the 12 live periods was placed by its measured gaming rate and burst size;
  - theory said whether strict priority, WFQ, both or neither are **guaranteed** to meet the requirements;
  - in all 36 policy-periods (3 policies × 12 periods), every time theory guaranteed the rule a policy ran, that policy met the requirements on the testbed. There were 0 violations of the sufficient condition.
- **Regions:**
  - "both" in 2 periods;
  - "strict priority only" in 3, where WFQ met the requirements anyway, because the bound is sufficient, not necessary;
  - "neither" in 7, where someone must lose. The baseline sacrificed best-effort (gate failures); the agent and the best single configuration sacrificed gaming.
- **The shield is the theory.**
  - The agent's shield uses the same network-calculus bounds for voice: strict priority (σ_v + L)/C; WFQ σ_v/R_v + L/R_v + 2L/C.
  - The task's A4 WFQ form b/(wC) + L/C leaves out the packetisation terms, so the shield is the more conservative.
  - Its best-effort rule is the conservation argument (A1/A2) over the gate's 0.5-s window.
  - The bound held on the testbed in 26 of 28 runs (E3, section 3.2), and the shield allowed no gate failure in the live hour.
- **Against the claim "no fixed configuration is best":**
  - On the task's requirements, strict priority is never worse than WFQ anywhere on the load-by-burst map (E5, simulator only).
  - The testbed confirmation agrees as far as it goes. Strict priority has the lowest misses at gaming 0.9 and 1.1, but fails the gate's best-effort condition there (`results/pktsched/testbed2/confirm_summary.json`).
  - **So adapting pays off only under the gate's best-effort condition, in the "neither" region, and for isolating a misbehaving flow.** The agent's live advantage is about 1 pp of gaming misses over the best fixed configuration that keeps the gate.

## 5. Not done
- E2, E4 and E5 on the testbed (reasons in section 1).
- More than 2 seeds per point on the testbed.
- A correction of the simulator for the 0.7-ms offset. It was found after the predictions were frozen; applying it is a decision for the user.
