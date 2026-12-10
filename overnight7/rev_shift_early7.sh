#!/bin/bash
# 29 Nov 2026 20:00: EARLY pass of the retrained RL-PCF arm on the checkpoints saved so far (<= 73,728 steps of 300k), because the
# results are needed on 30 Nov. Pauses the 12 trainers (SIGSTOP) to free the CPU, scores the saved checkpoints on the ramps, runs the
# pcf_base arm, analysis + write-up, then MOVES the pcf_base runs to results/shift_exp/runs_early74k/ and the analysis to
# analysis_base74k/ so that driver-b regenerates the arm from the full 300k checkpoints later. Resumes the trainers on exit.
cd "$(dirname "$0")/.."
PY=/home/g6/rl7venv/bin/python; PD=/home/g6/flagship_venv/bin/python; LOG=results/shift_exp/logs/driver_early.log
say() { echo "$(date '+%d %b %H:%M') $*" | tee -a $LOG; }
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
PAT='dqn7.py pc'; PAT="${PAT}f"
PIDS=$(pgrep -f "$PAT"); KIDS=$(for p in $PIDS; do pgrep -P $p; done)
resume() { kill -CONT $PIDS $KIDS 2>/dev/null; say "trainers resumed ($(echo $PIDS | wc -w) parents)"; }
trap resume EXIT
kill -STOP $KIDS $PIDS 2>/dev/null; say "early pass start: trainers paused ($(echo $PIDS | wc -w) parents, $(echo $KIDS | wc -w) env workers)"
DIRS=$(ls -d results/shift_exp/train/beta0.2_pcfbase-*/ckpt)
say "scoring saved checkpoints on the ramps"; $PY overnight7/rev_conv_eval7.py 14 $DIRS >> results/shift_exp/logs/conv_eval_pcfbase_early.log 2>&1 || { say "conv_eval FAILED"; exit 1; }
say "running RL-PCF (B*-base, retrained <=74k) arm"; $PY overnight7/rev_shift_run7.py all 14 pcf_base >> results/shift_exp/logs/runs_pcfbase_early.log 2>&1 || { say "pcf_base arm FAILED"; exit 1; }
say "analysis"; $PY overnight7/rev_shift_analysis7.py > results/shift_exp/logs/analysis_base74k.log 2>&1 || { say "analysis FAILED"; exit 1; }
SHIFT_PCF_ARM=pcf_base $PD overnight7/rev_shift_writeup7.py >> results/shift_exp/logs/analysis_base74k.log 2>&1 || say "writeup FAILED (non-fatal)"
mv results/shift_exp/analysis results/shift_exp/analysis_base74k; [ -d results/shift_exp/writeup ] && mv results/shift_exp/writeup results/shift_exp/writeup_base74k
mkdir -p results/shift_exp/runs_early74k; mv results/shift_exp/runs/pcf_base_* results/shift_exp/runs_early74k/
say "early pass done: results/shift_exp/analysis_base74k/ and writeup_base74k/ (pcf_base runs moved to runs_early74k/)"
