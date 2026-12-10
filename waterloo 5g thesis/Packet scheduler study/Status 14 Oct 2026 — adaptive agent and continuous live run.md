# Status 14 Oct 2026: adaptive agent and continuous live run

Related: [[Plan 14 Oct 2026 — continuous live run]] · [[Agent phase 2 and T5 shield — results]] · [[Plan 13 Oct 2026 — testbed, phase 2, T5, cost]] · [[Packet scheduler — lessons and testbed traps]] · [[Packet scheduler — glossary]]

This note collects everything done on 13–14 Oct. Repo `/home/g6/Aly/open5gs-k8s-pcf`, branch `pipeline-freeze-2026-09`. Every number below comes from the file named next to it.

## 1. Decisions by the user (13–14 Oct)
- **Removed from the action space:**
  - order by deadline inside a queue, virtual clock, RED and CoDel;
  - the whole-link bucket;
  - on 14 Oct, EDF for the outer and inner rule: "remove edf for outer and inner rule and retrain everything".
- **"Remove EDF" was read as** removing plain EDF across classes and the voice-first hybrid. The inner rules never had EDF. Keeping the hybrid would be a one-line change.
- **Final action space: 528 configurations.**
  - 8 queue setups × 3 inner rules (round robin, largest queue first, oldest head of line);
  - × 4 outer rules (strict priority; WFQ with weights from guaranteed rates, from 3GPP priority levels, or from delay budgets);
  - × 2 drop policies (drop when full, drop late);
  - × 3 buckets (none, per flow, per class).
- **The agent must adapt:** "it should find different configurations for different mixes if applicable". The phase-2b agent, which used one configuration family for every mix, was rejected. "If we need to redo the training and all the work from the start do that."
- **The live run** should last about 3 hours. The user asked what the papers do, continuous or per period. The answer is continuous, see the plan note.
- **Deliverables are PDFs.** Everything goes into the vault.

## 2. Simulator against testbed, and the EDF finding (13 Oct)
- **Coverage campaign:** 32 testbed runs covering every value of every stage.
  - The mean gap between testbed and simulator misses is 1.90 pp overall and 0.57 pp outside plain EDF.
  - The rank correlation is 0.93–1.00.
  - (`results/pktsched/testbed2/coverage_summary.json`)
- **Plain EDF lost 35–47 % of voice on the testbed.**
  - The audit replay found a difference in the simulator's drop-late behaviour. After a late drop, the real scheduler re-runs the outer and inner rule; the simulator drained the same queue.
  - The simulator was fixed: voice decisions now agree 97–99 %, and all 16 simulator tests pass.
  - (`scripts/rl/ps_agent/audit_replay.py`, SPEC §11)
- **The voice-first EDF hybrid** was added to the BPF scheduler and the simulator.
  - The checker found 0 mismatches.
  - Voice misses were 0 % in all 16 hybrid coverage runs.
  - It was removed on 14 Oct by the user's decision; the investigation is kept.

## 3. Shield and exhaustive results on the 528 space
- **Shield (T5):** 0 of 33 440 runs under allowed configurations fail the gate.
  - The price of safety is 0 at gaming 0.9 and 1.1, because the optimum is itself allowed.
  - Elsewhere it is at most 0.29 pp.
  - (`results/pktsched/theory/t5_v4_validation.json`)
- **Test mixes, exhaustive** (all configurations × 12 test mixes × seeds 1–10, `results/pktsched/phase2b/eval_exhaustive.csv.gz`):
  - the per-mix best gives 2.99 % misses;
  - the best single configuration, which is also safe, gives 3.74 %: per-flow queues, oldest head of line, WFQ with delay-budget weights, drop late, no bucket;
  - the gain from adapting is 0.75 ± 0.23 pp. It is concentrated at gaming 0.8–0.95: strict priority is best at low gaming load and WFQ with guaranteed-rate weights at high load, which matches the 7 Oct study.
  - The baseline averages 1.38 % but fails the gate in 6 of 12 mixes, because best-effort is starved.
  - The v3 recommendation averages 16.56 %, with no gate failures and voice at 0. Gaming loses heavily when there are few gaming flows, because 4 queues split the class buffer and each flow's quarter overflows (T3).

## 4. Adaptive agent, phase 2c (14 Oct)
- **Score table:** all 528 configurations × 48 training mixes × training seeds 11–15 in the corrected simulator (`results/pktsched/phase2c/train_table.csv.gz`).
- **Training:**
  - PPO learns from the table. The reward is the configuration's mean score on the mix minus the best score on that mix (regret), so the only way to score well is to choose per mix.
  - 5 seeds × {with, without the shield}, 3000 updates, network 128 × 128 (`scripts/rl/ps_agent/phase2c_train.py`).
- **Check without learning:** a nearest-neighbour lookup in the table (`phase2c_knn.py`) shows how much adaptation the training data supports.
- **Results** (simulator, 12 unseen test mixes × test seeds 1–10, `results/pktsched/phase2c/phase2c_results.json`):

| policy | misses % (voice + gaming) | gap to the per-mix best, pp (95 %) | gate failures / 120 | distinct configurations over 12 mixes |
|---|---|---|---|---|
| best configuration per mix (exhaustive) | 2.99 | 0 | 0 | 8 |
| **agent + shield, seed 0** (used in the live run, chosen in advance) | **3.25** | **0.26 ± 0.16** | **0** | **8** |
| agent + shield, 5 seeds | 3.09–3.88 | 0.09–0.88 | 0 each | 6–9 |
| agent without shield, 5 seeds | 3.06–3.14 | 0.07–0.15 | 4 each | 6–10 |
| best single configuration in hindsight (also safe) | 3.74 | 0.75 ± 0.23 | 0 | 1 |
| nearest-3 lookup in the table (no learning) | 3.88 | 0.89 ± 0.38 | 0 | 7 |
| one configuration chosen from the training table | 4.31 | 1.32 ± 0.41 | 0 | 1 |
| baseline (strict priority, 1 queue per class, arrival order, drop when full, no bucket) | 1.38 | below the best, but | **34** | 1 |
| v3 recommendation | 16.56 | 13.56 ± 4.73 | 0 | 1 |

  - **The agent adapts.** It uses 6–10 different configurations over the 12 mixes. It picks strict priority or WFQ with priority-level weights at light gaming load, and WFQ with guaranteed-rate weights at heavy gaming load, which is the 7 Oct finding.
  - **Shielded seed 0 beats the best single configuration.** Its gap to the per-mix best is 0.26 pp, against 0.75 pp for the best single configuration.
  - **The shield costs little and removes the failures.** Without it, the agents fail the gate in 4 of 120 runs. With it, 0 fail, at about 0.1–0.7 pp in misses.
  - **The baseline's low misses are not a win.** They come from starving best-effort, and it fails the gate in 34 of 120 runs.
  - **Convergence.** The training regret on the 48 training mixes stopped improving by update 1000–2000 in every seed (`train_s*.csv`).
- **Fixed traffic models** (`results/pktsched/theory/v4_analysis.json`): no configuration is best at all 8 models (T4: g1.10 and m2x have disjoint best sets).
- **Smoke test with the real agent in the live loop** (3 periods of 60 s):
  - it switched once per mix: WFQ with guaranteed-rate weights for the gaming-heavy mixes, WFQ with delay-budget weights for the 12-call mix;
  - voice misses were 0 %;
  - 2 hidden socket drops in 3 minutes (reported).

## 5. Continuous live run (14 Oct)
- **Design, the smoke tests and their two fixes:** see [[Plan 14 Oct 2026 — continuous live run]].
- **Tool:** `scripts/rl/ps_agent/live_cont.py`, with commands smoke, run, analyse and report. Results go to `results/pktsched/live_cont/`.
- **Three runs of about 1 hour each, on identical traffic:**
  1. agent + shield, seed 0;
  2. the best single safe configuration;
  3. the baseline.
- **Then** the confirmation runs on the testbed and the rest of the processing-cost runs (`scripts/rl/ps_agent/run_live_seq.sh`).

## 6. Earlier results that are superseded
- **Phase 2 and phase 2b agents.** They learned from single noisy runs and settled on one configuration family.
- **Results on the 792 space with EDF.** These include the 13 Oct "optimum beats the shield", which was plain EDF trading gaming against best-effort.
- **The per-period live-run design.**

## 7. Queued: queueing theory on the testbed (user, 14 Oct)
- **The user asked:** "run the theory stuff on the testbed and also somehow link it to the parallel work, when the simulator finishes".
- **Plan.** When the simulator experiments E1–E7 finish, run on the testbed the experiments whose measurements the testbed can make. This happens after the live runs and the confirmation and cost runs, since they share the UPF. Predictions are written before each run, as in the simulator part.
- **Link to the agent and live-run work:**
  - mark where each live-run period falls on the theory's map of gaming rate against burst size;
  - check that the agent's configuration in each period lies where theory says that rule meets the requirements;
  - show that the shield's rules are the same bounds (A4).

### Queueing theory against the simulator, finished 03:00 (details in [[Queueing theory vs simulator — experiments E1–E7]])
- **Score:** 9 of 17 checks pass. Every prediction was saved before its runs, with a timestamp and a SHA-256 fingerprint (`results/pktsched/qtheory/predictions.json`, `run_log.txt`).
- **The delay bounds hold.** Across 160 runs, the maximum simulated delay never exceeded the bound (E3). Where the bound is under 50 ms it is tight: the simulated maximum is 0.91–0.99 of it.
- **The lemmas hold exactly:**
  - deadline order equals arrival order (0 of 9.57 M packets differ);
  - oldest head of line equals one arrival-order queue (0 out of order).
- **Voice matches Cobham's priority formula** (ratio 0.96–0.99). Gaming needs the batch-arrival correction (ratio 0.69–1.12); plain Cobham underestimates it 2.2–4.5×.
- **The fluid rate model misses the knees.** For example, WFQ starts losing gaming at 17.1 Mbit/s against 17.65 predicted. The cause is that the gaming traces swing by about ±2.5 Mbit/s from one second to the next. A model applied per 1-second window fits within 0.14 Mbit/s.
- **The burst limit marks where misses start, not where they reach 1 %.** Misses cross 1 % at 4.8–6.1 times the limit.
- **The shared queue hurts fewer compliant flows than predicted:** 0.5–3.5 flows, not 7 (lemma iii).
- **Important for the paper's claim.** On the task's own requirements, strict priority is never worse than WFQ anywhere on the load-by-burst map (E5). The map points split as follows: 9 where both rules work, 8 where only strict priority works, 0 where only WFQ works, and 23 where neither does.
  - So the case for adapting rests on two things. In the "neither" region, the configuration decides who loses (E2, and the agent's per-mix choices in section 4). Isolating a misbehaving flow depends on the queue setup (E6).
  - Section 4's gate is stricter in a way this map does not capture. Strict priority without policing starves best-effort in the gate's 0.5-second windows. That is why the agent prefers WFQ at heavy gaming load.

### Queueing theory on the testbed (queued)
- **Experiments:** E1, E3, E6 and E7 on the real UPF, with the same scenarios, configurations and seeds 1–2. That is 88 runs (`scripts/rl/qtheory/testbed_theory.py`).
- **Frozen first.** The predictions, the simulator tables and the pass criteria were frozen before any run (`results/pktsched/qtheory/testbed/predictions_testbed.json`).
- **Not on the testbed:**
  - E2 needs an arbitrary best-effort weight;
  - E4 and E5 need rescaled frames.
- **Timing:** it starts automatically after the live-run sequence (`run_after_seq.sh`).

## 8. Results (updated as runs finish)
- **Agent training and test evaluation:** done, see section 4.
- **Continuous live run:** done. Full results in [[Continuous live run — results 14 Oct 2026]] (with PDF). One hour per policy on identical testbed traffic:
  - **agent + shield:** gaming misses 8.36 %, 0 of 12 periods fail the gate, mean score −5.83 (the best);
  - **best single safe configuration:** 9.46 %, 0 periods fail, score −6.71;
  - **baseline:** 3.81 %, but fails the gate in 5 of 12 periods because best-effort is starved, score −10.80.
  - Voice is protected under all three policies.
  - The agent switched 44 times and lost 14,864 queued packets in those switches. It flaps between tied configurations.
  - The same order as the simulator.
- **Simulator against testbed on the same packets:**
  - baseline: within 0.18 pp;
  - drop-late configurations: 1–2 pp optimistic.
  - Drops agree. The gap is packets delivered 50–52 ms after entering the queue: the simulator does not count the packet's own transmission time, about 0.6 ms (`results/pktsched/live_cont/gap_investigation.md`). Not corrected after the fact.
- **Confirmation on the testbed** (gaming 0.9 and 1.1, seeds 1–3, `results/pktsched/testbed2/confirm_summary.json`):
  - drop-when-full configurations match the simulator within 0.1 pp;
  - drop-late configurations are 0.5–1.8 pp worse.
  - So the v3 recommendation (drop when full) edges out the simulator's drop-late optimum on real traffic: 6.17 against 6.98 % at gaming 0.9, and 18.59 against 18.76 % at 1.1. In the simulator these were 0.09–0.33 pp the other way.
  - The baseline fails the gate in 1 of 3 runs at 0.9 and in 3 of 3 at 1.1.
- **Processing cost** (13 configurations × 4 runs at light load, `results/pktsched/testbed2/cost2_summary.json`):
  - the baseline costs 1.9 µs of scheduler CPU per packet;
  - every stage changed alone costs 0.99–1.11× that, within the run-to-run spread (median 14.5 %).
  - No stage measurably adds cost.
- **Live periods on the theory map** (`results/pktsched/qtheory/link_live.json`): the sufficient condition held in all 36 policy-periods.
- **Queueing theory on the testbed:** done (88 runs, 06:06–07:20). Details in [[Queueing theory — simulator and testbed]] (with PDF).
  - The testbed agrees with the simulator: delivered rates within 0.001 Mbit/s, gaming misses within 0.7 pp, compliant flows hurt equal in 18 of 24 runs. So the theory verdicts do not change.
  - New: the real link adds about 0.7 ms to every packet, which the simulator does not have. This explains two small breaks of the E3 bound (0.12 and 0.26 ms), the voice-against-Cobham failure, and the live run's drop-late gap.
- **Handoff:** `HANDOFF_14OCT.pdf`, rebuilt 14 Oct after all campaigns, is in this folder.

## Afternoon and evening of 14 Oct (written 17:50)
Details in [[Simulator offset correction — results 14 Oct 2026]], [[Plan 14 Oct 2026 — agent observation fix (phase 2d)]], [[RL agent — recommended configuration per traffic type 14 Oct 2026]], [[RL agent on the 7 Oct test points — 14 Oct 2026]], [[Continuous live run — results 14 Oct 2026]] §8, and the report folder `Report 14 Oct 2026 — RL agent/` (LaTeX report for the supervisor; `CONTEXT_FOR_REVISION.md` holds every number and the reviewer's comments).

- **User decisions:** baselines are (1) no scheduler, one shared queue (stock Open5GS) and (2) strict priority per class; the result that matters is the 12 shifting mixes of 12 Oct; the extra 7 Oct sweeps (gaming 0.8, total-load 0.9 mixes, gaming-only, voice-only) are dropped; no CPU-cost section; no "regret", only the best configuration per mix and the agent's pick.
- **0.65 ms offset:** opt-in (`PS_SCORE_OFFSET_MS`), confirmed on the testbed (largest confirm gap 1.84 → 0.11 pp); not the default (user's call). Retraining with it does not help the agent.
- **No-scheduler baseline** `1q|-|-|FIFO|tail|none` (all flows in one queue): live rep 1 voice 24.8 %, gaming 39.6 %, 11 of 12 periods fail the gate; rep 2 voice 23.3 %, gaming 35.5 %, 11 of 12.
- **Defect:** the first agent flapped (44 / 59 switches per hour) because it was trained on exact rates and lived on 30-s measured rates. **Phase 2d fix:** observe the traffic since the last session change, live and in training (`LIVE_OBS_MODE=session`, `obs_samples.py`, agents in `results/pktsched/phase2d/`).
- **Phase-2d agent on the testbed** (same traffic as before; `p2d_verdict.py`): gaming misses 7.92 / 8.67 % (first agent 8.36 / 9.29; best single safe 9.46 / 10.60; strict priority 3.81 / 3.91 with 5 of 12 gate failures), voice 0.001 %, 22 / 27 switches, 0 gate failures. Figures `config_timeline_new_r1.png`, `config_timeline_new_r2.png` (in `results/pktsched/live_cont/` and the report folder).
- **Remaining blemish, located:** when a period ends, the old configuration stays until the first pick of the new period is confirmed (20–25 s). In period 11 of rep 2 the old period's per-flow token bucket dropped 97 % of the two new light flows' packets for 20 s (windows 3003 and 3013 of `analysis.json`), nothing afterwards; the period lost 8.22 pp. The heavy-flow flag itself was right at every decision of that period.
- **Fix 2 (session-change rule), 17:33:** `LIVE_SESSION_RESET=1` in `live_cont.py` and `replay_estimator.py`: at a session change the token bucket is dropped (its evidence left with the old flows) and the first pick of the new period is applied without the confirmation delay. Offline replay on the recorded traffic: 22 / 27 switches (unchanged), 3 buckets dropped at session changes per rep, period 11 of rep 2 now bucket-free. **Running on the testbed** (`run_p2d_fix.sh`, log `results/pktsched/phase2d/live_fix.log`, policy `phase2d/ppo_s0_shield_reset.zip`, rep 2 then rep 1, frozen predictions in `live_cont/replay_est/r{1,2}_p2d_reset`); ends about 20:00. Verdict: `python3 scripts/rl/ps_agent/p2d_verdict.py <run dir> fix`.
- **Still open for the user:** the gate's 5 % best-effort floor at gaming 0.9; making 0.65 ms the simulator default; widening the training pool (6 Mbit/s link, 24 calls: the voice-heavy point where seed 0 loses 1.9 pp); more repetitions before publication; the first pick after a session change is now applied on the shortest window (5–10 s), where the heavy flag is least reliable (replay: 2 of 29 false flags in period 1 of both reps); if the testbed shows a cost there, the rule should apply at once only when the pick removes a bucket, and keep the confirmation when it adds one.

### Update 19:45
- **Fix 2 on the testbed, rep 2** (`live_agent__r2__20261014_173416`, verdict label `fix`): gaming 9.11 %, 29 switches, 0 gate failures; period 11 loses 4.26 pp instead of 8.22. **The bucket was not the cause:** with the bucket dropped at the session change, the first 10 s of period 11 still lost 99 % of gaming packets. The cause is the previous period's guaranteed-rate WFQ weights kept until the first pick: with 2 gaming flows they give gaming 4.4 Mbit/s of share for 5 offered, and the simulator table gives 65–87 % misses for that configuration with 2 light flows, bucket or not. Run-to-run noise: periods 3–5 ran the same configurations as the 8.67 % run and differ by 1–2 pp each.
- **Fix 2, rep 1: lost.** The UPF pod was OOM-killed at 19:09 (see [[Packet scheduler — lessons and testbed traps]]); periods 1–7 ran (13 switches up to then), no packet data.
- **Fix 3** (nominal pick at the session change; plan in [[Plan 14 Oct 2026 evening — session-change rules (fixes 2 and 3)]]) started 19:37 on the restarted pod: rep 2 then rep 1, ends about 21:45. UPF memory logged meanwhile.

### Update 21:10
- **Fix 3 rep 2** (`live_agent__r2__20261014_193700`, verdict label `fix3`): gaming 8.34 % (best single 10.60; phase 2d alone 8.67; fix 2 alone 9.11), voice 0.001 %, best-effort 5.63 Mbit/s, 25 switches, 0 gate failures, **period 11 = 0.01 %** (the carry-over loss is gone: the nominal pick at the session change put delay-budget weights in place from the first second). All four criteria of the plan note met for rep 2. Nominal picks were: guaranteed-rate WFQ, drop late, for the 8-flow periods; delay-budget WFQ for the 12–14-call periods and the 2-flow period. The verdict script still flags periods 1, 7, 11 for "a bucket configuration ran": in 11 it is the 3 s before the boundary, in 1 and 7 brief flags on short windows at a cost of 0.00–0.02 pp.
- **UPF memory** grows about 0.6 GiB per hour of live run, all in the UPF process (anon), not in the kernel/BPF line: 0.31 GiB at 19:41, 1.10 at 21:05. So the day-long pod reached its 8 GiB limit after roughly 10 hours of runs. Restart the pod before campaigns longer than about 6 hours.
- Fix 3 rep 1 running (`live_agent__r1__20261014_203747`), ends about 21:40.

### Update 21:45: fix 3 rep 1 done, campaign finished
- **Fix 3 rep 1** (`live_agent__r1__20261014_203747`): gaming 7.53 % (best single 9.46; phase 2d alone 7.92; first agent 8.36), voice 0.001 %, best-effort 5.64 Mbit/s, 20 switches, 0 gate failures; light periods 0.00 %. All four criteria met on both reps. **This is the final agent: phase 2d + `LIVE_SESSION_RESET=1` + `LIVE_SESSION_PICK=1`.** Over the two hours it beats the best single safe configuration by 1.9 and 2.3 pp, about four times the 0.44 pp hour-to-hour spread seen for one agent on one traffic.
- UPF memory at the end: 1.50 GiB (anon 1.41), still the UPF process; the logger keeps running (`pkill -f upf_mem_logg[e]r` to stop).
- Verdict figures: `results/pktsched/live_cont/config_timeline_fix3_r{1,2}.png`, copied to the report folder.

### Update 15 Oct 01:55: repetition 3 on new traffic done (independent confirmation)
- Campaign `run_rep3.sh` (21:41 to 01:45, four live hours, no OOM; UPF process 1.5 → 3.8 GiB) on new random traffic with the final agent frozen beforehand and the pass criteria written first ([[Plan 14 Oct 2026 night — repetition 3 on new traffic]]).
- **Repetition 3 (finished 15 Oct 01:45; new random traffic; the agent and its rules were frozen before the run; pass criteria written first in the plan note):** final agent 8.11 % gaming misses, voice 0.001 %, best-effort 5.66 Mbit/s, 27 switches, 0 gate failures, period 11 (the one that had lost 8.2 pp) 0.00 %; best single safe configuration 9.96 % / 5.68 / 0; strict priority 4.08 % / 4.90 / 5 (periods 4, 5, 9, 10, 12); no scheduler 38.6 % (voice 23.6 %) / 6.55 / 11. By traffic type (agent / best single / strict priority): light 0.01 / 0.01 / 0.00; near capacity 12.28 / 15.48 / 5.36; overload 19.80 / 20.40 / 12.25; one flow above its guarantee 0.31 / 2.44 / 0.17. Per period (agent / best single / strict priority): 1: 0.00/0.00/0.00; 2: 0.00/0.00/0.00; 3: 4.75/7.64/0.81; 4: 18.34/22.22/11.12; 5: 19.80/20.40/12.25; 6: 0.61/4.89/0.34; 7: 0.05/0.03/0.00; 8: 0.00/0.00/0.00; 9: 14.34/14.63/4.05; 10: 0.01/0.00/0.00; 11: 0.00/0.00/0.00; 12: 11.70/17.44/5.48. Criteria: lead over the best single ≥ 1 pp: yes (1.85); 0 gate failures: yes; no light period more than 1 pp above the best single: yes; at most 25 switches: **no, 27** (period 7 alone had 5), a narrow miss reported as such. Lead over the three repetitions: 1.93 / 2.26 / 1.85 pp. Figure `config_timeline_final_r3.png`; run dirs `live_agent__r3__20261014_214211`, `live_fixed_*__r3__*`; `live_report_r3.json`.
- Conclusion: the three repetitions converge (agent 7.53 / 8.34 / 8.11 % against the best single safe configuration 9.46 / 10.60 / 9.96; strict priority 3.81 / 3.91 / 4.08 with 5 gate failures each; no scheduler 39.6 / 35.5 / 38.6 with 11). The session-change rule's gain is confirmed on traffic it was not designed on (period 11 at 0.00 %). The one miss is the switch count (27 vs the 25 limit), stated as such in the report's limitation paragraph.
- Report: rep-3 column added to the live table (`report_rl_agent_14oct.tex` / `.pdf`, still 6 pages; copy `REPORT_RL_AGENT_14OCT.pdf`), context file §6.5, START HERE note. Committed as dbff5b8.
