#!/bin/bash
# Sensitivity check (14 Oct 2026): the whole phase-2c pipeline with the simulator's scoring offset of 0.65 ms
# (PS_SCORE_OFFSET_MS, ps_study3.py). Frozen results in results/pktsched/phase2c/ are not touched.
cd /home/g6/Aly/open5gs-k8s-pcf/scripts/rl/ps_agent
export PS_SCORE_OFFSET_MS=0.65
export PHASE2C_OUT=/home/g6/Aly/open5gs-k8s-pcf/results/pktsched/phase2c_off065
export EVAL_PATH=$PHASE2C_OUT/eval_exhaustive.csv.gz
export AGENT_DIR=$PHASE2C_OUT
mkdir -p $PHASE2C_OUT
L=$PHASE2C_OUT/run.log
echo "$(date +%T) table" >> $L
nice -n 10 python3 phase2c_table.py 28 >> $L 2>&1 || { echo FAILED table >> $L; exit 1; }
echo "$(date +%T) test evaluation" >> $L
nice -n 10 python3 phase2b_eval.py run 28 >> $L 2>&1 || { echo FAILED eval >> $L; exit 1; }
echo "$(date +%T) training" >> $L
for s in 0 1 2 3 4; do
  nice -n 10 python3 phase2c_train.py --seed $s > $PHASE2C_OUT/train_s$s.stdout 2>&1 &
  nice -n 10 python3 phase2c_train.py --seed $s --shield > $PHASE2C_OUT/train_s${s}_shield.stdout 2>&1 &
done
wait
echo "$(date +%T) report" >> $L
python3 phase2b_eval.py report >> $L 2>&1
echo "$(date +%T) OFFSET DONE" >> $L
