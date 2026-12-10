# RL agent on the 7 Oct test points (14 Oct 2026)

Related: [[RL agent — recommended configuration per traffic type 14 Oct 2026]] · [[Plan 14 Oct 2026 — agent observation fix (phase 2d)]] · [[Packet scheduler — glossary]]

**What the user asked:** "what makes sense is having the configurations we had last week for testing so we can see the agent making the same choices as last week."

**Why the agent was tested on other mixes until now (flagged):** on 12 Oct I replaced the 7 Oct test points with 12 "shifting traffic" mixes that change the number of calls and gaming flows (4–14 calls, 2–8 flows), to test whether the agent reacts to sessions starting and stopping, and to fit the testbed's 18 QoS tunnels. That was my choice. It broke the continuity with the 7 Oct report, which this note restores. No retraining was needed: the agent reads a description of the traffic, so it can be asked about any point.

**Data:** the exhaustive simulator tables of the v3 study, `results/pktsched/agent1/truth_v3_<point>.csv.gz`, every one of the 528 configurations × seeds 1–10, for 8 of the 7 Oct points. Script `ps_agent/eval_7oct.py` → `phase2d/eval_7oct.json`. **Not in the tables:** gaming 0.8, the three mixes at total load 0.9, gaming-only and voice-only; they need a simulator sweep (528 × 10 runs per point, about 30 min each), to be run after the testbed is free.

**The agent here** is the one trained this afternoon on live-style observations (phase 2d), with the shield, seed 0, the one now going to the testbed. The other four seeds and the earlier (phase 2c) agents are in the JSON; differences are noted where they matter.

## 1. Per point: the agent's choice next to last week's

Voice and gaming misses in % (gaming = the flows within their guarantee); best-effort delivered in Mbit/s; gate failures out of 10 seeds (voice misses over 1 %, or best-effort under 5 % of the link while waiting).

### Gaming 0.7 of the link (4 calls, 8 flows)
| policy | configuration | voice | gaming | best-effort | gate failures |
|---|---|---|---|---|---|
| best in hindsight | `1pc\|-\|WFQ-gbr\|FIFO\|tail\|none` | 0.00 | 0.00 | 5.17 | 0 |
| 7 Oct per-type recommendation | `4pc.RR-flow\|OHOL\|SP\|FIFO\|tail\|none` | 0.00 | 0.00 | 5.14 | 0 |
| 7 Oct one setting for all | `4pc.JSQB-flow\|OHOL\|WFQ-gbr\|FIFO\|tail\|none` | 0.00 | 0.00 | 5.14 | 0 |
| **agent** | `1pc\|-\|WFQ-gbr\|FIFO\|tail\|none` | 0.00 | 0.00 | 5.17 | 0 |

Same as last week: everything fits, the configuration does not matter. The agent's pick is the best one.

### Gaming 0.9
| policy | configuration | voice | gaming | best-effort | gate failures |
|---|---|---|---|---|---|
| best in hindsight | `1pc\|-\|WFQ-gbr\|FIFO\|late\|none` | 0.00 | 5.69 | 2.40 | 0 |
| 7 Oct per-type recommendation | `4pc.RR-flow\|OHOL\|SP\|FIFO\|tail\|none` | 0.00 | **1.74** | 1.39 | **4** |
| 7 Oct one setting for all | `4pc.JSQB-flow\|OHOL\|WFQ-gbr\|FIFO\|tail\|none` | 0.00 | 5.75 | 2.38 | 0 |
| baseline | `1pc\|-\|SP\|FIFO\|tail\|none` | 0.00 | 1.67 | 1.37 | 4 |
| **agent** | `1pc\|-\|WFQ-gbr\|FIFO\|late\|none` | 0.00 | **5.69** | 2.40 | 0 |

**Different from last week, and the difference is the gate.** The 7 Oct report recommended strict priority here (gaming 1.94 % on the testbed). By the study's gate, strict priority starves best-effort in 4 of 10 seeds: best-effort gets 1.39 of 3.36 Mbit/s. The agent was trained never to fail the gate, so it picks WFQ with guaranteed-rate weights and drop late, which is the best configuration that keeps the gate. The price is 4 pp of gaming misses. **Forced:** at 0.9 of the link plus best-effort filling to 1.1, someone must lose; the gate says it must not be best-effort. The 7 Oct report made the opposite choice at this point. Both are defensible; they answer different objectives, and the agent's objective is the gate.

### Gaming 1.1 (overload)
| policy | configuration | voice | gaming | best-effort | gate failures |
|---|---|---|---|---|---|
| best in hindsight | `4pc.RR-flow\|RR\|WFQ-gbr\|FIFO\|late\|none` | 0.00 | 17.94 | 1.84 | 0 |
| 7 Oct per-type recommendation | `4pc.RR-flow\|OHOL\|WFQ-gbr\|FIFO\|tail\|none` | 0.00 | 18.19 | 1.88 | 0 |
| baseline | `1pc\|-\|SP\|FIFO\|tail\|none` | 0.00 | 11.22 | 0.20 | 10 |
| **agent** | `1pc\|-\|WFQ-gbr\|FIFO\|late\|none` | 0.00 | 18.05 | 1.88 | 0 |

**Same as last week:** WFQ with guaranteed-rate weights, best-effort keeps its share. The agent adds drop late and uses 1 queue per class; 0.14 pp fewer misses than the 7 Oct choice, 0.11 pp more than the best.

### One flow at 2× its guarantee, 7 at 0.8×
| policy | configuration | voice | gaming (the 7 compliant flows) | best-effort | gate failures |
|---|---|---|---|---|---|
| best in hindsight | `1pf\|RR\|SP\|FIFO\|tail\|flow` | 0.00 | 0.00 | 3.76 | 0 |
| 7 Oct per-type recommendation | `1pf\|RR\|WFQ-gbr\|FIFO\|tail\|flow` | 0.00 | 0.02 | 3.87 | 0 |
| 7 Oct one setting for all | `4pc.JSQB-flow\|OHOL\|WFQ-gbr\|FIFO\|tail\|none` | 0.00 | 0.94 | 3.00 | 0 |
| **agent** | `1pf\|OHOL\|WFQ-gbr\|FIFO\|late\|flow` | 0.00 | 0.05 | 3.92 | 0 |

**Same as last week:** 1 queue per flow and a token bucket per flow. The agent differs only in the inner rule (oldest head of line instead of round robin) and drop late. Misses equal within 0.05 pp; best-effort 0.05 Mbit/s higher.

### One flow at 4×, 7 at 0.8×
| policy | configuration | voice | gaming (7 compliant flows) | best-effort | gate failures |
|---|---|---|---|---|---|
| best in hindsight | `1pf\|OHOL\|SP\|FIFO\|tail\|flow` | 0.00 | 0.00 | 1.88 | 0 |
| 7 Oct per-type recommendation | `1pf\|RR\|WFQ-gbr\|FIFO\|tail\|flow` | 0.00 | 0.00 | 1.88 | 0 |
| 7 Oct one setting for all | `4pc.JSQB-flow\|OHOL\|WFQ-gbr\|FIFO\|tail\|none` | 0.00 | 1.84 | 1.88 | 0 |
| baseline | `1pc\|-\|SP\|FIFO\|tail\|none` | 0.00 | 6.30 | 0.42 | 10 |
| **agent** | `1pf\|OHOL\|WFQ-gbr\|FIFO\|tail\|flow` | 0.00 | 0.01 | 1.88 | 0 |

**Same as last week:** bucket per flow, 1 queue per flow; the agent's pick equals the 7 Oct one except for the inner rule. Note that the earlier (phase 2c) agent got this wrong on 2 of 5 seeds (no bucket, 7.88 %); the phase-2d retraining fixed it on 5 of 5.

### Gaming-heavy mix (4 calls, gaming 0.75)
| policy | configuration | voice | gaming | best-effort | gate failures |
|---|---|---|---|---|---|
| best in hindsight | `1pc\|-\|SP\|FIFO\|tail\|none` | 0.00 | 0.00 | 4.19 | 0 |
| 7 Oct recommendation | `4pc.RR-flow\|OHOL\|WFQ-gbr\|FIFO\|tail\|none` | 0.00 | 0.31 | 4.25 | 0 |
| **agent** | `1pc\|-\|WFQ-gbr\|FIFO\|late\|none` | 0.00 | 0.29 | 4.26 | 0 |

Equivalent to last week's choice (0.29 against 0.31 %). Strict priority would give 0.00 % here and keeps the gate; the agent plays safe with WFQ and pays 0.3 pp.

### Best-effort-heavy mix (gaming 0.20)
Every policy, including all agents: 0.00 % misses, best-effort 14.59 Mbit/s. As last week: the configuration does not matter.

### Voice-heavy mix (6 Mbit/s link, 24 calls, gaming 0.25)
| policy | configuration | voice | gaming | best-effort | gate failures |
|---|---|---|---|---|---|
| best in hindsight | `1pc\|-\|SP\|FIFO\|tail\|none` | 0.00 | 0.00 | 1.62 | 0 |
| 7 Oct recommendation | `4pc.RR-flow\|OHOL\|WFQ-gbr\|FIFO\|tail\|none` | 0.00 | 0.26 | 1.62 | 0 |
| **agent (seed 0)** | `4pc.RR-pkt\|RR\|WFQ-prio\|FIFO\|tail\|none` | 0.00 | **1.92** | 1.62 | 0 |
| agent seeds 2, 3 | `1pc\|-\|WFQ-gbr\|FIFO\|late\|none` | 0.00 | 0.15 | 1.63 | 0 |

**The agent's one real miss on these points.** This mix is a 6 Mbit/s link with 24 calls; the agent was trained on a 20 Mbit/s link with 4–16 calls, so the point is outside everything it has seen. Seed 0 picks priority-level weights and loses 1.9 pp on gaming; seeds 2 and 3 pick well. Voice is safe under every pick. **To fix properly:** add link rate and call counts of this range to the training pool. Not done; it is a decision for the user, since it changes the training pool.

## 2. Summary: the same choices as last week?

| 7 Oct point | 7 Oct choice | the agent's choice | same? |
|---|---|---|---|
| gaming ≤ 0.7, best-effort-heavy mix | any | several, all 0 misses | yes (nothing to choose) |
| gaming 0.9 | strict priority, 4 queues per class | WFQ guaranteed-rate weights, drop late | **no**: strict priority fails the gate in 4 of 10 seeds; the agent keeps the gate and pays 4 pp of gaming |
| gaming 1.1 | WFQ guaranteed-rate weights, 4 queues, drop when full | WFQ guaranteed-rate weights, 1 queue per class, drop late | yes, 0.14 pp better |
| one flow at 2×, 4× | 1 queue per flow, bucket per flow | 1 queue per flow, bucket per flow | yes |
| gaming-heavy mix | WFQ guaranteed-rate weights | WFQ guaranteed-rate weights, drop late | yes |
| voice-heavy mix (6 Mbit/s) | WFQ guaranteed-rate weights | priority-level weights (seed 0) | no; 1.9 pp worse; outside the training range |

- **The agent reproduces last week's per-type rules in overload and with a misbehaving flow, and its small departures (drop late, 1 queue per class) are equal or better.**
- **The one disagreement that matters, gaming 0.9, is not a bug but the objective:** last week's choice starves best-effort by the study's gate; the agent is built never to do that.
- **The one failure, the voice-heavy mix, is a training-range gap**, not a scheduler or estimator problem.

## 3. Not done
- Gaming 0.8, the three mixes at total load 0.9, gaming-only, voice-only: no exhaustive table yet; simulator sweep after the testbed is free.
- These points on the testbed with the agent: the live hours use the 12 shifting mixes. A testbed run of the 7 Oct points with the agent is about 8 points × 35 s × 3 seeds, under 15 min; can be queued after the current runs.
