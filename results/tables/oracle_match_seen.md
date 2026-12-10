# Oracle match rate per traffic model (% of scenarios in which the design matches the oracle)

Source: results/csv/oracle_match.csv, config 6f0d91c060bb, script scripts/rl/pl_analyze.py. Oracle over the 35 spec designs (legacy design evaluated against it, not a candidate); epsilon = 2 pp worst-flow SLA; match = in the epsilon set and best-effort within max(1 pp, 5 % of the oracle's value) of the oracle's. Columns 'ALL feasible' / 'ALL infeasible' split scenarios by whether the mean voice + gaming demand fits the link (gbr_load <= 1). In infeasible scenarios no design can meet every SLA; the same lexicographic rule is applied and then only ranks degrees of failure, so match rates there say little about SLA quality (see the delivered/entitled columns of per_model_designs).

| design | ALL | ALL feasible | ALL infeasible | balanced, bursty | balanced, smooth | best-effort heavy hitter | best-effort-heavy, downloads | best-effort-heavy, streaming | gaming heavy hitter | gaming-heavy, bursty | gaming-heavy, smooth | light load, bursty | voice-heavy |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ADM-0|Q1/x2|O-SP | 71 | 82 | 26 | 60 | 85 | 100 | 100 | 55 | 80 | 15 | 35 | 80 | 100 |
| ADM-0|Q1/scaled|O-SP | 71 | 81 | 28 | 80 | 85 | 100 | 100 | 100 | 80 | 15 | 35 | 75 | 40 |
| LEGACY-OVF@0.5|Q1|O-SP | 66 | 76 | 23 | 70 | 85 | 100 | 100 | 100 | 55 | 0 | 35 | 75 | 40 |
| ADM-0|Q2/x2|O-SP | 64 | 68 | 44 | 50 | 85 | 100 | 100 | 25 | 70 | 30 | 35 | 45 | 95 |
| ADM-0|Q2/full|O-SP | 60 | 66 | 33 | 65 | 85 | 100 | 100 | 45 | 60 | 40 | 35 | 30 | 35 |
| ADM-0|K3/full|O-SP | 53 | 61 | 18 | 45 | 80 | 100 | 100 | 45 | 60 | 15 | 20 | 30 | 35 |
| ADM-0|Q1|O-SP | 50 | 57 | 23 | 25 | 85 | 100 | 100 | 40 | 60 | 0 | 35 | 20 | 35 |
| ADM-0|Q2/split|O-SP | 48 | 52 | 33 | 30 | 85 | 100 | 100 | 25 | 45 | 20 | 35 | 10 | 35 |
| ADM-0|Q1|O-SPF | 48 | 60 | 3 | 25 | 95 | 100 | 100 | 40 | 60 | 0 | 10 | 20 | 35 |
| ADM-0|K3/split|O-SP | 46 | 53 | 15 | 25 | 80 | 100 | 100 | 30 | 50 | 10 | 20 | 10 | 35 |
| ADM-0|Q1|O-SP-G | 46 | 57 | 0 | 25 | 80 | 100 | 100 | 40 | 55 | 0 | 0 | 20 | 35 |
| ADM-0|Q2/split|O-SPF | 44 | 55 | 3 | 25 | 95 | 100 | 100 | 25 | 40 | 5 | 10 | 10 | 35 |
| ADM-0|Q1|O-WFQ-D | 32 | 40 | 0 | 0 | 80 | 45 | 100 | 25 | 55 | 0 | 0 | 0 | 15 |
| ADM-0|Q2/split|O-WFQ-D | 30 | 37 | 0 | 0 | 80 | 45 | 100 | 15 | 40 | 0 | 0 | 0 | 15 |
| ADM-2P@1|Q2/full|O-SP | 24 | 24 | 23 | 5 | 85 | 20 | 55 | 0 | 0 | 5 | 35 | 0 | 30 |
| ADM-2P@1|Q2/split|O-SP | 24 | 24 | 23 | 5 | 85 | 20 | 55 | 0 | 0 | 5 | 35 | 0 | 30 |
| ADM-2P@1|Q2/split|O-SPF | 23 | 23 | 23 | 0 | 85 | 20 | 55 | 0 | 0 | 5 | 35 | 0 | 30 |
| ADM-2P@1|Q1|O-SPF | 22 | 23 | 21 | 0 | 85 | 20 | 55 | 0 | 0 | 0 | 35 | 0 | 30 |
| ADM-2P@1|Q1|O-SP | 22 | 23 | 21 | 0 | 85 | 20 | 55 | 0 | 0 | 0 | 35 | 0 | 30 |
| ADM-2P@1|Q1/scaled|O-SP | 22 | 23 | 21 | 0 | 85 | 20 | 55 | 0 | 0 | 0 | 35 | 0 | 30 |
| ADM-2P@1|Q2/split|O-FIFO | 22 | 21 | 23 | 0 | 85 | 20 | 55 | 0 | 0 | 5 | 35 | 0 | 15 |
| ADM-2P@1|K3/full|O-SP | 21 | 23 | 13 | 0 | 80 | 20 | 55 | 0 | 0 | 5 | 20 | 0 | 30 |
| ADM-2P@1|K3/split|O-SP | 21 | 23 | 13 | 0 | 80 | 20 | 55 | 0 | 0 | 5 | 20 | 0 | 30 |
| ADM-2P@1|Q1|O-SP-G | 18 | 23 | 0 | 0 | 80 | 20 | 55 | 0 | 0 | 0 | 0 | 0 | 30 |
| ADM-2P@1|Q1|O-FIFO | 17 | 21 | 0 | 0 | 80 | 20 | 55 | 0 | 0 | 0 | 0 | 0 | 15 |
| ADM-0|Q2/split|O-FIFO | 10 | 4 | 36 | 0 | 0 | 20 | 5 | 0 | 10 | 15 | 55 | 0 | 0 |
| ADM-0|Q1|O-WFQ-g1.5 | 2 | 3 | 0 | 5 | 0 | 0 | 0 | 0 | 10 | 0 | 0 | 5 | 5 |
| ADM-0|Q1|O-WFQ | 2 | 3 | 0 | 5 | 0 | 0 | 0 | 0 | 10 | 0 | 0 | 5 | 5 |
| ADM-2P@1|Q1|O-WFQ | 2 | 2 | 0 | 0 | 0 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| ADM-0|Q2/split|O-WRR | 2 | 2 | 0 | 5 | 0 | 0 | 0 | 0 | 10 | 0 | 0 | 0 | 5 |
| ADM-0|Q1|O-WRR | 2 | 3 | 0 | 5 | 0 | 0 | 0 | 0 | 10 | 0 | 0 | 5 | 5 |
| ADM-0|Q2/split|O-WFQ | 2 | 2 | 0 | 5 | 0 | 0 | 0 | 0 | 10 | 0 | 0 | 0 | 5 |
| ADM-2P@1|Q2/split|O-WFQ | 2 | 2 | 0 | 0 | 0 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| ADM-2P@1|Q1|O-WRR | 2 | 2 | 0 | 0 | 0 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| ADM-2P@1|Q2/split|O-WRR | 2 | 2 | 0 | 0 | 0 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| ADM-0|Q1|O-FIFO | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 10 | 0 | 0 | 0 | 0 |
