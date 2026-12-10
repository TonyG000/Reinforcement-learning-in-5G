#!/bin/bash
# T5: train the three agents x seeds in parallel (2 torch threads each), logs in overnight/logs/.
# Usage: overnight/run_t5.sh [updates] [seeds...]   e.g. overnight/run_t5.sh 3000 0 1 2 3 4
cd "$(dirname "$0")/.." || exit 1
UPD=${1:-3000}; shift
SEEDS=${@:-0 1 2 3 4}
mkdir -p overnight/logs results/grid_sweep/agents
for s in $SEEDS; do
  for a in pcf upf masked; do
    if [ -f results/grid_sweep/agents/${a}_s${s}.done ]; then echo "skip ${a}_s${s}"; continue; fi
    nohup nice -n 19 python3 overnight/agents.py --agent $a --seed $s --updates $UPD > overnight/logs/t5_${a}_s${s}.log 2>&1 &
  done
done
wait
echo "T5 DONE" >> overnight/logs/t5_done.log
