# Plan 14 Oct 2026 evening: what the controller does at a session change (fixes 2 and 3)

Related: [[Plan 14 Oct 2026 — agent observation fix (phase 2d)]] · [[Status 14 Oct 2026 — adaptive agent and continuous live run]] · [[Packet scheduler — glossary]]

Written 19:15 on 14 Oct, before the fix-3 testbed hours. **These two fixes were my choice, not asked for by the user**; they follow from the loss located in period 11 of the phase-2d agent's second live hour.

## What was found
- Phase-2d agent, rep 2, period 11 (8 calls, 2 gaming flows, load 0.25, right after the period with one flow at 4×): 8.22 % gaming misses against 0.00 for the best single configuration. All of it fell in the first 20 s of the period (97 % of the two flows' packets lost in windows 3003 and 3013 of `analysis.json`), nothing after.
- Cause, verified in the simulator table (`phase2c/train_table.csv.gz`): the configuration of the previous period, 1 queue per flow with **guaranteed-rate WFQ weights**, stayed until the first pick of the new period was confirmed (two equal picks 10 s apart). With 2 gaming flows those weights give gaming a share of 2 × 2.2 = 4.4 Mbit/s while the flows offer 5 Mbit/s and best-effort fills the link: the simulator gives 65–87 % misses for that configuration with 2 flows at light load, with or without the token bucket. The bucket, which I first blamed, is not the cause.
- The heavy-flow flag (the phase-2d estimator) was right at every decision of that period.

## Fix 2 (`LIVE_SESSION_RESET=1`, 17:33, tested 17:34–19:35)
At a session change the token bucket is dropped and the first pick of the new period is applied without the confirmation delay. Testbed rep 2: period 11 loses 4.26 pp instead of 8.22 (one 10-s window at 99 % instead of two); hour total 9.11 % (same agent without the rule: 8.67 %; the difference is run-to-run noise in periods 3–5, same configurations, 1–2 pp per period). 29 switches, 0 gate failures.

## Fix 3 (`LIVE_SESSION_PICK=1`, on top of fix 2)
At the session change itself the controller asks the agent for a pick from what the core knows at flow set-up, before any measurement: the number of calls, gaming flows and best-effort flows, every flow at its guaranteed rate (voice 114 kbit/s, gaming 2.2 Mbit/s), best-effort filling the rest of the link. That pick is installed at once; measured picks follow every 10 s as before. Offline replay on the recorded rep-2 traffic: period 11 starts on delay-budget weights (the right family), 25 switches (27 before), nominal picks: guaranteed-rate WFQ for 8 flows, delay-budget WFQ for 12 calls or 2 flows.

## How it is judged (fixed now)
Live hours rep 2 then rep 1 (`run_p2d_fix3.sh`, policy copy `phase2d/ppo_s0_shield_nominal.zip`, log `phase2d/live_fix3.log`, frozen predictions `live_cont/replay_est/r{1,2}_p2d_nominal`). Success: period 11 of rep 2 within 1 pp of the best single configuration; hour totals below the best single configuration (9.46 / 10.60 %); 0 gate failures; switches not above 27 / 22. Verdict: `p2d_verdict.py <run dir> fix3`.

## Risks (flagged)
- The nominal load for 8 gaming flows is 0.88 whatever the real load, so periods 1 and 2 (loads 0.3 and 0.6) start on a near-capacity configuration; harmless by the table (0 misses for that configuration with 8 flows at light load) and corrected at the first measurement.
- Run-to-run noise on the testbed is 1–2 pp per period for the same configuration sequence; hour totals of the same agent on rep-2 traffic so far: 8.67 and 9.11 %. Claims below 1 pp per hour need more repetitions (user's decision).
