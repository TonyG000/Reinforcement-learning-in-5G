# NOMS paper numbers: recomputed with 95 % block-bootstrap CIs (29 Nov 2026, stored logs only)

Method: block bootstrap over 10-s windows, blocks of 3, 2000 resamples, percentile CI; differences and percent changes paired by window (same run, same window index) and computed inside each resample. 'matches?' = within 1 unit of the paper's rounded number; flagged when the CI of a difference crosses zero.

| section | quantity | paper | recomputed | 95 % CI | matches? | note |
|---|---|---|---|---|---|---|
| Fig 4a | % change RL-UPF vs RL-PCF, balanced | -25 | -25.38 | [-48.49, 8.05] | yes (CI crosses 0) |  |
| Fig 4a | % change RL-UPF vs Best fixed, balanced | -49 | -48.65 | [-64.73, -27.75] | yes |  |
| Fig 4a | % change RL-UPF vs Threshold rule, balanced | -38 | -38.24 | [-57.64, -9.64] | yes |  |
| Fig 4a | % change RL-PCF vs Best fixed, balanced |  | -31.19 | [-51.86, -2.33] | - | paper: RL-PCF beats baselines only on balanced -> supported |
| Fig 4a | % change RL-PCF vs Threshold rule, balanced |  | -17.24 | [-42.87, 20.38] | - | paper: RL-PCF beats baselines only on balanced -> NOT supported |
| Fig 4a | % change RL-UPF vs RL-PCF, gaming-heavy | -27 | -26.82 | [-53.76, 15.34] | yes (CI crosses 0) |  |
| Fig 4a | % change RL-PCF vs Best fixed, gaming-heavy |  | 14.90 | [-26.86, 80.27] | - | paper: RL-PCF beats baselines only on balanced -> supported |
| Fig 4a | % change RL-PCF vs Threshold rule, gaming-heavy |  | 12.43 | [-27.51, 74.44] | - | paper: RL-PCF beats baselines only on balanced -> supported |
| Fig 4a | % change RL-UPF vs RL-PCF, video-heavy | -30 | -30.05 | [-51.85, 2.57] | yes (CI crosses 0) |  |
| Fig 4a | % change RL-PCF vs Best fixed, video-heavy |  | 68.16 | [12.34, 154.64] | - | paper: RL-PCF beats baselines only on balanced -> supported |
| Fig 4a | % change RL-PCF vs Threshold rule, video-heavy |  | 68.53 | [14.41, 153.28] | - | paper: RL-PCF beats baselines only on balanced -> supported |
| Fig 4a | % change RL-UPF vs RL-PCF, voice-video | -19 | -19.18 | [-48.38, 26.13] | yes (CI crosses 0) |  |
| Fig 4a | % change RL-PCF vs Best fixed, voice-video |  | 3.30 | [-34.08, 60.11] | - | paper: RL-PCF beats baselines only on balanced -> supported |
| Fig 4a | % change RL-PCF vs Threshold rule, voice-video |  | 2.27 | [-34.84, 57.11] | - | paper: RL-PCF beats baselines only on balanced -> supported |
| Fig 4a | % change RL-UPF vs RL-PCF, average | -26 | -26.01 | [-39.61, -9.46] | yes |  |
| Fig 4a | % change RL-UPF vs Best fixed, average | -22 | -22.22 | [-36.49, -5.72] | yes |  |
| Fig 4a | % change RL-UPF vs Threshold rule, average | -18 | -17.71 | [-33.24, 1.29] | yes (CI crosses 0) |  |
| Fig 5 | check: at 0.8 both agents above both baselines |  | Best fixed 8.7; Threshold rule 5.8; RL-PCF 11.9; RL-UPF 11.8 |  | yes | point means |
| Fig 5 | % change RL-UPF vs RL-PCF at intensity 1.0 | -36 | -36.42 | [-46.91, -21.79] | yes |  |
| Fig 5 | check: RL-UPF lowest at 1.0 |  | Best fixed 56.7; Threshold rule 50.3; RL-PCF 46.2; RL-UPF 29.4 |  | yes | point means |
| Fig 5 | check: RL-UPF lowest at 1.2 |  | Best fixed 85.9; Threshold rule 84.3; RL-PCF 90.6; RL-UPF 64.5 |  | yes | point means |
| Fig 5 | % change RL-UPF vs RL-PCF at intensity 1.4 | -22 | -22.37 | [-27.07, -18.09] | yes |  |
| Fig 5 | check: RL-UPF lowest at 1.4 |  | Best fixed 100.5; Threshold rule 97.7; RL-PCF 116.0; RL-UPF 90.1 |  | yes | point means |
| Fig 4b | % change late-or-lost cvideo, RL-UPF vs RL-PCF | -74 | -74.27 | [-90.42, -50.99] | yes |  |
| Fig 4b | % change late-or-lost bvideo, RL-UPF vs RL-PCF | -61 | -62.29 | [-73.53, -48.76] | NO |  |
| Fig 4b | check: gaming late-or-lost exactly 0 under RL-UPF (max window value) | 0 | 0.9543 |  | NO | all 440 windows |
| Fig 4b | check: ptt never above 1 % under RL-UPF (max window value) | <1 | 0.4000 |  | yes | all 440 windows |
| Fig 4b | check: ptt never above 1 % under RL-PCF (max window value) | <1 | 0.2000 |  | yes | all 440 windows |
| Fig 4b | check: voice never above 1 % under RL-UPF (max window value) | <1 | 0.2000 |  | yes | all 440 windows |
| Fig 4b | check: voice never above 1 % under RL-PCF (max window value) | <1 | 0.2004 |  | yes | all 440 windows |
| Fig 4c | (per-packet part skipped on this run; fig4c_p99_ci.csv is from the previous full run) |  |  |  | - |  |
| Table IV | % change RL-UPF vs RL-PCF, PPO, mean of four (recomputed from eval_cache best checkpoints) | -14 | -19.53 | [-28.46, -10.23] | NO | stored CSV gives -14.0 %; the stored per-cell means (e.g. PPO balanced RL-UPF 46.7) are NOT reproduced by any on-disk evaluation I could find |
| Table IV | % change RL-UPF vs RL-PCF, DQN, mean of four (recomputed from eval_cache best checkpoints) | -15 | -12.15 | [-21.61, -1.43] | NO | stored CSV gives -14.7 %; the stored per-cell means (e.g. DQN balanced RL-UPF 48.7) are NOT reproduced by any on-disk evaluation I could find |
| Table IV | % change from switching algorithm, RL-UPF, mean of four (paper: <= 5 %) | <=5 | recomputed 8.9; stored CSV 4.3 |  | NO |  |
| Table IV | % change from switching algorithm, RL-PCF, mean of four (paper: <= 5 %) | <=5 | recomputed 0.3; stored CSV 5.2 |  | NO |  |
| Fig 6 | % gap at the last checkpoint (raw curve), RL-UPF vs RL-PCF, DQN |  | 33.71 | [20.51, 48.59] | - | raw-curve end point; the paper's 12 % is the best-so-far curve (next row) |
| Fig 6 | % gap, best-so-far curve end, RL-UPF vs RL-PCF, DQN (paper: RL-UPF 12 % below) | -12 | -12.15 | [-21.61, -1.43] | yes | DQN is the main-text algorithm |
| Fig 6 | % gap at the last checkpoint (raw curve), RL-UPF vs RL-PCF, PPO |  | -15.58 | [-24.51, -5.37] | - | raw-curve end point; the paper's 12 % is the best-so-far curve (next row) |
| Fig 6 | % gap, best-so-far curve end, RL-UPF vs RL-PCF, PPO (paper: RL-UPF 12 % below) |  | -19.53 | [-28.46, -10.23] | - |  |
| Sec III-D | switching cost in the next three windows: 0.00 +- 0.01 | 0.00 +- 0.01 | -0.002 | [-0.005, +0.001] | yes | the +- was the SD across the 8 (distribution x intensity) cases per offset (flush_horizon7.py: 'sd'), not a CI; per-flush raw values are not stored, so the CI is a plain bootstrap over the 24 case-offset means (3 offsets x 8 cases) |

CSV files: fig4a_mean_ci.csv, fig4a_changes_ci.csv, fig5_mean_ci.csv, fig5_changes_ci.csv, fig4b_mean_ci.csv, fig4b_changes_ci.csv, fig4c_p99_ci.csv, tableIV_ci.csv, tableIV_changes_ci.csv, fig6_final_ci.csv, secIIID_switching_cost_ci.csv.
