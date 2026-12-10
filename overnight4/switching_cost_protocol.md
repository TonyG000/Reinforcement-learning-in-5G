# Switching-cost protocol for Tony (route 3a; write-only tonight)

Purpose: measure the transient late-or-lost cost of changing the UPF configuration while traffic runs, which the simulator cannot do (it builds every run from an empty queue; `pktsched.sim.simulate` has no mid-run reconfiguration). The result sets kappa (score points per switch) on the route 3a map (results/v4/route3a/map.md).

## Setup pairs (6; each is a pair the agent actually switches between on the grid)
1. strict priority, 1 queue per class, drop late, no bucket <-> WFQ guaranteed-rate, 1 queue per class, drop late, no bucket (the knee switch)
2. strict priority, drop late, no bucket <-> strict priority, drop late, bucket per flow (heavy-flow reaction)
3. WFQ guaranteed-rate, 1 queue per class, drop late <-> WFQ guaranteed-rate, 4 queues per class (JSQB-flow), oldest head of line, drop late (queue-layout change, a re-install)
4. strict priority, drop when full <-> strict priority, drop late (drop-rule change only)
5. WFQ guaranteed-rate, drop late, no bucket <-> WFQ guaranteed-rate, drop late, bucket per class (policer on/off)
6. the best single safe setup (WFQ delay-budget, 4 queues per class JSQB-flow, oldest head of line, drop late) <-> strict priority, 1 queue per class, drop late
Configuration ids are in `results/v4/online/family.json` and `overnight/sla.py`.

## Traffic
One near-capacity grid cell (rho 1.0, split 5/85/10: 8 calls, 8 gaming flows at 2.2 Mbit/s, best effort 1.5 Mbit/s) held constant for the whole run, generated with `live_cont.py` (one period, 300 s, repeated).

## Procedure (about 1 h)
For each pair, in both directions (12 switches), 4 switches each = 48 switches; one switch every 60 s:
1. install setup A, wait 60 s (steady state);
2. at t0 install setup B with the controller's re-install path (`reinstall_script`) or in-place path (`inplace_script`) as the controller would (record which path was used);
3. log per 1-s window for the 60 s after t0: gaming late-or-lost %, voice late-or-lost %, best-effort delivered;
4. transient cost = sum over the 60 s of (late-or-lost in the window minus the steady-state late-or-lost of setup B), in percentage-point-seconds, converted to score points per switch by dividing by 10 (one decision = 10 s);
5. also note the re-install duration (time without an installed scheduler, if any).

## Output
`results/v4/route3a/switching_cost_testbed.csv`: pair, direction, path, switch index, transient cost (points), re-install duration (ms). The mean over pairs is kappa_meas; the per-pair spread tells whether a single kappa is enough. Place kappa_meas on the (kappa, p) map.

Duration: about 1 h of testbed time (plus 15 min set-up).
