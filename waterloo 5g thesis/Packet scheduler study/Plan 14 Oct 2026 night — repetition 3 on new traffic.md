# Plan 14 Oct 2026 night: repetition 3 on new traffic (independent confirmation)

Related: [[START HERE — 14 Oct 2026 evening handoff]] · [[Plan 14 Oct 2026 evening — session-change rules (fixes 2 and 3)]] · [[Status 14 Oct 2026 — adaptive agent and continuous live run]]

Written 21:55 on 14 Oct, before the runs. **My choice, not asked for by the user** (the user left "more repetitions before publication" open); it answers a fair objection: the session-change rules were designed after seeing the rep-2 loss and then tested on rep-1 and rep-2 traffic, so their gain is not yet confirmed on traffic they have never seen.

## What runs
One hour each on **repetition 3** (same 12 mixes in the same order, new random traffic: new video-trace offsets and call timings; seed 100000 × 3 + …), in this order, log `results/pktsched/phase2d/live_r3.log`, ends with `R3 DONE` at about 02:00:
1. the final agent + shield (phase 2d, `LIVE_OBS_MODE=session LIVE_SESSION_RESET=1 LIVE_SESSION_PICK=1`, policy `phase2d/ppo_s0_shield_nominal.zip`);
2. the best single safe configuration (1 queue per flow, oldest head of line, WFQ delay-budget weights, drop late, no bucket);
3. strict priority per class;
4. no scheduler, one shared queue.
No predictions are frozen for this repetition (the simulator replay needs the recorded counters; it can be run afterwards on the agent's recorded decisions, as for reps 1–2).

## How it is judged (fixed now)
`python3 scripts/rl/ps_agent/p2d_verdict.py <agent run dir> final` (prints the table against the fixed policies of rep 3 and the figure `config_timeline_final_r3.png`). Success: hour gaming misses below the best single configuration's by at least 1 pp, 0 gate failures, at most 25 switches, no period more than 1 pp above the best single configuration at light load. Failure on any of these is reported as such; the rules stay optional environment switches.

## Risk
UPF memory was 1.50 GiB at 21:40 and grows about 0.6 GiB per live hour; four hours bring it to about 4 GiB, under the 8 GiB limit (the logger keeps recording). If a run dies, the trap note says what to check.

## Result (15 Oct 01:50)
All four hours ran (21:41 to 01:45; UPF 3.8 GiB at the end, no OOM). **Repetition 3 (finished 15 Oct 01:45; new random traffic; the agent and its rules were frozen before the run; pass criteria written first in the plan note):** final agent 8.11 % gaming misses, voice 0.001 %, best-effort 5.66 Mbit/s, 27 switches, 0 gate failures, period 11 (the one that had lost 8.2 pp) 0.00 %; best single safe configuration 9.96 % / 5.68 / 0; strict priority 4.08 % / 4.90 / 5 (periods 4, 5, 9, 10, 12); no scheduler 38.6 % (voice 23.6 %) / 6.55 / 11. By traffic type (agent / best single / strict priority): light 0.01 / 0.01 / 0.00; near capacity 12.28 / 15.48 / 5.36; overload 19.80 / 20.40 / 12.25; one flow above its guarantee 0.31 / 2.44 / 0.17. Per period (agent / best single / strict priority): 1: 0.00/0.00/0.00; 2: 0.00/0.00/0.00; 3: 4.75/7.64/0.81; 4: 18.34/22.22/11.12; 5: 19.80/20.40/12.25; 6: 0.61/4.89/0.34; 7: 0.05/0.03/0.00; 8: 0.00/0.00/0.00; 9: 14.34/14.63/4.05; 10: 0.01/0.00/0.00; 11: 0.00/0.00/0.00; 12: 11.70/17.44/5.48. Criteria: lead over the best single ≥ 1 pp: yes (1.85); 0 gate failures: yes; no light period more than 1 pp above the best single: yes; at most 25 switches: **no, 27** (period 7 alone had 5), a narrow miss reported as such. Lead over the three repetitions: 1.93 / 2.26 / 1.85 pp. Figure `config_timeline_final_r3.png`; run dirs `live_agent__r3__20261014_214211`, `live_fixed_*__r3__*`; `live_report_r3.json`.

**Verdict against the criteria above: 3 of 4 met; the switch count missed by two.** The lead over the best single configuration (1.85 pp) and the clean period 11 confirm the session-change rules on traffic they were not designed on; the rules stay optional environment switches (`LIVE_SESSION_RESET=1`, `LIVE_SESSION_PICK=1`), on in `run_rep3.sh` and in the final agent's row of the report.
