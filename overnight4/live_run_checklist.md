# Live run checklist for Tony (route 1 hybrid on the real UPF; write-only tonight, nothing was run)

Goal: one hour of the hybrid agent (contextual Thompson sampling over the family F, bootstrapping to the rule R*, safe fallback) on the testbed, so that the measured gap between the simulator's scores and the UPF's can be placed on the break-even map (results/v4/online/breakeven.md).

## Before the run
1. `kubectl get pod -n open5gs | grep upf`: the UPF pod has been up for less than 6 h (it leaks about 0.6 GiB per live hour and was OOM-killed at 8 GiB on 14 Oct); otherwise `kubectl delete pod` and wait for it to come back.
2. Tunnels: `python3 scripts/rl/ps_agent/live_cont.py smoke` reports at least 24 working UE tunnels (10 and 19 are dead).
3. Load gate: no other heavy process on the machine (load under 19).
4. Family and rule: `results/v4/online/family.json` (F, at most 12 setups) and `results/v4/rstar.json` (R*: the best non-learned rule and its parameters). Both are frozen; do not change them.
5. Start the UPF memory logger: `scripts/rl/ps_agent/upf_mem_logger.sh` (detached).

## Wiring (overnight4/run_online.py, class TestbedBackend)
- `install(setup)`: the configuration id string is the same as in `live_cont.py`; use `settings_for(cid, key, classes, active)` and `reinstall_script` exactly as the fixed-policy runs did (session-change rules `LIVE_SESSION_RESET=1 LIVE_SESSION_PICK=1` stay on).
- `read_counters()`: `window_rates` over the window since the last session change and `estimate(rates, classes, rates, sessions=True)`; return `est["obs"]` (the 8 numbers).
- `score_window()`: from the meter's last 10-s window: gaming late-or-lost % (20 ms budget, compliant flows), voice late-or-lost % (20 ms), best-effort delivered Mbit/s while backlogged; score = -gaming - 20 x max(0, 1 - BE / min(1 Mbit/s, BE offered)) - 100 x [voice > 1 %].
- `rstar()`: index in F of `rules4` rule R* applied to the current estimate's voice+gaming load, voice share and heavy flag.

## The run
1. Traffic: the 12 grid mixes in a random order, 5 minutes each (the S1 schedule), same packets as the simulator's seed B traffic is not possible on the testbed; use `live_cont.py` schedule generation with a new seed and record it.
2. `python3 overnight4/run_online.py testbed --minutes 60` writes `results/v4/online/live_run.jsonl` (one line per decision: arm, setup, reward, state).
3. Also run, on the same traffic (replay the schedule): the frozen rule R* alone, and the frozen selector alone (fixed-policy style runs with the selector's per-window pick), one hour each.

## After the run
1. Per decision, compute the simulator's expected score of the installed setup on the matching grid cell (seed-B mean from `results/grid_sweep/grid`) and the testbed's score: the difference, averaged over the near-capacity and overload cells, is the measured gap g_meas; place it on the break-even map (x axis) and read off whether the hybrid's predicted regret reduction at that gap is above 30 %.
2. Report the hybrid's regret against the rule and the selector on the testbed hour, violations per 100 decisions, fallback triggers, switches.
3. Nothing from this run changes the frozen policies; it is a validation.

Duration: about 3.5 h of testbed time (three one-hour runs plus set-up), listed in overnight4/testbed_slots.md.
