---
tags: [packet-scheduler, rl-agent, workstream-c, results]
date: 2026-10-12
---

# Agent over the pipeline — phase 1 results (fixed traffic), 11–12 Oct 2026

Related: [[Plan to NOMS — 11 Oct 2026]] · [[Meeting 9 Oct 2026 — scheduler review and the plan after it]] · [[Theory T1–T4 — results]] · [[Packet scheduler — status and handoff]]
Report: `results/pktsched/agent1/REPORT_AGENT1.pdf` (copy: [[REPORT_AGENT1.pdf]]). Code: `scripts/rl/ps_agent/` (space, pipeline_env, truth, train, evalc, report). Data: `results/pktsched/agent1/` (truth_*.csv.gz, train_*.csv, compare.json/csv, ppo_* policies, pilot/).

## The question (professor, 9 Oct)
Let an agent set **every stage** of the pipeline for one fixed traffic model and see whether it reaches the configuration our sweeps found.

## What was done
- **Exhaustive ground truth.** All **5 280** configurations the pipeline can take (8 queue/dispatch setups × 3 inner rules × 5 outer rules × 3 orders × 4 drop policies × 4 bucket placements, minus the inner rule for 1 queue per class) were run in the v3 simulator on the v3 test seeds 1–10 for **8 traffic models**: gaming 0.7 / 0.9 / 1.1 of the link, one gaming flow at 2× / 4× its guarantee, and the gaming-heavy, best-effort-heavy and voice-heavy mixes at total 1.1. 422 400 simulator runs; ranking by the v3 rule (gate, then voice + gaming misses, best-effort delivered rate as tie-break).
- **Agent.** PPO (stable-baselines3), multi-discrete policy over the six stages, reward = the v3 rule as a number (−misses, −20 on a gate failure, +0.4 × best-effort delivered fraction), trained on fresh seeds 11–40, 100 updates × 64 runs = 6 400 runs per training run, **5 training seeds per traffic model** (40 runs) + 2 sensitivity runs with a larger entropy bonus. Convergence judged afterwards by the **quality** of the greedy pick on the truth seeds (last 25 picks on one plateau), optimality by equivalence to the exhaustive optimum under the v3 rule.
- **Comparison** of agent pick, exhaustive optimum and the v3 sweep's winner on the same ten seeds, paired, 95 % intervals.

## Result (one line per traffic model; full names in the report)
| traffic model | exhaustive optimum (misses %) | agent: 5 seeds | agent = optimum? | agent = sweep winner? |
|---|---|---|---|---|
| gaming 0.7 | WFQ-GBR, 1 queue per class (0.00); 1 241 configurations tie | all converge, misses 0.00 | 5 of 5 | 5 of 5 |
| gaming 0.9 | **EDF across classes + CoDel + 4 queues per class, per-packet round robin, oldest head of line (2.59)**; only 4 configurations tie | all converge to **a class token bucket at Σ GFBR** (6.17 in every seed) | 0 of 5 (+3.58 ± 0.52 pp) | 5 of 5 (sweep winner is +3.10 ± 0.61 above the optimum too) |
| gaming 1.1 | **EDF across classes + drop-late + 1 queue per flow (16.30)**; 2 tie | 4 of 5 converge to a class bucket (18.21); 1 seed picks a whole-link bucket under WFQ-PDB that **fails the voice gate on 1 of 10 seeds** | 0 of 5 (+1.91 ± 0.16) | 4 of 5 |
| one flow at 2× | per-flow queues + per-flow bucket, strict priority (0.00) | all converge, 0.00 | 5 of 5 | 5 of 5 |
| one flow at 4× | same family (0.00) | all converge, ≤ 0.01 | 5 of 5 | 5 of 5 |
| gaming-heavy / best-effort-heavy / voice-heavy mix | forced (0.00; hundreds to thousands tie) | all converge, 0.00 | 15 of 15 | 15 of 15 |

- **39 of 40 runs converged**; 30 of 40 picks are equivalent to the exhaustive optimum; 39 of 40 are equivalent to the v3 sweep's winner; 1 of 40 fails the v3 gate on the test seeds.
- **The agent reproduces the human sweep from scratch** (6 400 runs per model) and finds the same load-dependent rule.
- **Where the configuration matters (gaming 0.9 and 1.1) the exhaustive optimum is a narrow interaction niche** (EDF across classes kept safe for voice by an early-drop policy) that neither the one-factor-at-a-time sweep nor the agent found. The agent's policy ends with probability 0.000 on EDF across classes and on CoDel: EDF without the right drop policy fails the voice gate on most early samples, so its probability collapses before the combination is tried. A larger entropy bonus (0.03) did not change that.
- **The agent's plateau is a policy insight of its own:** a per-class token bucket at the class's total guarantee turns delay misses into deterministic policer drops (exactly the share above the guarantee) and always passes the gate; strict priority and WFQ-GBR then tie.

## Choices nobody asked for (flagged in the report too)
Simulator as environment (not testbed); WFQ weights = the three v3 mappings (same action set as the sweep); fail penalty 20 pp and tie-break 0.4; fixed budget of 100 updates after a pilot showed early-stopping on pick identity flips among equals (pilot logs kept); learning rate 1e-3 after a 3e-4 pilot was too slow; the 8 traffic models; convergence judged by pick quality on the truth seeds.

## Not done / next
- Testbed confirmation of the agent picks (needs a short plan first; 2–3 reps).
- Phase 2 (changing mix, with and without the T5 mask) should start from the plateau configurations, not from the EDF niche whose voice safety hangs on one drop policy.
- The niche optimum at 0.9 / 1.1 deserves a testbed check before anyone quotes it: it is a simulator result.
