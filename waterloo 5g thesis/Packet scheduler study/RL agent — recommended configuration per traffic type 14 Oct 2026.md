# RL agent: what it chooses per traffic type (14 Oct 2026)

Related: [[Continuous live run — results 14 Oct 2026]] · [[Plan 14 Oct 2026 — agent observation fix (phase 2d)]] · [[Simulator offset correction — results 14 Oct 2026]] · [[Packet scheduler — glossary]]

**What the user asked:** the RL counterpart of Table 5 of the 7 Oct report ("Best configuration per traffic type"): for each traffic type, what the agent chooses and what it gets.

**Data:** simulator `results/pktsched/phase2b/eval_exhaustive.csv.gz` (12 test mixes × seeds 1–10, every one of the 528 configurations), table built by `ps_agent/rl_table.py` → `phase2d/rl_table.json`; testbed `live_cont/live_report.json` and `live_report_r2.json`.

## 1. How to read the tables
- **Traffic types.** The 12 test mixes are grouped the way the 7 Oct report grouped its test points:
  - **light:** voice and gaming at or below 0.6 of the link (5 mixes: 4 calls with 8 gaming flows at 0.30 and 0.60; 8 calls with 2 gaming flows at 0.25; 12 calls with 6 at 0.60; 14 calls with 4 at 0.45);
  - **gaming near capacity:** 0.8–0.95 of the link (4 mixes: 4 calls with 8 flows at 0.80, 0.90, 0.95; 12 calls with 6 flows at 0.80);
  - **overload:** gaming above the link rate (1 mix: 4 calls, 8 flows at 1.05);
  - **one gaming flow above its guarantee** (2 mixes: 4 calls, 8 flows at 0.80 with one flow at 2×; 10 calls, 8 flows at 0.85 with one flow at 4×).
- **Policies:**
  - **best configuration per mix (hindsight):** for each mix, the configuration with the fewest misses among all 528, chosen after the fact. No policy can do better; it is the ceiling.
  - **best single safe configuration:** the one configuration that does best when it must serve all 12 mixes and never fail the gate: `1pf|OHOL|WFQ-pdb|FIFO|late|none` = weighted fair queueing with weights from the delay budgets; 1 queue per flow, inner rule oldest head of line; arrival order; drop packets already past their deadline; no token bucket.
  - **7 Oct recommendation:** `4pc.JSQB-flow|OHOL|WFQ-gbr|FIFO|tail|none` = WFQ with weights from the guaranteed rates; 4 queues per class, dispatch shortest queue in bytes per flow, inner rule oldest head of line; arrival order; drop when the buffer is full; no token bucket. (The 7 Oct report also recommended a token bucket per flow; that combination was not in its tests, and it is not the one carried forward in the study.)
  - **baseline:** `1pc|-|SP|FIFO|tail|none` = strict priority; 1 queue per class; arrival order; drop when full; no token bucket.
  - **agent + shield, seed 0:** the agent trained on live-style observations (phase 2d, this afternoon), and the earlier one (phase 2c) that ran the two live hours. Both with the shield.
- **Columns.** Misses in % of packets; best-effort as delivered / offered Mbit/s; gate failures out of runs (a run fails the gate if voice misses exceed 1 % or best-effort is starved); "above best" = misses above the best configuration per mix, in percentage points.

## 2. Simulator: the agent's choice and result per traffic type

### Light: voice and gaming at or below 0.6 of the link
| policy | configuration(s) | voice % | gaming % | best-effort Mbit/s | gate failures | above best (pp) |
|---|---|---|---|---|---|---|
| best per mix | `1pc\|-\|SP\|FIFO\|tail\|none`; `1pc\|-\|WFQ-pdb\|FIFO\|tail\|none`; `1pc\|-\|WFQ-prio\|FIFO\|tail\|none` | 0.00 | 0.00 | 9.62 / 11.49 | 0 of 50 | 0.00 |
| best single safe | `1pf\|OHOL\|WFQ-pdb\|FIFO\|late\|none` | 0.00 | 0.00 | 9.58 / 11.49 | 0 of 50 | 0.00 |
| 7 Oct recommendation | `4pc.JSQB-flow\|OHOL\|WFQ-gbr\|FIFO\|tail\|none` | 0.00 | **27.24** | 9.89 / 11.49 | 0 of 50 | +27.24 |
| baseline | `1pc\|-\|SP\|FIFO\|tail\|none` | 0.00 | 0.00 | 9.62 / 11.49 | 0 of 50 | 0.00 |
| **agent (phase 2d) + shield** | 5 different, all with 0 misses | 0.00 | **0.00** | 9.62 / 11.49 | 0 of 50 | **0.00** |
| agent (phase 2c) + shield | 5 different, all with 0 misses | 0.00 | 0.00 | 9.62 / 11.49 | 0 of 50 | 0.00 |

- **Finding:** as the 7 Oct report said, the configuration does not matter here. Voice and gaming fit, every reasonable configuration delivers them with 0 misses, and best-effort gets the rest. The agent's five different picks are all equivalent.
- **Finding, and a correction to the 7 Oct report:** the 7 Oct recommendation (WFQ with guaranteed-rate weights) is **not** fine at light load with few gaming flows. With 2 or 4 gaming flows, the guaranteed-rate weights give gaming only 2 × 2.2 = 4.4 Mbit/s of share while the flows offer 5 Mbit/s; best-effort fills the link, so gaming loses the excess: 74 % misses in the 8-calls-2-flows mix and 60 % in the 14-calls-4-flows mix. The 7 Oct mixes all had 8 gaming flows, which hides this. **Forced:** any WFQ with guaranteed-rate weights behaves so when gaming flows send above their guarantee and best-effort is saturating.

### Gaming near capacity: 0.8–0.95 of the link
| policy | configuration(s) | voice % | gaming % | best-effort Mbit/s | gate failures | above best (pp) |
|---|---|---|---|---|---|---|
| best per mix | `1pc\|-\|SP\|FIFO\|tail\|none` (0.80); `1pc\|-\|WFQ-gbr\|FIFO\|late\|none` (0.90, 0.95); `1pc\|-\|WFQ-pdb\|FIFO\|late\|none` (12 calls, 0.80) | 0.00 | 5.23 | 2.72 / 3.82 | 0 of 40 | 0.00 |
| best single safe | `1pf\|OHOL\|WFQ-pdb\|FIFO\|late\|none` | 0.00 | 7.28 | 3.06 / 3.82 | 0 of 40 | +2.04 |
| 7 Oct recommendation | `4pc.JSQB-flow\|OHOL\|WFQ-gbr\|FIFO\|tail\|none` | 0.00 | 11.51 | 3.03 / 3.82 | 0 of 40 | +6.28 |
| baseline | `1pc\|-\|SP\|FIFO\|tail\|none` | 0.00 | **1.58** | 1.87 / 3.82 | **17 of 40** | −3.65 |
| **agent (phase 2d) + shield** | `1pc\|-\|WFQ-gbr\|FIFO\|late\|none` (4 calls); `1pc\|-\|WFQ-pdb\|FIFO\|late\|none` (12 calls) | 0.00 | **5.49** | 2.78 / 3.82 | 0 of 40 | **+0.26** |
| agent (phase 2c) + shield | same two | 0.00 | 5.49 | 2.78 / 3.82 | 0 of 40 | +0.26 |

- **The agent's rule here:** 1 queue per class, WFQ, drop late. Guaranteed-rate weights with 4 calls; delay-budget weights with 12 calls (voice then needs a larger share). It is 0.26 pp from the ceiling, 1.8 pp ahead of the best single configuration and 6 pp ahead of the 7 Oct recommendation.
- **Forced:** the baseline's lower gaming misses are paid for by best-effort, which gets under 5 % of the link in 17 of 40 runs. The gate forbids that, which is why the baseline is not a candidate.
- **Choice not asked for (flagged):** at exactly 0.80 with 4 calls, strict priority is the best configuration and still keeps the gate (barely). The agent plays safe with WFQ and loses about 1 pp there.

### Overload: gaming above the link rate (1.05)
| policy | configuration(s) | voice % | gaming % | best-effort Mbit/s | gate failures | above best (pp) |
|---|---|---|---|---|---|---|
| best per mix | `4pc.RR-flow\|RR\|WFQ-gbr\|FIFO\|late\|none` | 0.00 | 14.98 | 1.84 / 1.88 | 0 of 10 | 0.00 |
| best single safe | `1pf\|OHOL\|WFQ-pdb\|FIFO\|late\|none` | 0.00 | 15.49 | 1.88 / 1.88 | 0 of 10 | +0.51 |
| 7 Oct recommendation | `4pc.JSQB-flow\|OHOL\|WFQ-gbr\|FIFO\|tail\|none` | 0.00 | 15.10 | 1.88 / 1.88 | 0 of 10 | +0.12 |
| baseline | `1pc\|-\|SP\|FIFO\|tail\|none` | 0.00 | 8.50 | 0.32 / 1.88 | **10 of 10** | −6.48 |
| **agent (phase 2d) + shield** | `1pc\|-\|WFQ-gbr\|FIFO\|late\|none` | 0.00 | **15.03** | 1.88 / 1.88 | 0 of 10 | **+0.05** |
| agent (phase 2c) + shield | `4pc.JSQP-pkt\|OHOL\|WFQ-gbr\|FIFO\|late\|none` | 0.00 | 15.03 | 1.88 / 1.88 | 0 of 10 | +0.05 |

- **Same conclusion as 7 Oct:** in overload, WFQ with guaranteed-rate weights, and someone must lose. Every rule that keeps best-effort at its share loses about 15 % of gaming. The agent is within 0.05 pp of the ceiling; the 7 Oct recommendation is within 0.12 pp.
- **Forced:** the baseline's 8.5 % is bought by giving best-effort 0.32 of 1.88 Mbit/s.

### One gaming flow above its guarantee (2× and 4×)
| policy | configuration(s) | voice % | gaming % (the 7 compliant flows) | best-effort Mbit/s | gate failures | above best (pp) |
|---|---|---|---|---|---|---|
| best per mix | `1pf\|RR\|WFQ-gbr\|FIFO\|tail\|flow` (2×); `1pc\|-\|SP\|FIFO\|tail\|flow` (4×) | 0.00 | 0.00 | 4.11 / 4.42 | 0 of 20 | 0.00 |
| best single safe | `1pf\|OHOL\|WFQ-pdb\|FIFO\|late\|none` | 0.00 | 0.14 | 3.61 / 4.42 | 0 of 20 | +0.14 |
| 7 Oct recommendation | `4pc.JSQB-flow\|OHOL\|WFQ-gbr\|FIFO\|tail\|none` | 0.00 | 0.67 | 2.73 / 4.42 | 0 of 20 | +0.67 |
| baseline | `1pc\|-\|SP\|FIFO\|tail\|none` | 0.00 | 0.86 | 2.27 / 4.42 | 7 of 20 | +0.86 |
| **agent (phase 2d) + shield** | `1pf\|OHOL\|WFQ-gbr\|FIFO\|late\|flow` (2×); `1pf\|OHOL\|WFQ-gbr\|FIFO\|tail\|flow` (4×) | 0.00 | **0.00** | **4.14** / 4.42 | 0 of 20 | **0.00** |
| agent (phase 2c) + shield | `4pc.RR-flow\|OHOL\|WFQ-gbr\|FIFO\|late\|class`; `4pc.RR-flow\|OHOL\|WFQ-prio\|FIFO\|late\|flow` | 0.00 | 1.03 | 3.58 / 4.42 | 0 of 20 | +1.03 |

- **Same conclusion as 7 Oct, and the clearest case for the agent:** the misbehaving flow needs a **token bucket per flow**, which only hurts that flow. The new agent picks exactly that, with 1 queue per flow, and matches the ceiling: 0 misses for the compliant flows and 4.14 Mbit/s for best-effort, against 2.73 Mbit/s under the 7 Oct recommendation and 3.61 under the best single configuration.
- **The phase-2c agent got this wrong** (a bucket per class, which the 7 Oct report already showed hurts the compliant flows). The retraining on live-style observations fixed it.

## 3. The RL version of Table 5

| traffic type | what the agent (phase 2d + shield) chooses | simulator result (10 seeds) | 7 Oct recommendation on the same traffic |
|---|---|---|---|
| **light:** voice and gaming at or below 0.6 of the link | any of several; all keep 1 queue per class or 4 per class, WFQ, drop when full or late | voice 0.00 %, gaming 0.00 %, best-effort 9.62 of 11.49 Mbit/s | gaming 27 % missed with 2–4 gaming flows (0 % with 8) |
| **gaming near capacity** (0.8–0.95) | WFQ, 1 queue per class, drop late; guaranteed-rate weights with 4 calls, delay-budget weights with 12 calls | gaming 5.49 % (ceiling 5.23 %), best-effort 2.78 of 3.82 Mbit/s, 0 gate failures | gaming 11.51 % |
| **overload** (gaming 1.05 of the link) | WFQ with guaranteed-rate weights, 1 queue per class, drop late | gaming 15.03 % (ceiling 14.98 %), best-effort 1.88 of 1.88 Mbit/s | gaming 15.10 % |
| **one flow above its guarantee** (2×, 4×) | 1 queue per flow, oldest head of line, WFQ with guaranteed-rate weights, **token bucket per flow** | compliant flows 0.00 %, best-effort 4.14 of 4.42 Mbit/s | compliant flows 0.67 %, best-effort 2.73 Mbit/s |

- **What this says:** the agent reproduces the 7 Oct per-type recommendations where they were right (overload: WFQ guaranteed-rate weights; misbehaving flow: a bucket per flow), chooses better than them where they were not (near capacity: drop late instead of drop when full, 6 pp fewer misses; light load with few gaming flows: not guaranteed-rate weights), and does it without being told which traffic type it is in.
- **Over the 12 mixes:** the agent is 0.20 pp above the ceiling on average; the best single configuration 0.75 pp; the 7 Oct recommendation 13.6 pp (dominated by the two few-flow light mixes).

## 4. Testbed: the same table from the two live hours (phase-2c agent)
Each policy ran one continuous hour per repetition on identical traffic; here the 12 periods are grouped by traffic type. Gaming misses in %, mean over the periods of the type; best-effort in Mbit/s. The agent here is the **phase-2c** one; the phase-2d agent's live hours run this afternoon (section 5).

| traffic type | policy | rep 1 gaming % | rep 2 gaming % | best-effort (rep 1 / 2) | gate failures (rep 1 / 2) |
|---|---|---|---|---|---|
| light (5 periods) | agent (phase 2c) + shield | 0.27 | 1.71 | 9.47 / 9.66 | 0 / 0 |
| | best single safe | 0.00 | 0.01 | 9.45 / 9.55 | 0 / 0 |
| | baseline | 0.00 | 0.00 | 9.47 / 9.57 | 0 / 0 |
| near capacity (4 periods) | **agent (phase 2c) + shield** | **12.00** | **12.01** | 2.77 / 2.72 | 0 / 0 |
| | best single safe | 13.49 | 14.95 | 3.00 / 3.01 | 0 / 0 |
| | baseline | 3.85 | 4.11 | 1.74 / 1.58 | **3 of 4 / 3 of 4** |
| overload (1 period) | **agent (phase 2c) + shield** | **22.64** | **22.99** | 1.83 / 1.86 | 0 / 0 |
| | best single safe | 23.18 | 23.54 | 1.87 / 1.89 | 0 / 0 |
| | baseline | 14.80 | 14.52 | 0.56 / 0.50 | 1 / 1 |
| one flow above its guarantee (2 periods) | **agent (phase 2c) + shield** | **0.90** | **4.59** | 3.37 / 3.47 | 0 / 0 |
| | best single safe | 3.67 | 6.00 | 3.25 / 3.25 | 0 / 0 |
| | baseline | 1.13 | 0.91 | 1.98 / 1.82 | 1 of 2 / 1 of 2 |

- **The testbed agrees with the simulator on the ordering** in the three types where the configuration matters: the agent is ahead of the best single configuration near capacity (1.5–2.9 pp), in overload (0.5 pp) and with a misbehaving flow (1.4–2.8 pp), with 0 gate failures; the baseline fails the gate in every one of those types.
- **At light load the phase-2c agent loses 0.3–1.7 pp where it should lose nothing.** That is the switching problem and the false heavy-flow alarms described in the live note (section 8) and the phase-2d plan. The best single configuration and the baseline get 0.00 % there.
- **Testbed misses are higher than the simulator's** (for example 12 % against 5.5 % near capacity) for two known reasons: the 0.65 ms the real link adds to every packet (drop-late configurations), and the switching losses of the agent; and the live periods are 5 minutes of changing traffic, not 30-second stationary runs.

## 5. Not done yet
- The phase-2d agent on the testbed (two live hours, after the stock-UPF baseline runs; expected by about 17:30). Its row will be added to section 4.
- The stock-UPF baseline (one shared queue) row in all tables, once its live hours finish.
