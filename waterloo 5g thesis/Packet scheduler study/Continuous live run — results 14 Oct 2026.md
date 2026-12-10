# Continuous live run: results (14 Oct 2026)

Related: [[Plan 14 Oct 2026 — continuous live run]] · [[Status 14 Oct 2026 — adaptive agent and continuous live run]] · [[Queueing theory vs simulator — experiments E1–E7]] · [[Packet scheduler — glossary]]

All numbers are from `results/pktsched/live_cont/live_report.json` (testbed), the simulator predictions `results/pktsched/live_cont/sim_same_traffic_*.json` (saved at 03:28, before runs 2 and 3 started on the testbed), and `results/pktsched/qtheory/link_live.json` (theory), unless another file is named.

## 1. What was run
- **The real 5G testbed:** the real UPF on the N3 link of 20 Mbit/s, with the scheduler in the kernel and real phones' tunnels.
- **One continuous hour per policy, on identical traffic.** The hour is made of 12 periods of 5 minutes. Each period is one of the 12 test mixes the agent never saw in training: the number of voice calls, the number of gaming flows, the gaming load, and in two periods a gaming flow sending far more than its share (a "heavy" flow).
  - The traffic does not stop between periods. Sessions are added or removed at each period boundary, the way a real cell changes.
  - The same packet schedule (same packets, same times) was replayed for every policy.
- **The three policies:**
  1. **Adaptive agent + shield, seed 0.** It reads the queue counters every 0.5 s, decides every 10 s, and switches only after the same pick twice in a row. The shield blocks configurations that the delay bounds cannot prove safe.
  2. **Best single safe configuration** (fixed for the whole hour): weighted fair queueing (WFQ) with weights from the delay budgets, 1 queue per flow, inner rule "oldest head of line", arrival order, drop packets already past their deadline, no token bucket. In the simulator, this was the best configuration that never fails the gate when one configuration must serve all 12 mixes.
  3. **Baseline** (fixed): strict priority (voice before gaming before best-effort), 1 queue per class, arrival order, drop when the buffer is full, no token bucket.
- **What is measured.** For every packet: whether it arrived within its delay budget (voice 20 ms, gaming 50 ms after queueing; these are the 3GPP packet delay budgets of the classes). A packet that is lost or late counts as a **miss**. Best-effort throughput is measured as application data in Mbit/s.
- **The gate.** A period fails the gate if voice misses exceed 1 %, or if best-effort gets under 5 % of the link (median over 0.5-s windows while best-effort has packets waiting). This is the same gate the agent was trained and checked with.
- **Score.** The score is the training score: −(voice misses + gaming misses) − 20 if the gate fails, + 0.4 × the fraction of best-effort data delivered. Gaming misses here count only the well-behaved gaming flows; the heavy flow is reported separately.

## 2. Main result

| policy (one hour, testbed) | voice misses % | gaming misses %, well-behaved flows | heavy gaming flow misses % | best-effort Mbit/s | periods failing the gate | mean score per period |
|---|---|---|---|---|---|---|
| adaptive agent + shield | 0.001 | 8.36 | 46.1 | 5.58 | **0 of 12** | **−5.83** |
| best single safe configuration | 0.000 | 9.46 | 26.2 | 5.64 | 0 of 12 | −6.71 |
| baseline (strict priority) | 0.000 | **3.81** | **5.2** | 4.90 | **5 of 12** (periods 4, 5, 9, 10, 12) | −10.80 |

- **The agent beats the best single configuration on the testbed, as the simulator said it would.** It has fewer gaming misses (8.36 against 9.46 %) and a better score, and it fails no gate. In the simulator, on the same 12 mixes, the order was the same: 3.25 % against 3.74 % (`phase2c/phase2c_results.json`).
- **The baseline has the fewest gaming misses, but it does so by starving best-effort.** In the five overloaded periods, best-effort gets a median 0–5 % of the link while it has packets waiting. In periods 4 and 5 it gets 0.92 and 0.56 Mbit/s. This is the same trade-off as in the simulator, where the baseline fails the gate in 34 of 120 runs. **Forced:** with more gaming traffic than the link can carry, either gaming or best-effort must lose. Strict priority picks best-effort; the gate forbids that.
- **Voice is protected by all three policies.** Voice misses never exceed 0.05 % in any 10-s window. The few non-zero windows of the agent fall at its switches (top panel of the figure).
- **The heavy flow fares worst under the agent** (46 %, mostly period 10 at 65 %). The agent's score does not count the heavy flow, so it has no reason to protect it. The simulator predicted the same 65.8 % for the configurations the agent ran there, so this is not a testbed effect. **Choice not asked for (flagged):** the score leaves out the heavy flow on purpose, as in the 7 Oct study, because that flow breaks its own rate. Isolating it is the job of per-flow queues or buckets, not of the score.

![timeline](Continuous%20live%20run%20%E2%80%94%20figures/live_timeline.png)

*Per 10-s window, on identical traffic. Top: voice misses. Middle: gaming misses (well-behaved flows). Bottom: best-effort throughput. The grey lines are the mix changes every 5 minutes.*

## 3. Per period (gaming misses %, well-behaved flows, testbed; simulator prediction on the same packets in brackets)

| period | mix: voice calls / gaming flows / gaming load | agent + shield | best single safe configuration | baseline |
|---|---|---|---|---|
| 1 | 4 / 8 / 0.3 | 0.00 (0.00) | 0.00 (0.00) | 0.00 (0.00) |
| 2 | 4 / 8 / 0.6 | 0.00 (0.00) | 0.00 (0.00) | 0.00 (0.00) |
| 3 | 4 / 8 / 0.8 | 1.35 (1.24) | 3.93 (3.01) | 0.05 (0.04) |
| 4 | 4 / 8 / 0.95 | 13.93 (12.73) | 17.98 (14.84) | 7.65 (7.54), gate fails |
| 5 | 4 / 8 / 1.05 | 22.64 (20.68) | 23.18 (21.00) | 14.80 (14.66), gate fails |
| 6 | 4 / 8 / 0.8, one heavy flow at 2× | 0.30 (0.12) | 1.12 (0.46) | 0.02 (0.00) |
| 7 | 12 / 6 / 0.6 | 0.00 (0.00) | 0.00 (0.00) | 0.00 (0.00) |
| 8 | 14 / 4 / 0.45 | 0.01 (0.00) | 0.00 (0.00) | 0.00 (0.00) |
| 9 | 12 / 6 / 0.8 | 23.20 (16.41) | 19.13 (13.63) | 5.04 (4.90), gate fails |
| 10 | 10 / 8 / 0.85, one heavy flow at 4× | 1.49 (0.48) | 6.21 (1.32) | 2.25 (0.47), gate fails |
| 11 | 8 / 2 / 0.25 | 1.35 (0.47) | 0.00 (0.00) | 0.00 (0.00) |
| 12 | 4 / 8 / 0.9 | 9.51 (8.86) | 12.91 (9.62) | 2.65 (2.65), gate fails |
| **mean gap to the simulator** | | **1.07 pp** | **1.72 pp** | **0.18 pp** |

- **"Gaming load"** is the gaming traffic offered divided by the gaming guaranteed rate. From about 0.8 upward, the theory can guarantee neither rule (section 6): in the busy seconds, gaming plus voice plus the best-effort minimum does not fit on the link.
- **The simulator predicted the baseline almost exactly** (mean gap 0.18 pp). The fixed WFQ configuration's prediction, saved before its run, was too optimistic by 1.72 pp on average and up to 5.5 pp (period 9). Drops agree; the gap is packets delivered 0–2 ms after the deadline, because the simulator does not count transmission time (section 5).
- **Period 11, agent 1.35 % against 0.00 % for the others: switching losses, not a wrong rule.** After the first minute of the period (when the agent's switches have settled) the agent's gaming misses are 0.00 %. The misses come from the packets queued at the moment of each re-install, which are lost.

## 4. Switching costs (agent)
- **44 configuration changes in the hour, each a re-install of about 0.13 s.** Packets queued at each re-install are lost: 14,864 packets in total, counted as misses.
- **The agent flaps** between configurations that tie in the light periods (periods 1, 6 and 8 have 3–7 switches each, with gaming misses of 0–0.3 %). The training score gives it no reason to stay put when configurations tie. **Finding, not tuned after the fact.** A switching penalty in the training score, or a longer confirmation, would remove most of these switches. Neither was done, so that the run tests the agent as frozen before the run.
- **Hidden socket drops** (packets lost in the UPF's socket buffer before the scheduler; they count as misses): agent 6, best single configuration 3, baseline 0, each out of 8.84 million packets sent (`validity` in `live_report.json`).

## 5. Where the testbed and the simulator disagree
Source: `results/pktsched/live_cont/gap_investigation.md` and `gap_investigation/summary.json`. The investigation was report-only: nothing in the scheduler, the simulator or the analysis was changed after the fact.

- **The scheduler drops the same packets on both.** For the fixed WFQ configuration, lost gaming packets (buffer full plus dropped late) agree within 0.3 pp in every overloaded period. Examples: period 9, 13.69 % testbed against 13.63 % simulator; period 4, 15.14 % against 14.84 %. The real scheduler's own class counters agree too.
- **The whole gap is packets delivered just over the 50-ms budget.**
  - On the testbed, 0.9–5.4 % of gaming packets arrive between 50 and about 52 ms, in periods 3, 4, 5, 9, 10 and 12.
  - The simulator has none.
- **Why.** Both systems use the same deadline rule: a packet may leave the queue up to exactly 50 ms after it entered (`pktsched.bpf.c` and `sim.py`). The difference is where delay is measured.
  - The simulator measures to the moment the packet starts to leave.
  - The testbed measures to the phone, so it also counts the packet's own transmission (0.55 ms for a full packet on the 20 Mbit/s link) and a little path jitter.
  - So "drop late" sends packets right up to the deadline, which then arrive just after it.
  - Adding one fixed offset of 0.60–0.68 ms to the simulator's delays reproduces the testbed's late share in all six periods.
  - Drop when full keeps gaming delays under about 48 ms, which is why the baseline matches within 0.18 pp.
- **Ruled out:**
  - the late-drop rule dropping more on the testbed;
  - the 30-second replay pieces (one continuous simulation per period gives the same drops within 0.3 pp);
  - a different start time for the deadline.
- **The same pattern is in the 13 Oct coverage campaign** (only its WFQ rows were checked). Drop-late rows put the testbed up to 3.6 pp above the simulator, while drop-when-full rows agree within about 0.2 pp.
- **Not explained: period 10, 2.7 pp of extra loss, all on one well-behaved gaming flow** (28.4 % testbed against 9.3 % simulator).
  - The likely cause is that the number of gaming queues was raised in place (6 → 8) at the start of that period, keeping the old flow-to-queue assignments.
  - This cannot be checked, because the real scheduler's flow-to-queue map is not recorded.
- **Agent run, period 9 (gap 6.8 pp):**
  - drops agree (14.68 % against 14.48 %);
  - the offset explains about 3.6 pp of the late deliveries;
  - the remaining ~3 pp arrive later than 52 ms. That is impossible under drop late, so it comes from the stretches when the agent ran a drop-when-full configuration, from re-install transients, or from the replay using one configuration per 30-s piece while the agent switched 5 times. These were not separated.
- **What it means for the agent.** The simulator is about 0.6 ms more lenient than the testbed at the deadline. This makes drop-late configurations look slightly better in the training table than they are on the real link.
  - Two corrections are possible: score the simulator's delay including transmission time, or set the drop-late deadline 1 ms short of the budget.
  - Neither was applied, because the rule is no changes after the fact.
  - The order of the three live policies does not hinge on this. The agent and the best single configuration both mostly run drop late, so the offset affects both. The baseline ranks last because of its gate failures, not because of delay measurement.

## 6. The live periods on the queueing-theory map

![live on map](Continuous%20live%20run%20%E2%80%94%20figures/fig_live_on_map.png)

- **How each period is placed.** It is placed from its actual packets: the gaming rate offered, and the gaming burst size b(R). The burst size is the largest backlog that builds when the gaming traffic is served at rate R. From these, the delay bounds of [[Queueing theory vs simulator — experiments E1–E7]] (E3 and E5) say whether strict priority, WFQ with guaranteed-rate weights, both or neither are **guaranteed** to meet the requirements: gaming misses ≤ 1 %, voice ≤ 1 %, best-effort ≥ 1 Mbit/s.
- **The bounds held in all 36 policy-periods.** Wherever theory guaranteed the rule a policy ran, that policy met the requirements on the testbed. There were 0 violations of the sufficient condition, counting either the whole period or only the part after the switches settle (`summary` in `link_live.json`).
- **Theory regions of the 12 periods:**
  - "both" in 2 periods (1 and 2);
  - "strict priority only" in 3 (7, 8 and 11);
  - "neither" in 7 (3–6, 9, 10 and 12).
  - In the "neither" periods, someone must lose. The policy only decides who: the baseline sacrifices best-effort, the WFQ configurations sacrifice gaming.
- **The bound is sufficient, not necessary.** In periods 7, 8 and 11 theory guarantees only strict priority, yet WFQ also met the requirements on the testbed. In periods 3 and 6, "neither" is guaranteed, yet the baseline met them.
- **In the three "strict priority only" periods the agent ran WFQ,** which theory does not guarantee there. It still met the requirements once its switches settled.
- **The shield is the same theory.** The shield's voice conditions are the network-calculus bounds:
  - strict priority: (σ_v + L) / C;
  - WFQ: σ_v / R_v + L / R_v + 2L / C.
  - The task's A4 WFQ form b / (wC) + L / C leaves out the packetisation terms, so the shield is the more conservative of the two.
  - The shield's best-effort condition σ_H ≤ 0.5 s × (0.95 C − ρ_H) is the conservation argument (A1/A2) applied over the gate's 0.5-s window.
  - Terms: σ is a burst size, ρ a long-run rate, L the largest packet, C the link rate, and R_v the rate WFQ guarantees voice.

## 7. Verdict
- **On the testbed, on one hour of shifting traffic, the adaptive agent kept voice safe and never starved best-effort.** It had fewer gaming misses than the best fixed configuration that also keeps the gate (8.36 against 9.46 %), and the best score of the three policies.
- **Its advantage is small in absolute terms** (about 1 pp), as the simulator predicted (0.49 pp on the same mixes). It is paid for with 44 switches.
- **The baseline's lower gaming misses are a forced trade, not a better policy.** They come from starving best-effort in 5 of 12 periods.
- **Limits:**
  - one run per policy (one hour each);
  - one traffic realisation;
  - switching losses are counted, but not simulated in the simulator's prediction for the agent;
  - the clock offset between the two PCs drifted by up to 42 ms (agent run), 59 ms (baseline) and 29 ms (best single). The analysis removes it with a per-10-s baseline, but a drift faster than that would add error.

## 8. Repetition 2: new traffic (14 Oct, 09:08–13:12)
Plan written before the runs: [[Plan 14 Oct 2026 — simulator offset and live repetition 2]].
- **Same 12 mixes in the same order, new random packets** (traffic seed 2 of the live schedule).
- The simulator predictions for the fixed policies were saved at 07:35–07:40, before the first rep-2 run.
- Data: `live_cont/live_report_r2.json`, `live_cont/offset_check_r2.json`.

### 8.1 Main result, rep 2
"Packet-weighted" means all packets of the hour counted together, as in section 2. "Mean of periods" gives each 5-minute period the same weight, as the simulator predictions do.

| policy (one hour, testbed) | voice misses % | gaming misses %, packet-weighted | gaming misses %, mean of periods | heavy flow % | best-effort Mbit/s | periods failing the gate | switches |
|---|---|---|---|---|---|---|---|
| adaptive agent + shield, seed 0 (as in rep 1) | 0.002 | **9.29** | **7.40** | 49.0 | 5.67 | **0 of 12** | 59 |
| agent retrained with the 0.65 ms correction + shield, seed 0 | 0.001 | 9.64 | 8.12 | 54.0 | 5.79 | 0 of 12 | 60 |
| best single safe configuration | 0.000 | 10.60 | 7.95 | 23.6 | 5.68 | 0 of 12 | 0 |
| baseline (strict priority) | 0.000 | 3.91 | 2.73 | 6.2 | 4.86 | **5 of 12** (periods 4, 5, 9, 10, 12) | 0 |

- **Rep 2 repeats rep 1.**
  - The agent has fewer gaming misses than the best single configuration: 9.29 against 10.60 % packet-weighted, and 7.40 against 7.95 % as a mean of periods. Both keep the gate.
  - The baseline again fails the gate in the same 5 overloaded periods (forced, see section 2).
- **The retrained agent is not better than the original.** It gets 9.64 against 9.29 % packet-weighted, and 8.12 against 7.40 % as a mean of periods. This matches the simulator, where it was also no better (see [[Simulator offset correction — results 14 Oct 2026]]).
- **Hidden socket drops:** 46 for the original agent and 45 for the retrained one, against 6 in rep 1. That is about 5 per million packets sent, too few to change any number above.

### 8.2 Both repetitions together: is the agent really better than the best single configuration?

| | rep 1 | rep 2 |
|---|---|---|
| agent, gaming misses packet-weighted / mean of periods | 8.36 / 6.15 | 9.29 / 7.40 |
| best single configuration | 9.46 / 7.04 | 10.60 / 7.95 |
| agent minus best single | −1.10 / −0.89 | −1.31 / −0.55 |

- **The overall totals favour the agent in both repetitions**, by about 1.1–1.3 pp packet-weighted.
- **Period by period, the difference is not statistically significant.**
  - Over the 24 period pairs, the mean difference is −0.72 pp, with a 95 % interval of −1.89 to +0.45 pp.
  - Of the 18 periods where the two differ, the agent is better in 11 and worse in 7 (sign test p = 0.48).
- **Where the agent wins:** at high load.
  - Periods 3, 4 and 12 in both repetitions, by 2.6–4.8 pp.
  - Period 10 in rep 1 (−4.72) and period 6 in rep 2 (−3.13).
- **Where it loses:**
  - **Period 11** (8 calls, 2 gaming flows, gaming load 0.25), in both repetitions: by 1.35 pp in rep 1 and 7.25 pp in rep 2.
    - Each of the two gaming flows sends 2.5 Mbit/s, above its guaranteed rate of 2.2 Mbit/s.
    - The agent ran configurations with a **token bucket per flow**, which caps each flow at its guaranteed rate and drops the excess. That costs about 12 % of the packets while the bucket is in place.
    - The best single configuration has no bucket and misses nothing.
    - **This is an agent mistake.** The shield does not catch it, because the shield protects voice and best-effort, not gaming. The simulator showed the same weakness: the retrained agent lost 4.29 pp at this mix (see [[Simulator offset correction — results 14 Oct 2026]], section 4).
  - **Period 9 of rep 1:** by 4.07 pp (section 5).
- **Honest verdict:** the agent is ahead in both repetitions overall, but the lead is about 1 pp and within the period-to-period spread. It comes from high-load periods, and it is cut by one clear mistake at light load and by switching losses: 16,982 packets lost at switches in rep 2.
  - The two fixes would be a cost for switching and a check against policing flows that exceed their guaranteed rate. Both are design changes for the user to decide.

### 8.3 Does the 0.65 ms correction predict new traffic better? (the clean test)
The mean absolute gap is between the testbed's and the simulator's gaming misses per period, over the 12 periods. The fixed-policy predictions were frozen before the runs; the agents were replayed on their own choices after the runs.

| policy | testbed, mean of periods | simulator, no correction | simulator, 0.65 ms | mean absolute gap, no correction → corrected |
|---|---|---|---|---|
| baseline | 2.73 | 2.71 | 2.72 | 0.06 → 0.06 |
| best single safe configuration | 7.95 | 6.23 | 7.77 | **1.72 → 0.43** |
| agent + shield (replay) | 7.40 | 5.96 | 6.81 | 1.43 → 0.73 |
| retrained agent (replay) | 8.12 | 6.79 | 7.71 | 1.33 → 0.51 |

- **The correction passes on traffic it was not fitted to.**
  - For the drop-late configurations, the gap falls by a factor of 2 to 4.
  - The drop-when-full baseline did not need it, and it does not move.
- **What remains for the agents** (0.5–0.7 pp) is mostly switching losses, which the simulator does not model.
- **Correction of an earlier message:** at 11:52 I compared the prediction 7.77 % with the testbed's 10.60 %. That mixed a mean of periods with a packet-weighted total. Like for like, it is 7.77 against 7.95 %.
