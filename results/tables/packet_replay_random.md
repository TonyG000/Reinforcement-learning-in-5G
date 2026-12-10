# Packet-level replay of the S6 controllers, infeasible scenarios, timing 'random'

Source: results/csv/packet_replay_random.csv (config ddf65df3d192) and controllers_with_oracle.csv / menu_fixed.csv (fluid); script PKT_PLACEMENT=random scripts/rl/pl_packet.py replay. Not replayable (a pipeline outside ADM-0 x SP/SPF): 0 of 858 runs.

| set | controller | metric | packet: controller - best fixed | fluid: controller - best fixed |
|---|---|---|---|---|
| seen | fixed ADM-0|Q2/full|O-SP (n=39) | sla_worst_flow | 0.51 [-0.18, 1.28] | 0.55 [-0.21, 1.45] |
| seen | fixed ADM-0|Q2/full|O-SP (n=39) | be_delivered | -0.54 [-1.12, -0.19] | -0.51 [-1.06, -0.17] |
| seen | fixed ADM-0|Q2/full|O-SP (n=39) | starvation_rate | 2.41 [0.32, 5.68] | 2.28 [0.27, 5.36] |
| seen | fixed ADM-0|Q2/full|O-SP (n=39) | gaming_delay_p95 | 35.81 [31.50, 39.82] | 35.92 [31.62, 39.95] |
| seen | toggle rule on Q2/full (th=0.4) (n=39) | sla_worst_flow | -12.79 [-19.35, -6.47] | -12.91 [-19.53, -6.67] |
| seen | toggle rule on Q2/full (th=0.4) (n=39) | be_delivered | 10.42 [8.36, 12.49] | 10.45 [8.40, 12.50] |
| seen | toggle rule on Q2/full (th=0.4) (n=39) | starvation_rate | -33.06 [-39.31, -26.93] | -33.18 [-39.39, -27.09] |
| seen | toggle rule on Q2/full (th=0.4) (n=39) | gaming_delay_p95 | 41.16 [37.07, 44.96] | 41.42 [37.24, 45.33] |
| seen | RL, model-selected (ppo_chooser_s2) (n=39) | sla_worst_flow | 0.51 [-0.18, 1.28] | 0.55 [-0.21, 1.45] |
| seen | RL, model-selected (ppo_chooser_s2) (n=39) | be_delivered | 9.82 [5.83, 14.42] | 9.86 [5.86, 14.44] |
| seen | RL, model-selected (ppo_chooser_s2) (n=39) | starvation_rate | -32.12 [-46.83, -19.14] | -32.25 [-47.02, -19.21] |
| seen | RL, model-selected (ppo_chooser_s2) (n=39) | gaming_delay_p95 | 38.11 [33.28, 42.78] | 38.20 [33.34, 42.88] |
| unseen | fixed ADM-0|Q2/full|O-SP (n=39) | sla_worst_flow | 0.54 [-0.19, 1.35] | 0.55 [-0.21, 1.45] |
| unseen | fixed ADM-0|Q2/full|O-SP (n=39) | be_delivered | -1.12 [-2.55, -0.17] | -0.97 [-2.13, -0.15] |
| unseen | fixed ADM-0|Q2/full|O-SP (n=39) | starvation_rate | 3.10 [0.81, 6.17] | 2.77 [0.61, 5.54] |
| unseen | fixed ADM-0|Q2/full|O-SP (n=39) | gaming_delay_p95 | 35.81 [31.50, 39.83] | 35.92 [31.62, 39.95] |
| unseen | toggle rule on Q2/full (th=0.4) (n=39) | sla_worst_flow | -10.31 [-15.91, -4.97] | -10.46 [-16.00, -5.11] |
| unseen | toggle rule on Q2/full (th=0.4) (n=39) | be_delivered | 9.94 [8.21, 11.63] | 10.08 [8.31, 11.85] |
| unseen | toggle rule on Q2/full (th=0.4) (n=39) | starvation_rate | -31.51 [-37.20, -25.62] | -32.05 [-37.48, -26.37] |
| unseen | toggle rule on Q2/full (th=0.4) (n=39) | gaming_delay_p95 | 41.25 [37.22, 45.01] | 41.56 [37.47, 45.35] |
| unseen | RL, model-selected (ppo_chooser_s2) (n=39) | sla_worst_flow | 0.54 [-0.19, 1.35] | 0.55 [-0.21, 1.45] |
| unseen | RL, model-selected (ppo_chooser_s2) (n=39) | be_delivered | 8.30 [5.09, 11.90] | 8.44 [5.22, 12.07] |
| unseen | RL, model-selected (ppo_chooser_s2) (n=39) | starvation_rate | -28.08 [-41.30, -16.15] | -28.41 [-41.60, -16.43] |
| unseen | RL, model-selected (ppo_chooser_s2) (n=39) | gaming_delay_p95 | 38.20 [33.32, 42.92] | 38.32 [33.39, 43.05] |

## Versus the best fixed design chosen at packet level under this timing (6.5 rule over the 8 ADM-0 SP/SPF menu designs)

| set | best fixed (packet) | controller | worst-flow SLA diff | best-effort diff | starvation diff | gaming p95 diff |
|---|---|---|---|---|---|---|
| seen | fixed ADM-0|Q2/split|O-SP | fixed ADM-0|Q2/full|O-SP | 0.51 [-0.18, 1.28] | -0.54 [-1.12, -0.19] | 2.41 [0.32, 5.68] | 35.81 [31.50, 39.82] |
| seen | fixed ADM-0|Q2/split|O-SP | toggle rule on Q2/full (th=0.4) | -12.79 [-19.35, -6.47] | 10.42 [8.36, 12.49] | -33.06 [-39.31, -26.93] | 41.16 [37.07, 44.96] |
| seen | fixed ADM-0|Q2/split|O-SP | RL, model-selected (ppo_chooser_s2) | 0.51 [-0.18, 1.28] | 9.82 [5.83, 14.42] | -32.12 [-46.83, -19.14] | 38.11 [33.28, 42.78] |
| unseen | fixed ADM-0|Q2/split|O-SP | fixed ADM-0|Q2/full|O-SP | 0.54 [-0.19, 1.35] | -1.12 [-2.55, -0.17] | 3.10 [0.81, 6.17] | 35.81 [31.50, 39.83] |
| unseen | fixed ADM-0|Q2/split|O-SP | toggle rule on Q2/full (th=0.4) | -10.31 [-15.91, -4.97] | 9.94 [8.21, 11.63] | -31.51 [-37.20, -25.62] | 41.25 [37.22, 45.01] |
| unseen | fixed ADM-0|Q2/split|O-SP | RL, model-selected (ppo_chooser_s2) | 0.54 [-0.19, 1.35] | 8.30 [5.09, 11.90] | -28.08 [-41.30, -16.15] | 38.20 [33.32, 42.92] |
