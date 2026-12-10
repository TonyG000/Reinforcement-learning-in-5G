---
tags: [packet-scheduler, rl-agent, phase2, t5, shield, results]
date: 2026-10-13
---

# Agent phase 2 and the T5 shield — results, 13 Oct 2026

Related: [[Agent over the pipeline — phase 1 results]] · [[Theory T1–T4 — results]] · [[Plan 13 Oct 2026 — testbed, phase 2, T5, cost]] · [[HANDOFF_13OCT.pdf]]
Code: `scripts/rl/ps_agent/phase2.py`, `phase2_eval.py`; `scripts/rl/ps_theory/t5.py`, `t5_sample.py`. Data: `results/pktsched/phase2/` (phase2_results.json, eval_candidates.csv.gz, figures/), `results/pktsched/theory/t5_validation.json`, `t5_phase2_sample.json`. Theory report with the T5 section: `results/pktsched/theory/REPORT_THEORY.pdf`.

## T5 shield (from T1)
Guarantees both gate conditions for conforming voice traffic: voice within 100 ms with no policing loss, and best-effort at least 5 % in every 0.5 s window. Checks: strict priority or WFQ only (EDF across classes has no latency-rate bound); voice's T1 bound at most 100 ms; no whole-link bucket; best-effort's 5 % (WFQ weight, or under strict priority policed higher classes with σ_H ≤ 0.5 s × (0.95 C − ρ_H)). The shield maps an unsafe action to the nearest safe one, and every result is checked.
- **Validation:** 0 of 200640 runs under shield-safe configurations fail the gate (all exhaustive phase-1 runs). On phase-2 mixes, 0 of 960 shielded runs fail; unshielded, the same configurations fail 97 times, all of them among the ones the shield flagged.
- **Two errors caught by the validation before use:** v1 lacked the burst term (3 304 failing runs, best-effort starved by deep per-flow buckets under strict priority); v2 had an unchecked fallback (8 of 240 sampled runs failed where guarantees exceed the link).
- **Price of safety:** +3.10 ± 0.61 pp at gaming 0.9 and +1.64 ± 0.12 at 1.1 (the EDF niche is excluded); about 0 elsewhere.

## Phase 2: changing mix
**Setup.** 20 Mbit/s link, total offered 1.1 of the link, mix shifting (calls 4–32, gaming flows 2–8, gaming load 0.2–1.0, sometimes one flow at 2× / 4×). PPO observes the 8-number traffic descriptor. Trained on 48 random mixes, seeds 11–40, 300 updates × 40 runs, 3 seeds × with and without the shield. Tested on a 12-epoch trajectory not in the pool, seeds 1–10, each epoch simulated separately (no switching transient). The oracle is the best of 221 candidates per epoch; an exhaustive check on two epochs is in the handoff.

| policy | mean voice + gaming misses % | − oracle, pp (95 %, 120 paired epoch-seeds) | gate failures | best-effort Mbit/s |
|---|---|---|---|---|
| baseline | 2.13 | -0.03 ± 0.62 | 36 of 120 | 5.08 |
| v3 one-setting-for-all | 13.43 | +11.27 ± 3.76 | 9 of 120 | 5.66 |
| best single configuration in hindsight | 3.34 | +1.19 ± 0.36 | 0 of 120 | 5.72 |
| best candidate per epoch (oracle) | 2.16 | +0.00 ± 0.00 | 0 of 120 | 5.56 |
| best safe candidate per epoch (oracle + shield) | 2.77 | +0.62 ± 0.19 | 0 of 120 | 5.72 |
| agent s0 | 3.35 | +1.19 ± 0.37 | 0 of 120 | 5.71 |
| agent s1 | 3.35 | +1.19 ± 0.37 | 0 of 120 | 5.71 |
| agent s2 | 3.45 | +1.29 ± 0.40 | 0 of 120 | 5.72 |
| agent+shield s0 | 3.34 | +1.19 ± 0.36 | 0 of 120 | 5.72 |
| agent+shield s1 | 3.53 | +1.37 ± 0.40 | 0 of 120 | 5.72 |
| agent+shield s2 | 4.01 | +1.85 ± 0.51 | 0 of 120 | 5.73 |

- **The v3 one-setting-for-all does not carry over to other mixes:** 13.43 % mean misses, up to 65 % on voice-heavy epochs, and 9 gate failures.
- **The baseline fails the gate 36 times** (best-effort starved in 6 of 12 epochs).
- **The agents learned the best single configuration rather than adapting.** 5 of 6 pick one configuration for all 12 epochs: per-flow or 4 queues per class, WFQ with delay-budget weights, drop-late, no bucket. The best single configuration in hindsight is the same family (weighted fair queueing, weights from delay budgets; 1 queue per flow, inner rule oldest head of line; arrival order; drop packets already past their deadline; no token bucket) at 3.34 %; agents score 3.34–3.53 % (one shielded seed 4.01 %), with 0 gate failures.
- **Value of adapting on this trajectory:** oracle 2.16 % against best fixed 3.34 %, 1.19 ± 0.36 pp; restricted to safe configurations, 0.57 pp. The agents did not capture it within 12 000 training runs each.
- **Safety while learning:** unshielded 509 of 36 000 training runs failed the gate; shielded 0 of 36 000. At test time the shield never had to intervene (the shielded agents learned to propose safe configurations).

## Not modelled / next
Switching transients (the switching bound); adaptation with a richer observation or longer training; phase 2 on the testbed (needs 32 UEs with both QoS flows, 18 available).
