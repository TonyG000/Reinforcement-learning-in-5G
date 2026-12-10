# How long a configuration switch affects the reward (basis for the one-step return)

## Simulator: forced flush of the same setup at decisions 6, 12, 18 (best single safe setup, 4 testbed distributions x intensities 1.0, 1.2)

Penalty difference (flushed run minus untouched run) by window offset after the flush; offset 0 = the window of the flush.

| distribution | rho | packets flushed (3 flushes) | offset 0 | offset 1 | offset 2 | offset 3 |
|---|---|---|---|---|---|---|
| gaming-heavy | 1.0 | 1113 | -0.01 | -0.00 | +0.00 | +0.00 |
| gaming-heavy | 1.2 | 1680 | -0.02 | -0.01 | -0.01 | -0.01 |
| video-heavy | 1.0 | 1608 | -0.01 | +0.00 | -0.01 | +0.00 |
| video-heavy | 1.2 | 1691 | -0.04 | +0.00 | +0.00 | +0.00 |
| balanced | 1.0 | 1657 | +0.01 | +0.00 | +0.01 | -0.00 |
| balanced | 1.2 | 1739 | -0.14 | +0.00 | +0.01 | -0.02 |
| voice-video | 1.0 | 1654 | -0.03 | +0.01 | -0.00 | +0.00 |
| voice-video | 1.2 | 1732 | -0.06 | -0.01 | -0.00 | -0.00 |

Mean over all flushes: offset 0: -0.04 (sd 0.05); offset 1: +0.00 (sd 0.01); offset 2: -0.00 (sd 0.01); offset 3: -0.00 (sd 0.01).

## Testbed: stored runs of the learned arms, mean score of windows with an install, the window after, two after, and quiet windows (no install in the last three)

| distribution | arm | installs | install window | +1 | +2 | quiet windows |
|---|---|---|---|---|---|---|
| balanced | pcf10 | 12 | -12.3 | -12.1 | -17.3 | -68.4 |
| balanced | pcf | 7 | -18.6 | -13.4 | -10.4 | -61.0 |
| gaming-heavy | pcf | 9 | -53.0 | -37.5 | -34.6 | -73.3 |
| video-heavy | pcf | 5 | -18.4 | -19.7 | -19.3 | -62.5 |
| voice-video | pcf | 6 | -7.1 | -7.1 | -6.3 | -46.4 |
| balanced | upf | 21 | -40.2 | -41.9 | -36.5 | -48.9 |
| gaming-heavy | upf | 20 | -60.1 | -56.3 | -48.9 | -59.7 |
| video-heavy | upf | 20 | -36.6 | -39.5 | -33.4 | -41.1 |
| voice-video | upf | 20 | -29.9 | -30.4 | -29.9 | -29.8 |
| balanced | upfx | 10 | -36.2 | -35.3 | -34.1 | -46.6 |
| gaming-heavy | upfx | 7 | -190.9 | -95.8 | -84.1 | -39.9 |
| video-heavy | upfx | 3 | -223.0 | -54.2 | -57.4 | -33.3 |
