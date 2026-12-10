# Packet-level replay of the S6 controllers, infeasible scenarios, timing 'frame_paced4ms'

Source: results/csv/packet_replay_frame_paced4ms.csv (config 16bec391fcf3) and controllers_with_oracle.csv / menu_fixed.csv (fluid); script PKT_PLACEMENT=frame scripts/rl/pl_packet.py replay. Not replayable (a pipeline outside ADM-0 x SP/SPF): 0 of 858 runs.

| set | controller | metric | packet: controller - best fixed | fluid: controller - best fixed |
|---|---|---|---|---|
| seen | fixed ADM-0|Q2/full|O-SP (n=39) | sla_worst_flow | 35.28 [23.52, 46.89] | 0.55 [-0.21, 1.45] |
| seen | fixed ADM-0|Q2/full|O-SP (n=39) | be_delivered | -21.89 [-26.77, -17.44] | -0.51 [-1.06, -0.17] |
| seen | fixed ADM-0|Q2/full|O-SP (n=39) | starvation_rate | 64.62 [53.35, 76.36] | 2.28 [0.27, 5.36] |
| seen | fixed ADM-0|Q2/full|O-SP (n=39) | gaming_delay_p95 | 36.95 [32.71, 40.99] | 35.92 [31.62, 39.95] |
| seen | toggle rule on Q2/full (th=0.4) (n=39) | sla_worst_flow | 22.22 [14.02, 30.87] | -12.91 [-19.53, -6.67] |
| seen | toggle rule on Q2/full (th=0.4) (n=39) | be_delivered | -10.96 [-15.29, -6.93] | 10.45 [8.40, 12.50] |
| seen | toggle rule on Q2/full (th=0.4) (n=39) | starvation_rate | 29.19 [19.81, 37.87] | -33.18 [-39.39, -27.09] |
| seen | toggle rule on Q2/full (th=0.4) (n=39) | gaming_delay_p95 | 41.45 [37.11, 45.44] | 41.42 [37.24, 45.33] |
| seen | RL, model-selected (ppo_chooser_s2) (n=39) | sla_worst_flow | 35.28 [23.52, 46.89] | 0.55 [-0.21, 1.45] |
| seen | RL, model-selected (ppo_chooser_s2) (n=39) | be_delivered | -11.56 [-18.04, -5.36] | 9.86 [5.86, 14.44] |
| seen | RL, model-selected (ppo_chooser_s2) (n=39) | starvation_rate | 30.26 [15.07, 45.19] | -32.25 [-47.02, -19.21] |
| seen | RL, model-selected (ppo_chooser_s2) (n=39) | gaming_delay_p95 | 39.14 [34.29, 43.92] | 38.20 [33.34, 42.88] |
| unseen | fixed ADM-0|Q2/full|O-SP (n=39) | sla_worst_flow | 35.19 [23.37, 46.68] | 0.55 [-0.21, 1.45] |
| unseen | fixed ADM-0|Q2/full|O-SP (n=39) | be_delivered | -21.92 [-26.01, -18.16] | -0.97 [-2.13, -0.15] |
| unseen | fixed ADM-0|Q2/full|O-SP (n=39) | starvation_rate | 63.93 [53.74, 73.79] | 2.77 [0.61, 5.54] |
| unseen | fixed ADM-0|Q2/full|O-SP (n=39) | gaming_delay_p95 | 36.95 [32.71, 40.99] | 35.92 [31.62, 39.95] |
| unseen | toggle rule on Q2/full (th=0.4) (n=39) | sla_worst_flow | 24.74 [15.50, 34.36] | -10.46 [-16.00, -5.11] |
| unseen | toggle rule on Q2/full (th=0.4) (n=39) | be_delivered | -10.92 [-14.41, -7.41] | 10.08 [8.31, 11.85] |
| unseen | toggle rule on Q2/full (th=0.4) (n=39) | starvation_rate | 29.49 [21.41, 37.19] | -32.05 [-37.48, -26.37] |
| unseen | toggle rule on Q2/full (th=0.4) (n=39) | gaming_delay_p95 | 41.30 [37.05, 45.28] | 41.56 [37.47, 45.35] |
| unseen | RL, model-selected (ppo_chooser_s2) (n=39) | sla_worst_flow | 35.19 [23.37, 46.68] | 0.55 [-0.21, 1.45] |
| unseen | RL, model-selected (ppo_chooser_s2) (n=39) | be_delivered | -12.56 [-18.21, -7.04] | 8.44 [5.22, 12.07] |
| unseen | RL, model-selected (ppo_chooser_s2) (n=39) | starvation_rate | 32.75 [18.60, 46.66] | -28.41 [-41.60, -16.43] |
| unseen | RL, model-selected (ppo_chooser_s2) (n=39) | gaming_delay_p95 | 39.11 [34.35, 43.79] | 38.32 [33.39, 43.05] |

## Versus the best fixed design chosen at packet level under this timing (6.5 rule over the 8 ADM-0 SP/SPF menu designs)

| set | best fixed (packet) | controller | worst-flow SLA diff | best-effort diff | starvation diff | gaming p95 diff |
|---|---|---|---|---|---|---|
| seen | fixed ADM-0|Q2/full|O-SP | fixed ADM-0|Q2/full|O-SP | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| seen | fixed ADM-0|Q2/full|O-SP | toggle rule on Q2/full (th=0.4) | -13.05 [-19.44, -7.01] | 10.94 [8.97, 12.94] | -35.43 [-40.82, -29.70] | 4.50 [3.61, 5.71] |
| seen | fixed ADM-0|Q2/full|O-SP | RL, model-selected (ppo_chooser_s2) | 0.00 [0.00, 0.00] | 10.33 [6.31, 14.88] | -34.36 [-49.66, -20.90] | 2.19 [1.31, 3.14] |
| unseen | fixed ADM-0|Q2/full|O-SP | fixed ADM-0|Q2/full|O-SP | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| unseen | fixed ADM-0|Q2/full|O-SP | toggle rule on Q2/full (th=0.4) | -10.45 [-15.87, -5.31] | 11.00 [9.08, 13.28] | -34.44 [-39.47, -29.06] | 4.36 [3.39, 5.61] |
| unseen | fixed ADM-0|Q2/full|O-SP | RL, model-selected (ppo_chooser_s2) | 0.00 [0.00, 0.00] | 9.36 [5.92, 13.18] | -31.18 [-44.46, -19.25] | 2.16 [1.35, 3.08] |
