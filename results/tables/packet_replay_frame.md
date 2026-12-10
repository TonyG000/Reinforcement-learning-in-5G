# Packet-level replay of the S6 controllers, infeasible scenarios, timing 'frame'

Source: results/csv/packet_replay_frame.csv (config c07b4a62c0f6) and controllers_with_oracle.csv / menu_fixed.csv (fluid); script PKT_PLACEMENT=frame scripts/rl/pl_packet.py replay. Not replayable (a pipeline outside ADM-0 x SP/SPF): 0 of 858 runs.

| set | controller | metric | packet: controller - best fixed | fluid: controller - best fixed |
|---|---|---|---|---|
| seen | fixed ADM-0|Q2/full|O-SP (n=39) | sla_worst_flow | 43.99 [31.21, 56.82] | 0.55 [-0.21, 1.45] |
| seen | fixed ADM-0|Q2/full|O-SP (n=39) | be_delivered | -73.92 [-82.62, -64.81] | -0.51 [-1.06, -0.17] |
| seen | fixed ADM-0|Q2/full|O-SP (n=39) | starvation_rate | 78.45 [68.22, 87.79] | 2.28 [0.27, 5.36] |
| seen | fixed ADM-0|Q2/full|O-SP (n=39) | gaming_delay_p95 | 38.34 [34.12, 42.34] | 35.92 [31.62, 39.95] |
| seen | toggle rule on Q2/full (th=0.4) (n=39) | sla_worst_flow | 31.08 [21.87, 40.43] | -12.91 [-19.53, -6.67] |
| seen | toggle rule on Q2/full (th=0.4) (n=39) | be_delivered | -63.01 [-70.23, -55.61] | 10.45 [8.40, 12.50] |
| seen | toggle rule on Q2/full (th=0.4) (n=39) | starvation_rate | 43.15 [37.08, 49.17] | -33.18 [-39.39, -27.09] |
| seen | toggle rule on Q2/full (th=0.4) (n=39) | gaming_delay_p95 | 42.38 [38.07, 46.42] | 41.42 [37.24, 45.33] |
| seen | RL, model-selected (ppo_chooser_s2) (n=39) | sla_worst_flow | 43.99 [31.21, 56.82] | 0.55 [-0.21, 1.45] |
| seen | RL, model-selected (ppo_chooser_s2) (n=39) | be_delivered | -63.62 [-71.18, -56.43] | 9.86 [5.86, 14.44] |
| seen | RL, model-selected (ppo_chooser_s2) (n=39) | starvation_rate | 44.09 [30.78, 56.81] | -32.25 [-47.02, -19.21] |
| seen | RL, model-selected (ppo_chooser_s2) (n=39) | gaming_delay_p95 | 40.52 [35.73, 45.18] | 38.20 [33.34, 42.88] |
| unseen | fixed ADM-0|Q2/full|O-SP (n=39) | sla_worst_flow | 44.00 [31.26, 56.80] | 0.55 [-0.21, 1.45] |
| unseen | fixed ADM-0|Q2/full|O-SP (n=39) | be_delivered | -69.25 [-75.66, -62.51] | -0.97 [-2.13, -0.15] |
| unseen | fixed ADM-0|Q2/full|O-SP (n=39) | starvation_rate | 76.72 [66.19, 86.43] | 2.77 [0.61, 5.54] |
| unseen | fixed ADM-0|Q2/full|O-SP (n=39) | gaming_delay_p95 | 38.34 [34.12, 42.34] | 35.92 [31.62, 39.95] |
| unseen | toggle rule on Q2/full (th=0.4) (n=39) | sla_worst_flow | 33.61 [23.44, 43.79] | -10.46 [-16.00, -5.11] |
| unseen | toggle rule on Q2/full (th=0.4) (n=39) | be_delivered | -58.27 [-64.13, -51.62] | 10.08 [8.31, 11.85] |
| unseen | toggle rule on Q2/full (th=0.4) (n=39) | starvation_rate | 42.34 [36.08, 48.55] | -32.05 [-37.48, -26.37] |
| unseen | toggle rule on Q2/full (th=0.4) (n=39) | gaming_delay_p95 | 42.21 [37.98, 46.15] | 41.56 [37.47, 45.35] |
| unseen | RL, model-selected (ppo_chooser_s2) (n=39) | sla_worst_flow | 44.00 [31.26, 56.80] | 0.55 [-0.21, 1.45] |
| unseen | RL, model-selected (ppo_chooser_s2) (n=39) | be_delivered | -59.91 [-67.26, -52.25] | 8.44 [5.22, 12.07] |
| unseen | RL, model-selected (ppo_chooser_s2) (n=39) | starvation_rate | 45.65 [33.69, 57.19] | -28.41 [-41.60, -16.43] |
| unseen | RL, model-selected (ppo_chooser_s2) (n=39) | gaming_delay_p95 | 40.44 [35.74, 45.06] | 38.32 [33.39, 43.05] |

## Versus the best fixed design chosen at packet level under this timing (6.5 rule over the 8 ADM-0 SP/SPF menu designs)

| set | best fixed (packet) | controller | worst-flow SLA diff | best-effort diff | starvation diff | gaming p95 diff |
|---|---|---|---|---|---|---|
| seen | fixed ADM-0|Q2/full|O-SP | fixed ADM-0|Q2/full|O-SP | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| seen | fixed ADM-0|Q2/full|O-SP | toggle rule on Q2/full (th=0.4) | -12.90 [-19.24, -6.77] | 10.92 [8.94, 12.91] | -35.30 [-40.76, -29.59] | 4.04 [3.34, 4.97] |
| seen | fixed ADM-0|Q2/full|O-SP | RL, model-selected (ppo_chooser_s2) | 0.00 [0.00, 0.00] | 10.31 [6.30, 14.87] | -34.36 [-49.66, -20.90] | 2.18 [1.31, 3.12] |
| unseen | fixed ADM-0|Q2/full|O-SP | fixed ADM-0|Q2/full|O-SP | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| unseen | fixed ADM-0|Q2/full|O-SP | toggle rule on Q2/full (th=0.4) | -10.39 [-15.78, -5.25] | 10.98 [9.05, 13.28] | -34.38 [-39.36, -29.00] | 3.86 [3.07, 4.85] |
| unseen | fixed ADM-0|Q2/full|O-SP | RL, model-selected (ppo_chooser_s2) | 0.00 [0.00, 0.00] | 9.34 [5.91, 13.13] | -31.07 [-44.21, -19.25] | 2.10 [1.32, 2.97] |
