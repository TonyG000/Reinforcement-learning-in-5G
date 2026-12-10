# Oracle match rate per traffic model (% of scenarios in which the design matches the oracle)

Source: results/csv/oracle_match.csv, config 63782162b697, script scripts/rl/pl_analyze.py. Oracle over the 35 spec designs (legacy design evaluated against it, not a candidate); epsilon = 2 pp worst-flow SLA; match = in the epsilon set and best-effort within max(1 pp, 5 % of the oracle's value) of the oracle's. Columns 'ALL feasible' / 'ALL infeasible' split scenarios by whether the mean voice + gaming demand fits the link (gbr_load <= 1). In infeasible scenarios no design can meet every SLA; the same lexicographic rule is applied and then only ranks degrees of failure, so match rates there say little about SLA quality (see the delivered/entitled columns of per_model_designs).

| design | ALL | ALL feasible | ALL infeasible | balanced, bursty | balanced, smooth | best-effort heavy hitter | best-effort-heavy, downloads | best-effort-heavy, streaming | gaming heavy hitter | gaming-heavy, bursty | gaming-heavy, smooth | light load, bursty | voice-heavy |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ADM-0|Q1/scaled|O-SP | 65 | 75 | 23 | 80 | 80 | 100 | 100 | 100 | 70 | 5 | 35 | 75 | 5 |
| ADM-0|Q1/x2|O-SP | 64 | 73 | 23 | 70 | 75 | 60 | 65 | 60 | 80 | 10 | 35 | 85 | 95 |
| LEGACY-OVF@0.5|Q1|O-SP | 62 | 71 | 21 | 75 | 70 | 100 | 100 | 100 | 45 | 0 | 35 | 85 | 5 |
| ADM-0|Q2/full|O-SP | 42 | 45 | 33 | 45 | 50 | 40 | 60 | 60 | 50 | 40 | 35 | 40 | 5 |
| ADM-0|Q2/x2|O-SP | 36 | 35 | 41 | 30 | 35 | 0 | 10 | 15 | 55 | 35 | 35 | 50 | 95 |
| ADM-0|K3/full|O-SP | 32 | 36 | 15 | 25 | 45 | 30 | 45 | 50 | 50 | 15 | 20 | 35 | 5 |
| ADM-0|Q1|O-SP | 16 | 16 | 21 | 20 | 20 | 10 | 15 | 30 | 30 | 0 | 35 | 5 | 0 |
| ADM-0|Q1|O-SPF | 15 | 18 | 3 | 20 | 30 | 10 | 15 | 30 | 30 | 0 | 10 | 5 | 0 |
| ADM-0|Q1|O-SP-G | 12 | 16 | 0 | 20 | 15 | 10 | 15 | 30 | 30 | 0 | 0 | 5 | 0 |
| ADM-0|Q2/split|O-FIFO | 10 | 2 | 41 | 5 | 5 | 0 | 0 | 0 | 5 | 15 | 55 | 0 | 10 |
| ADM-0|Q2/split|O-SP | 8 | 2 | 31 | 10 | 5 | 0 | 5 | 5 | 0 | 20 | 35 | 0 | 0 |
| ADM-0|K3/split|O-SP | 6 | 4 | 13 | 10 | 5 | 0 | 10 | 5 | 0 | 10 | 20 | 0 | 0 |
| ADM-0|Q1|O-WFQ-D | 6 | 8 | 0 | 0 | 15 | 0 | 15 | 10 | 25 | 0 | 0 | 0 | 0 |
| ADM-2P@1|Q2/split|O-SP | 5 | 1 | 23 | 5 | 5 | 0 | 0 | 0 | 0 | 5 | 35 | 0 | 0 |
| ADM-0|Q2/split|O-SPF | 4 | 5 | 3 | 10 | 15 | 0 | 5 | 5 | 0 | 0 | 10 | 0 | 0 |
| ADM-2P@1|Q1|O-SPF | 4 | 0 | 21 | 0 | 5 | 0 | 0 | 0 | 0 | 0 | 35 | 0 | 0 |
| ADM-2P@1|Q1|O-SP | 4 | 0 | 21 | 0 | 5 | 0 | 0 | 0 | 0 | 0 | 35 | 0 | 0 |
| ADM-2P@1|Q1/scaled|O-SP | 4 | 0 | 21 | 0 | 5 | 0 | 0 | 0 | 0 | 0 | 35 | 0 | 0 |
| ADM-2P@1|Q2/split|O-FIFO | 4 | 0 | 23 | 0 | 5 | 0 | 0 | 0 | 0 | 5 | 35 | 0 | 0 |
| ADM-2P@1|Q2/full|O-SP | 4 | 0 | 23 | 0 | 5 | 0 | 0 | 0 | 0 | 5 | 35 | 0 | 0 |
| ADM-2P@1|Q2/split|O-SPF | 4 | 0 | 23 | 0 | 5 | 0 | 0 | 0 | 0 | 5 | 35 | 0 | 0 |
| ADM-2P@1|K3/full|O-SP | 2 | 0 | 13 | 0 | 0 | 0 | 0 | 0 | 0 | 5 | 20 | 0 | 0 |
| ADM-0|Q1|O-FIFO | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 5 | 0 | 0 | 10 |
| ADM-2P@1|K3/split|O-SP | 2 | 0 | 13 | 0 | 0 | 0 | 0 | 0 | 0 | 5 | 20 | 0 | 0 |
| ADM-0|Q2/split|O-WFQ-D | 1 | 1 | 3 | 5 | 0 | 0 | 5 | 0 | 0 | 0 | 0 | 0 | 0 |
| ADM-0|Q1|O-WFQ | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 5 |
| ADM-0|Q1|O-WFQ-g1.5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| ADM-0|Q1|O-WRR | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 5 |
| ADM-0|Q2/split|O-WRR | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 5 |
| ADM-0|Q2/split|O-WFQ | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 5 |
| ADM-2P@1|Q1|O-FIFO | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| ADM-2P@1|Q1|O-SP-G | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| ADM-2P@1|Q1|O-WFQ | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| ADM-2P@1|Q1|O-WRR | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| ADM-2P@1|Q2/split|O-WFQ | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| ADM-2P@1|Q2/split|O-WRR | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
