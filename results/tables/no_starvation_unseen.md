# S5.4 best fixed design when starvation is forbidden

Source: results/csv/starvation_by_design.csv, paired_S5_nostarvation.csv (config 63782162b697), script scripts/rl/pl_analyze.py. A starved second = best-effort delivered < 10 % of its offered demand in that second.

- strict (0 starved seconds in every one of the 200 scenarios): **ADM-0|Q2/split|O-FIFO**
- relaxed (mean starved seconds <= 2 %): **ADM-0|Q1|O-SPF**
- unconstrained fixed winner (highest oracle match): **ADM-0|Q1/scaled|O-SP**

| design | scenarios with 0 starved seconds % | mean starved seconds % | mean worst-flow SLA % | mean best-effort % |
|---|---|---|---|---|
| ADM-0|Q1|O-FIFO | 100.0 | 0.0 | 20.7 | 65.6 |
| ADM-0|Q2/split|O-FIFO | 100.0 | 0.0 | 34.2 | 76.7 |
| ADM-0|Q2/split|O-SPF | 89.5 | 1.3 | 81.0 | 50.7 |
| ADM-0|Q1|O-SPF | 89.5 | 1.3 | 81.2 | 51.7 |
| ADM-0|Q1|O-WRR | 88.0 | 2.3 | 20.8 | 56.4 |
| ADM-0|Q1|O-WFQ | 88.0 | 2.3 | 20.8 | 56.4 |
| ADM-0|Q2/split|O-WFQ | 88.0 | 2.2 | 22.7 | 55.5 |
| ADM-0|Q2/split|O-WRR | 88.0 | 2.2 | 22.7 | 55.5 |
| ADM-0|Q1|O-WFQ-g1.5 | 84.5 | 4.1 | 20.6 | 52.5 |
| ADM-0|Q2/split|O-WFQ-D | 77.0 | 5.5 | 59.7 | 49.8 |
| ADM-0|Q1|O-WFQ-D | 76.5 | 5.6 | 58.8 | 50.7 |
| ADM-0|Q2/x2|O-SP | 70.5 | 18.1 | 86.6 | 47.6 |
| ADM-0|K3/split|O-SP | 70.5 | 17.8 | 83.9 | 45.9 |
| ADM-0|K3/full|O-SP | 70.5 | 18.4 | 84.4 | 47.0 |
| ADM-0|Q1|O-SP-G | 70.5 | 18.3 | 81.3 | 46.5 |
| ADM-0|Q1|O-SP | 70.5 | 18.2 | 85.9 | 46.5 |
| ADM-0|Q1/x2|O-SP | 70.5 | 18.4 | 86.5 | 49.0 |
| ADM-0|Q2/split|O-SP | 70.5 | 18.0 | 86.1 | 45.7 |
| ADM-0|Q2/full|O-SP | 70.5 | 18.8 | 87.6 | 47.1 |
| ADM-0|Q1/scaled|O-SP | 70.0 | 19.2 | 87.0 | 49.0 |
| ADM-2P@1|Q1|O-FIFO | 70.0 | 25.8 | 75.7 | 25.5 |
| ADM-2P@1|Q2/split|O-FIFO | 70.0 | 26.0 | 79.5 | 25.5 |
| ADM-2P@1|Q1|O-SPF | 69.0 | 26.0 | 85.4 | 25.4 |
| ADM-2P@1|Q2/split|O-SPF | 69.0 | 26.0 | 85.6 | 25.4 |
| ADM-2P@1|Q1|O-WRR | 69.0 | 25.9 | 70.6 | 25.5 |
| ADM-2P@1|Q1|O-WFQ | 69.0 | 25.9 | 70.6 | 25.5 |
| ADM-2P@1|Q2/split|O-WRR | 69.0 | 25.9 | 70.9 | 25.5 |
| ADM-2P@1|Q2/split|O-WFQ | 69.0 | 25.9 | 70.9 | 25.5 |
| ADM-2P@1|Q2/split|O-SP | 67.5 | 26.0 | 86.1 | 25.3 |
| ADM-2P@1|Q1|O-SP-G | 67.0 | 26.1 | 81.3 | 25.3 |
| ADM-2P@1|Q1/scaled|O-SP | 67.0 | 26.1 | 87.0 | 25.4 |
| ADM-2P@1|K3/full|O-SP | 67.0 | 26.1 | 84.4 | 25.4 |
| ADM-2P@1|Q1|O-SP | 67.0 | 26.0 | 85.9 | 25.3 |
| ADM-2P@1|K3/split|O-SP | 67.0 | 26.0 | 83.9 | 25.3 |
| ADM-2P@1|Q2/full|O-SP | 67.0 | 26.1 | 87.6 | 25.4 |

## Cost of ADM-0|Q2/split|O-FIFO vs ADM-0|Q1/scaled|O-SP, paired differences B - A, mean [95 % CI]

| traffic model | worst-flow SLA (pp) | best-effort (pp) | starvation (pp) |
|---|---|---|---|
| balanced, bursty | -70.9 [-82.6, -57.7] | 22.3 [10.1, 36.7] | -15.0 [-29.7, -3.0] |
| balanced, smooth | -80.3 [-87.9, -69.7] | 40.6 [27.9, 53.2] | -13.7 [-27.5, -2.2] |
| best-effort heavy hitter | -56.9 [-66.5, -46.5] | -3.1 [-5.1, -0.0] | 0.0 [0.0, 0.0] |
| best-effort-heavy, downloads | -28.2 [-32.4, -24.3] | -5.7 [-6.7, -4.7] | 0.0 [0.0, 0.0] |
| best-effort-heavy, streaming | -41.6 [-50.2, -33.5] | -5.0 [-6.3, -3.8] | 0.0 [0.0, 0.0] |
| gaming heavy hitter | -67.4 [-79.2, -55.1] | 40.0 [30.5, 51.1] | -7.4 [-16.8, -0.7] |
| gaming-heavy, bursty | -28.8 [-41.0, -17.4] | 68.5 [59.4, 78.0] | -59.0 [-74.4, -44.8] |
| gaming-heavy, smooth | -31.5 [-49.2, -14.0] | 93.5 [88.9, 97.5] | -95.9 [-100.0, -87.9] |
| light load, bursty | -58.8 [-65.7, -51.8] | 10.7 [3.1, 18.6] | -0.8 [-1.7, 0.0] |
| voice-heavy | -63.9 [-74.7, -52.0] | 15.0 [11.4, 18.9] | -0.5 [-1.3, 0.0] |
| ALL | -52.8 [-57.0, -48.5] | 27.7 [22.6, 32.5] | -19.2 [-24.0, -14.3] |

## Cost of ADM-0|Q1|O-SPF vs ADM-0|Q1/scaled|O-SP, paired differences B - A, mean [95 % CI]

| traffic model | worst-flow SLA (pp) | best-effort (pp) | starvation (pp) |
|---|---|---|---|
| balanced, bursty | -6.1 [-13.8, -0.9] | 1.3 [-3.1, 6.9] | -14.5 [-28.5, -3.0] |
| balanced, smooth | -4.7 [-14.0, 0.0] | -1.1 [-3.6, 2.1] | -10.9 [-23.7, -1.0] |
| best-effort heavy hitter | 0.0 [0.0, 0.0] | -4.7 [-5.4, -4.0] | 0.0 [0.0, 0.0] |
| best-effort-heavy, downloads | 0.0 [0.0, 0.0] | -5.0 [-5.8, -4.2] | 0.0 [0.0, 0.0] |
| best-effort-heavy, streaming | 0.0 [0.0, 0.0] | -4.8 [-5.6, -3.9] | 0.0 [0.0, 0.0] |
| gaming heavy hitter | -5.6 [-12.5, -0.7] | 0.2 [-2.4, 3.4] | -7.4 [-16.8, -0.7] |
| gaming-heavy, bursty | -17.7 [-26.2, -10.4] | 14.8 [10.7, 18.8] | -53.6 [-68.4, -39.1] |
| gaming-heavy, smooth | -23.9 [-41.5, -8.2] | 30.0 [25.2, 37.1] | -92.1 [-98.1, -83.6] |
| light load, bursty | -0.4 [-0.9, 0.0] | -4.0 [-5.2, -2.7] | -0.4 [-1.0, 0.0] |
| voice-heavy | 0.0 [0.0, 0.0] | -0.2 [-0.5, 0.0] | 0.0 [0.0, 0.0] |
| ALL | -5.8 [-8.4, -3.6] | 2.7 [0.9, 4.4] | -17.9 [-22.6, -13.2] |
