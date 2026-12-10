# NOMS testbed numbers: stratified 95 % block-bootstrap CIs (29 Nov 2026, stored logs only)

Method: block bootstrap over 10-s windows, blocks of 3 consecutive windows drawn inside each (distribution, intensity) stratum of 22 scored windows, the same indices for every arm (paired by window), strata pooled with equal weight, 2000 resamples, percentile CI; % changes computed inside each resample. The earlier `noms_ci` run drew blocks across the whole 0.6 -> 1.4 ramp, so the deterministic load steps counted as noise; the load schedule is a fixed design factor, so it is held fixed here.

| section | quantity | estimate | pooled-ramp 95 % CI (noms_ci) | stratified 95 % CI |
|---|---|---|---|---|
| Fig 4a | mean penalty, Best fixed, balanced | 74.37 | [57.31, 91.39] | [69.06, 79.90] |
| Fig 4a | mean penalty, Threshold rule, balanced | 61.83 | [45.40, 77.35] | [57.46, 66.80] |
| Fig 4a | mean penalty, RL-PCF, balanced | 51.17 | [38.09, 64.14] | [47.58, 55.34] |
| Fig 4a | mean penalty, RL-UPF, balanced | 38.18 | [28.28, 47.97] | [35.65, 40.31] |
| Fig 4a | % change RL-UPF vs RL-PCF, balanced | -25.4 | [-48.5, 8.1] | [-33.0, -18.4] |
| Fig 4a | % change RL-UPF vs Best fixed, balanced | -48.7 | [-64.7, -27.7] | [-53.6, -43.8] |
| Fig 4a | % change RL-UPF vs Threshold rule, balanced | -38.2 | [-57.6, -9.6] | [-44.3, -32.3] |
| Fig 4a | % change RL-PCF vs Best fixed, balanced | -31.2 | [-51.9, -2.3] | [-38.1, -23.3] |
| Fig 4a | % change RL-PCF vs Threshold rule, balanced | -17.2 | [-42.9, 20.4] | [-25.7, -7.9] |
| Fig 4a | mean penalty, Best fixed, gaming-heavy | 54.89 | [38.99, 71.39] | [51.72, 56.64] |
| Fig 4a | mean penalty, Threshold rule, gaming-heavy | 56.10 | [39.28, 73.06] | [53.57, 57.65] |
| Fig 4a | mean penalty, RL-PCF, gaming-heavy | 63.07 | [43.74, 81.73] | [56.52, 68.21] |
| Fig 4a | mean penalty, RL-UPF, gaming-heavy | 46.16 | [31.65, 60.17] | [40.46, 49.71] |
| Fig 4a | % change RL-UPF vs RL-PCF, gaming-heavy | -26.8 | [-53.8, 15.3] | [-37.0, -16.8] |
| Fig 4a | % change RL-UPF vs Best fixed, gaming-heavy | -15.9 | [-46.8, 29.2] | [-25.9, -7.2] |
| Fig 4a | % change RL-UPF vs Threshold rule, gaming-heavy | -17.7 | [-48.0, 27.5] | [-27.4, -10.3] |
| Fig 4a | % change RL-PCF vs Best fixed, gaming-heavy | 14.9 | [-26.9, 80.3] | [3.0, 26.7] (worse) |
| Fig 4a | % change RL-PCF vs Threshold rule, gaming-heavy | 12.4 | [-27.5, 74.4] | [0.5, 23.3] (worse) |
| Fig 4a | mean penalty, Best fixed, video-heavy | 35.40 | [25.33, 45.51] | [33.47, 37.26] |
| Fig 4a | mean penalty, Threshold rule, video-heavy | 35.32 | [25.24, 45.72] | [33.47, 37.20] |
| Fig 4a | mean penalty, RL-PCF, video-heavy | 59.53 | [43.86, 75.01] | [54.97, 64.39] |
| Fig 4a | mean penalty, RL-UPF, video-heavy | 41.64 | [31.16, 51.98] | [40.04, 43.34] |
| Fig 4a | % change RL-UPF vs RL-PCF, video-heavy | -30.1 | [-51.9, 2.6] | [-36.0, -23.5] |
| Fig 4a | % change RL-UPF vs Best fixed, video-heavy | 17.6 | [-18.8, 77.8] | [10.2, 25.6] (worse) |
| Fig 4a | % change RL-UPF vs Threshold rule, video-heavy | 17.9 | [-20.7, 76.1] | [10.4, 25.9] (worse) |
| Fig 4a | % change RL-PCF vs Best fixed, video-heavy | 68.2 | [12.3, 154.6] | [52.2, 85.2] (worse) |
| Fig 4a | % change RL-PCF vs Threshold rule, video-heavy | 68.5 | [14.4, 153.3] | [52.5, 84.3] (worse) |
| Fig 4a | mean penalty, Best fixed, voice-video | 36.77 | [26.46, 46.87] | [34.67, 38.53] |
| Fig 4a | mean penalty, Threshold rule, voice-video | 37.14 | [26.30, 47.46] | [35.21, 38.79] |
| Fig 4a | mean penalty, RL-PCF, voice-video | 37.98 | [26.15, 49.76] | [36.03, 39.74] |
| Fig 4a | mean penalty, RL-UPF, voice-video | 30.69 | [22.09, 39.56] | [29.42, 31.95] |
| Fig 4a | % change RL-UPF vs RL-PCF, voice-video | -19.2 | [-48.4, 26.1] | [-24.1, -14.2] |
| Fig 4a | % change RL-UPF vs Best fixed, voice-video | -16.5 | [-44.9, 25.9] | [-21.8, -10.3] |
| Fig 4a | % change RL-UPF vs Threshold rule, voice-video | -17.3 | [-45.8, 25.6] | [-22.3, -11.7] |
| Fig 4a | % change RL-PCF vs Best fixed, voice-video | 3.3 | [-34.1, 60.1] | [-3.7, 11.5] (crosses 0) |
| Fig 4a | % change RL-PCF vs Threshold rule, voice-video | 2.3 | [-34.8, 57.1] | [-4.1, 9.9] (crosses 0) |
| Fig 4a | mean penalty, Best fixed, average | 50.36 | [43.51, 56.91] | [48.62, 51.83] |
| Fig 4a | mean penalty, Threshold rule, average | 47.60 | [40.79, 54.44] | [46.14, 49.00] |
| Fig 4a | mean penalty, RL-PCF, average | 52.94 | [45.27, 60.57] | [50.65, 54.97] |
| Fig 4a | mean penalty, RL-UPF, average | 39.17 | [33.52, 44.65] | [37.45, 40.23] |
| Fig 4a | % change RL-UPF vs RL-PCF, average | -26.0 | [-39.6, -9.5] | [-30.3, -22.0] |
| Fig 4a | % change RL-UPF vs Best fixed, average | -22.2 | [-36.5, -5.7] | [-26.3, -18.7] |
| Fig 4a | % change RL-UPF vs Threshold rule, average | -17.7 | [-33.2, 1.3] | [-21.9, -14.3] |
| Fig 4a | % change RL-PCF vs Best fixed, average | 5.1 | [-13.5, 27.8] | [-0.3, 10.4] (crosses 0) |
| Fig 4a | % change RL-PCF vs Threshold rule, average | 11.2 | [-8.7, 36.3] | [5.5, 16.7] (worse) |
| Fig 5 | % change RL-UPF vs RL-PCF at intensity 0.6 | 352.7 | (same: one stratum) | [205.5, 764.2] |
| Fig 5 | % change RL-UPF vs RL-PCF at intensity 0.8 | -0.7 | (same: one stratum) | [-33.9, 64.9] (crosses 0) |
| Fig 5 | % change RL-UPF vs RL-PCF at intensity 1.0 | -36.4 | (same: one stratum) | [-46.9, -21.8] |
| Fig 5 | % change RL-UPF vs RL-PCF at intensity 1.2 | -28.8 | (same: one stratum) | [-35.4, -23.7] |
| Fig 5 | % change RL-UPF vs RL-PCF at intensity 1.4 | -22.4 | (same: one stratum) | [-27.1, -18.1] |
| Fig 4b | % change late-or-lost ptt, RL-UPF vs RL-PCF | 44.4 | [-66.7, 466.7] | [-69.4, 325.0] (crosses 0) |
| Fig 4b | % change late-or-lost voice, RL-UPF vs RL-PCF | -18.9 | [-58.6, 47.8] | [-41.3, 24.4] (crosses 0) |
| Fig 4b | % change late-or-lost gaming, RL-UPF vs RL-PCF | -99.8 | [-99.9, -99.6] | [-99.9, -99.7] |
| Fig 4b | % change late-or-lost cvideo, RL-UPF vs RL-PCF | -74.3 | [-90.4, -51.0] | [-84.2, -62.5] |
| Fig 4b | % change late-or-lost bvideo, RL-UPF vs RL-PCF | -62.3 | [-73.5, -48.8] | [-67.2, -58.4] |
| Fig 4b | % change late-or-lost tcp, RL-UPF vs RL-PCF | -9.3 | [-31.1, 14.7] | [-17.9, -2.6] |
| Fig 4b | % change late-or-lost igame, RL-UPF vs RL-PCF | 2.9 | [-14.6, 23.4] | [-2.8, 8.3] (crosses 0) |

CSV files: fig4a_mean_ci_strat.csv, fig4a_changes_ci_strat.csv, fig5_mean_ci.csv, fig5_changes_ci.csv, fig4b_mean_ci_strat.csv, fig4b_changes_ci_strat.csv.
