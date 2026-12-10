# Oracle match at equal memory budget

Source: results/csv/oracle_match_by_memory.csv, config 1c661c53cda3, script scripts/rl/pl_analyze.py. For each memory budget (total class buffer relative to the standard class buffer: 1x, 2x, 3x, n x) the oracle is recomputed over the designs with that budget only.

## memory budget 1x

| design | ALL | ALL feasible | ALL infeasible |
|---|---|---|---|
| ADM-0|Q1|O-SP | 79.0 | 91.3 | 28.2 |
| ADM-0|Q2/split|O-SP | 78.0 | 85.7 | 46.2 |
| ADM-0|K3/split|O-SP | 75.0 | 88.2 | 20.5 |
| ADM-0|Q1|O-SPF | 75.0 | 91.9 | 5.1 |
| ADM-0|Q1|O-SP-G | 73.5 | 90.7 | 2.6 |
| ADM-0|Q2/split|O-SPF | 71.5 | 87.0 | 7.7 |
| ADM-0|Q1|O-WFQ-D | 40.0 | 49.1 | 2.6 |
| ADM-0|Q2/split|O-WFQ-D | 38.5 | 47.2 | 2.6 |

## memory budget 2x

| design | ALL | ALL feasible | ALL infeasible |
|---|---|---|---|
| ADM-0|Q1/x2|O-SP | 92.5 | 98.1 | 69.2 |
| ADM-0|Q2/x2|O-SP | 89.5 | 88.2 | 94.9 |

## memory budget 3x

| design | ALL | ALL feasible | ALL infeasible |
|---|---|---|---|
| ADM-0|K3/full|O-SP | 100.0 | 100.0 | 100.0 |
| ADM-2P@1|K3/full|O-SP | 32.5 | 26.7 | 56.4 |

## memory budget n x

| design | ALL | ALL feasible | ALL infeasible |
|---|---|---|---|
| ADM-0|Q1/scaled|O-SP | 91.5 | 96.9 | 69.2 |
| ADM-0|Q2/full|O-SP | 82.5 | 80.1 | 92.3 |
| ADM-2P@1|Q2/full|O-SP | 32.5 | 26.7 | 56.4 |
| ADM-2P@1|Q1/scaled|O-SP | 32.0 | 26.1 | 56.4 |

