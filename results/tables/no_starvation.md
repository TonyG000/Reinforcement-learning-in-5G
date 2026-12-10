# S5.4 best fixed design when starvation is forbidden

Source: results/csv/starvation_by_design.csv, paired_S5_nostarvation.csv (config 1c661c53cda3), script scripts/rl/pl_analyze.py. A starved second = best-effort delivered < 10 % of its offered demand in that second.

- strict (0 starved seconds in every one of the 200 scenarios): **ADM-0|Q2/split|O-FIFO**
- relaxed (mean starved seconds <= 2 %): **ADM-0|Q2/split|O-SPF**
- unconstrained fixed winner (highest oracle match): **ADM-0|Q1/scaled|O-SP**

| design | scenarios with 0 starved seconds % | mean starved seconds % | mean worst-flow SLA % | mean best-effort % |
|---|---|---|---|---|
| ADM-0|Q1|O-FIFO | 100.0 | 0.0 | 14.6 | 69.2 |
| ADM-0|Q2/split|O-FIFO | 100.0 | 0.0 | 25.2 | 80.9 |
| ADM-0|Q1|O-WFQ | 91.5 | 1.8 | 15.6 | 59.3 |
| ADM-0|Q2/split|O-SPF | 91.5 | 1.6 | 80.2 | 53.0 |
| ADM-0|Q2/split|O-WFQ | 91.5 | 1.8 | 16.9 | 58.8 |
| ADM-0|Q1|O-WRR | 91.5 | 1.8 | 15.6 | 59.3 |
| ADM-0|Q1|O-SPF | 91.5 | 1.7 | 80.1 | 53.5 |
| ADM-0|Q2/split|O-WRR | 91.5 | 1.8 | 16.9 | 58.8 |
| ADM-0|Q1|O-WFQ-g1.5 | 90.0 | 2.6 | 15.3 | 54.6 |
| ADM-0|Q2/split|O-WFQ-D | 89.5 | 3.1 | 57.9 | 51.9 |
| ADM-0|Q1|O-WFQ-D | 89.0 | 3.3 | 57.0 | 52.3 |
| ADM-2P@1|Q2/split|O-FIFO | 74.5 | 23.9 | 77.8 | 32.3 |
| ADM-0|Q2/full|O-SP | 74.0 | 18.5 | 87.6 | 48.5 |
| ADM-0|K3/full|O-SP | 74.0 | 18.1 | 84.4 | 48.5 |
| ADM-0|K3/split|O-SP | 74.0 | 17.7 | 83.9 | 47.8 |
| ADM-0|Q1|O-SP | 74.0 | 17.9 | 85.9 | 48.2 |
| ADM-0|Q1/x2|O-SP | 74.0 | 18.1 | 86.5 | 50.1 |
| ADM-0|Q2/split|O-SP | 74.0 | 17.7 | 86.1 | 47.7 |
| ADM-0|Q1|O-SP-G | 74.0 | 18.0 | 81.3 | 48.2 |
| ADM-0|Q2/x2|O-SP | 74.0 | 17.9 | 86.6 | 49.4 |
| ADM-0|Q1/scaled|O-SP | 73.5 | 18.7 | 87.0 | 49.4 |
| ADM-2P@1|Q1|O-FIFO | 73.5 | 24.1 | 74.6 | 32.3 |
| ADM-2P@1|Q1|O-SPF | 73.0 | 24.1 | 85.4 | 32.2 |
| ADM-2P@1|Q2/split|O-SPF | 73.0 | 24.0 | 85.7 | 32.2 |
| ADM-2P@1|Q1|O-WRR | 73.0 | 24.1 | 54.2 | 32.3 |
| ADM-2P@1|Q1|O-WFQ | 73.0 | 24.1 | 54.2 | 32.3 |
| ADM-2P@1|Q2/split|O-WRR | 73.0 | 24.2 | 54.3 | 32.3 |
| ADM-2P@1|Q2/split|O-WFQ | 73.0 | 24.2 | 54.3 | 32.3 |
| ADM-2P@1|Q1|O-SP-G | 71.0 | 24.4 | 81.3 | 32.2 |
| ADM-2P@1|K3/split|O-SP | 71.0 | 24.4 | 83.9 | 32.2 |
| ADM-2P@1|Q1/scaled|O-SP | 71.0 | 24.5 | 87.0 | 32.2 |
| ADM-2P@1|K3/full|O-SP | 71.0 | 24.4 | 84.4 | 32.2 |
| ADM-2P@1|Q1|O-SP | 71.0 | 24.4 | 85.9 | 32.2 |
| ADM-2P@1|Q2/full|O-SP | 71.0 | 24.4 | 87.6 | 32.2 |
| ADM-2P@1|Q2/split|O-SP | 71.0 | 24.4 | 86.1 | 32.2 |

## Cost of ADM-0|Q2/split|O-FIFO vs ADM-0|Q1/scaled|O-SP, paired differences B - A, mean [95 % CI]

| traffic model | worst-flow SLA (pp) | best-effort (pp) | starvation (pp) |
|---|---|---|---|
| balanced, bursty | -79.1 [-89.3, -67.0] | 26.4 [13.1, 41.1] | -14.1 [-28.1, -2.8] |
| balanced, smooth | -100.0 [-100.0, -100.0] | 57.1 [46.9, 67.3] | -10.0 [-25.0, 0.0] |
| best-effort heavy hitter | -45.7 [-62.9, -27.6] | 1.9 [-0.3, 5.7] | 0.0 [0.0, 0.0] |
| best-effort-heavy, downloads | -62.2 [-81.8, -43.9] | 1.4 [0.2, 2.7] | 0.0 [0.0, 0.0] |
| best-effort-heavy, streaming | -29.9 [-36.7, -23.7] | -5.5 [-6.7, -4.3] | 0.0 [0.0, 0.0] |
| gaming heavy hitter | -75.4 [-88.4, -59.1] | 36.1 [25.3, 47.8] | -7.8 [-17.0, -1.1] |
| gaming-heavy, bursty | -18.8 [-30.4, -8.7] | 63.0 [54.0, 72.0] | -59.4 [-74.7, -45.4] |
| gaming-heavy, smooth | -45.0 [-65.0, -20.0] | 98.9 [96.9, 100.0] | -95.0 [-100.0, -85.0] |
| light load, bursty | -67.1 [-75.3, -57.7] | 13.6 [5.5, 22.7] | -1.1 [-2.9, 0.0] |
| voice-heavy | -94.6 [-98.6, -90.4] | 21.7 [17.9, 25.3] | 0.0 [0.0, 0.0] |
| ALL | -61.8 [-67.1, -56.2] | 31.5 [26.6, 36.1] | -18.7 [-23.6, -13.9] |

## Cost of ADM-0|Q2/split|O-SPF vs ADM-0|Q1/scaled|O-SP, paired differences B - A, mean [95 % CI]

| traffic model | worst-flow SLA (pp) | best-effort (pp) | starvation (pp) |
|---|---|---|---|
| balanced, bursty | -5.1 [-12.5, 0.1] | -1.2 [-4.8, 2.9] | -13.6 [-27.0, -2.8] |
| balanced, smooth | -5.0 [-15.0, 0.0] | 2.1 [0.3, 4.7] | -10.0 [-25.0, 0.0] |
| best-effort heavy hitter | 0.0 [0.0, 0.0] | -0.6 [-1.0, -0.3] | 0.0 [0.0, 0.0] |
| best-effort-heavy, downloads | 0.0 [0.0, 0.0] | -0.8 [-1.3, -0.3] | 0.0 [0.0, 0.0] |
| best-effort-heavy, streaming | 0.0 [0.0, 0.0] | -6.2 [-7.3, -5.1] | 0.0 [0.0, 0.0] |
| gaming heavy hitter | -12.1 [-25.9, -1.4] | 1.4 [-1.6, 5.0] | -7.8 [-17.0, -1.1] |
| gaming-heavy, bursty | -9.9 [-21.2, -0.5] | 12.9 [8.6, 17.6] | -44.0 [-57.0, -31.6] |
| gaming-heavy, smooth | -35.0 [-55.0, -15.0] | 33.8 [31.0, 36.3] | -95.0 [-100.0, -85.0] |
| light load, bursty | -1.3 [-2.6, -0.3] | -5.2 [-7.2, -3.3] | -0.6 [-1.7, 0.0] |
| voice-heavy | 0.0 [0.0, 0.0] | -0.6 [-1.8, 0.0] | 0.0 [0.0, 0.0] |
| ALL | -6.8 [-10.1, -3.8] | 3.5 [1.9, 5.4] | -17.1 [-21.7, -12.5] |
