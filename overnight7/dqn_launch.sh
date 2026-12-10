#!/bin/bash
# Launch the DQN trainings once the testbed driver has finished (BANDIT DONE), beside the resumed PPO runs (4 Nov evening).
cd "$(dirname "$0")/.." || exit 1
until grep -q "BANDIT DONE" overnight7/logs/driver7.log; do sleep 120; done
sleep 90
for spec in "upf 0" "upf 1" "pcf 0"; do
  set -- $spec
  nohup nice -n 5 python3 overnight7/dqn7.py $1 $2 4 300000 > overnight7/logs/dqn_$1_seed$2.log 2>&1 &
  echo "dqn $1 seed $2 pid $! $(date)"
done
echo "DQN LAUNCHED $(date)"
