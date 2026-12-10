# FQI evaluation in the sequential simulator (continuous ramps, flush on; 4 testbed distributions and 30 random ones)

excess = penalty per 10-s window above the static oracle of the point (lower is better); switches and flushed packets per 20-min ramp; convergence from the training curves (within 1 point of the final value, learn7's rule). Per-seed range in brackets where 3 seeds exist.

| policy | excess, 4 testbed dists | excess, 30 random dists | switches / ramp | packets flushed / ramp | rollouts to converge (per seed) | hours of traffic | converged |
|---|---|---|---|---|---|---|---|
| bandit RL-UPF, two-in-a-row (partial feedback, 3 seeds) | 11.70 [8.37, 15.97] | 11.74 [10.94, 12.86] | 15.4 | 8555 | - | - | - |
| bandit RL-PCF, two-in-a-row (partial feedback, 3 seeds) | 15.82 [14.35, 17.12] | 21.54 [20.47, 23.40] | 7.8 | 6517 | - | - | - |
| dm7 RL-UPF, two-in-a-row (deployed) | 7.83 [7.83, 7.83] | 11.36 [11.36, 11.36] | 17.0 | 10734 | - | - | - |
| dm7 RL-PCF, two-in-a-row | 16.66 [16.66, 16.66] | 23.10 [23.10, 23.10] | 8.5 | 4484 | - | - | - |
| best single safe (fixed) | 14.75 [14.75, 14.75] | 14.02 [14.02, 14.02] | 0.0 | 0 | - | - | - |
| threshold rule | 12.75 [12.75, 12.75] | 12.07 [12.07, 12.07] | 10.2 | 5170 | - | - | - |

Per distribution (excess, testbed four):

| policy | gaming-heavy | video-heavy | balanced | voice-video |
|---|---|---|---|---|
| bandit RL-UPF, two-in-a-row (partial feedback, 3 seeds) | 11.3 | 21.7 | 9.4 | 4.4 |
| bandit RL-PCF, two-in-a-row (partial feedback, 3 seeds) | 17.2 | 17.3 | 14.9 | 13.9 |
| dm7 RL-UPF, two-in-a-row (deployed) | 6.3 | 13.1 | 9.3 | 2.6 |
| dm7 RL-PCF, two-in-a-row | 15.9 | 21.8 | 15.4 | 13.6 |
| best single safe (fixed) | 9.6 | 2.2 | 37.2 | 10.0 |
| threshold rule | 11.6 | 2.2 | 26.5 | 10.6 |
