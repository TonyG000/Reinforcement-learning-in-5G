#!/bin/bash
# 5 Nov 18:30: every 10 min pull PC2's revision training outputs to results/rev_nov5/pc2/, and start the next queued run:
# on the host when fewer than 7 DQN trainers run and more than 18 GB are available (6 Nov 11:55: raised from 14; the eval workers free ~5 GB between passes and let a PPO run slip in at 8 GB), else on PC2 when it runs fewer than 8.
# Queue file: results/rev_nov5/queue.txt (lines "beta agent seed [n_envs] [dqn|ppo]").
cd "$(dirname "$0")/.."
PC2=192.168.100.2
while true; do
  rsync -a --exclude "*_replay.pkl" $PC2:~/rl7/results/rev_nov5/train/ results/rev_nov5/pc2/train/ 2>/dev/null
  rsync -a $PC2:~/rl7/results/rev_nov5/logs/ results/rev_nov5/pc2/logs/ 2>/dev/null
  if [ -s results/rev_nov5/queue.txt ]; then
    n=$(ps -C python3 -o cmd | grep -c "dqn7.py\|ppo7.py"); avail=$(free -g | awk '/Mem/ {print $7}')
    n2=$(ssh $PC2 'ps -o cmd -C python | grep -c "dqn7.py\|ppo7.py"' 2>/dev/null || echo 99)
    if [ "$n" -lt 7 ] && [ "$avail" -gt 18 ]; then
      line=$(head -1 results/rev_nov5/queue.txt); sed -i 1d results/rev_nov5/queue.txt; set -- $line; overnight7/rev_train7.sh python3 $1 $2 $3 ${4:-3} ${5:-dqn} $6
    elif [ "$n2" -lt 8 ]; then
      line=$(head -1 results/rev_nov5/queue.txt); sed -i 1d results/rev_nov5/queue.txt; set -- $line
      ssh $PC2 "cd ~/rl7 && overnight7/rev_train7.sh /home/g6/rl7venv/bin/python $1 $2 $3 ${4:-3} ${5:-dqn} $6" | tee -a results/rev_nov5/logs/launch.log
    fi
  fi
  sleep 600
done
