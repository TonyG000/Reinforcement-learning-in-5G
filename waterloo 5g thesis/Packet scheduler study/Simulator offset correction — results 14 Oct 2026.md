# Simulator offset correction: results (14 Oct 2026)

Related: [[Plan 14 Oct 2026 — simulator offset and live repetition 2]] · [[Continuous live run — results 14 Oct 2026]] · [[Queueing theory — simulator and testbed]] · [[Packet scheduler — glossary]]

## 1. What was changed, and what was not
- **The problem.** The simulator measures a packet's delay when its transmission **starts**. The testbed measures it at the phone, so it adds the packet's own transmission and the path jitter, about 0.65 ms.
  - The drop-late configurations deliberately send packets close to their 50 ms gaming budget, so the simulator scores them slightly too well.
- **The correction.** An optional scoring offset: in the simulator, a packet counts as late if its queueing delay plus 0.65 ms is over its budget.
  - The offset is set by the environment variable `PS_SCORE_OFFSET_MS` and is 0 by default, so all earlier results are unchanged.
- **Where 0.65 comes from.** It is the middle of 0.60–0.73 ms, which three independent measurements gave:
  - the live-run gap investigation;
  - the voice delay floor in the theory runs;
  - the late packets in the live run.
  - It is not tuned to the results below.
- **Not changed:** the scheduler, the configurations, the traffic, the gate, or the shield.

## 2. Check 1: the confirm campaign (testbed, 13 Oct, seeds 1–3)
Each row is one configuration, scored as voice plus gaming misses in %. The testbed numbers are the old measured ones; only the simulator column is re-scored. Script: `ps_agent/confirm_offset.py`; output: `results/pktsched/testbed2/confirm_offset.json`.

| gaming load | configuration (in full below) | testbed | simulator, no offset | simulator, offset 0.65 ms |
|---|---|---|---|---|
| 0.9 | baseline | 2.00 | 1.98 | 1.98 |
| 0.9 | 1 queue per class, WFQ-gbr, drop late | 6.98 | 6.06 | **6.88** |
| 0.9 | v3 recommendation | 6.17 | 6.15 | 6.15 |
| 1.1 | baseline | 11.62 | 11.52 | 11.52 |
| 1.1 | v3 recommendation | 18.59 | 18.64 | 18.66 |
| 1.1 | 4 queues, round robin, drop late | 18.76 | 18.31 | **18.76** |
| 1.1 | agent's pick, 4 queues, JSQ-pkt, drop late | 20.23 | 18.40 | **20.29** |

- **Configurations in full:**
  - **baseline:** `1pc|-|SP|FIFO|tail|none`, which is 1 queue per class, strict priority, arrival order, drop when full, no token bucket;
  - **1 queue per class, WFQ-gbr, drop late:** `1pc|-|WFQ-gbr|FIFO|late|none`;
  - **v3 recommendation:** `4pc.JSQB-flow|OHOL|WFQ-gbr|FIFO|tail|none`;
  - **4 queues, round robin, drop late:** `4pc.RR-flow|RR|WFQ-gbr|FIFO|late|none`;
  - **agent's pick, 4 queues, JSQ-pkt, drop late:** `4pc.JSQP-pkt|OHOL|WFQ-gbr|FIFO|late|none`.
- **Finding: the gap almost disappears.** The largest simulator-to-testbed gap falls from 1.84 to 0.11 pp.
  - The drop-when-full configurations do not move, because they never drop by the budget.
- **Finding: the ranking now matches the testbed at both loads.** Without the offset, the simulator put the drop-late configurations ahead of the v3 recommendation, and the testbed did not. With the offset, both put the v3 recommendation ahead. Only the baseline does better, and it fails the gate.
- **Why this is a real check, not a fit:** this campaign was not used to choose 0.65.

## 3. Check 2: the rep-1 live hour, same traffic (after the fact)
Mean gaming misses over the 12 periods, testbed minus simulator, in pp:

| policy | no offset | offset 0.65 ms |
|---|---|---|
| baseline | +0.18 | +0.18 |
| best single safe configuration, `1pf|OHOL|WFQ-pdb|FIFO|late|none` | +1.72 | +0.33 |
| agent with shield, seed 0 (replayed on its own choices; switching losses not simulated) | +1.07 | +0.26 |

- Rep 1 was used to find the offset, so this check is only consistent with the correction; it does not prove it. Rep 2 is the clean test: its predictions were saved before its runs.

## 4. The study rebuilt with the offset (simulator, 12 test mixes, 10 seeds each)
Output: `results/pktsched/phase2c_off065/phase2c_results.json`. "Regret" means mean gaming plus voice misses above the best configuration per mix, in pp.

| policy | misses, no offset | regret | misses, offset 0.65 | regret | gate failures (no offset / offset) |
|---|---|---|---|---|---|
| baseline | 1.38 | −1.61 | 1.38 | −1.65 | 34 / 34 of 120 |
| best configuration per mix (exhaustive) | 2.99 | 0 | 3.02 | 0 | 0 / 0 |
| best safe configuration per mix (with the shield) | 3.08 | 0.09 | 3.12 | 0.09 | 0 / 0 |
| best single safe configuration in hindsight | 3.74 | 0.75 | 3.93 | 0.91 | 0 / 0 |
| agent with shield, seed 0 | 3.25 | 0.26 | 3.78 | 0.75 | 0 / 0 |
| agents with shield, mean of seeds 0–4 | – | 0.39 | – | 0.48 | 0 / 0 |
| agents without shield, mean of seeds 0–4 | – | 0.09 | – | 0.53 | 20 / 12 |

- **Finding: the overall picture holds.**
  - One configuration per mix still beats any single fixed configuration, by 0.75 pp without the offset and 0.91 pp with it.
  - The best configuration still changes with the mix: 9 different configurations over 12 mixes, both with and without the offset.
- **Finding: the best configurations shift away from drop late at some mixes.**
  - At gaming 0.90 and 0.95, the best becomes a drop-when-full configuration: `4pc.RR-flow|OHOL|WFQ-gbr|FIFO|tail|none` and `1pf|OHOL|WFQ-gbr|FIFO|tail|none`.
  - At those mixes the old and new best configurations are within 0.1–0.2 pp of each other.
- **Finding: the best single configuration** changes from `1pf|OHOL|WFQ-pdb|FIFO|late|none` to `1pf|RR|WFQ-pdb|FIFO|late|none`, a change of inner rule only.
- **Finding: the retrained agents are no better.** The shielded agents' mean regret is 0.48 pp, against 0.39 before.
  - Corrected seed 0 makes two clear mistakes: 4.29 pp at the light mix of 8 voice and 2 gaming flows (best 0), and 3.60 pp with two heavy flows (best 0).
  - Two of the five corrected shielded agents (seeds 1 and 4) come within 0.14 pp of the best per mix.
  - Unshielded agents still fail the gate (12 of 120 runs), which is why the shield stays.
- **Forced, not a finding:** the shield intervened 0 times in the test runs. All the agents' picks were already safe.

## 5. Check 3: live repetition 2, new traffic, predictions frozen before the runs (the clean test)
Mean absolute gap in gaming misses per period, testbed against simulator, over 12 periods:

| policy | no correction | 0.65 ms |
|---|---|---|
| baseline (drop when full) | 0.06 | 0.06 |
| best single safe configuration (drop late), frozen prediction | **1.72** | **0.43** |
| agent + shield (replayed on its own choices after the run) | 1.43 | 0.73 |
| retrained agent (replayed) | 1.33 | 0.51 |

- **Finding: the correction holds on traffic it was not fitted to.** For the drop-late configurations the gap falls by a factor of 2 to 4. The drop-when-full baseline is not affected, as expected.
- **What is left for the agents is mostly their switching losses**, which the simulator does not model.
- Details: [[Continuous live run — results 14 Oct 2026]], section 8.3.

## 6. Still open
- **Making the correction the default** is the user's decision. It would change every simulator number in the earlier reports by up to about 2 pp for drop-late configurations. The scheduler, the agents' testbed results and the ranking of drop-when-full configurations would not change.
