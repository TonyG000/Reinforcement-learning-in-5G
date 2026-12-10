# Convergence: RL-UPF vs RL-PCF (simulator table, objective `sla`)

Learning curves: rollouts and steps to converge, RL-UPF vs RL-PCF, against a heuristic and a fixed baseline.

Environment = the training table of the multi-SLA study (results/v7/train_sweep.jsonl: score7 of every setup on every
training mix, one seed). A rollout = one 4-minute segment on a mix drawn at random from the training mixes; within it the
learner makes one decision per decision interval (RL-UPF: 10 s -> 24 steps; RL-PCF: 60 s -> 4 steps), each observing the
mix's state with 5 % measurement noise on the loads and receiving score7 of the chosen setup plus N(0, 0.5) noise. The
learner is the deployed policy's own model (gradient-boosted regressor of score7 from state and setup features) trained
online: epsilon-greedy (0.1) over its action set, refit after every rollout (every 5th after rollout 20). Performance =
mean gap to the oracle on the 15 held-out ramp points (results/v7/sweep.jsonl, two seeds), evaluated after each refit.
Converged = first rollout after which the gap stays within 1 point of its final level (mean of the last 20 % of rollouts).
References: the threshold heuristic (best training setup per regime), strict priority with the vendor default, the best
single safe setup. Three learner seeds; the band is min-max over seeds.
Usage: python3 overnight7/learn7.py [rollouts]   -> results/v7/convergence7.{json,md,png}

| learner | action set | decision interval | rollouts to converge | steps to converge | final gap to oracle (ramp points) |
|---|---|---|---|---|---|
| RL-UPF | 528 setups | 10 s | 987.5 | 23700.0 | 3.35 |
| RL-PCF | 8 setups | 60 s | 932.5 | 3730.0 | 15.35 |

References (no learning): threshold heuristic 12.99; strict priority (vendor default) 15.00; best single safe (fixed) 13.85.

![convergence](convergence7.png)
