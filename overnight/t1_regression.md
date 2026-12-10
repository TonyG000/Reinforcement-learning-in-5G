# T1 regression: legacy profile, legacy score, old 12 test mixes, seeds 1-10

Table `results/pktsched/phase2b/eval_exhaustive.csv.gz`; 528 setups; oracle = best (gate, misses, best-effort) per mix.
Best single safe configuration found: `1pf|OHOL|WFQ-pdb|FIFO|late|none`.

| policy | all 12 mixes | light | near capacity | overload | heavy flow | target (brief) |
|---|---|---|---|---|---|---|
| best single safe | 0.75 | 0.00 | 2.04 | 0.51 | 0.14 | {'all': 0.75, 'light': 0.0, 'near': 2.04, 'over': 0.5, 'heavy': 0.1} MATCH |
| 7 Oct one setting | 13.56 | 27.24 | 6.28 | 0.12 | 0.67 | {'all': 13.6} MATCH |
| agent (5 shielded seeds, live-style mean; per-type columns = seed 0 exact picks) | 0.20 | 0.00 | 0.26 | 0.05 | 0.00 | {'all': 0.2} MATCH |
| agent seed 0, exact picks, all 12 mixes | 0.09 | | | | | (14 Oct phase2d_eval 'exact descriptor' 0.09) |
| agent live-style per seed | 0.14, 0.15, 0.37, 0.14, 0.19 | | | | | (14 Oct phase2d_eval live-style 0.14, 0.15, 0.38, 0.14, 0.19) |

Legacy-score identity check: 0 of 6336 (mix, setup) means differ from the 14 Oct formula.

**Verdict: PASS** (every number within 0.1 pp of the brief's targets).
