# Overnight 18 Oct 2026: summary and handoff (final, written 20:00 Africa/Cairo; all tasks T0 to T7 done; machine idle)

## Verdict (gates computed mechanically; core20 profile, lambda = 20, 12 cells x 10 seeds, 528 setups; nothing UNVALIDATED)
1. T1 regression PASS: best single safe +0.75 / 2.04 / 0.51 / 0.14 / 0.00, 7 Oct setting +13.56, agent +0.20 (all within 0.1 pp of the brief).
2. G1 adaptation pays: best single safe gaming gap over the 6 hard cells +2.40 pp (threshold 0.5): PASS. Overload +5.78, one near-capacity cell +2.28, light 0.00.
3. G2 learning has room: nearest-neighbour lookup +1.15 pp gaming / +0.85 score over the hard cells: PASS. Closed-form rule: gaming gap -0.63 pp (FAIL on the literal criterion) but SLA score gap +1.14 pp (PASS): the rule starves best effort in 20 of its 60 hard-cell runs. G2 = PASS on the SLA score, FAIL on gaming pp (DECISIONS 20).
4. G3 UPF internals matter: PCF-reach strict gap in the 4 near-capacity cells +6.72 pp gaming / +8.86 score (generous set identical): the UPF angle STANDS. Overload +49.6 pp. Across lambda 0 / 5 / 20 / 100: 7.4 / 7.3 / 6.7 / 13.7 pp.
5. G4 agent beats the rule: UPF unmasked agent +0.66 ± 0.84 pp gaming over the hard cells vs rule -0.63: FAIL on gaming pp; on the SLA score 0.54 ± 0.70 vs rule 1.14: PASS. The agent beats the best single safe setup (2.40 / 2.10) and the lookup (1.15 / 0.85) on both metrics; 3 of 5 training seeds reach the oracle exactly in the hard cells, 2 seeds lose 1.3 and 2.0 pp in overload.
6. G5 mask cuts violating training picks: FAIL. The masked agent's raw picks violate the bound in 739k of 1.54M training steps (unmasked: 33k) because the projection rewards the projected pick, so the policy never learns to avoid the mask; its executed picks never violate the bound. Deployed, no agent's pick violates the voice SLA (0 of 120 per agent).
7. Price of the 20 ms mask: masked agent +1.22 ± 0.01 pp gaming (score 0.92) over the hard cells vs unmasked +0.66 ± 0.84 (0.54); the mask forbids guaranteed-rate WFQ (voice bound 20 to 33 ms, loose) in 11 of 12 cells, so the masked agent cannot reach the oracle near 0.93 of the link; it is far more stable across seeds. Deployment override rate 0.52 (masked agent's raw picks) and 0.10 (unmasked agent's picks the mask would change).
8. PCF-reach agent (8 setups): +19.1 pp over the hard cells, +7.2 near capacity, +43.0 overload: the learner cannot buy back what the action set lacks (the drop rule and the class policer).
9. Steps to settle after a traffic jump (controller emulation, 132 cell pairs x 10 seeds): 2.0 to 2.1 decisions for every agent (the two-in-a-row minimum), max 4, none unsettled: the measured-style state at 10 s already gives the final pick.
10. Plateau (50-update moving average within 0.1 pp of its final value): unmasked 2230 ± 533 updates (1.14M picks), masked 647 ± 1079, PCF-reach 2985 ± 11 (its reward keeps fluctuating at -12 because the regret depends on the drawn mix); the 0.1 pp tolerance is tight next to the mix-sampling noise.
11. Oracle: drop late in 12 of 12 cells (best drop-when-full setup +0.25 near capacity, +10.7 overload); strict priority below about 0.92 of the link, guaranteed-rate WFQ above; Eq. 3's 0.95 boundary predicts 3 of 5 decisive cells (7 ties), the two misses at 0.926 and 0.931.
12. Side test (one flow at 2x / 4x in the near-capacity cell): oracle = strict priority, a queue per flow, drop late, bucket per flow (0.42 / 0.39 % compliant late-or-lost); the grid's best single safe setup +8.4 / +10.9 pp, bucket per class +11.3 / +14.7, PCF-reach +5.7 / +4.1; per-flow queues without any bucket within 0.37 / 0.11 pp.
13. Lambda sweep: lambda 0 makes strict priority the oracle everywhere (best effort unprotected); 5 adds per-flow buckets in overload; 20 and 100 pick guaranteed-rate WFQ above 0.92. Best-single-safe overload gap +0.01 / -1.36 / +5.78 / +2.34 at lambda 0 / 5 / 20 / 100.
14. Baselines: strict priority 0 voice violations, 24 best-effort starvations of 120; shared queue 61 voice violations, 43.8 % gaming late-or-lost; the 7 Oct one-setting-for-all +27.4 pp (drop when full on a 50 ms buffer under a 20 ms budget).
15. Which paper: C1 (adaptation pays) and C3 (UPF internals) stand on this grid; C2 stands against the best fixed setup and the lookup, and against the rule only on the SLA score; C4 does not stand with a projection mask (the mask costs 0.6 pp and saves nothing at deployment). Nothing touched the testbed; testbed numbers are not cited anywhere.

## Gap table (results/grid_sweep/gap_table.md; gaming pp above the oracle / SLA score gap / voice violations / best-effort starvations; agents: mean over 5 training seeds, measured-style states)
| policy | light (6) | near capacity (4) | overload (2) | average (12) | hard cells (6) |
|---|---|---|---|---|---|
| oracle (best setup per cell) | +0.00 / 0.00 / 0 / 0 | +0.00 / 0.00 / 0 / 0 | +0.00 / 0.00 / 0 / 10 | +0.00 / 0.00 / 0 / 10 | +0.00 / 0.00 / 0 / 10 |
| best single safe setup (WFQ delay-budget, 4 queues per class JSQB-flow, oldest head of line, drop late, no bucket) | +0.00 / 0.00 / 0 / 0 | +0.71 / 0.71 / 0 / 0 | +5.78 / 4.89 / 0 / 0 | +1.20 / 1.05 / 0 / 0 | +2.40 / 2.10 / 0 / 0 |
| PCF-reach strict (best of 4 per cell) | +0.00 / 0.00 / 0 / 0 | +6.72 / 8.86 / 0 / 8 | +49.61 / 52.08 / 0 / 15 | +10.51 / 11.63 / 0 / 23 | +21.01 / 23.27 / 0 / 23 |
| PCF-reach generous (best of 8 per cell) | same as strict | same | same | same | same |
| nearest-neighbour lookup (K = 3 training mixes) | +0.00 / 0.00 / 0 / 1 | +0.00 / 0.00 / 0 / 0 | +3.45 / 2.55 / 0 / 0 | +0.57 / 0.43 / 0 / 1 | +1.15 / 0.85 / 0 / 0 |
| closed-form rule | +0.37 / 0.38 / 0 / 1 | -0.38 / 1.38 / 0 / 6 | -1.14 / 0.66 / 0 / 14 | -0.13 / 0.76 / 0 / 21 | -0.63 / 1.14 / 0 / 20 |
| strict priority (vendor default) | +0.00 / 0.34 / 0 / 2 | +7.69 / 10.02 / 0 / 8 | +43.84 / 55.93 / 0 / 15 | +9.87 / 12.83 / 0 / 25 | +19.74 / 25.33 / 0 / 23 |
| shared queue (no scheduler) | +12.36 / 29.36 / 10 / 2 | +61.64 / 139.14 / 31 / 0 | +92.95 / 192.06 / 20 / 0 | +42.22 / 93.07 / 61 / 2 | +72.08 / 156.78 / 51 / 0 |
| 7 Oct one-setting-for-all | +8.82 / 8.82 / 0 / 0 | +39.81 / 39.81 / 0 / 0 | +58.50 / 58.52 / 0 / 10 | +27.43 / 27.43 / 0 / 10 | +46.04 / 46.04 / 0 / 10 |
| UPF agent, unmasked (528) | +0.00 / – / 0 / – | +0.04 / – / 0 / – | +1.88 / – / 0 / – | +0.33 / 0.27 / 0 / – | +0.66 / 0.54 / 0 / – |
| UPF agent, SLA-masked (528) | +0.00 / – / 0 / – | +0.10 / – / 0 / – | +3.45 / – / 0 / – | +0.61 / 0.46 / 0 / – | +1.22 / 0.92 / 0 / – |
| PCF-reach agent (8) | +0.00 / – / 0 / – | +7.17 / – / 0 / – | +42.95 / – / 0 / – | +9.55 / 12.24 / 0 / – | +19.09 / 24.48 / 0 / – |

Oracle gaming late-or-lost: light 0.00 %, near capacity 1.13 %, overload 6.91 %. Agent rows: results/grid_sweep/agent_comparison.md (per-seed score gaps in agents_eval.json; starvation counts there are relative to the oracle: 10 of 120 deployed picks for both UPF agents, 30 for the PCF-reach agent).

## The three biggest problems
1. **The rule beats the oracle on gaming misses by starving best effort.** G2 and G4 are written in gaming pp while the SLA enforces the floor through lambda; both verdicts flip with the metric. Recommendation: define the gates on the SLA score (the brief's single source of truth), state the gaming numbers alongside.
2. **The projection mask does not teach the policy anything.** Raw picks of the masked agent violate the bound in 48 % of training steps (unmasked: 2 %), because a projected pick still earns the projected setup's reward; C4 as phrased (mask cuts violating picks, speeds convergence) does not hold with this implementation. A logit mask (MaskablePPO with a Discrete(528) action space) would be the fair test; sb3-contrib was not installed. Also the voice bound Eq. 6 with guaranteed-rate weights is loose (voice share 3 to 5 %), so the mask forbids the oracle's near-capacity setup; the mask's price is 0.6 pp over the hard cells.
3. **Two of five unmasked seeds lose 1.3 and 2.0 pp in overload** (the other three hit the oracle); with 5 seeds the agent's hard-cell mean carries ± 0.84 pp. Four grid cells also miss their target voice+gaming load by 3.6 to 8.7 % (whole calls and flows), and one "overload" cell is at 0.931 achieved.

## Decisions made
overnight/DECISIONS.md, 20 items. The ones that change numbers: regimes by target load (8), floor = min(5 % of the link, offered best effort) (18), mask as projection (13), PCF-reach sets (11), rule on achieved load (17), T5/T6 run despite the literal G2 (20).

## Questions for Aly and Tony
1. Gates on gaming pp or on the SLA score? (Changes G2 and G4.)
2. Should the mask be re-done as a logit mask (install sb3-contrib, Discrete(528) actions) before the paper claims anything about C4?
3. Keep the per-flow bucket at exactly the GFBR in the closed-form rule? It costs 0.3 to 0.4 pp of gaming at light load.
4. Is the vendor default (1 queue per class, 50 ms gaming buffer, drop when full) the right PCF-reach baseline under a 20 ms budget?
5. The 7 Oct one-setting-for-all is +27 pp on this grid: say so in the paper or drop it?
6. More training seeds (the unmasked agent's overload result depends on the seed) and more grid seeds before the paper?

## What ran, when (all simulator; machine free at the end; nothing left running)
T0 18:15-18:45; T1 PASS 18:20; T2 18:25; T3 sweep 18:26-18:51 (63 480 runs) + analysis; T4 sweep 18:53-19:49 (126 960 runs); side test 19:00-19:30 (10 580 runs); T5 15 trainings 19:50-19:55 (about 7 min each, parallel); T6 19:56-19:59; T7 skeleton written from 18:40 and filled as results landed (paper/main.pdf, 5 pages). Branch overnight-2026-10-18, one commit per task; working tree clean except pre-existing modified and untracked files that are not part of tonight's work (NWDAF, dockerfiles, open5gs, mongo-tools, roles.json, the UPF memory logger's upf_mem.log, which a 14 Oct process still appends to). Index of outputs: overnight/FILES.md.
