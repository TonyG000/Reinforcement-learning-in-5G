# FQI evaluation in the sequential simulator (continuous ramps, flush on; 4 testbed distributions and 30 random ones)

excess = penalty per 10-s window above the static oracle of the point (lower is better); switches and flushed packets per 20-min ramp; convergence from the training curves (within 1 point of the final value, learn7's rule). Per-seed range in brackets where 3 seeds exist.

| policy | excess, 4 testbed dists | excess, 30 random dists | switches / ramp | packets flushed / ramp | rollouts to converge (per seed) | hours of traffic | converged |
|---|---|---|---|---|---|---|---|
| FQI RL-UPF (gamma 0.9, 3 seeds) | 32.82 [19.69, 53.22] | 35.19 [25.66, 49.02] | 62.3 | 30090 | 200, 200, 190 | 13.3, 13.3, 12.7 | yes, yes, yes |
| FQI RL-PCF (gamma 0.9, 3 seeds) | 18.88 [18.06, 20.20] | 27.37 [26.23, 28.15] | 20.9 | 12629 | 190, 200, 190 | 12.7, 13.3, 12.7 | yes, yes, yes |
| gamma 0 RL-UPF, no rule | 23.25 [23.25, 23.25] | 18.60 [18.60, 18.60] | 63.5 | 35797 | None | - | no (cap) |
| gamma 0 RL-UPF, two-in-a-row | 21.39 [21.39, 21.39] | 20.20 [20.20, 20.20] | 16.2 | 9189 | None | - | no (cap) |
| gamma 0 RL-PCF, no rule | 17.06 [17.06, 17.06] | 25.60 [25.60, 25.60] | 31.8 | 21612 | 50 | 3.3 | yes |
| gamma 0 RL-PCF, two-in-a-row | 16.97 [16.97, 16.97] | 25.47 [25.47, 25.47] | 10.5 | 8418 | 50 | 3.3 | yes |
| dm7 RL-UPF, two-in-a-row (deployed) | 7.83 [7.83, 7.83] | 11.36 [11.36, 11.36] | 17.0 | 10734 | - | - | - |
| dm7 RL-PCF, two-in-a-row | 16.66 [16.66, 16.66] | 23.10 [23.10, 23.10] | 8.5 | 4484 | - | - | - |
| best single safe (fixed) | 14.75 [14.75, 14.75] | 14.02 [14.02, 14.02] | 0.0 | 0 | - | - | - |
| threshold rule | 12.75 [12.75, 12.75] | 12.07 [12.07, 12.07] | 10.2 | 5170 | - | - | - |

Per distribution (excess, testbed four):

| policy | gaming-heavy | video-heavy | balanced | voice-video |
|---|---|---|---|---|
| FQI RL-UPF (gamma 0.9, 3 seeds) | 36.6 | 23.4 | 42.8 | 28.4 |
| FQI RL-PCF (gamma 0.9, 3 seeds) | 21.2 | 21.4 | 17.2 | 15.7 |
| gamma 0 RL-UPF, no rule | 28.4 | 23.2 | 32.4 | 9.1 |
| gamma 0 RL-UPF, two-in-a-row | 26.9 | 21.9 | 26.6 | 10.2 |
| gamma 0 RL-PCF, no rule | 17.1 | 18.7 | 17.8 | 14.6 |
| gamma 0 RL-PCF, two-in-a-row | 18.2 | 20.1 | 16.2 | 13.4 |
| dm7 RL-UPF, two-in-a-row (deployed) | 6.3 | 13.1 | 9.3 | 2.6 |
| dm7 RL-PCF, two-in-a-row | 15.9 | 21.8 | 15.4 | 13.6 |
| best single safe (fixed) | 9.6 | 2.2 | 37.2 | 10.0 |
| threshold rule | 11.6 | 2.2 | 26.5 | 10.6 |
