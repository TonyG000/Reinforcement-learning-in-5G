#!/bin/bash
# 5 Nov 10:40: deep RL factorial on all 34 distributions (4 testbed + 30 random) for the CDF figure; waits until the
# host has >= 16 GB available (the trainings hold most of the memory; a memory crunch once broke the PFCP association).
# fqi_eval7 writes eval7_factorial.md / eval7_raw.json and, because EVAL_ONLY is set, eval7_bandit.{md,json}: those
# are backed up first and the new outputs renamed to *_deeprl_all.*
cd /home/g6/Aly/open5gs-k8s-pcf
LOG=overnight7/logs/driver7.log
echo "FACTORIAL-ALL WAIT $(date)" >> $LOG
while [ "$(free -g | awk '/Mem/ {print $7}')" -lt 12 ]; do sleep 300; done   # 5 Nov 13:55: threshold lowered from 16 to 12 GB, 5 workers
echo "FACTORIAL-ALL START $(date) avail $(free -g | awk '/Mem/ {print $7}') GB" >> $LOG
B=results/v7/fqi/bak_5nov; mkdir -p $B
for f in eval7_factorial.md eval7_raw.json eval7_bandit.md eval7_bandit.json; do [ -f results/v7/fqi/$f ] && cp -p results/v7/fqi/$f $B/; done
OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 EVAL_ONLY="PPO,DQN,best single safe,threshold rule,fixed PCF-reach" nice -n 10 python3 overnight7/fqi_eval7.py 6 > overnight7/logs/fqi_eval7_all.log 2>&1
mv results/v7/fqi/eval7_factorial.md results/v7/fqi/eval7_factorial_deeprl_all.md
mv results/v7/fqi/eval7_raw.json results/v7/fqi/eval7_raw_deeprl_all.json
mv results/v7/fqi/eval7_bandit.md results/v7/fqi/eval7_deeprl_all.md
mv results/v7/fqi/eval7_bandit.json results/v7/fqi/eval7_deeprl_all.json
cp -p $B/* results/v7/fqi/
echo "FACTORIAL-ALL DONE $(date)" >> $LOG
