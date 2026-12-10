#!/bin/bash
# 29 Nov 2026: second-stage driver after the PC2 reboot of 28 Nov 17:49 killed rev_shift_driver7.sh and the 12 RL-PCF trainers.
# Resumes the trainers from their last saved model + replay buffer (RL_RESUME7=1), re-runs the crashed pcf_default arm (cached runs
# are kept), then waits for training, scores the checkpoints, runs the RL-PCF (B*-base) arm and the analysis. Log: driver.log
cd "$(dirname "$0")/.."
PY=/home/g6/rl7venv/bin/python; LOG=results/shift_exp/logs/driver.log
say() { echo "$(date '+%d %b %H:%M') $*" | tee -a $LOG; }
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 RL_RESUME7=1
say "driver-c start (resume after reboot, trainers launched 30 s apart)"
BASES=$(grep -h "^launched RL-PCF base" results/shift_exp/logs/launch.log | awk '{print $4}' | sort -u)
for B in $BASES; do for S in 0 1 2; do bash overnight7/rev_shift_train7.sh $PY "$B" $S 3; sleep 30; done; done
say "resumed $(echo "$BASES" | wc -w) bases x 3 seeds"
say "re-running pcf_default arm"; $PY overnight7/rev_shift_run7.py all 4 pcf_default >> results/shift_exp/logs/runs_testonly.log 2>&1 && say "pcf_default arm done" || say "pcf_default arm FAILED (see runs_testonly.log)"
sleep 60; while pgrep -f "dqn7.py pcf" >/dev/null; do sleep 600; done; say "training finished"
DIRS=$(ls -d results/shift_exp/train/beta0.2_pcfbase-*/ckpt 2>/dev/null)
if [ -n "$DIRS" ]; then say "scoring new checkpoints on the ramps"; $PY overnight7/rev_conv_eval7.py 8 $DIRS >> results/shift_exp/logs/conv_eval_pcfbase.log 2>&1; fi
say "running RL-PCF (B*-base) arm"; $PY overnight7/rev_shift_run7.py all 6 pcf_base >> results/shift_exp/logs/runs_pcfbase.log 2>&1 && say "pcf_base arm done" || say "pcf_base arm FAILED"
say "analysis"; $PY overnight7/rev_shift_analysis7.py > results/shift_exp/logs/analysis.log 2>&1 && say "driver-b done: results/shift_exp/analysis/" || say "analysis FAILED (see analysis.log)"
