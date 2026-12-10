# RL agent over the whole pipeline, phase 1 (fixed traffic): agent versus exhaustive optimum versus the v3 sweep

Built 11 October 2026 23:24. Simulator study; no testbed runs. Workstream C of the plan of 9 October 2026.

## Answer

| traffic model | exhaustive optimum (seeds 1–10) | agent's pick (training seeds) | agent − optimum, misses pp (95 %) | agent equivalent to optimum? / to the sweep's winner? | v3 sweep's winner equivalent to optimum? |
|---|---|---|---|---|---|
| gaming 0.7 of the link (4 calls, 8 equal gaming flows, best-effort tops up to 1.1) | weighted fair queueing, weights from guaranteed rates; 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket; misses 0.00 %, best-effort 5.17 of 7.10 Mbit/s | 5 training seeds, 5 distinct configurations, misses 0.00 %. Seed 0: strict priority (voice before gaming before best-effort); 4 queues per class, dispatch round robin per packet, inner rule largest queue first; earliest deadline first (deadline = send time + delay budget); drop when the buffer is full; no token bucket. Every pick is in the per-model table below. | +0.00 ± 0.00; +0.00 ± 0.00; +0.00 ± 0.00; +0.00 ± 0.00; +0.00 ± 0.00 | 5 of 5 / 5 of 5 | yes |
| gaming 0.9 of the link (4 calls, 8 equal gaming flows, best-effort tops up to 1.1) | earliest deadline first across classes (deadline = arrival + delay budget); 4 queues per class, dispatch round robin per packet, inner rule oldest head of line; arrival order; controlled delay (CoDel); no token bucket; misses 2.59 %, best-effort 1.56 of 3.34 Mbit/s | 5 training seeds, 5 distinct configurations, misses 6.17 %. Seed 0: weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch round robin per packet, inner rule oldest head of line; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; token bucket per class at the sum of its guaranteed rates. Every pick is in the per-model table below. | +3.58 ± 0.52; +3.58 ± 0.52; +3.58 ± 0.52; +3.58 ± 0.52; +3.58 ± 0.52 | 0 of 5 / 5 of 5 | no (+3.10 ± 0.61) |
| gaming 1.1 of the link (4 calls, 8 equal gaming flows, best-effort 0.1) | earliest deadline first across classes (deadline = arrival + delay budget); 1 queue per flow, inner rule round robin; arrival order; drop packets already past their deadline; no token bucket; misses 16.30 %, best-effort 1.46 of 1.88 Mbit/s | 5 training seeds, 5 distinct configurations, misses 18.21 / 18.37 %. Seed 0: weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch round robin per flow, inner rule oldest head of line; arrival order; drop when the buffer is full; token bucket per class at the sum of its guaranteed rates. Every pick is in the per-model table below. | +1.91 ± 0.16; +1.91 ± 0.16; +1.91 ± 0.16; +1.91 ± 0.16; +2.07 ± 0.33 | 0 of 5 / 4 of 5 | no (+1.64 ± 0.12) |
| one gaming flow at 2 × its guaranteed rate, 7 at 0.8 ×, 4 calls, best-effort tops up | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule round robin; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate; misses 0.00 %, best-effort 3.76 of 4.53 Mbit/s | 5 training seeds, 4 distinct configurations, misses 0.00 %. Seed 0: strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule oldest head of line; earliest deadline first (deadline = send time + delay budget); drop when the buffer is full; token bucket per flow at its guaranteed rate. Every pick is in the per-model table below. | +0.00 ± 0.00; +0.00 ± 0.00; +0.00 ± 0.00; +0.00 ± 0.00; +0.00 ± 0.00 | 5 of 5 / 5 of 5 | yes |
| one gaming flow at 4 × its guaranteed rate, 7 at 0.8 ×, 4 calls, best-effort tops up | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule oldest head of line; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate; misses 0.00 %, best-effort 1.88 of 1.88 Mbit/s | 5 training seeds, 5 distinct configurations, misses 0.00 / 0.01 %. Seed 0: strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule oldest head of line; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate. Every pick is in the per-model table below. | +0.00 ± 0.00; +0.01 ± 0.02; +0.00 ± 0.01; +0.01 ± 0.02; +0.01 ± 0.02 | 5 of 5 / 5 of 5 | yes |
| gaming-heavy mix at total 1.1 (4 calls, 8 gaming flows at 0.75 of the link together) | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket; misses 0.00 %, best-effort 4.19 of 6.15 Mbit/s | 5 training seeds, 5 distinct configurations, misses 0.00 %. Seed 0: strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; earliest deadline first (deadline = send time + delay budget); drop when the buffer is full; no token bucket. Every pick is in the per-model table below. | +0.00 ± 0.00; +0.00 ± 0.00; +0.00 ± 0.00; +0.00 ± 0.00; +0.00 ± 0.00 | 5 of 5 / 5 of 5 | yes |
| best-effort-heavy mix at total 1.1 (4 calls, 4 gaming flows at 0.2 of the link together) | weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch join the shortest queue (packets) per packet, inner rule largest queue first; arrival order; drop when the buffer is full; no token bucket; misses 0.00 %, best-effort 14.59 of 16.48 Mbit/s | 5 training seeds, 5 distinct configurations, misses 0.00 %. Seed 0: weighted fair queueing, weights from 3GPP priority levels; 1 queue per class, no dispatch rule, no inner rule; earliest deadline first (deadline = send time + delay budget); drop when the buffer is full; token bucket per flow at its guaranteed rate. Every pick is in the per-model table below. | +0.00 ± 0.00; +0.00 ± 0.00; +0.00 ± 0.00; +0.00 ± 0.00; +0.00 ± 0.00 | 5 of 5 / 5 of 5 | yes |
| voice-heavy mix at total 1.1 on a 6 Mbit/s link (24 calls, 1 gaming flow at 0.25) | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket; misses 0.00 %, best-effort 1.62 of 2.22 Mbit/s | 5 training seeds, 5 distinct configurations, misses 0.00 %. Seed 0: strict priority (voice before gaming before best-effort); 4 queues per class, dispatch round robin per flow, inner rule oldest head of line; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate. Every pick is in the per-model table below. | +0.00 ± 0.00; +0.00 ± 0.00; +0.00 ± 0.00; +0.00 ± 0.00; +0.00 ± 0.00 | 5 of 5 / 5 of 5 | yes |

## Method

- **Action space.** Every stage of the pipeline, factorised as the v3 configuration id: queues per class and dispatch rule (8 choices), inner rule (3), outer rule and weights (5), order inside a queue (3), drop policy (4), token bucket (4). 5280 distinct configurations (1 queue per class has no inner rule). The same set the v3 study drew its sweeps from.
- **Environment.** One step = one run of the v3 simulator (`scripts/rl/pktsched`) with the chosen configuration on one traffic pattern of the fixed traffic model; the pattern (seed) is drawn from seeds 11–40, which the v3 study never used. One-step episodes: the traffic model is fixed, so there is no state to carry.
- **Reward.** The v3 ranking rule as a number: −(voice miss % + gaming miss %), minus 20 if the run fails the gate (voice misses > 1 % or best-effort below 5 % of the link while backlogged), plus 0.4 × the fraction of offered best-effort delivered (the v3 tie-break). The penalty and the tie-break weight are our choices.
- **Agent.** PPO (stable-baselines3 2.9), multi-discrete policy, two hidden layers of 64, learning rate 1e-3, entropy bonus 0.005, 64 runs per update (8 parallel simulators, 8 runs each). Five training seeds per traffic model, a fixed budget of 100 updates (6 400 simulator runs) each. **Convergence** is judged afterwards by quality, not by identity: after every update the policy's greedy configuration is scored on the truth seeds 1–10. A run has *converged* when every pick of its last 25 updates has the same gate outcome and a score within 0.5 pp of its final pick (the identity may still flip among equals); it is *optimal* when those picks are all equivalent to the exhaustive optimum by the v3 rule. The update after which the picks stay on the plateau is the settling point.
- **Ground truth.** Every configuration was run on seeds 1–10 (the v3 test seeds) in the simulator: the exhaustive optimum is the top of the v3 ranking rule over all configurations. Agent, optimum and sweep winner are compared on these same ten patterns, paired, with the 95 % interval of the mean difference; two configurations are the same if they do not differ by the v3 rule (gap < 0.5 pp or interval covering 0, same gate outcome, best-effort within 0.1 Mbit/s).
- **The sweep's winner** is the top of the v3 rule over the configurations the v3 study simulated at that point (grid 1, grid 2, token-bucket and mix stages).

## Per traffic model

### gaming 0.7: gaming 0.7 of the link (4 calls, 8 equal gaming flows, best-effort tops up to 1.1)

Configurations passing the gate on all ten seeds: 4872 of 5280. Configurations the v3 rule cannot tell from the optimum: 322 (of the top 400).
Baseline (strict priority, 1 queue per class, arrival order, drop when full, no bucket): rank 57 of 5280, misses 0.00 %, passes, best-effort 5.17 Mbit/s.

| who | configuration | gate | voice + gaming misses % | best-effort Mbit/s | rank of all | − optimum, pp (95 %) | settled at update |
|---|---|---|---|---|---|---|---|
| exhaustive optimum | weighted fair queueing, weights from guaranteed rates; 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket | pass | 0.00 | 5.17 | 1 | – | – |
| v3 sweep winner (275 configurations swept) | weighted fair queueing, weights from guaranteed rates; 1 queue per class, no dispatch rule, no inner rule; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; no token bucket | pass | 0.00 | 5.17 | 7 | +0.00 ± 0.00 (same) | – |
| agent, training seed 0 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 4 queues per class, dispatch round robin per packet, inner rule largest queue first; earliest deadline first (deadline = send time + delay budget); drop when the buffer is full; no token bucket | pass | 0.00 | 5.16 | 141 | +0.00 ± 0.00 (same) | 1 |
| agent, training seed 1 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket | pass | 0.00 | 5.17 | 57 | +0.00 ± 0.00 (same) | 1 |
| agent, training seed 2 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 4 queues per class, dispatch round robin per packet, inner rule round robin; arrival order; drop when the buffer is full; no token bucket | pass | 0.00 | 5.17 | 117 | +0.00 ± 0.00 (same) | 1 |
| agent, training seed 3 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; no token bucket | pass | 0.00 | 5.17 | 63 | +0.00 ± 0.00 (same) | 1 |
| agent, training seed 4 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 4 queues per class, dispatch join the shortest queue (packets) per packet, inner rule round robin; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; no token bucket | pass | 0.00 | 5.17 | 73 | +0.00 ± 0.00 (same) | 1 |

Where the trained policies ended up (probability the policy gives each choice, mean over training seeds; the optimum's choice in bold):

- queues+dispatch: **1pc 0.30**, 1pf 0.02, 4pc.RR-pkt 0.40, 4pc.RR-flow 0.01, 4pc.JSQP-pkt 0.18, 4pc.JSQP-flow 0.05, 4pc.JSQB-pkt 0.03, 4pc.JSQB-flow 0.02
- inner rule: RR 0.32, LQF 0.54, OHOL 0.15
- outer rule: SP 1.00, **WFQ-gbr 0.00**, WFQ-prio 0.00, WFQ-pdb 0.00, EDF 0.00
- order in queue: **FIFO 0.52**, EDFSEND 0.48, EDFVC 0.00
- drop policy: **tail 0.69**, late 0.31, RED 0.00, CODEL 0.00
- token bucket: **none 0.98**, flow 0.02, class 0.00, link 0.00

![learning curve](figures/lc_g0.70.png)

Figure: left, the true misses (seeds 1–10) of the configuration the policy would pick after each update, one line per training seed, crosses where that pick fails the gate; right, the policy's entropy (ln 5280 ≈ 8.57 nats = uniform).

Top of the exhaustive ranking:

| rank | configuration | misses % | best-effort Mbit/s |
|---|---|---|---|
| 1 | weighted fair queueing, weights from guaranteed rates; 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket | 0.00 | 5.17 |
| 2 | weighted fair queueing, weights from guaranteed rates; 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate | 0.00 | 5.17 |
| 3 | weighted fair queueing, weights from guaranteed rates; 1 queue per class, no dispatch rule, no inner rule; arrival order; drop packets already past their deadline; no token bucket | 0.00 | 5.17 |
| 4 | weighted fair queueing, weights from guaranteed rates; 1 queue per class, no dispatch rule, no inner rule; arrival order; drop packets already past their deadline; token bucket per flow at its guaranteed rate | 0.00 | 5.17 |
| 5 | weighted fair queueing, weights from guaranteed rates; 1 queue per class, no dispatch rule, no inner rule; earliest deadline first (deadline = send time + delay budget); drop when the buffer is full; no token bucket | 0.00 | 5.17 |
| 6 | weighted fair queueing, weights from guaranteed rates; 1 queue per class, no dispatch rule, no inner rule; earliest deadline first (deadline = send time + delay budget); drop when the buffer is full; token bucket per flow at its guaranteed rate | 0.00 | 5.17 |

### gaming 0.9: gaming 0.9 of the link (4 calls, 8 equal gaming flows, best-effort tops up to 1.1)

Configurations passing the gate on all ten seeds: 4380 of 5280. Configurations the v3 rule cannot tell from the optimum: 4 (of the top 400).
Baseline (strict priority, 1 queue per class, arrival order, drop when full, no bucket): rank 4385 of 5280, misses 1.67 %, fails the gate, best-effort 1.37 Mbit/s.

| who | configuration | gate | voice + gaming misses % | best-effort Mbit/s | rank of all | − optimum, pp (95 %) | settled at update |
|---|---|---|---|---|---|---|---|
| exhaustive optimum | earliest deadline first across classes (deadline = arrival + delay budget); 4 queues per class, dispatch round robin per packet, inner rule oldest head of line; arrival order; controlled delay (CoDel); no token bucket | pass | 2.59 | 1.56 | 1 | – | – |
| v3 sweep winner (275 configurations swept) | weighted fair queueing, weights from guaranteed rates; 1 queue per class, no dispatch rule, no inner rule; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; no token bucket | pass | 5.69 | 2.40 | 18 | +3.10 ± 0.61 | – |
| agent, training seed 0 (converged; 0 of the last 25 picks equivalent to the optimum; 6400 runs) | weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch round robin per packet, inner rule oldest head of line; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; token bucket per class at the sum of its guaranteed rates | pass | 6.17 | 2.50 | 168 | +3.58 ± 0.52 | 5 |
| agent, training seed 1 (converged; 0 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule oldest head of line; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; token bucket per class at the sum of its guaranteed rates | pass | 6.17 | 2.46 | 247 | +3.58 ± 0.52 | 5 |
| agent, training seed 2 (converged; 0 of the last 25 picks equivalent to the optimum; 6400 runs) | weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule round robin; arrival order; drop packets already past their deadline; token bucket per class at the sum of its guaranteed rates | pass | 6.17 | 2.41 | 298 | +3.58 ± 0.52 | 11 |
| agent, training seed 3 (converged; 0 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule round robin; arrival order; drop packets already past their deadline; token bucket per class at the sum of its guaranteed rates | pass | 6.17 | 2.41 | 312 | +3.58 ± 0.52 | 7 |
| agent, training seed 4 (converged; 0 of the last 25 picks equivalent to the optimum; 6400 runs) | weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch join the shortest queue (packets) per flow, inner rule oldest head of line; arrival order; random early detection; token bucket per class at the sum of its guaranteed rates | pass | 6.17 | 2.39 | 365 | +3.58 ± 0.52 | 1 |
| sensitivity variant: entropy bonus 0.03, training seed 0 (converged; 6400 runs) | weighted fair queueing, weights from guaranteed rates; 1 queue per flow, inner rule round robin; arrival order; random early detection; token bucket per class at the sum of its guaranteed rates | pass | 6.18 | 2.40 | 577 | +3.59 ± 0.52 | 5 |
| sensitivity variant: entropy bonus 0.03, training seed 1 (converged; 6400 runs) | strict priority (voice before gaming before best-effort); 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule round robin; earliest deadline first (deadline = send time + delay budget); controlled delay (CoDel); token bucket per class at the sum of its guaranteed rates | pass | 6.17 | 2.30 | 412 | +3.58 ± 0.52 | 5 |

Where the trained policies ended up (probability the policy gives each choice, mean over training seeds; the optimum's choice in bold):

- queues+dispatch: 1pc 0.02, 1pf 0.07, **4pc.RR-pkt 0.21**, 4pc.RR-flow 0.06, 4pc.JSQP-pkt 0.08, 4pc.JSQP-flow 0.15, 4pc.JSQB-pkt 0.02, 4pc.JSQB-flow 0.40
- inner rule: RR 0.33, LQF 0.02, **OHOL 0.65**
- outer rule: SP 0.36, WFQ-gbr 0.64, WFQ-prio 0.00, WFQ-pdb 0.00, **EDF 0.00**
- order in queue: **FIFO 0.48**, EDFSEND 0.52, EDFVC 0.00
- drop policy: tail 0.01, late 0.63, RED 0.26, **CODEL 0.10**
- token bucket: **none 0.00**, flow 0.00, class 1.00, link 0.00

![learning curve](figures/lc_g0.90.png)

Figure: left, the true misses (seeds 1–10) of the configuration the policy would pick after each update, one line per training seed, crosses where that pick fails the gate; right, the policy's entropy (ln 5280 ≈ 8.57 nats = uniform).

Top of the exhaustive ranking:

| rank | configuration | misses % | best-effort Mbit/s |
|---|---|---|---|
| 1 | earliest deadline first across classes (deadline = arrival + delay budget); 4 queues per class, dispatch round robin per packet, inner rule oldest head of line; arrival order; controlled delay (CoDel); no token bucket | 2.59 | 1.56 |
| 2 | earliest deadline first across classes (deadline = arrival + delay budget); 4 queues per class, dispatch round robin per packet, inner rule oldest head of line; earliest deadline first (deadline = send time + delay budget); controlled delay (CoDel); no token bucket | 2.59 | 1.56 |
| 3 | earliest deadline first across classes (deadline = arrival + delay budget); 1 queue per flow, inner rule oldest head of line; arrival order; controlled delay (CoDel); no token bucket | 3.09 | 1.54 |
| 4 | earliest deadline first across classes (deadline = arrival + delay budget); 1 queue per flow, inner rule oldest head of line; earliest deadline first (deadline = send time + delay budget); controlled delay (CoDel); no token bucket | 3.09 | 1.54 |
| 5 | earliest deadline first across classes (deadline = arrival + delay budget); 4 queues per class, dispatch round robin per flow, inner rule round robin; arrival order; drop packets already past their deadline; no token bucket | 5.39 | 2.25 |
| 6 | earliest deadline first across classes (deadline = arrival + delay budget); 4 queues per class, dispatch round robin per flow, inner rule round robin; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; no token bucket | 5.39 | 2.25 |

### gaming 1.1: gaming 1.1 of the link (4 calls, 8 equal gaming flows, best-effort 0.1)

Configurations passing the gate on all ten seeds: 3106 of 5280. Configurations the v3 rule cannot tell from the optimum: 2 (of the top 400).
Baseline (strict priority, 1 queue per class, arrival order, drop when full, no bucket): rank 3112 of 5280, misses 11.22 %, fails the gate, best-effort 0.20 Mbit/s.

| who | configuration | gate | voice + gaming misses % | best-effort Mbit/s | rank of all | − optimum, pp (95 %) | settled at update |
|---|---|---|---|---|---|---|---|
| exhaustive optimum | earliest deadline first across classes (deadline = arrival + delay budget); 1 queue per flow, inner rule round robin; arrival order; drop packets already past their deadline; no token bucket | pass | 16.30 | 1.46 | 1 | – | – |
| v3 sweep winner (275 configurations swept) | weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch join the shortest queue (bytes) per flow, inner rule round robin; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; no token bucket | pass | 17.94 | 1.84 | 10 | +1.64 ± 0.12 | – |
| agent, training seed 0 (converged; 0 of the last 25 picks equivalent to the optimum; 6400 runs) | weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch round robin per flow, inner rule oldest head of line; arrival order; drop when the buffer is full; token bucket per class at the sum of its guaranteed rates | pass | 18.21 | 1.88 | 90 | +1.91 ± 0.16 | 66 |
| agent, training seed 1 (converged; 0 of the last 25 picks equivalent to the optimum; 6400 runs) | weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch join the shortest queue (bytes) per packet, inner rule oldest head of line; earliest deadline first (deadline = send time + delay budget); controlled delay (CoDel); token bucket per class at the sum of its guaranteed rates | pass | 18.21 | 1.80 | 489 | +1.91 ± 0.16 | 5 |
| agent, training seed 2 (converged; 0 of the last 25 picks equivalent to the optimum; 6400 runs) | weighted fair queueing, weights from guaranteed rates; 1 queue per class, no dispatch rule, no inner rule; arrival order; drop packets already past their deadline; token bucket per class at the sum of its guaranteed rates | pass | 18.21 | 1.88 | 48 | +1.91 ± 0.16 | 18 |
| agent, training seed 3 (not converged; 0 of the last 25 picks equivalent to the optimum; 6400 runs) | weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch round robin per flow, inner rule round robin; arrival order; drop packets already past their deadline; token bucket per class at the sum of its guaranteed rates | pass | 18.21 | 1.87 | 257 | +1.91 ± 0.16 | 92 |
| agent, training seed 4 (converged; 0 of the last 25 picks equivalent to the optimum; 6400 runs) | weighted fair queueing, weights from delay budgets; 1 queue per class, no dispatch rule, no inner rule; arrival order; drop packets already past their deadline; one token bucket for the whole link | fail | 18.37 | 1.78 | 3599 | +2.07 ± 0.33 | 76 |

Where the trained policies ended up (probability the policy gives each choice, mean over training seeds; the optimum's choice in bold):

- queues+dispatch: 1pc 0.33, **1pf 0.02**, 4pc.RR-pkt 0.05, 4pc.RR-flow 0.29, 4pc.JSQP-pkt 0.01, 4pc.JSQP-flow 0.10, 4pc.JSQB-pkt 0.17, 4pc.JSQB-flow 0.03
- inner rule: **RR 0.20**, LQF 0.13, OHOL 0.67
- outer rule: SP 0.06, WFQ-gbr 0.81, WFQ-prio 0.01, WFQ-pdb 0.10, **EDF 0.01**
- order in queue: **FIFO 0.67**, EDFSEND 0.33, EDFVC 0.00
- drop policy: tail 0.15, **late 0.46**, RED 0.14, CODEL 0.25
- token bucket: **none 0.00**, flow 0.00, class 0.71, link 0.29

![learning curve](figures/lc_g1.10.png)

Figure: left, the true misses (seeds 1–10) of the configuration the policy would pick after each update, one line per training seed, crosses where that pick fails the gate; right, the policy's entropy (ln 5280 ≈ 8.57 nats = uniform).

Top of the exhaustive ranking:

| rank | configuration | misses % | best-effort Mbit/s |
|---|---|---|---|
| 1 | earliest deadline first across classes (deadline = arrival + delay budget); 1 queue per flow, inner rule round robin; arrival order; drop packets already past their deadline; no token bucket | 16.30 | 1.46 |
| 2 | earliest deadline first across classes (deadline = arrival + delay budget); 1 queue per flow, inner rule round robin; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; no token bucket | 16.30 | 1.46 |
| 3 | earliest deadline first across classes (deadline = arrival + delay budget); 1 queue per flow, inner rule round robin; arrival order; drop packets already past their deadline; token bucket per flow at its guaranteed rate | 17.84 | 1.53 |
| 4 | earliest deadline first across classes (deadline = arrival + delay budget); 1 queue per flow, inner rule round robin; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; token bucket per flow at its guaranteed rate | 17.84 | 1.53 |
| 5 | weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch round robin per flow, inner rule round robin; arrival order; drop packets already past their deadline; no token bucket | 17.94 | 1.84 |
| 6 | weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch round robin per flow, inner rule round robin; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; no token bucket | 17.94 | 1.84 |

### one flow at 2×: one gaming flow at 2 × its guaranteed rate, 7 at 0.8 ×, 4 calls, best-effort tops up

Configurations passing the gate on all ten seeds: 4696 of 5280. Configurations the v3 rule cannot tell from the optimum: 217 (of the top 400).
Baseline (strict priority, 1 queue per class, arrival order, drop when full, no bucket): rank 4795 of 5280, misses 0.59 %, fails the gate, best-effort 2.40 Mbit/s.

| who | configuration | gate | voice + gaming misses % | best-effort Mbit/s | rank of all | − optimum, pp (95 %) | settled at update |
|---|---|---|---|---|---|---|---|
| exhaustive optimum | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule round robin; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate | pass | 0.00 | 3.76 | 1 | – | – |
| v3 sweep winner (287 configurations swept) | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule round robin; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate | pass | 0.00 | 3.76 | 1 | +0.00 ± 0.00 (same) | – |
| agent, training seed 0 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule oldest head of line; earliest deadline first (deadline = send time + delay budget); drop when the buffer is full; token bucket per flow at its guaranteed rate | pass | 0.00 | 3.81 | 16 | +0.00 ± 0.00 (same) | 6 |
| agent, training seed 1 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule oldest head of line; earliest deadline first (deadline = send time + delay budget); drop when the buffer is full; token bucket per flow at its guaranteed rate | pass | 0.00 | 3.81 | 16 | +0.00 ± 0.00 (same) | 6 |
| agent, training seed 2 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule oldest head of line; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate | pass | 0.00 | 3.81 | 14 | +0.00 ± 0.00 (same) | 1 |
| agent, training seed 3 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule oldest head of line; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; token bucket per flow at its guaranteed rate | pass | 0.00 | 3.81 | 17 | +0.00 ± 0.00 (same) | 3 |
| agent, training seed 4 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule oldest head of line; arrival order; drop packets already past their deadline; token bucket per flow at its guaranteed rate | pass | 0.00 | 3.81 | 15 | +0.00 ± 0.00 (same) | 4 |

Where the trained policies ended up (probability the policy gives each choice, mean over training seeds; the optimum's choice in bold):

- queues+dispatch: 1pc 0.00, **1pf 0.99**, 4pc.RR-pkt 0.00, 4pc.RR-flow 0.00, 4pc.JSQP-pkt 0.00, 4pc.JSQP-flow 0.00, 4pc.JSQB-pkt 0.00, 4pc.JSQB-flow 0.00
- inner rule: **RR 0.00**, LQF 0.00, OHOL 1.00
- outer rule: **SP 1.00**, WFQ-gbr 0.00, WFQ-prio 0.00, WFQ-pdb 0.00, EDF 0.00
- order in queue: **FIFO 0.36**, EDFSEND 0.64, EDFVC 0.00
- drop policy: **tail 0.55**, late 0.44, RED 0.00, CODEL 0.00
- token bucket: none 0.00, **flow 1.00**, class 0.00, link 0.00

![learning curve](figures/lc_m2x.png)

Figure: left, the true misses (seeds 1–10) of the configuration the policy would pick after each update, one line per training seed, crosses where that pick fails the gate; right, the policy's entropy (ln 5280 ≈ 8.57 nats = uniform).

Top of the exhaustive ranking:

| rank | configuration | misses % | best-effort Mbit/s |
|---|---|---|---|
| 1 | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule round robin; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate | 0.00 | 3.76 |
| 2 | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule round robin; arrival order; drop packets already past their deadline; token bucket per flow at its guaranteed rate | 0.00 | 3.76 |
| 3 | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule round robin; earliest deadline first (deadline = send time + delay budget); drop when the buffer is full; token bucket per flow at its guaranteed rate | 0.00 | 3.76 |
| 4 | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule round robin; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; token bucket per flow at its guaranteed rate | 0.00 | 3.76 |
| 5 | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule round robin; virtual clock at the guaranteed rate; drop when the buffer is full; token bucket per flow at its guaranteed rate | 0.00 | 3.76 |
| 6 | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule round robin; arrival order; random early detection; token bucket per flow at its guaranteed rate | 0.00 | 3.71 |

### one flow at 4×: one gaming flow at 4 × its guaranteed rate, 7 at 0.8 ×, 4 calls, best-effort tops up

Configurations passing the gate on all ten seeds: 4830 of 5280. Configurations the v3 rule cannot tell from the optimum: 394 (of the top 400).
Baseline (strict priority, 1 queue per class, arrival order, drop when full, no bucket): rank 5011 of 5280, misses 6.30 %, fails the gate, best-effort 0.42 Mbit/s.

| who | configuration | gate | voice + gaming misses % | best-effort Mbit/s | rank of all | − optimum, pp (95 %) | settled at update |
|---|---|---|---|---|---|---|---|
| exhaustive optimum | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule oldest head of line; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate | pass | 0.00 | 1.88 | 1 | – | – |
| v3 sweep winner (287 configurations swept) | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule round robin; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate | pass | 0.00 | 1.86 | 12 | +0.00 ± 0.00 (same) | – |
| agent, training seed 0 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule oldest head of line; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate | pass | 0.00 | 1.88 | 1 | +0.00 ± 0.00 (same) | 2 |
| agent, training seed 1 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | weighted fair queueing, weights from guaranteed rates; 1 queue per flow, inner rule oldest head of line; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate | pass | 0.01 | 1.88 | 47 | +0.01 ± 0.02 (same) | 3 |
| agent, training seed 2 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | weighted fair queueing, weights from guaranteed rates; 1 queue per flow, inner rule round robin; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate | pass | 0.00 | 1.88 | 28 | +0.00 ± 0.01 (same) | 1 |
| agent, training seed 3 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | weighted fair queueing, weights from guaranteed rates; 1 queue per flow, inner rule oldest head of line; earliest deadline first (deadline = send time + delay budget); drop when the buffer is full; token bucket per flow at its guaranteed rate | pass | 0.01 | 1.88 | 49 | +0.01 ± 0.02 (same) | 1 |
| agent, training seed 4 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | weighted fair queueing, weights from guaranteed rates; 1 queue per flow, inner rule oldest head of line; virtual clock at the guaranteed rate; drop when the buffer is full; token bucket per flow at its guaranteed rate | pass | 0.01 | 1.88 | 51 | +0.01 ± 0.02 (same) | 1 |

Where the trained policies ended up (probability the policy gives each choice, mean over training seeds; the optimum's choice in bold):

- queues+dispatch: 1pc 0.04, **1pf 0.94**, 4pc.RR-pkt 0.00, 4pc.RR-flow 0.01, 4pc.JSQP-pkt 0.00, 4pc.JSQP-flow 0.00, 4pc.JSQB-pkt 0.00, 4pc.JSQB-flow 0.00
- inner rule: RR 0.24, LQF 0.01, **OHOL 0.75**
- outer rule: **SP 0.28**, WFQ-gbr 0.64, WFQ-prio 0.02, WFQ-pdb 0.02, EDF 0.04
- order in queue: **FIFO 0.41**, EDFSEND 0.41, EDFVC 0.18
- drop policy: **tail 0.71**, late 0.17, RED 0.10, CODEL 0.02
- token bucket: none 0.00, **flow 1.00**, class 0.00, link 0.00

![learning curve](figures/lc_m4x.png)

Figure: left, the true misses (seeds 1–10) of the configuration the policy would pick after each update, one line per training seed, crosses where that pick fails the gate; right, the policy's entropy (ln 5280 ≈ 8.57 nats = uniform).

Top of the exhaustive ranking:

| rank | configuration | misses % | best-effort Mbit/s |
|---|---|---|---|
| 1 | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule oldest head of line; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate | 0.00 | 1.88 |
| 2 | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule oldest head of line; arrival order; drop packets already past their deadline; token bucket per flow at its guaranteed rate | 0.00 | 1.88 |
| 3 | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule oldest head of line; earliest deadline first (deadline = send time + delay budget); drop when the buffer is full; token bucket per flow at its guaranteed rate | 0.00 | 1.88 |
| 4 | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule oldest head of line; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; token bucket per flow at its guaranteed rate | 0.00 | 1.88 |
| 5 | strict priority (voice before gaming before best-effort); 1 queue per flow, inner rule oldest head of line; virtual clock at the guaranteed rate; drop when the buffer is full; token bucket per flow at its guaranteed rate | 0.00 | 1.88 |
| 6 | earliest deadline first across classes (deadline = arrival + delay budget); 1 queue per flow, inner rule round robin; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate | 0.00 | 1.87 |

### gaming-heavy mix: gaming-heavy mix at total 1.1 (4 calls, 8 gaming flows at 0.75 of the link together)

Configurations passing the gate on all ten seeds: 4910 of 5280. Configurations the v3 rule cannot tell from the optimum: 306 (of the top 400).
Baseline (strict priority, 1 queue per class, arrival order, drop when full, no bucket): rank 1 of 5280, misses 0.00 %, passes, best-effort 4.19 Mbit/s.

| who | configuration | gate | voice + gaming misses % | best-effort Mbit/s | rank of all | − optimum, pp (95 %) | settled at update |
|---|---|---|---|---|---|---|---|
| exhaustive optimum | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket | pass | 0.00 | 4.19 | 1 | – | – |
| v3 sweep winner (217 configurations swept) | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; no token bucket | pass | 0.00 | 4.19 | 7 | +0.00 ± 0.00 (same) | – |
| agent, training seed 0 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; earliest deadline first (deadline = send time + delay budget); drop when the buffer is full; no token bucket | pass | 0.00 | 4.19 | 5 | +0.00 ± 0.00 (same) | 1 |
| agent, training seed 1 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket | pass | 0.00 | 4.19 | 1 | +0.00 ± 0.00 (same) | 1 |
| agent, training seed 2 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 4 queues per class, dispatch round robin per packet, inner rule oldest head of line; arrival order; drop packets already past their deadline; no token bucket | pass | 0.00 | 4.19 | 43 | +0.00 ± 0.00 (same) | 1 |
| agent, training seed 3 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; no token bucket | pass | 0.00 | 4.19 | 7 | +0.00 ± 0.00 (same) | 3 |
| agent, training seed 4 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 4 queues per class, dispatch round robin per packet, inner rule round robin; arrival order; drop packets already past their deadline; no token bucket | pass | 0.00 | 4.19 | 51 | +0.00 ± 0.00 (same) | 3 |

Where the trained policies ended up (probability the policy gives each choice, mean over training seeds; the optimum's choice in bold):

- queues+dispatch: **1pc 0.52**, 1pf 0.02, 4pc.RR-pkt 0.22, 4pc.RR-flow 0.01, 4pc.JSQP-pkt 0.11, 4pc.JSQP-flow 0.03, 4pc.JSQB-pkt 0.07, 4pc.JSQB-flow 0.02
- inner rule: RR 0.63, LQF 0.19, OHOL 0.18
- outer rule: **SP 1.00**, WFQ-gbr 0.00, WFQ-prio 0.00, WFQ-pdb 0.00, EDF 0.00
- order in queue: **FIFO 0.62**, EDFSEND 0.38, EDFVC 0.00
- drop policy: **tail 0.47**, late 0.51, RED 0.01, CODEL 0.01
- token bucket: **none 1.00**, flow 0.00, class 0.00, link 0.00

![learning curve](figures/lc_mix-gaming-heavy-1.1.png)

Figure: left, the true misses (seeds 1–10) of the configuration the policy would pick after each update, one line per training seed, crosses where that pick fails the gate; right, the policy's entropy (ln 5280 ≈ 8.57 nats = uniform).

Top of the exhaustive ranking:

| rank | configuration | misses % | best-effort Mbit/s |
|---|---|---|---|
| 1 | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket | 0.00 | 4.19 |
| 2 | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate | 0.00 | 4.19 |
| 3 | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; arrival order; drop packets already past their deadline; no token bucket | 0.00 | 4.19 |
| 4 | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; arrival order; drop packets already past their deadline; token bucket per flow at its guaranteed rate | 0.00 | 4.19 |
| 5 | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; earliest deadline first (deadline = send time + delay budget); drop when the buffer is full; no token bucket | 0.00 | 4.19 |
| 6 | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; earliest deadline first (deadline = send time + delay budget); drop when the buffer is full; token bucket per flow at its guaranteed rate | 0.00 | 4.19 |

### best-effort-heavy mix: best-effort-heavy mix at total 1.1 (4 calls, 4 gaming flows at 0.2 of the link together)

Configurations passing the gate on all ten seeds: 4920 of 5280. Configurations the v3 rule cannot tell from the optimum: 400 (of the top 400).
Baseline (strict priority, 1 queue per class, arrival order, drop when full, no bucket): rank 316 of 5280, misses 0.00 %, passes, best-effort 14.59 Mbit/s.

| who | configuration | gate | voice + gaming misses % | best-effort Mbit/s | rank of all | − optimum, pp (95 %) | settled at update |
|---|---|---|---|---|---|---|---|
| exhaustive optimum | weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch join the shortest queue (packets) per packet, inner rule largest queue first; arrival order; drop when the buffer is full; no token bucket | pass | 0.00 | 14.59 | 1 | – | – |
| v3 sweep winner (217 configurations swept) | weighted fair queueing, weights from guaranteed rates; 1 queue per class, no dispatch rule, no inner rule; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; no token bucket | pass | 0.00 | 14.59 | 40 | +0.00 ± 0.00 (same) | – |
| agent, training seed 0 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | weighted fair queueing, weights from 3GPP priority levels; 1 queue per class, no dispatch rule, no inner rule; earliest deadline first (deadline = send time + delay budget); drop when the buffer is full; token bucket per flow at its guaranteed rate | pass | 0.00 | 14.59 | 113 | +0.00 ± 0.00 (same) | 1 |
| agent, training seed 1 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 4 queues per class, dispatch join the shortest queue (bytes) per packet, inner rule largest queue first; virtual clock at the guaranteed rate; drop when the buffer is full; token bucket per class at the sum of its guaranteed rates | pass | 0.00 | 14.59 | 423 | +0.00 ± 0.00 (same) | 1 |
| agent, training seed 2 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 4 queues per class, dispatch round robin per packet, inner rule largest queue first; virtual clock at the guaranteed rate; drop when the buffer is full; token bucket per flow at its guaranteed rate | pass | 0.00 | 14.59 | 608 | +0.00 ± 0.00 (same) | 1 |
| agent, training seed 3 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 4 queues per class, dispatch join the shortest queue (bytes) per packet, inner rule largest queue first; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; no token bucket | pass | 0.00 | 14.59 | 418 | +0.00 ± 0.00 (same) | 1 |
| agent, training seed 4 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | weighted fair queueing, weights from 3GPP priority levels; 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket | pass | 0.00 | 14.59 | 106 | +0.00 ± 0.00 (same) | 1 |

Where the trained policies ended up (probability the policy gives each choice, mean over training seeds; the optimum's choice in bold):

- queues+dispatch: 1pc 0.26, 1pf 0.03, 4pc.RR-pkt 0.16, 4pc.RR-flow 0.01, **4pc.JSQP-pkt 0.04**, 4pc.JSQP-flow 0.02, 4pc.JSQB-pkt 0.44, 4pc.JSQB-flow 0.05
- inner rule: RR 0.01, **LQF 0.87**, OHOL 0.11
- outer rule: SP 0.39, **WFQ-gbr 0.08**, WFQ-prio 0.48, WFQ-pdb 0.05, EDF 0.00
- order in queue: **FIFO 0.25**, EDFSEND 0.47, EDFVC 0.29
- drop policy: **tail 0.80**, late 0.20, RED 0.00, CODEL 0.00
- token bucket: **none 0.41**, flow 0.28, class 0.31, link 0.00

![learning curve](figures/lc_mix-be-heavy-1.1.png)

Figure: left, the true misses (seeds 1–10) of the configuration the policy would pick after each update, one line per training seed, crosses where that pick fails the gate; right, the policy's entropy (ln 5280 ≈ 8.57 nats = uniform).

Top of the exhaustive ranking:

| rank | configuration | misses % | best-effort Mbit/s |
|---|---|---|---|
| 1 | weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch join the shortest queue (packets) per packet, inner rule largest queue first; arrival order; drop when the buffer is full; no token bucket | 0.00 | 14.59 |
| 2 | weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch join the shortest queue (packets) per packet, inner rule largest queue first; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate | 0.00 | 14.59 |
| 3 | weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch join the shortest queue (packets) per packet, inner rule largest queue first; arrival order; drop when the buffer is full; token bucket per class at the sum of its guaranteed rates | 0.00 | 14.59 |
| 4 | weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch join the shortest queue (packets) per packet, inner rule largest queue first; arrival order; drop packets already past their deadline; no token bucket | 0.00 | 14.59 |
| 5 | weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch join the shortest queue (packets) per packet, inner rule largest queue first; arrival order; drop packets already past their deadline; token bucket per flow at its guaranteed rate | 0.00 | 14.59 |
| 6 | weighted fair queueing, weights from guaranteed rates; 4 queues per class, dispatch join the shortest queue (packets) per packet, inner rule largest queue first; arrival order; drop packets already past their deadline; token bucket per class at the sum of its guaranteed rates | 0.00 | 14.59 |

### voice-heavy mix: voice-heavy mix at total 1.1 on a 6 Mbit/s link (24 calls, 1 gaming flow at 0.25)

Configurations passing the gate on all ten seeds: 3086 of 5280. Configurations the v3 rule cannot tell from the optimum: 400 (of the top 400).
Baseline (strict priority, 1 queue per class, arrival order, drop when full, no bucket): rank 1 of 5280, misses 0.00 %, passes, best-effort 1.62 Mbit/s.

| who | configuration | gate | voice + gaming misses % | best-effort Mbit/s | rank of all | − optimum, pp (95 %) | settled at update |
|---|---|---|---|---|---|---|---|
| exhaustive optimum | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket | pass | 0.00 | 1.62 | 1 | – | – |
| v3 sweep winner (217 configurations swept) | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; no token bucket | pass | 0.00 | 1.62 | 7 | +0.00 ± 0.00 (same) | – |
| agent, training seed 0 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 4 queues per class, dispatch round robin per flow, inner rule oldest head of line; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate | pass | 0.00 | 1.61 | 122 | +0.00 ± 0.00 (same) | 1 |
| agent, training seed 1 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 4 queues per class, dispatch join the shortest queue (packets) per packet, inner rule oldest head of line; arrival order; controlled delay (CoDel); no token bucket | pass | 0.00 | 1.58 | 311 | +0.00 ± 0.00 (same) | 2 |
| agent, training seed 2 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 4 queues per class, dispatch round robin per packet, inner rule round robin; earliest deadline first (deadline = send time + delay budget); drop when the buffer is full; no token bucket | pass | 0.00 | 1.62 | 65 | +0.00 ± 0.00 (same) | 1 |
| agent, training seed 3 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 4 queues per class, dispatch round robin per packet, inner rule largest queue first; earliest deadline first (deadline = send time + delay budget); drop packets already past their deadline; no token bucket | pass | 0.00 | 1.61 | 157 | +0.00 ± 0.00 (same) | 1 |
| agent, training seed 4 (converged, optimal; 25 of the last 25 picks equivalent to the optimum; 6400 runs) | strict priority (voice before gaming before best-effort); 4 queues per class, dispatch round robin per flow, inner rule round robin; earliest deadline first (deadline = send time + delay budget); drop when the buffer is full; token bucket per flow at its guaranteed rate | pass | 0.00 | 1.61 | 176 | +0.00 ± 0.00 (same) | 1 |

Where the trained policies ended up (probability the policy gives each choice, mean over training seeds; the optimum's choice in bold):

- queues+dispatch: **1pc 0.05**, 1pf 0.18, 4pc.RR-pkt 0.30, 4pc.RR-flow 0.25, 4pc.JSQP-pkt 0.10, 4pc.JSQP-flow 0.07, 4pc.JSQB-pkt 0.02, 4pc.JSQB-flow 0.03
- inner rule: RR 0.38, LQF 0.18, OHOL 0.44
- outer rule: **SP 0.97**, WFQ-gbr 0.01, WFQ-prio 0.01, WFQ-pdb 0.01, EDF 0.00
- order in queue: **FIFO 0.44**, EDFSEND 0.50, EDFVC 0.06
- drop policy: **tail 0.54**, late 0.14, RED 0.06, CODEL 0.26
- token bucket: **none 0.52**, flow 0.47, class 0.02, link 0.00

![learning curve](figures/lc_mix-voice-heavy-1.1.png)

Figure: left, the true misses (seeds 1–10) of the configuration the policy would pick after each update, one line per training seed, crosses where that pick fails the gate; right, the policy's entropy (ln 5280 ≈ 8.57 nats = uniform).

Top of the exhaustive ranking:

| rank | configuration | misses % | best-effort Mbit/s |
|---|---|---|---|
| 1 | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; no token bucket | 0.00 | 1.62 |
| 2 | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; arrival order; drop when the buffer is full; token bucket per flow at its guaranteed rate | 0.00 | 1.62 |
| 3 | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; arrival order; drop packets already past their deadline; no token bucket | 0.00 | 1.62 |
| 4 | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; arrival order; drop packets already past their deadline; token bucket per flow at its guaranteed rate | 0.00 | 1.62 |
| 5 | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; earliest deadline first (deadline = send time + delay budget); drop when the buffer is full; no token bucket | 0.00 | 1.62 |
| 6 | strict priority (voice before gaming before best-effort); 1 queue per class, no dispatch rule, no inner rule; earliest deadline first (deadline = send time + delay budget); drop when the buffer is full; token bucket per flow at its guaranteed rate | 0.00 | 1.62 |

## What the comparison says

- **Where the configuration does not matter** (gaming 0.7, one flow at 2×, one flow at 4×, gaming-heavy mix, best-effort-heavy mix, voice-heavy mix: the optimum has 0.00 % misses and hundreds to thousands of configurations tie with it), the agent lands on a configuration equivalent to the optimum and to the v3 sweep's winner in every training seed that has finished. That is the professor's question answered in the affirmative for the forced points: agent, sweep and exhaustive search agree.
- **Where the configuration matters** (gaming 0.9, gaming 1.1), the agent agrees with the **sweep**, not with the exhaustive optimum. At gaming 0.9 all five seeds, and at 1.1 four of five, converge to the same plateau: a **token bucket per class at the sum of its guaranteed rates**, under either strict priority or WFQ-GBR. The class bucket drops exactly the gaming traffic above the class's guarantee, so the misses are the same number in every seed (6.17 % at 0.9, 18.21 % at 1.1: the share above the guarantee) and the gate is always passed; the agent found a configuration whose reward is deterministic. The v3 sweep's winner at these points is not distinguishable from the agent's plateau by the v3 rule. The fifth seed at 1.1 settled late (update 76) on a whole-link bucket under WFQ with delay-budget weights, which **fails the voice gate on one of the ten test seeds** (voice 1.13 % missed): 1 of the 40 picks fails the v3 gate, and it is the one trained at the hardest point. Settling was slowest there (5 to 92 updates against at most 11 at 0.9 and at most 6 everywhere else).
- **The exhaustive optimum at those points is a narrow niche that neither the sweep nor the agent reached**: earliest deadline first across classes, kept from collapsing voice by an early-drop policy (CoDel at gaming 0.9, drop-late at 1.1), with per-packet dispatch and oldest head of line. Only 4 of 5 280 configurations are equivalent to it at gaming 0.9 and 2 at 1.1. It needs three or four stages set jointly; one-factor-at-a-time sweeps cannot find it because EDF across classes without the right drop policy fails the voice gate (v3 excluded it for that reason), and the agent cannot find it because EDF without CoDel earns the fail penalty on most of its early samples, so the policy's probability of EDF falls to 0.000 before the combination is ever tried (the end-state probabilities above). A higher entropy bonus (0.03, the sensitivity variant) did not change this.
- **Convergence.** 39 of the 40 runs converged by the quality criterion (the fortieth, gaming 1.1 seed 3, was still moving between two equally good plateaus at update 100). Pick quality reached its plateau within the first 1–6 updates at the forced points and 1–11 at gaming 0.9, and stayed there for the rest of the 100 updates; the identity of the pick keeps flipping among configurations that tie, which is why the pilot's early-stopping rule on pick identity was dropped (its two pilot runs are kept in `pilot/`). Policy entropy fell from 8.6 nats (uniform) to about 1–3.
- **For the paper.** The agent reproduces the human sweep from scratch in 6 400 simulator runs per traffic model and finds the same load-dependent rule (strict priority below the guarantee, protect best-effort above it); the exhaustive search shows that a better configuration exists at the knife-edge points and that it is an interaction effect. Phase 2 (changing traffic) should start from the plateau configurations, not from the niche: the niche's voice safety depends on one drop policy.

## Choices nobody asked for (flagged)

- The simulator, not the testbed, is the environment (the v3 report documents its agreement with the testbed: 0.44 pp mean miss-rate gap, the five check configurations matched). Testbed confirmation of the picks needs a short plan first.
- The WFQ weights are the three v3 mappings, not free numbers, so the agent's action set equals the sweep's.
- Fail penalty 20 pp and best-effort tie-break weight 0.4 pp in the reward.
- Convergence judged by quality over the last 25 of 100 updates (picks equivalent to the optimum by the v3 rule); five training seeds per model.
- The eight traffic models: the four v3 grid points where the configuration mattered (gaming 0.7, 0.9, 1.1 of the link; one flow at 2× and 4×) and three v3 mixes at total 1.1, which the v3 study found forced (every configuration alike); for those the agent only has to find a passing configuration.