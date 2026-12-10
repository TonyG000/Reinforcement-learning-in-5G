#!/bin/bash
# simulator replays of the two rep-2 agent runs (their own decisions), offsets 0 and 0.65
cd /home/g6/Aly/open5gs-k8s-pcf/scripts/rl/ps_agent
L=/home/g6/Aly/open5gs-k8s-pcf/results/pktsched/live_cont/replay_r2.log
for d in /home/g6/Aly/open5gs-k8s-pcf/results/pktsched/live_cont/runs/live_agent__r2__*; do
  for off in 0 0.65; do PS_SCORE_OFFSET_MS=$off python3 live_sim.py $d 12 >> $L 2>&1; done
done
echo "$(date +%T) REPLAY DONE" >> $L
