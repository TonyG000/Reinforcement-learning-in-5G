# Factorial view: SLA penalty per 10-s window (lower is better); reward is only the training signal

## A. Each testbed distribution, penalty against intensity

### gaming-heavy

| policy | rho 0.6 | rho 0.8 | rho 1.0 | rho 1.2 | rho 1.4 | mean |
|---|---|---|---|---|---|---|
| fixed 1pc|-|SP|FIFO|late|none | 0.0 | 7.3 | 32.4 | 79.9 | 115.9 | 47.1 |

### video-heavy

| policy | rho 0.6 | rho 0.8 | rho 1.0 | rho 1.2 | rho 1.4 | mean |
|---|---|---|---|---|---|---|
| fixed 1pc|-|SP|FIFO|late|none | 0.2 | 13.9 | 32.7 | 72.4 | 84.5 | 40.7 |

### balanced

| policy | rho 0.6 | rho 0.8 | rho 1.0 | rho 1.2 | rho 1.4 | mean |
|---|---|---|---|---|---|---|
| fixed 1pc|-|SP|FIFO|late|none | 0.2 | 13.7 | 31.1 | 60.4 | 83.1 | 37.7 |

### voice-video

| policy | rho 0.6 | rho 0.8 | rho 1.0 | rho 1.2 | rho 1.4 | mean |
|---|---|---|---|---|---|---|
| fixed 1pc|-|SP|FIFO|late|none | 0.0 | 10.8 | 20.1 | 43.4 | 77.7 | 30.4 |

## B. Each intensity, across the 30 random distributions: mean penalty, and the number of distributions where the policy is the best of all

### rho 0.6

| policy | mean penalty over 30 distributions | best on (of 30) |
|---|---|---|
| fixed 1pc|-|SP|FIFO|late|none | 1.8 | 30 |

### rho 0.8

| policy | mean penalty over 30 distributions | best on (of 30) |
|---|---|---|
| fixed 1pc|-|SP|FIFO|late|none | 12.9 | 30 |

### rho 1.0

| policy | mean penalty over 30 distributions | best on (of 30) |
|---|---|---|
| fixed 1pc|-|SP|FIFO|late|none | 36.0 | 30 |

### rho 1.2

| policy | mean penalty over 30 distributions | best on (of 30) |
|---|---|---|
| fixed 1pc|-|SP|FIFO|late|none | 58.3 | 30 |

### rho 1.4

| policy | mean penalty over 30 distributions | best on (of 30) |
|---|---|---|
| fixed 1pc|-|SP|FIFO|late|none | 79.0 | 30 |

