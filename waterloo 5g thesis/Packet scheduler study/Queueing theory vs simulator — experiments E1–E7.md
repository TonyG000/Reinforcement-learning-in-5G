# Queueing theory vs simulator — experiments E1–E7

Tony Gerges and Ali Elaswad (AUC × University of Waterloo), supervisor Noura Limam. Written 14 Oct 2026. Simulator only; the testbed was not used.

## What this report does

Each experiment below puts a result from the packet-scheduler simulator next to a prediction from queueing theory. For every experiment the prediction was computed from the traffic alone and saved, with a timestamp and a fingerprint (SHA-256 hash), in `predictions.json` **before** the simulator was run. No prediction was changed after a run. The log `run_log.txt` shows the order (prediction saved, then simulation, then comparison). One extra model (the "1-second window" model, see E1) was formulated after the E1 results were seen. It is labelled post-hoc everywhere. It was then saved before E2, E5 and E6 were run and used there as a real prediction.

All files named below are in `results/pktsched/qtheory/`. The scripts are in `scripts/rl/qtheory/`, one per experiment. Each script prints the seeds it uses. All experiments use seeds 1–10.

**Rates in this report are rates on the wire.** "On the wire" means payload plus the 86 bytes of tunnel headers that every packet carries on the N3 link. The usual rule for these reports is to give application rates, not wire rates. The task asks for the actual offered rate on the wire on every x-axis, so that rule is set aside here. Some explanations also need the buffer sizes, so those appear too, although the usual rule leaves them out.

### Terms used

- **Class**: voice, gaming or best effort (best effort means traffic with no guarantee).
- **Offered rate (λ, "lambda")**: what a class sends, in Mbit/s on the wire, measured over the 30-second measured window (5–35 s of each run). Delivered rate (s): what the link carried for that class in the same window.
- **Link rate C** = 20 Mbit/s. **Voice rate λ_v** = 0.457 Mbit/s, which is 4 calls × 114.3 kbit/s. The task's 0.4 Mbit/s is the voice payload, not the wire rate.
- **Strict priority**: voice is always sent first, then gaming, then best effort.
- **WFQ** (weighted fair queueing, with weights from the guaranteed rates): voice, gaming and best effort get the link in the ratio 0.0256 : 0.88 : 0.0944 when all three have packets waiting. The simulator implements this as start-time fair queueing (Goyal, Vin and Cheng 1997), with integer weights 256 : 8800 : 944.
- **Miss**: a packet that is lost (dropped) or late (it waited longer than its delay budget: 50 ms for gaming, 100 ms for voice). Lost and late are always reported separately.
- **Burst b(R)**: the largest backlog, in megabits, that builds up when a class's packets are drained at a constant rate R. In formula form, b(R) = max over s < t of [A(s,t) − R(t − s)], where A(s,t) is the number of bits that arrive between times s and t. Network calculus calls this the burst of an "arrival curve".
- **Delay bound**: a worst-case delay that theory guarantees for every packet. It is not an average.
- **Seed**: one random repetition. The seed fixes the gaming trace window, the frame phases, the voice phases and the best-effort arrival times.
- **Forced**: a result that follows from arithmetic (for example, "the link is full, so the delivered total is fixed"). A forced result is not a finding.

### Configurations, named in full

- **Strict priority, 1 queue per class**: strict priority (voice before gaming before best effort); 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket.
- **WFQ, 1 queue per class**: weighted fair queueing with weights from guaranteed rates; 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket.
- **Recommended setup** (as the task defines it), with either outer rule: 4 queues per class, dispatch round robin per flow, inner rule oldest head of line; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate.
  - Flag: the 7 Oct report actually recommended "dispatch join the shortest queue (bytes) per flow" and **no** token bucket. I followed the task. That report also found that every per-flow dispatch rule places 2 flows on each queue.
  - Flag: the per-flow bucket depth used by the simulator is 1.86 MB (`results/pktsched/v3/bucket_depths.json`), so the bucket almost never drops.

Unless a section says otherwise, E1, E2, E4, E5 and E7 use the two "1 queue per class" configurations. The task did not fix this. I chose it because the theory treats each class as one queue, and it changes only the outer rule (one factor).

---

## STEP 0 — the load definition

Script: `step0_load.py`. Sources: `step0_offered.csv` and `step0_accounting_g110.csv`.

**Actual offered rates** (wire, measured window, mean of seeds 1–10):

| nominal gaming load | gaming offered (Mbit/s) | per flow (Mbit/s) | per flow ÷ guarantee 2.2 | voice per call (kbit/s) | best effort offered (Mbit/s) | total offered (Mbit/s) |
|---|---|---|---|---|---|---|
| 0.6 | 11.93 | 1.491 | 0.68 | 114.3 | 9.56 | 21.94 |
| 0.7 | 13.96 | 1.744 | 0.79 | 114.3 | 7.57 | 21.98 |
| 0.8 | 16.01 | 2.001 | 0.91 | 114.3 | 5.56 | 22.02 |
| 0.9 | 17.95 | 2.244 | 1.02 | 114.3 | 3.56 | 21.97 |
| 1.1 | 21.85 | 2.731 | 1.24 | 114.3 | 2.01 | 24.31 |

**Table 1 multipliers do not match the loads they are attached to.** The report pairs the loads 0.7, 0.8, 0.9 and 1.1 with the per-flow multipliers 0.68, 0.80, 0.91 and 1.25 × guarantee. Measured, the multipliers belong to the loads **0.6, 0.7, 0.8 and 1.1**. The load 0.9 is actually 1.02 × guarantee: each gaming flow sends slightly more than its guarantee. The text in `REPORT_V3.md` (line 83) and in the 7 Oct queueing report (Table 2) should read "0.80, 0.91, 1.02, 1.24". Separately, some seeds fall short of their target: at 1.1, seeds 2 and 8 offer 21.38 and 21.32 Mbit/s instead of 22. The generator's six rescaling steps do not always reach the target.

**The 1.1 point does not offer 22 Mbit/s in total.** Gaming alone offers 1.1 × C (21.85 Mbit/s measured). Best effort then sits at its floor of 0.1 × C (2 Mbit/s), and voice adds 0.46. The total offered is 24.31 Mbit/s, which is 1.22 × C, not 1.1 × C.

**Why the report's numbers do not add up to 20.** The report's throughput columns (`thr_mbps` in `ps_study3.py`) are application payload, not wire rate. A 1300-byte gaming packet carries only 1300 of its 1386 bytes as payload. At 1.1 under WFQ, the report's simulator rows give gaming 16.30, best effort 1.87 and voice 0.32 Mbit/s of payload, which sums to 18.5. On the wire the same runs carry 19.9. Also, a miss rate counts packets, while a rate counts bytes, so "11 % of gaming packets missed" is not "11 % of gaming bytes".

**Prediction saved first** (`predictions.json`, entry STEP0): delivered voice + gaming + best effort on the wire = 20.00 ± 0.01 Mbit/s at the 1.1 point, because the link is overloaded.

**Measured** (wire, mean of 10 seeds):

| configuration | voice | gaming | best effort | sum |
|---|---|---|---|---|
| strict priority, 1 queue per class | 0.457 | 19.163 | 0.313 | 19.934 |
| WFQ, 1 queue per class | 0.457 | 17.540 | 1.912 | 19.909 |
| recommended setup, strict priority | 0.457 | 18.494 | 0.795 | 19.747 |
| recommended setup, WFQ | 0.457 | 17.219 | 1.981 | 19.657 |

**Verdict: FAIL.** The sum never exceeds 20, but it falls below 20 in 3 of 10 seeds under strict priority with 1 queue per class (seed 3: 19.45), and in more seeds with the recommended setup (seed 3: 18.75).

**Reason: the gaming rate is not steady.** In seed 3 the gaming trace offers 22–27 Mbit/s per second for 22 seconds, then falls to 13–15 Mbit/s in the last 8 seconds. The per-second rates were checked directly. In that quiet stretch, everything offered (about 13 + 2 + 0.46 Mbit/s) is below 20, so the link sits idle for 1.6 s in total. The busy seconds cannot be used to fill the quiet ones. The gaming buffer holds about 50 ms and the best-effort buffer about 0.3 s at full link rate, so the excess sent during busy seconds is dropped instead of stored. **"Offered 1.1 × C" is a 30-second average, not a constant overload.** This breaks the stationarity assumption (constant rates) behind every fluid prediction below.

---

## E1 — rate predictions (A1 conservation, A2 fluid shares)

Script: `e1_rates.py`. Sources: `e1_runs.csv`, `e1_summary.csv`, `e1_verdict.json`. Figure: `fig_rates.png`.

**Setup.** 8 equal gaming flows offering 16 to 21 Mbit/s in 0.5 steps, plus 17.7, 18.6 and 19.6. Best effort follows the study rule: it fills the total to 1.1 × C and never drops below 0.1 × C, so it always offers at least 2 Mbit/s. Both outer rules use 1 queue per class. 10 seeds give 280 runs.

**Formulas** (fluid model: traffic is treated as a continuous flow at constant rates):
- A1 (conservation): s_g + s_b ≤ C − λ_v for any rule that never idles while packets wait ("work-conserving").
- A2, strict priority: s_g = min(λ_g, C − λ_v).
- A2, WFQ: s_g = min(λ_g, max((C − λ_v)·0.88/(0.88 + 0.0944), C − λ_v − λ_b)).
- Dropped share = 1 − s_g/λ_g.

**Assumptions.** Rates are constant over the run. Voice is always served in full. Best effort always has packets waiting. With the measured λ_v = 0.457, the predicted knees are 17.65 (WFQ starts to lose gaming), 18.54 (strict priority pushes best effort below 1 Mbit/s) and 19.54 (strict priority starts to lose gaming). The task's 17.70, 18.6 and 19.6 use λ_v = 0.4 (payload, not wire). The difference is 0.05–0.06 Mbit/s.

**Pass criteria (saved before the runs).** Each measured knee within 0.25 Mbit/s of its prediction. Every point within 0.2 Mbit/s for s_g and s_b.

**Measured.**

| quantity | predicted | measured | verdict |
|---|---|---|---|
| WFQ: level where gaming stops growing (least-squares fit of s_g = min(λ_g, K)) | 17.65 | 17.08 | FAIL (−0.57) |
| WFQ: gaming dropped > 1 % from | 17.65 | already 1.32 % at 16.01 | FAIL |
| strict priority: gaming level K | 19.54 | 18.53 | FAIL (−1.01) |
| strict priority: gaming dropped > 1 % from | 19.54 | 17.49 (misses > 1 % from 17.54) | FAIL |
| strict priority: best effort below 1 Mbit/s from | 18.54 | 19.15 | FAIL (+0.61) |
| A1: s_g + s_b never above C − λ_v | ≤ 0 | largest excess −0.076 | **PASS** |
| points within 0.2 Mbit/s | 56 checks | 37 fail | FAIL |

Examples (wire, Mbit/s, mean of 10 seeds):
- Strict priority at λ_g = 19.90: gaming delivered 18.66 against 19.54 predicted. Best effort 0.72 against 0.00 predicted.
- WFQ at λ_g = 16.01: gaming dropped 1.32 % of bytes against 0 predicted.
- Delivered gaming + best effort is about 19.35 at every load, against the predicted 19.54.

Late packets:
- Strict priority: 0.00 % late at every load. This is forced. The 88-packet gaming buffer empties in at most 88 × 1386 B × 8 / 19.54 Mbit/s = 49.95 ms, so a gaming packet that gets into the buffer cannot wait longer than its 50 ms budget. Under strict priority every gaming miss is a loss.
- WFQ: 0.12–1.16 % late, against 0 predicted. The prediction of 0 came from comparing the delay of a full buffer of average-size packets with 50 ms.

**Verdict: A1 PASS. A2 FAIL.** The fluid knees are not sharp in the simulator. Gaming starts losing about 2 Mbit/s before the strict-priority knee and about 1.6 Mbit/s before the WFQ knee, and best effort keeps more than predicted.

**The assumption that broke: stationarity.** Over 1-second windows the gaming rate swings widely around its 30-second mean. At a mean of 16 Mbit/s, the 10 %–90 % range of the per-second rate is 13.0–18.5 Mbit/s (`e1_posthoc.csv`). The busy seconds overflow and lose, and the quiet seconds leave capacity that best effort cannot fill, because best effort arrives at a steady average (Poisson arrivals) with a bounded buffer.

**Post-hoc check (labelled; formulated after seeing E1).** `e1_posthoc.py` applies the same A2 formulas second by second to each seed's offered rates, with no buffering between seconds. It reproduces the simulator's gaming rate to within 0.03 Mbit/s and both rates to within 0.14 Mbit/s at every point of both rules (largest error 0.138, mean 0.056; `e1_posthoc.json`). With 0.25 s windows the largest error is 0.14, and with 0.05 s windows it is 0.23. So A2 is right locally in time. It fails only because it is applied to a 30-second average. This 1-second model was saved as a prediction before E2, E5 and E6 were run.

---

## E2 — the frontier s_g + s_b = C − λ_v (A1)

Script: `e2_frontier.py`. Sources: `e2_runs.csv`, `e2_summary.csv`, `e2_verdict.json`. Figure: `fig_frontier.png`.

**Setup.** Gaming fixed at 18.5 and 20 Mbit/s (measured 18.53 and 19.90). WFQ with 1 queue per class. The voice weight (0.0256) and gaming weight (0.88) stay fixed. Only the best-effort weight changes: 0.01, 0.02, 0.05, 0.0944, 0.15, 0.20, 0.30, 0.40. Same traffic for every weight. 10 seeds give 160 runs.

**Predictions (saved first).**
- Stationary model: every point on the line, within 0.01 Mbit/s.
- 1-second model: every point below the line by 0.34 (at 18.5) or 0.27 (at 20) Mbit/s, never above it.
- Split between gaming and best effort: the A2 formula, within 0.2 Mbit/s.

**Measured.**
- Never above the line: the largest excess over all 160 runs is +0.0001 Mbit/s. **A1 PASS.**
- Distance below the line: the mean over seeds is −0.17 to −0.35 Mbit/s, and the worst single run is −1.02 Mbit/s (λ_g = 20, best-effort weight 0.20). **"On the line" (stationary) FAIL.**
- Split: the stationary A2 split misses gaming by up to 0.95 Mbit/s (λ_g = 18.5, best-effort weight 0.05: 17.48 measured against 18.44 predicted). **FAIL.** The 1-second model's gaming rate is within 0.014 Mbit/s at all 16 points. Its total deviation is within 0.135 of the measured one.

**Reason.** As in STEP 0 and E1, quiet gaming seconds leave the link partly idle. Points with a large best-effort weight (0.15 and above) sit further below the line. There best effort is no longer limited by its weight but by what it offers (3.06 and 2.01 Mbit/s), so the link idles whenever gaming is quiet.

**Finding.** Changing the best-effort weight moves the operating point along (just below) the line. Gaming goes from 18.53 down to 16.14 Mbit/s at λ_g = 18.5, and best effort from 1.48 up to 3.06 Mbit/s. The gaming miss rate at λ_g = 18.5 goes from 3.27 % (weight 0.01) to 35.45 % (weight 0.20). This trade-off between the two classes is what a PCF setting the weight would control.

---

## E3 — worst-case delay bound against the simulator's maximum delay (A3, A4)

Script: `e3_bound.py`. Sources: `e3_b_of_rho.csv` (b(ρ) for ρ = 14 to 19.6 in 0.2 steps, every load and seed), `e3_compare.csv`, `e3_summary.csv`, `e3_verdict.json`. Figure: `fig_bound_vs_sim.png`.

**Formulas.**
- Strict priority: D_g ≤ (b_v + b_g(C − λ_v) + L)/(C − λ_v).
- WFQ: D_g ≤ b_g(0.88 C)/(0.88 C) + L/C. This is the Parekh–Gallager bound. It is valid when λ_g ≤ 17.6.
- Extra check, not asked for: voice, with D_v ≤ (b_v + L)/C under strict priority and D_v ≤ b_v/(0.0256 C) + L/C under WFQ.

**Assumptions.**
- L = 1386 bytes on the wire (11 088 bits): the largest packet the simulator sees (1300 B payload + 86 B). The simulator's own setting `l_max_bytes` = 1514 only sets its catch-up credit (how far the link may run ahead after an idle moment).
- Voice packet = 286 bytes on the wire. b_v is taken at the voice calls' exact long-run rate, 457.6 kbit/s. Measured b_v is 4.1–7.1 kbit.
- b is computed over the whole run (all arrivals), for the 8 gaming flows together.
- Measured delay = time from arrival until the packet's last bit is on the wire. The reported value is the maximum over every gaming packet of the run.
- The recommended setup sends each class out in global arrival order (lemma A5 ii, verified in E6), so the same class bound applies. Token-bucket and buffer drops only remove packets.
- The simulator runs start-time fair queueing, not packet-by-packet generalized processor sharing (the scheduler Parekh and Gallager analysed). For start-time fair queueing the last term is (sum of the other classes' largest packets)/C = 0.67 ms, not L/C = 0.55 ms. A violation of up to 0.12 ms would be explained by that.

**Prediction (saved first).** The maximum simulated gaming delay is at most the bound in every valid (load, seed, configuration) case. Loads: 0.70, 0.80, 0.88 and 0.90 (measured 13.95, 16.01, 17.51 and 17.95 Mbit/s). Configurations: strict priority and WFQ, each with 1 queue per class and with the recommended setup. 10 seeds give 160 runs.

**Trace numbers** (`predictions.json` E3, `e3_b_of_rho.csv`), means over seeds:
- b_g(C − λ_v) = 0.15 / 1.2 / 6.3 / 10.4 Mbit at the four loads.
- b_g(17.6) = 0.31 / 7.0 / 25 / 35 Mbit.
- The burst limits at D = 50 ms are 0.960 Mbit (strict priority) and 0.870 Mbit (WFQ).
- The rate gaming needs to meet 50 ms, R_req, is 15.5–17.6 Mbit/s at load 0.7 and 17.9–19.5 at load 0.8 (above 20, i.e. no rate is enough, in seed 5). At loads 0.88 and 0.9 no rate up to 20 is enough in 19 of the 20 seeds.

**Measured.**
- **No violation**: 0 of 160 runs, valid or not. Voice: 0 of 160 runs.
- Where the bound is below 50 ms (56 runs), it is tight: simulated maximum / bound = 0.91–0.99. Example: strict priority, load 0.8, a seed with bound 43.6 ms; the simulated maximum was 43.3 ms.
- Where the bound is far above 50 ms, the simulator's maximum stays at 42–53 ms. Tightness falls to 0.02–0.5. The buffer drops the excess, so the maximum delay is capped by the buffer's draining time, and the bound (which assumes no losses) is loose.
- Strict priority's largest gaming delay in any run is 47.7 ms, and WFQ's is 52.6 ms. Voice: maximum / bound ≤ 0.88 (strict priority) and ≤ 0.69 (WFQ).

**Verdict: PASS.** The bound holds everywhere, is nearly exact when the burst fits the buffer, and is uninformative (but still true) when it does not. The disagreement with `ps_theory/t1.py`, reported as the task asks:
- t1.py measures b only over the measured window, uses L = 1514 B, and uses the start-time-fair-queueing form σ/R + L/R + 2L/C for WFQ.
- This report uses the task's Parekh–Gallager form, the whole run, and L = 1386 B. Over the measured window only, b can come out smaller than over the whole run.

---

## E4 — the burst axis at a fixed mean rate (A4)

Script: `e4_burst.py`. Sources: `e4_trace.csv`, `e4_runs.csv`, `e4_summary.csv`, `e4_verdict.json`. Figure: `fig_burst.png`.

**How burst was scaled** (my choices, flagged):
- For each gaming flow, take each frame's payload total F after the 3 s pre-phase. Replace it by max(0, mean + k·(F − mean)), with k = 0.5, 1, 1.5, 2, 2.5.
- Rescale so the flow's total bytes are unchanged, then cut each frame into packets of at most 1300 bytes again, using the generator's own rule.
- k = 1 reproduces the original trace exactly.
- "Aligned" phase: each flow's frame times are shifted back by that flow's own phase, so all 8 flows send their frames at the same instants. "Random" is the trace's own random phase per flow.
- Gaming load 0.8 (16.0 Mbit/s); 1 queue per class; strict priority and WFQ. 10 seeds give 200 runs.

**Prediction (saved first).**
- Theorem: a run whose burst is within the limit has no gaming misses. The limit is b(C − λ_v) ≤ 0.960 Mbit for strict priority and b(0.88 C) ≤ 0.870 Mbit for WFQ. Pass if no run with b within the limit has misses above 1 %.
- Task's threshold hypothesis: the mean misses cross 1 % at a burst close to the limit. Pass if the crossing is within 0.5–2 × the limit. This is a hypothesis, not a consequence of the theorem.

**Measured.**
- Theorem: 0 runs with b within the limit and misses above 1 %, in 100 runs under each rule. **PASS.** Looked at more strictly (misses exactly 0), 2 strict-priority runs within the limit lost a few packets: aligned phases, k = 1, seeds 4 and 8, with b = 0.926 and 0.938 Mbit against limits of 0.959 and 0.960, and 0.008 % and 0.012 % lost. None of their packets was late (largest delay 45.1 and 45.5 ms). The buffer check saved with the prediction flagged exactly these 2 runs: drained at C − λ_v, their backlog peaks at 92 and 94 packets, more than the 88-packet buffer. The buffer is counted in packets and these bursts contain many small packets. No other run within the limit exceeds 88 packets. So the delay bound held, and the only losses within the limit were the ones the buffer check predicted.
- Misses start right at the limit: no run below 0.926 Mbit (strict priority) or 1.077 Mbit (WFQ) lost or delayed any packet (`e4_verdict.json`, `fig_burst.png`).
- Threshold: the mean misses cross 1 % at a burst of 5.84 Mbit (random phases) and 5.53 Mbit (aligned) under strict priority, which is 5.8–6.1 × the limit. Under WFQ the crossings are 4.36 and 4.17 Mbit, 4.8–5.0 × the limit. **FAIL.**
- Strict priority:
  - k = 2.5: mean burst 6.56 Mbit, mean misses 1.16 %.
  - Only 46 of 100 runs are within the limit, yet 86 of 100 runs have misses ≤ 1 %.
- WFQ:
  - 15 of 100 runs are within the limit, and 36 of 100 have misses ≤ 1 %.
  - k = 1: mean burst 6.97 Mbit, misses 1.28 %.
- Aligned phases raise the burst only a little (strict priority, k = 0.5: 0.32 against 0.14 Mbit; k = 1: 1.39 against 1.21 Mbit). They raise misses by 0.01–0.25 percentage points.

**Reason.** The burst limit guarantees zero misses. It does not mark where misses reach 1 %. Above the limit, the 88-packet buffer turns the excess into drops (strict priority: drops only, as shown in E1), and the share of packets dropped depends on how much excess volume there is, not on the single largest backlog. A burst 5 × the limit still drops under 1 % of packets.

---

## E5 — shape map: load × burst, per rule

Script: `e5_map.py`. Sources: `e5_trace.csv`, `e5_runs.csv`, `e5_map.csv`, `e5_verdict.json`. Figure: `fig_map.png`.

**Grid.** Gaming 14, 15, …, 21 Mbit/s (8 values) × burst scale k = 0.5–2.5 (E4 scaling, random phases). Strict priority and WFQ, each with 1 queue per class. 10 seeds give 800 runs.

**SLA** (mean over seeds): gaming misses ≤ 1 %, voice misses ≤ 1 %, and best effort not starved. "Starved" here means best effort delivered < 1 Mbit/s on the wire. Best effort always offers ≥ 2 Mbit/s, so whenever it gets less than that it is waiting.

**Predicted regions (all saved before the runs).**
- P1 (task theory, A2 + A4):
  - Gaming meets its SLA if the A4 bound is ≤ 50 ms in every seed.
  - Under strict priority, best effort is starved if λ_g > 18.54. Under WFQ it is never starved, because its share is 1.89 Mbit/s.
  - Voice always meets its SLA.
- P2: the A2 rates only (stationary).
- P3: the 1-second model, used as a real prediction here.
- The best-rule prediction: under P1, strict priority's region contains WFQ's region, because strict priority gives gaming the higher rate (19.54 against 17.6). Strict priority starves best effort only above 18.54, where WFQ already loses gaming. So the predicted best rule does not change across the map: strict priority meets the SLA at some points where WFQ does not, and WFQ never meets it where strict priority does not.

**Measured agreement** (80 rule × grid points):

| predictor | agreement | points predicted to meet the SLA that failed | points predicted to fail that met it |
|---|---|---|---|
| P1 bound (task theory) | 78.8 % (strict priority 75 %, WFQ 82.5 %) | **0** | 17 |
| P2 stationary rates | 76.3 % | 19 | 0 |
| P3 1-second model | **98.8 %** | 0 | 1 |

- P1's 17 disagreements are all on the safe side: the bound is a sufficient condition (it guarantees the SLA when it holds, but does not say the SLA fails when it does not hold). Examples: strict priority, 16 Mbit/s, k = 2 met the SLA with 0.95 % misses although the bound exceeded 50 ms in some seeds. WFQ, 14 Mbit/s, k = 1 met it with 0.00 %.
- P2's 19 disagreements are all unsafe. Examples: WFQ, 16 Mbit/s, k = 1 was predicted to meet the SLA but missed 1.28 %. Strict priority, 18 Mbit/s, k = 1 missed 1.67 %.
- P3's only disagreement: strict priority, 16 Mbit/s, k = 2, with measured misses 0.95 % against a predicted drop share just above 1 %.
- The full lists are in `e5_verdict.json`.

**Which rule meets the SLA** (simulation): both at 9 points, strict priority only at 8, WFQ only at 0, neither at 23.
- Strict priority only: for example 15 Mbit/s with k ≥ 1.5, 16 Mbit/s with k = 1–2, 17 Mbit/s with k = 1, and 18 Mbit/s with k = 0.5.
- Neither: everything at 19 Mbit/s and above, and bursty points at 16–18 Mbit/s.

**Verdict.** P1 PASS: it is never wrong in the unsafe direction. The best-rule prediction PASSES. **The best rule does not change across this map.** Between these two fixed configurations, strict priority is never worse on this SLA.

**What this means for the claim.** On load and burstiness alone, with this SLA, the simulator does **not** show that one fixed outer rule wins in one region and the other rule in another. The case for adapting rests on the "neither" region, where 23 of 40 grid points can be met by no fixed rule: someone must lose, and which class should lose is a policy choice (E2 shows that the best-effort weight sets it). It also rests on the misbehaving-flow case in E6. Under a different SLA, for example one that requires best effort to keep 5 % of the link at all loads, the answer could change. That SLA was not tested.

---

## E6 — lemma checks (A5)

Script: `e6_lemmas.py`. Sources: `e6_lemma1.csv`, `e6_lemma2.csv`, `e6_lemma3.csv`, `e6_verdict.json`.

**(i) Equal budgets inside a class mean deadline order = arrival order.**
- Prediction: 0 inversions. Prediction for the simulator: 0 packets whose transmission time differs between two versions of the recommended setup, one with earliest deadline first (deadline = send time + budget) and one with arrival order.
- Tested at loads 0.7, 0.8, 0.9 and 1.1 and on m2x and m4x (the misbehaving-flow scenarios below), under both outer rules, 10 seeds: 120 pairs, 9.57 million packets.
- Measured: 0 inversions on the traces and 0 packets differing. **PASS.** The 7 testbed packets that differed in the 7 Oct report came from testbed timing, not from the rule.

**(ii) Oldest head of line across a class's queues = one global queue in arrival order.**
- Prediction: 0 packets sent before an earlier-arrived packet of the same class, in the recommended setup.
- Measured over 120 runs: 0 out of order in 839 040 voice, 6 408 894 gaming and 1 203 436 best-effort delivered packets. **PASS.**
- I also tried to compare whole runs with 1 queue per class. That comparison says nothing, because best effort drops packets in every run, so no run is drop-free. It is not used.

**(iii) One flow at 2× and 4× its guarantee, 7 flows at 0.8× (scenarios m2x and m4x).**
- Setups, which differ only in the queues (one factor): 1 queue per class / 4 queues per class with round-robin dispatch per flow and inner rule oldest head of line / 1 queue per flow with inner rule oldest head of line. All use arrival order, drop when full and no token bucket, under each outer rule.
- I chose oldest head of line for the 1-queue-per-flow setup and "no token bucket" for all three, so that only the queue structure changes.
- "Hurt" = a compliant flow loses > 1 % of its packets. Hurt flows are counted per seed and the median is taken over 10 seeds.
- Task's prediction: 7, 1, 0.
- Derived fluid prediction (saved first): the class is served in global arrival order, and each queue loses 1 − (admitted / offered).
  - m2x offers 16.72 Mbit/s, below both rules' gaming rate, so 0/0/0 hurt.
  - m4x offers 21.12, above the gaming rate, so 7/1/0 hurt.

| scenario, rule | 1 queue per class | 4 queues per class, per-flow | 1 queue per flow | predictions (task / fluid) |
|---|---|---|---|---|
| m2x, strict priority | 0.5 (seeds: 2,0,0,3,2,0,1,0,0,1) | 0 | 0 | 7,1,0 / 0,0,0 |
| m2x, WFQ | 2.5 | 1 | 1 | 7,1,0 / 0,0,0 |
| m4x, strict priority | 2.5 | 0.5 | 0 | 7,1,0 / 7,1,0 |
| m4x, WFQ | 3.5 | 1 | 1 | 7,1,0 / 7,1,0 |

**Verdict: FAIL against both predictions.** Matches: the task's prediction matches 3 of 12 cells (m4x, strict priority, 1 queue per flow; m4x, WFQ, 4 queues per class; m2x, WFQ, 4 queues per class). The fluid prediction matches 6 of 12. The ordering is right: more queues means fewer compliant flows hurt. Worst compliant-flow loss:
- 1 queue per class: up to 65.8 % (m4x, strict priority).
- 4 queues per class: up to 66.7 %. This is the flow that shares the offender's queue.
- 1 queue per flow: at most 0.24 % (strict priority) and 3.19 % (WFQ).

**Reasons.**
1. **Losses are not shared in proportion.** The fluid model, and the task's "7", assume that a shared queue drops every flow's packets at the same rate. In the simulator the same few flows lose most: m4x, strict priority, 1 queue per class, seed 6 has flow losses 19.1, 33.4, 0, 65.8, 0, 0 and 0 %. Every flow sends exactly 60 frames per second at a fixed phase, so the flow whose frames arrive just after the buffer has filled loses every time. This is a phase effect of deterministic periodic arrivals. So only 2.5–3.5 flows, not 7, cross 1 %.
2. **Local overload in m2x.** m2x is below the gaming rate on average, but its 1-second rate is not (E1). Under WFQ the gaming rate is only 17.65, so a shared queue still overflows. With 1 queue per flow, under WFQ, 1 compliant flow (median) loses more than 1 %: its 11-packet queue overflows when the global wait grows.
3. Under strict priority, 1 queue per flow isolates fully (0 hurt in all 20 runs). Under WFQ it does not, because the gaming class as a whole is overloaded more often.

---

## E7 — stochastic cross-check (B1–B3)

Script: `e7_stochastic.py`. Sources: `e7_traffic_stats.csv`, `e7_meanwait.csv`, `e7_loss.csv`, `e7_runs.csv`, `e7_verdict.json`. Figure: `fig_stochastic.png`.

**One server, not several.** The link is one server, and the "4 queues per class" are queues, not parallel servers. The M/M/c model (c parallel servers) therefore does not apply and is not used.

**Measured traffic statistics** (load 0.8, means of 10 seeds; `e7_traffic_stats.csv`):
- Gaming packets average 1209 bytes on the wire. The squared coefficient of variation (SCV) of service times, c_s², is 0.08. The SCV of packet inter-arrival times, c_a², is 5.6, because the packets of a frame arrive back to back.
- Frames carry 3.46 packets on average.
- B = 1.45: the mean number of packets of the same frame ahead of a given packet.
- Voice: c_a² = 0.73, from 4 periodic calls.
- Best-effort packets are 1386 bytes.
- Sizes are in `*_size_hist`.

**Models.**
- B1, Cobham, for M/G/1 non-preemptive priority (Poisson arrivals, general service times, a packet in service is never interrupted):
  - W_k = W0 / ((1 − Σ_{i<k} σ_i)(1 − Σ_{i≤k} σ_i)), with W0 = Σ λ_i E[S_i²]/2.
  - Best effort always has packets waiting at these loads, so I gave it the server share 1 − σ_v − σ_g. Only its residual service time enters W0. This is my choice: best effort offers more than the link leaves, so it cannot be a Poisson class.
  - Cobham's own 1955 correction notes that his formula does not hold for a permanently saturated class. It is applied here only to voice and gaming, which are not saturated.
- B3, primary, batch arrivals (my derivation of the M^X/G/1 priority result, with frames as batches arriving as a Poisson stream): W_g = W0/((1 − σ_v)(1 − σ_v − σ_g)) + B·E[S_g]/(1 − σ_v − σ_g).
- B3, secondary, Kingman-style scaling: W = W_Cobham × (c_a² + c_s²)/(1 + c_s²).
- B2, M/M/1/K (Poisson arrivals, exponential sizes, room for K packets):
  - service rate μ = (C − λ_v)/(8·E[L_g]) packets/s, ρ = λ_g/μ;
  - K = packets that fit in one 50 ms budget at μ, which gives K = 97–99. The simulator's own buffer is K = 88.
- Simulated mean wait = time until the packet starts to be sent (the model's W), over delivered packets.

**Mean waits under strict priority with 1 queue per class** (ms, means of 10 seeds):

| load (Mbit/s) | voice: simulated / Cobham (ratio) | gaming simulated | Cobham (ratio sim/model) | batch correction (ratio) | Kingman scaling (ratio) |
|---|---|---|---|---|---|
| 13.95 | 0.262 / 0.265 (0.99) | 2.09 | 0.95 (2.2) | 3.03 (0.69) | 4.32 (0.49) |
| 16.01 | 0.259 / 0.265 (0.98) | 4.46 | 1.50 (3.0) | 5.49 (0.81) | 7.90 (0.54) |
| 17.51 | 0.259 / 0.265 (0.98) | 11.85 | 2.62 (4.5) | 10.48 (1.12) | 15.20 (0.79) |
| 17.95 | 0.256 / 0.265 (0.96) | 14.60 | 3.36 (4.3) | 13.77 (1.06) | 20.08 (0.76) |

Verdicts (pass = ratio within 0.5–2, saved first):
- Cobham voice PASS at all 4 loads.
- Cobham gaming FAIL at all 4 (it underestimates by 2.2–4.5×), as expected for frame arrivals.
- Batch correction PASS at all 4 and closer than Cobham at all 4.
- Kingman scaling PASS at 3 of 4 loads (0.49 at 13.95).

Voice's wait is almost entirely the residual service time of the packet already on the wire (W0 = 0.259 ms). This is why Poisson works for voice although voice is periodic.

**Loss against M/M/1/K under strict priority** (gaming lost %, means of 10 seeds, ± 95 % interval over seeds):

| load (Mbit/s) | ρ | M/M/1/K, K = one budget | K = 88 | 1 − 1/ρ | simulated |
|---|---|---|---|---|---|
| 17.95 | 0.919 | 0.002 | 0.005 | 0 | 1.67 ± 0.70 |
| 19.12 | 0.978 | 0.38 | 0.46 | 0.01 | 4.06 ± 1.17 |
| 19.90 | 1.019 | 2.28 | 2.37 | 1.79 | 5.61 ± 1.10 |
| 20.95 | 1.072 | 6.69 | 6.70 | 6.68 | 8.50 ± 1.29 |
| 21.85 | 1.118 | 10.54 | 10.54 | 10.54 | 11.22 ± 1.27 |

**Verdict: FAIL at 17.95, 19.12 and 19.90 Mbit/s; PASS at 20.95 and 21.85** (within a factor 2). Below and near ρ = 1, Poisson arrivals underestimate loss by a factor of about 2.5–800, because frames arrive as bursts and the rate changes from second to second. Well above ρ = 1, loss is set by arithmetic (1 − 1/ρ), whatever the arrival process, and the model fits. **Where Poisson fails:** gaming waits and gaming loss below and near saturation. **How much the batch correction helps:** the gaming wait error falls from a factor 2.2–4.5 to 0.69–1.12. No batch correction for loss was computed.

---

## Final verdict table

| experiment | what was tested | verdict | key numbers |
|---|---|---|---|
| STEP 0 | delivered total = 20 at 1.1 | FAIL | 19.93 (strict priority, mean); per seed 19.45–20.00 (strict priority), down to 18.61 (recommended setup, WFQ) |
| E1 | A1 conservation | PASS | never above C − λ_v (largest excess −0.076) |
| E1 | A2 knees | FAIL | WFQ 17.08 against 17.65; strict priority 18.53 against 19.54; best effort < 1 at 19.15 against 18.54 |
| E2 | never above the line | PASS | +0.0001 Mbit/s at most |
| E2 | on the line | FAIL | up to 1.02 Mbit/s below (single run); 0.17–0.35 on average |
| E3 | max delay ≤ bound | PASS | 0 of 160 violations; tightness 0.91–0.99 when bound < 50 ms |
| E4 | theorem (no misses above 1 % within the limit) | PASS | 0 of 200 runs; 2 runs lost ≤ 0.012 %, both flagged by the buffer check |
| E4 | 1 % crossing near 0.96 / 0.87 Mbit | FAIL | 5.5–5.8 Mbit (strict priority), 4.2–4.4 Mbit (WFQ) |
| E5 | P1 region safe | PASS | 0 unsafe; agreement 78.8 % |
| E5 | P2 stationary region | FAIL | 19 unsafe points; agreement 76.3 % |
| E5 | best rule unchanged (prediction) | PASS | both 9, strict priority only 8, WFQ only 0, neither 23 |
| E6 | lemma i | PASS | 0 of 9.57 million packets |
| E6 | lemma ii | PASS | 0 out of order |
| E6 | lemma iii, 7/1/0 | FAIL | 3 of 12 cells match; 1 queue per class hurts 0.5–3.5 flows, not 7 |
| E7 | Cobham voice | PASS | ratio 0.96–0.99 |
| E7 | Cobham gaming | FAIL (expected) | ratio 2.2–4.5 |
| E7 | batch correction | PASS | ratio 0.69–1.12 |
| E7 | M/M/1/K loss | FAIL below and near ρ = 1 | 1.67 % simulated against 0.002 % predicted at ρ = 0.92 |

## Everything that did not match theory

1. STEP 0: delivered total below 20 Mbit/s at the 1.1 point: 19.93, 19.91, 19.75 and 19.66 Mbit/s (mean of the four configurations); single seed 18.61 (recommended setup, WFQ, seed 3). Cause: the gaming trace rate falls to 13 Mbit/s for 8 s in seed 3.
2. STEP 0: Table 1 multipliers belong to loads 0.6/0.7/0.8/1.1, not 0.7/0.8/0.9/1.1. Load 0.9 is 1.02 × guarantee. The 1.1 point offers 24.31 Mbit/s in total, not 22.
3. E1, WFQ: gaming stops growing at 17.08, not 17.65. Gaming drops 1.32 % already at 16.01 and 5.13 % at 17.61 (predicted 0 and 0.22 %). WFQ late packets 0.12–1.16 % against 0 predicted.
4. E1, strict priority: gaming stops growing at 18.53, not 19.54. Gaming drops > 1 % from 17.49. Best effort falls below 1 Mbit/s at 19.15, not 18.54, and still gets 0.48 Mbit/s at λ_g = 20.95, where 0 is predicted.
5. E1: 37 of 56 point checks off by more than 0.2 Mbit/s. The largest is strict priority gaming at 19.90: 18.66 against 19.54 (−0.88).
6. E2: points 0.17–0.35 Mbit/s below the line on average, up to 1.02 below in one run. The stationary split is off by up to 0.95 Mbit/s for gaming.
7. E3: no mismatch (no violation). The bound is loose (tightness 0.02–0.5) wherever b exceeds the buffer.
8. E4: 2 strict-priority runs within the burst limit lost 0.008 % and 0.012 % of gaming packets, against 0 from the delay bound alone. Their backlogs of 92 and 94 packets exceed the 88-packet buffer; the buffer check in the saved prediction flagged both.
9. E4: the 1 % miss crossing is at 5.84 / 5.53 Mbit (strict priority, random / aligned phases) and 4.36 / 4.17 Mbit (WFQ), against 0.96 / 0.87. Per-run agreement of "within limit ⇔ misses ≤ 1 %": 60 % (strict priority) and 79 % (WFQ).
10. E5: P2 (stationary rates) wrong at 19 of 80 points, all unsafe (listed in `e5_verdict.json`). P1 wrong at 17 points, all on the safe side.
11. E5: the claim "no fixed configuration is best across load and burst" is **not** supported between strict priority and WFQ on this SLA. Strict priority is never worse (0 WFQ-only points).
12. E6 (iii): hurt counts 0.5/0/0, 2.5/1/1, 2.5/0.5/0 and 3.5/1/1 (m2x strict priority, m2x WFQ, m4x strict priority, m4x WFQ), against 7/1/0. Compliant flows lose very unequally (0 to 65.8 % in the same run).
13. E7: Cobham underestimates the gaming mean wait by 2.2–4.5×. Kingman scaling is off by 0.49× at 13.95 Mbit/s. M/M/1/K underestimates gaming loss by about 800× at ρ = 0.92, 11× at 0.98 and 2.5× at 1.02.

## Choices I made that the task did not specify

- 10 seeds everywhere (the task asked for 5 or 5+).
- Configurations: the "1 queue per class" versions for E1, E2, E4, E5 and E7. In E6 (iii): inner rule oldest head of line for 1 queue per flow, and no token bucket for all three setups.
- Recommended setup as the task defines it (round-robin dispatch per flow and a token bucket per flow), not the 7 Oct report's version (join the shortest queue by bytes, no bucket).
- Best effort in every sweep follows the study rule (fills to 1.1 C, never below 0.1 C). It is not literally "backlogged" all the time.
- λ_v = 0.457 Mbit/s (wire), measured, in all thresholds. The task's 0.4 is the payload rate. For the voice burst I used the exact long-run rate 457.6 kbit/s.
- L = 1386 bytes (the largest packet in the simulator input). The simulator setting of 1514 bytes only affects its catch-up credit.
- Delay measured to the last bit on the wire, maximum over the whole run (E3). Mean waits measured to the first bit (E7), to match the model's W.
- b(R) computed over the whole run, not only the measured window.
- "Starved" = best effort delivered < 1 Mbit/s on the wire over the measured window.
- Pass tolerances, all saved before the runs:
  - E1: 0.25 Mbit/s for knees, 0.2 Mbit/s for points.
  - E2: 0.01 Mbit/s for the line.
  - E4: crossing within 0.5–2 × the limit.
  - E7: ratio within 0.5–2; loss within a factor 2, or both ≤ 0.1 %.
  - E6: median over seeds equals the prediction.
- Late-packet prediction in E1: a full buffer of average-size packets compared with 50 ms.
- E5 P1: "met" only if the bound holds in every seed.
- E4/E5 burst scaling and phase alignment, as described in E4.
- E7: best effort's share of the server = 1 − σ_v − σ_g. Batch correction derived by me as the M^X/G/1 priority result. Kingman scaling defined as a multiplier on Cobham.
- The post-hoc 1-second model (E1), then used as a real prediction in E2, E5 and E6.

## Other problems and notes

- E1's first run stopped after the simulations had run, because `scipy` is not installed on this machine. That was before any comparison was printed. I replaced it with a t-table and re-ran only the analysis (`e1_rates.py --analyse`) against the saved prediction. The prediction entry was not changed (sha256 4cfaf41e…, see `run_log.txt`).
- In 7 of 280 gaming flow pairs (seeds 1–10, load 0.8), two flows follow the same trace window (rate correlation ≥ 0.998 in 0.1 s bins). For example, seed 1 has flows 2 and 4, and seed 8 has flows 2, 3 and 5. The 8 flows are therefore not always independent. This matters for any model that adds flows as independent sources.
- Quantities the simulator cannot give: none were needed. The simulator returns per-packet arrival, transmission and departure times, from which every number here is computed.

## References (each checked on 14 Oct 2026)

1. J.-Y. Le Boudec and P. Thiran, *Network Calculus: A Theory of Deterministic Queuing Systems for the Internet*, Lecture Notes in Computer Science vol. 2050, Springer, 2001. ISBN 978-3-540-42184-9, doi:10.1007/3-540-45318-0.
2. A. K. Parekh and R. G. Gallager, "A generalized processor sharing approach to flow control in integrated services networks: the single-node case," *IEEE/ACM Transactions on Networking*, vol. 1, no. 3, pp. 344–357, June 1993, doi:10.1109/90.234856.
3. A. Cobham, "Priority assignment in waiting line problems," *Journal of the Operations Research Society of America*, vol. 2, no. 1, pp. 70–76, 1954, doi:10.1287/opre.2.1.70. (Correction: A. Cobham, letter to the editor, *Operations Research*, vol. 3, no. 4, p. 547, 1955.)
4. L. Kleinrock, *Queueing Systems, Volume 1: Theory*, Wiley-Interscience, 1975 (ISBN 0-471-49110-1); *Volume 2: Computer Applications*, Wiley-Interscience, 1976 (ISBN 978-0-471-49111-8).
5. P. Goyal, H. M. Vin and H. Cheng, "Start-time fair queueing: a scheduling algorithm for integrated services packet switching networks," *IEEE/ACM Transactions on Networking*, vol. 5, no. 5, pp. 690–704, 1997. (This is the scheduler the simulator actually implements for WFQ.)
6. J. F. C. Kingman, "The single server queue in heavy traffic," *Proceedings of the Cambridge Philosophical Society*, vol. 57, pp. 902–904, 1961. (Source of the B3 heavy-traffic approximation.)

## Figures

![Rates](<Queueing theory vs simulator — figures/fig_rates.png>)

*fig_rates — E1: gaming and best-effort delivered rates and gaming losses against the A2 fluid lines.*

![Frontier](<Queueing theory vs simulator — figures/fig_frontier.png>)

*fig_frontier — E2: delivered gaming against best effort as the best-effort weight changes, with the line s_g + s_b = C − λ_v.*

![Bound vs simulator](<Queueing theory vs simulator — figures/fig_bound_vs_sim.png>)

*fig_bound_vs_sim — E3: one point per seed, delay bound against the simulated maximum delay; points on or below the diagonal pass. Right: b(ρ).*

![Burst](<Queueing theory vs simulator — figures/fig_burst.png>)

*fig_burst — E4: gaming misses against the burst of the scaled trace, with the predicted limit.*

![Map](<Queueing theory vs simulator — figures/fig_map.png>)

*fig_map — E5: SLA met (filled) per grid point and rule; dashed frame = the bound predicts the SLA is met; right: which rule meets it.*

![Stochastic](<Queueing theory vs simulator — figures/fig_stochastic.png>)

*fig_stochastic — E7: mean waits against Cobham, the batch correction and Kingman scaling; gaming loss against M/M/1/K.*


---
Source: `results/pktsched/qtheory/` (CSVs, predictions.json, run_log.txt) and scripts `scripts/rl/qtheory/` on branch pipeline-freeze-2026-09.
