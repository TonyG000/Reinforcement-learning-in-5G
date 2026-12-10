# trTCM point sweep (27 Nov 2026)

Score = SLA penalty per window (beta 0.2), mean over 5 intensities x 2 seeds; lower is better. PIR = peak rate / guaranteed rate, yellow admitted while the class backlog is below half its limit.

## (a) best fixed configuration per distribution

| distribution | bucket | best configuration | penalty |
|---|---|---|---|
| balanced | two-colour / none | `1pf|OHOL|SP|FIFO|late|none` | 37.16 |
| balanced | trTCM PIR 1.5 | `1pf|LQF|SP|FIFO|late|flow3` | 43.02 |
| balanced | trTCM PIR 2 | `1pf|LQF|SP|FIFO|late|flow3` | 34.24 |
| gaming-heavy | two-colour / none | `1pf|RR|SP|FIFO|late|none` | 45.92 |
| gaming-heavy | trTCM PIR 1.5 | `1pf|RR|SP|FIFO|late|flow3` | 45.81 |
| gaming-heavy | trTCM PIR 2 | `1pf|RR|SP|FIFO|late|flow3` | 45.93 |
| video-heavy | two-colour / none | `1pc|-|WFQ-pdb|FIFO|late|none` | 34.18 |
| video-heavy | trTCM PIR 1.5 | `1pc|-|WFQ-pdb|FIFO|late|class3` | 39.20 |
| video-heavy | trTCM PIR 2 | `1pc|-|WFQ-pdb|FIFO|late|class3` | 34.18 |
| voice-video | two-colour / none | `1pf|RR|SP|FIFO|late|none` | 27.17 |
| voice-video | trTCM PIR 1.5 | `1pf|RR|SP|FIFO|late|flow3` | 32.12 |
| voice-video | trTCM PIR 2 | `1pf|RR|SP|FIFO|late|class3` | 27.15 |

## (b) paired: each bucketed configuration vs its trTCM twin (same scheduler / reach / tail rule)

| distribution | PIR | pairs | twin better | twin worse | mean change | median change |
|---|---|---|---|---|---|---|
| balanced | 1.5 | 352 | 158 | 194 | -2.24 | +0.62 |
| balanced | 2 | 352 | 157 | 195 | -3.79 | +2.24 |
| gaming-heavy | 1.5 | 352 | 192 | 160 | +0.40 | -0.75 |
| gaming-heavy | 2 | 352 | 214 | 138 | -0.78 | -3.66 |
| video-heavy | 1.5 | 352 | 292 | 60 | -12.34 | -15.37 |
| video-heavy | 2 | 352 | 292 | 60 | -16.18 | -20.37 |
| voice-video | 1.5 | 352 | 300 | 52 | -16.88 | -21.48 |
| voice-video | 2 | 352 | 300 | 52 | -22.10 | -25.98 |

## (c) per-intensity best fixed configuration (oracle per load), mean over the two seeds

| distribution | rho | two-colour / none | trTCM PIR 1.5 | trTCM PIR 2.0 |
|---|---|---|---|---|
| balanced | 0.6 | 0.00 | 0.00 | 0.00 |
| balanced | 0.8 | 0.32 | 0.29 | 0.31 |
| balanced | 1.0 | 21.86 | 19.19 | 20.54 |
| balanced | 1.2 | 56.86 | 67.32 | 45.00 |
| balanced | 1.4 | 94.94 | 117.01 | 93.86 |
| gaming-heavy | 0.6 | 0.00 | 0.00 | 0.00 |
| gaming-heavy | 0.8 | 0.00 | 0.00 | 0.00 |
| gaming-heavy | 1.0 | 21.90 | 21.89 | 21.90 |
| gaming-heavy | 1.2 | 86.84 | 86.84 | 86.37 |
| gaming-heavy | 1.4 | 118.30 | 118.31 | 118.30 |
| video-heavy | 0.6 | 0.00 | 0.00 | 0.00 |
| video-heavy | 0.8 | 0.08 | 0.08 | 0.08 |
| video-heavy | 1.0 | 30.49 | 30.49 | 30.49 |
| video-heavy | 1.2 | 62.78 | 62.79 | 62.78 |
| video-heavy | 1.4 | 69.10 | 94.18 | 69.12 |
| voice-video | 0.6 | 0.00 | 0.00 | 0.00 |
| voice-video | 0.8 | 0.00 | 0.00 | 0.00 |
| voice-video | 1.0 | 16.89 | 16.89 | 16.89 |
| voice-video | 1.2 | 40.86 | 40.77 | 40.83 |
| voice-video | 1.4 | 71.59 | 96.91 | 71.59 |

Baselines for balanced / gaming-heavy / video-heavy are the October results/v7/sweep.jsonl rows (two-colour bucket code unchanged since); the voice-video baseline was rerun in the same pass as the trTCM rows.