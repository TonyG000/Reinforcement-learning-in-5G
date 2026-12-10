#!/bin/sh
# 14 Oct 2026: adaptive agents (table-trained, 528 configurations, no EDF) and everything after them
cd /home/g6/Aly/open5gs-k8s-pcf/scripts/rl/ps_agent
R=/home/g6/Aly/open5gs-k8s-pcf/results/pktsched
L=$R/phase2c/run_rest2.log
echo "$(date +%T) waiting for the score table" >> $L
while ! grep -q 'table done' $R/phase2c/table.log 2>/dev/null; do sleep 60; done
echo "$(date +%T) training 10 agents" >> $L
for s in 0 1 2 3 4; do
  python3 phase2c_train.py --seed $s > $R/phase2c/train_s$s.stdout 2>&1 &
  python3 phase2c_train.py --seed $s --shield > $R/phase2c/train_s${s}_shield.stdout 2>&1 &
done
wait
echo "$(date +%T) agents trained: $(ls $R/phase2c/train_s*.csv.done | wc -l) of 10" >> $L
while pgrep -f 'python3 [p]hase2b_eval.py run' >/dev/null; do sleep 60; done
echo "$(date +%T) test evaluation" >> $L
AGENT_DIR=$R/phase2c python3 phase2b_eval.py report >> $L 2>&1
echo "$(date +%T) per-model analysis" >> $L
(cd ../ps_theory && python3 v3_analysis.py) >> $L 2>&1
echo "$(date +%T) READY FOR TESTBED (checkpoint)" >> $L
touch $R/phase2c/READY_FOR_TESTBED
