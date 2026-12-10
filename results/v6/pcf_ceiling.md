# PCF ceiling under score6 (simulator analysis; approximate oracle; picks on seeds A, scores on seeds B)

| set | T-A hard: mean gap to the full oracle [95 % CI] | T-W hard: mean gap [95 % CI] | T-A hard: gap of the full oracle's pick vs F ceiling |
|---|---|---|---|
| PCF-reach strict, drop-when-full default | 21.87 [16.10, 28.39] (n 81) | 41.79 [32.80, 50.96] (n 50) | |
| PCF-reach strict, drop-late default | 0.34 [0.17, 0.54] (n 81) | -0.06 [-0.18, 0.04] (n 50) | |
| PCF-reach generous, drop-when-full default | 21.87 [16.10, 28.39] (n 81) | 41.79 [32.80, 50.96] (n 50) | |
| PCF-reach generous, drop-late default | 0.34 [0.17, 0.54] (n 81) | -0.06 [-0.18, 0.04] (n 50) | |
| family F (v6) | 0.11 [-0.02, 0.26] (n 81) | 0.15 [0.04, 0.28] (n 50) | |

Reading: the gap of a set is the score6 the oracle's setup gains over the best setup that the PCF (or F) can reach, picked on seeds A; a pick outside a mix's kept set is scored with its seed-A1 run (approximate).
