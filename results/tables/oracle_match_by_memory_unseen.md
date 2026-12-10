# Oracle match at equal memory budget

Source: results/csv/oracle_match_by_memory_unseen.csv, config 63782162b697, script scripts/rl/pl_analyze.py. For each memory budget (total class buffer relative to the standard class buffer: 1x, 2x, 3x, n x) the oracle is recomputed over the designs with that budget only.

## memory budget 1x

| design | ALL | ALL feasible | ALL infeasible |
|---|---|---|---|
| ADM-0|Q1|O-SP | 78.0 | 90.7 | 25.6 |
| ADM-0|Q2/split|O-SP | 75.5 | 82.6 | 46.2 |
| ADM-0|Q1|O-SP-G | 72.5 | 90.1 | 0.0 |
| ADM-0|Q1|O-SPF | 72.5 | 89.4 | 2.6 |
| ADM-0|K3/split|O-SP | 71.5 | 83.9 | 20.5 |
| ADM-0|Q2/split|O-SPF | 67.5 | 83.2 | 2.6 |
| ADM-0|Q1|O-WFQ-D | 37.5 | 46.6 | 0.0 |
| ADM-0|Q2/split|O-WFQ-D | 35.5 | 42.9 | 5.1 |

## memory budget 2x

| design | ALL | ALL feasible | ALL infeasible |
|---|---|---|---|
| ADM-0|Q1/x2|O-SP | 91.5 | 97.5 | 66.7 |
| ADM-0|Q2/x2|O-SP | 86.5 | 84.5 | 94.9 |

## memory budget 3x

| design | ALL | ALL feasible | ALL infeasible |
|---|---|---|---|
| ADM-0|K3/full|O-SP | 100.0 | 100.0 | 100.0 |
| ADM-2P@1|K3/full|O-SP | 12.0 | 1.2 | 56.4 |

## memory budget n x

| design | ALL | ALL feasible | ALL infeasible |
|---|---|---|---|
| ADM-0|Q1/scaled|O-SP | 91.0 | 96.3 | 69.2 |
| ADM-0|Q2/full|O-SP | 70.5 | 65.2 | 92.3 |
| ADM-2P@1|Q2/full|O-SP | 12.0 | 1.2 | 56.4 |
| ADM-2P@1|Q1/scaled|O-SP | 11.5 | 0.6 | 56.4 |

