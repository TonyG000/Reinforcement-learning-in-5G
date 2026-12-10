#!/bin/bash
# 5 Nov 10:20: same-algorithm UPF-vs-PCF pairs on the testbed (Tony): the driver already runs PPO RL-UPF seed 1 after
# the DQN RL-UPF and PPO RL-PCF rows; this adds DQN RL-PCF (best seed by the testbed-distribution ramps, seed 2) on the
# four distributions once overnight7/driver7_deeprl.sh has written DEEPRL DONE, then regenerates the summary and figures.
cd /home/g6/Aly/open5gs-k8s-pcf
LOG=overnight7/logs/driver7.log
# 5 Nov 12:00: freeze the checkpoint at run time (the extensions overwrite *_best.zip while the testbed runs)
while ! grep -q "DEEPRL DONE" $LOG; do sleep 120; done
cp -p results/v7/ppo/dqn_pcf_seed2_best.zip results/v7/ppo/dqn_pcf_seed2_best_testbed.zip; cp -p results/v7/ppo/dqn_pcf_seed2_best.json results/v7/ppo/dqn_pcf_seed2_best_testbed.json
ARM=dqnpcf:results/v7/ppo/dqn_pcf_seed2_best_testbed.zip
echo "DQNPCF WAIT $(date)" >> $LOG
while ! grep -q "DEEPRL DONE" $LOG; do sleep 120; done
for DIST in balanced gaming-heavy video-heavy voice-video; do
  nice -n 19 python3 overnight7/live7.py run "$ARM" $DIST 1 > overnight7/logs/deeprl_dqnpcf_$DIST.log 2>&1
  echo "$ARM $DIST done $(date)" >> $LOG
done
nice -n 19 python3 overnight7/summary7.py > overnight7/logs/summary7.log 2>&1
nice -n 19 python3 overnight7/figures7.py > overnight7/logs/figures7.log 2>&1
echo "DQNPCF DONE $(date)" >> $LOG
