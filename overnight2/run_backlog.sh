#!/bin/bash
# backlog sweeps B3 (96, 144 training mixes), B4 (rate +-20 %), B5 (C = 10, 40 Mbit/s), after the knee sweep
cd "$(dirname "$0")/.." || exit 1
until grep -q "knee: DONE" overnight2/logs/b1_knee.log; do sleep 15; done
for t in train96 train144 robust link; do
  nice -n 19 python3 overnight/sweep.py $t 31 > overnight2/logs/b_$t.log 2>&1
done
echo "BACKLOG SWEEPS DONE" >> overnight2/logs/b_backlog.log
