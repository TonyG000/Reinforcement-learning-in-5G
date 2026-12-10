# FQI evaluation in the sequential simulator (continuous ramps, flush on; 4 testbed distributions and 30 random ones)

excess = penalty per 10-s window above the static oracle of the point (lower is better); switches and flushed packets per 20-min ramp; convergence from the training curves (within 1 point of the final value, learn7's rule). Per-seed range in brackets where 3 seeds exist.

| policy | excess, 4 testbed dists | excess, 30 random dists | switches / ramp | packets flushed / ramp | rollouts to converge (per seed) | hours of traffic | converged |
|---|---|---|---|---|---|---|---|

Per distribution (excess, testbed four):

| policy | gaming-heavy | video-heavy | balanced | voice-video |
|---|---|---|---|---|
