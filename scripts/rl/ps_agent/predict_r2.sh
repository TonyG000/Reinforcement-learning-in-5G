#!/bin/bash
# Frozen simulator predictions for live repetition 2 (new traffic), saved before its testbed runs: fixed policies,
# simulator as used so far (offset 0) and with the 0.65 ms scoring offset. Also the offset-0.65 prediction for rep 1.
cd /home/g6/Aly/open5gs-k8s-pcf/scripts/rl/ps_agent
L=/home/g6/Aly/open5gs-k8s-pcf/results/pktsched/live_cont/predict_r2.log
for pol in "fixed:1pf|OHOL|WFQ-pdb|FIFO|late|none" "fixed:1pc|-|SP|FIFO|tail|none"; do
  for off in 0 0.65; do
    PS_SCORE_OFFSET_MS=$off nice -n 5 python3 live_sim.py "$pol" 4 2 >> $L 2>&1
  done
  PS_SCORE_OFFSET_MS=0.65 nice -n 5 python3 live_sim.py "$pol" 4 1 >> $L 2>&1
done
PS_SCORE_OFFSET_MS=0.65 nice -n 5 python3 live_sim.py /home/g6/Aly/open5gs-k8s-pcf/results/pktsched/live_cont/runs/live_agent__r1__20261014_022349 4 >> $L 2>&1
echo "$(date +%T) PREDICT DONE" >> $L
