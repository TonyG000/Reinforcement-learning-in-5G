#!/bin/bash
# phase 2d: the 10 agents trained on live-style observations (plan: vault "Plan 14 Oct 2026 — agent observation fix")
cd /home/g6/Aly/open5gs-k8s-pcf/scripts/rl/ps_agent
R=/home/g6/Aly/open5gs-k8s-pcf/results/pktsched
export PHASE2C_OUT=$R/phase2d PHASE2C_OBS=$R/phase2d/obs_samples.json
L=$R/phase2d/run.log
echo "$(date +%T) training" >> $L
for s in 0 1 2 3 4; do
  nice -n 19 python3 phase2c_train.py --seed $s > $R/phase2d/train_s$s.stdout 2>&1 &
  nice -n 19 python3 phase2c_train.py --seed $s --shield > $R/phase2d/train_s${s}_shield.stdout 2>&1 &
done
wait
echo "$(date +%T) live-style evaluation" >> $L
unset PHASE2C_OBS
nice -n 19 python3 phase2d_eval.py $R/phase2b/eval_exhaustive.csv.gz $R/phase2d $R/phase2c >> $L 2>&1
echo "$(date +%T) PHASE2D DONE" >> $L
