# S5.4 best fixed design when starvation is forbidden

Source: results/csv/starvation_by_design.csv, paired_S5_nostarvation.csv (config 6f0d91c060bb), script scripts/rl/pl_analyze.py. A starved second = best-effort delivered < 10 % of its offered demand in that second.

- strict (0 starved seconds in every one of the 200 scenarios): **ADM-0|Q2/split|O-FIFO**
- relaxed (mean starved seconds <= 2 %): **ADM-0|Q2/split|O-SPF**
- unconstrained fixed winner (highest oracle match): **ADM-0|Q1/scaled|O-SP**

| design | scenarios with 0 starved seconds % | mean starved seconds % | mean worst-flow SLA % | mean best-effort % |
|---|---|---|---|---|
| ADM-0|Q1|O-FIFO | 100.0 | 0.0 | 15.0 | 68.5 |
| ADM-0|Q2/split|O-FIFO | 100.0 | 0.0 | 25.7 | 80.1 |
| ADM-0|Q1|O-WFQ | 91.0 | 1.8 | 16.4 | 58.6 |
| ADM-0|Q2/split|O-SPF | 91.0 | 1.6 | 80.2 | 52.3 |
| ADM-0|Q2/split|O-WFQ | 91.0 | 1.8 | 17.5 | 58.1 |
| ADM-0|Q1|O-WRR | 91.0 | 1.8 | 16.4 | 58.6 |
| ADM-0|Q1|O-SPF | 91.0 | 1.7 | 80.1 | 52.8 |
| ADM-0|Q2/split|O-WRR | 91.0 | 1.8 | 17.5 | 58.1 |
| ADM-0|Q1|O-WFQ-g1.5 | 90.0 | 2.7 | 16.2 | 53.9 |
| ADM-0|Q2/split|O-WFQ-D | 89.5 | 3.2 | 57.8 | 51.1 |
| ADM-0|Q1|O-WFQ-D | 89.0 | 3.3 | 57.0 | 51.5 |
| ADM-2P@1|Q2/split|O-FIFO | 74.5 | 23.9 | 77.8 | 31.2 |
| ADM-0|Q2/full|O-SP | 73.5 | 18.5 | 87.6 | 47.7 |
| ADM-0|K3/full|O-SP | 73.5 | 18.1 | 84.4 | 47.8 |
| ADM-0|K3/split|O-SP | 73.5 | 17.7 | 83.9 | 47.1 |
| ADM-0|Q1|O-SP | 73.5 | 18.0 | 85.9 | 47.5 |
| ADM-0|Q1/x2|O-SP | 73.5 | 18.2 | 86.5 | 49.5 |
| ADM-0|Q2/split|O-SP | 73.5 | 17.8 | 86.1 | 47.0 |
| ADM-0|Q1|O-SP-G | 73.5 | 18.1 | 81.3 | 47.5 |
| ADM-2P@1|Q1|O-FIFO | 73.5 | 24.1 | 74.7 | 31.2 |
| ADM-0|Q2/x2|O-SP | 73.5 | 17.9 | 86.6 | 48.8 |
| ADM-0|Q1/scaled|O-SP | 73.0 | 18.8 | 87.0 | 48.7 |
| ADM-2P@1|Q1|O-WFQ | 73.0 | 24.1 | 54.4 | 31.2 |
| ADM-2P@1|Q2/split|O-WRR | 73.0 | 24.2 | 54.5 | 31.2 |
| ADM-2P@1|Q1|O-WRR | 73.0 | 24.1 | 54.4 | 31.2 |
| ADM-2P@1|Q2/split|O-WFQ | 73.0 | 24.2 | 54.5 | 31.2 |
| ADM-2P@1|Q1|O-SPF | 72.5 | 24.1 | 85.4 | 31.1 |
| ADM-2P@1|Q2/split|O-SPF | 72.5 | 24.1 | 85.7 | 31.1 |
| ADM-2P@1|Q1|O-SP-G | 70.5 | 24.5 | 81.3 | 31.0 |
| ADM-2P@1|K3/split|O-SP | 70.5 | 24.4 | 83.9 | 31.0 |
| ADM-2P@1|Q1/scaled|O-SP | 70.5 | 24.6 | 87.0 | 31.1 |
| ADM-2P@1|K3/full|O-SP | 70.5 | 24.5 | 84.4 | 31.1 |
| ADM-2P@1|Q1|O-SP | 70.5 | 24.4 | 85.9 | 31.1 |
| ADM-2P@1|Q2/full|O-SP | 70.5 | 24.5 | 87.6 | 31.1 |
| ADM-2P@1|Q2/split|O-SP | 70.5 | 24.4 | 86.1 | 31.0 |

## Cost of ADM-0|Q2/split|O-FIFO vs ADM-0|Q1/scaled|O-SP, paired differences B - A, mean [95 % CI]

| traffic model | worst-flow SLA (pp) | best-effort (pp) | starvation (pp) |
|---|---|---|---|
| balanced, bursty | -78.8 [-88.2, -67.6] | 24.5 [11.6, 38.9] | -14.3 [-28.2, -3.0] |
| balanced, smooth | -100.0 [-100.0, -100.0] | 57.1 [46.9, 67.3] | -10.0 [-25.0, 0.0] |
| best-effort heavy hitter | -45.7 [-62.9, -27.6] | 1.9 [-0.3, 5.7] | 0.0 [0.0, 0.0] |
| best-effort-heavy, downloads | -62.2 [-81.8, -43.9] | 1.4 [0.2, 2.7] | 0.0 [0.0, 0.0] |
| best-effort-heavy, streaming | -22.9 [-26.2, -19.3] | -3.8 [-4.6, -3.0] | 0.0 [0.0, 0.0] |
| gaming heavy hitter | -75.4 [-88.4, -59.1] | 36.1 [25.3, 47.8] | -7.8 [-17.0, -1.1] |
| gaming-heavy, bursty | -18.8 [-30.4, -8.7] | 63.0 [54.0, 72.0] | -59.4 [-74.7, -45.4] |
| gaming-heavy, smooth | -45.0 [-65.0, -20.0] | 98.9 [96.9, 100.0] | -95.0 [-100.0, -85.0] |
| light load, bursty | -69.5 [-77.9, -59.7] | 13.2 [5.3, 22.1] | -1.2 [-3.1, 0.0] |
| voice-heavy | -94.6 [-98.6, -90.4] | 21.7 [17.9, 25.3] | 0.0 [0.0, 0.0] |
| ALL | -61.3 [-66.6, -55.7] | 31.4 [26.5, 36.1] | -18.8 [-23.7, -13.9] |

## Cost of ADM-0|Q2/split|O-SPF vs ADM-0|Q1/scaled|O-SP, paired differences B - A, mean [95 % CI]

| traffic model | worst-flow SLA (pp) | best-effort (pp) | starvation (pp) |
|---|---|---|---|
| balanced, bursty | -5.3 [-12.5, -0.2] | -2.0 [-6.1, 2.3] | -13.8 [-27.6, -2.7] |
| balanced, smooth | -5.0 [-15.0, 0.0] | 2.1 [0.3, 4.7] | -10.0 [-25.0, 0.0] |
| best-effort heavy hitter | 0.0 [0.0, 0.0] | -0.6 [-1.0, -0.3] | 0.0 [0.0, 0.0] |
| best-effort-heavy, downloads | 0.0 [0.0, 0.0] | -0.8 [-1.3, -0.3] | 0.0 [0.0, 0.0] |
| best-effort-heavy, streaming | 0.0 [0.0, 0.0] | -4.4 [-5.1, -3.7] | 0.0 [0.0, 0.0] |
| gaming heavy hitter | -12.1 [-25.9, -1.4] | 1.4 [-1.6, 5.0] | -7.8 [-17.0, -1.1] |
| gaming-heavy, bursty | -9.9 [-21.2, -0.5] | 12.9 [8.6, 17.6] | -44.0 [-57.0, -31.6] |
| gaming-heavy, smooth | -35.0 [-55.0, -15.0] | 33.8 [31.0, 36.3] | -95.0 [-100.0, -85.0] |
| light load, bursty | -1.3 [-2.6, -0.3] | -5.3 [-7.3, -3.4] | -0.8 [-1.9, 0.0] |
| voice-heavy | 0.0 [0.0, 0.0] | -0.6 [-1.8, 0.0] | 0.0 [0.0, 0.0] |
| ALL | -6.9 [-10.1, -3.8] | 3.6 [2.0, 5.4] | -17.1 [-21.7, -12.6] |
