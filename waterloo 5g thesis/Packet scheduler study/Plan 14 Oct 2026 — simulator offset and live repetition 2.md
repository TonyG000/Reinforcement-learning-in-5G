# Plan 14 Oct 2026: simulator offset and live repetition 2

Related: [[Continuous live run — results 14 Oct 2026]] · [[Queueing theory — simulator and testbed]] · [[Plan 14 Oct 2026 — continuous live run]]

Written at 09:10 on 14 Oct, before any repetition-2 testbed run.

## Why
- **Problem 1: the simulator is optimistic.** It leaves out about 0.65 ms per packet: the transmission on the link and the path jitter. Three independent measurements found it:
  - the live-run gap investigation;
  - the voice delay floor in the theory runs;
  - the drop-late configurations doing worse on the testbed in the confirm campaign.
- **Problem 2: one repetition.** The live comparison between the agent and the best single configuration rests on one hour of traffic per policy.

## Part A: the simulator with the offset (done, 07:30–09:07)
- **The change.** Optional scoring offset `PS_SCORE_OFFSET_MS`: a packet counts as late if its queueing delay plus the offset is over its budget.
  - The default is 0, so all earlier results are unchanged.
  - It changes the scoring only, not the scheduler.
- **Rebuilt with offset 0.65 ms:**
  - the training table;
  - the 12-mix test evaluation;
  - all 10 agents (5 seeds, with and without the shield).
  - Output: `results/pktsched/phase2c_off065/`.
- **Confirm campaign re-scored at both offsets:** `ps_agent/confirm_offset.py` → `testbed2/confirm_offset.json`.

## Part B: live repetition 2 (new traffic, seed 2 of the live schedule)
- **Frozen predictions, saved 07:35–07:40 before this plan and before any rep-2 run:** `live_cont/sim_same_traffic_<configuration>_r2.json` and `_r2_off0.65.json`, for both fixed policies.
- **Testbed runs, one hour each, in this order:**
  1. **original agent with shield, seed 0:** `phase2c/ppo_s0_shield.zip`, the one from rep 1;
  2. **best single safe configuration from rep 1:** `1pf|OHOL|WFQ-pdb|FIFO|late|none` (1 queue per flow, inner rule oldest head of line, WFQ with budget weights, arrival order, drop late, no token bucket);
  3. **baseline:** `1pc|-|SP|FIFO|tail|none` (1 queue per class, strict priority, arrival order, drop when full, no token bucket);
  4. **corrected agent with shield, seed 0:** `phase2c_off065/ppo_s0_shield.zip`. Seed 0 is used for the same reason as before, so there is no picking the best seed after the fact.
- **Then:**
  - `live_cont.py report 2`;
  - simulator replays of both agents at offsets 0 and 0.65. The agents' predictions cannot be made in advance, because their choices depend on the traffic they see.
- **Questions, decided before the runs:**
  1. Does the offset-0.65 prediction match the testbed better than the offset-0 prediction? Measured as the mean absolute gap in gaming misses over the 12 periods, for both fixed policies.
  2. Over reps 1 and 2 together, is the agent with the shield still ahead of the best single configuration on gaming misses, with 0 gate failures?
  3. Does the corrected agent do better or worse on the testbed than the original agent?

## Choices the user did not ask for (flagged)
- The offset value is 0.65 ms. It is the middle of the measured 0.60–0.73 ms, not tuned.
- The corrected best single configuration in the simulator is `1pf|RR|WFQ-pdb|FIFO|late|none`. It differs from the rep-1 one only in the inner rule (round robin instead of oldest head of line), and the two are within 0.2 pp of each other. It is not run separately; this saves an hour of testbed.
- The corrected agent is a separate model file. The original agent and all earlier results stay as they were.
