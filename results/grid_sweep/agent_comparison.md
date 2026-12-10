# Agent comparison (T6): core20, 12 grid cells, measured-style states

## PCF-reach agent (8 setups): 5 training seeds

- (i) plateau: 2985 ± 11 updates = 1528320 ± 5409 picks (of 1536000); final 50-update mean reward -12.30
- (ii) training picks violating the voice or gaming bound: 2519 ± 82 (voice bound alone 412 ± 23); picks whose table outcome violates the voice SLA: 22 ± 7; mask overrides during training: 0 ± 0
- (iii) decision steps to settle after a jump (132 ordered cell pairs x 10 seeds): mean 2.00 ± 0.00, max 2 ± 0, unsettled after 12 steps 0.000 ± 0.000
- (iv) gaming gap to the oracle (pp, measured-style states, 10 seeds per cell): light 0.00 ± 0.00, near capacity 7.17 ± 0.26, overload 42.95 ± 0.65, hard cells 19.09 ± 0.36, all 12 9.55 ± 0.18; deployed picks with a voice violation 0.0 ± 0.0 of 120
- SLA score gap to the oracle (pp): hard cells 24.48 ± 0.48, all 12 12.24 ± 0.24; deployed picks that starve best effort where the oracle does not: 30.0 ± 0.0 of 120
- per training seed, gaming gap over the hard cells: +18.83, +18.83, +19.74, +18.83, +19.24; score gap: 24.12, 24.12, 25.33, 24.12, 24.70
- deployment override rate (fraction of this agent's raw greedy picks the 20 ms mask would change): 0.000 ± 0.000

## UPF agent, unmasked (528): 5 training seeds

- (i) plateau: 2230 ± 533 updates = 1141965 ± 273012 picks (of 1536000); final 50-update mean reward -0.21
- (ii) training picks violating the voice or gaming bound: 32704 ± 32598 (voice bound alone 19430 ± 30218); picks whose table outcome violates the voice SLA: 147 ± 220; mask overrides during training: 0 ± 0
- (iii) decision steps to settle after a jump (132 ordered cell pairs x 10 seeds): mean 2.03 ± 0.10, max 4 ± 0, unsettled after 12 steps 0.000 ± 0.000
- (iv) gaming gap to the oracle (pp, measured-style states, 10 seeds per cell): light 0.00 ± 0.00, near capacity 0.04 ± 0.05, overload 1.88 ± 2.40, hard cells 0.66 ± 0.84, all 12 0.33 ± 0.42; deployed picks with a voice violation 0.0 ± 0.0 of 120
- SLA score gap to the oracle (pp): hard cells 0.54 ± 0.70, all 12 0.27 ± 0.35; deployed picks that starve best effort where the oracle does not: 10.0 ± 0.0 of 120
- per training seed, gaming gap over the hard cells: +0.00, +0.00, +0.00, +2.01, +1.27; score gap: 0.00, 0.00, 0.00, 1.71, 0.97
- deployment override rate (fraction of this agent's raw greedy picks the 20 ms mask would change): 0.100 ± 0.082

## UPF agent, SLA-masked (528): 5 training seeds

- (i) plateau: 647 ± 1079 updates = 331366 ± 552655 picks (of 1536000); final 50-update mean reward -0.28
- (ii) training picks violating the voice or gaming bound: 738753 ± 13550 (voice bound alone 164313 ± 501); picks whose table outcome violates the voice SLA: 64215 ± 42; mask overrides during training: 734945 ± 13651
- (iii) decision steps to settle after a jump (132 ordered cell pairs x 10 seeds): mean 2.09 ± 0.04, max 4 ± 0, unsettled after 12 steps 0.000 ± 0.000
- (iv) gaming gap to the oracle (pp, measured-style states, 10 seeds per cell): light 0.00 ± 0.00, near capacity 0.10 ± 0.01, overload 3.45 ± 0.00, hard cells 1.22 ± 0.01, all 12 0.61 ± 0.00; deployed picks with a voice violation 0.0 ± 0.0 of 120
- SLA score gap to the oracle (pp): hard cells 0.92 ± 0.01, all 12 0.46 ± 0.00; deployed picks that starve best effort where the oracle does not: 10.0 ± 0.0 of 120
- per training seed, gaming gap over the hard cells: +1.21, +1.21, +1.23, +1.21, +1.23; score gap: 0.91, 0.91, 0.93, 0.91, 0.93
- deployment override rate (fraction of this agent's raw greedy picks the 20 ms mask would change): 0.517 ± 0.255

## Gates

- G4 agent beats the rule: upf agent gaming gap over the hard cells +0.66 pp vs rule -0.63 pp (needs <= rule - 0.3) -> FAIL; on the SLA score gap: agent 0.54 vs rule 1.14 -> PASS
- G5 mask cuts violating training picks: unmasked 32704 vs masked raw 738753 (needs <= 50 %) -> FAIL; executed picks of the masked agent never violate the bound by construction

- PCF-reach agent vs UPF masked agent, gap over the hard cells: +19.09 vs +1.22 pp; near capacity +7.17 vs +0.10
