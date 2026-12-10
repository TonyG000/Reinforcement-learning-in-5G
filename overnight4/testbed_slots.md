# Testbed slots Tony needs (write-only tonight; nothing was run)

| slot | protocol | duration | depends on | output feeds |
|---|---|---|---|---|
| 1 | oracle validation on 4 cells x 10 setups x 5 min (`testbed_validation_protocol.md`) | 4 h (3 h 20 min of runs + set-up; restart the UPF pod first) | frozen oracle sets (results/v4/validation.md) | Spearman per cell, testbed gap of the oracle, measured drop-late gap (G1 on the break-even map) |
| 2 | switching cost, 6 pairs x 2 directions x 4 switches (`switching_cost_protocol.md`) | 1 h 15 min | nothing | kappa_meas on the (kappa, p) map |
| 3 | live hybrid run: hybrid, frozen rule, frozen selector, 1 h each on the S1 schedule (`live_run_checklist.md`, `run_online.py` TestbedBackend wiring) | 3 h 30 min (plus about 2 h of wiring work before) | slots 1 (for g_meas) and the wiring | measured gap placed on the break-even map; hybrid vs rule vs selector on the UPF |
| 4 (optional) | repeat slot 3 on a second schedule (S2-like: 12 random test mixes) | 3 h 30 min | slot 3 | second point on the map |

Total: about 9 h of testbed time for slots 1 to 3, over at least two days (UPF pod restarts between campaigns longer than 6 h).
