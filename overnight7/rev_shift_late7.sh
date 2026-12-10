#!/bin/bash
# 30 Nov 2026: drop-late-only ablation. Pauses the 12 trainers, runs static_late on T1-T3 (15 runs), resumes.
cd "$(dirname "$0")/.."; PY=/home/g6/rl7venv/bin/python; LOG=results/shift_exp/logs/driver_late.log
say() { echo "$(date '+%d %b %H:%M') $*" | tee -a $LOG; }
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 SHIFT_SCEN_SET=T
PAT='dqn7.py pc'; PAT="${PAT}f"; PIDS=$(pgrep -f "$PAT"); KIDS=$(for p in $PIDS; do pgrep -P $p; done)
resume() { kill -CONT $PIDS $KIDS 2>/dev/null; say "trainers resumed"; }; trap resume EXIT
kill -STOP $KIDS $PIDS 2>/dev/null; say "trainers paused; static_late T1-T3"
$PY overnight7/rev_shift_run7.py all 14 static_late >> results/shift_exp/logs/runs_late.log 2>&1 && say "late runs done" || say "late runs FAILED"
