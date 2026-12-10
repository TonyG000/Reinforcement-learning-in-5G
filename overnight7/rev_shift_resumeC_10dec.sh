#!/bin/bash
# 10 Dec 2026: PC2 rebooted 2 Dec 19:43 and killed the resume driver. Finish only the C-set sweep (video-heavy 0.8 remainder),
# table, oracle runs, analysis_C, writeup_C. Trainers and stress sweep are not restarted here.
cd "$(dirname "$0")/.."
PY=/home/g6/rl7venv/bin/python; PD=/home/g6/flagship_venv/bin/python; LOG=results/shift_exp/logs/driver_resume.log
say() { echo "$(date '+%d %b %H:%M') $*" | tee -a $LOG; }
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 SHIFT_SCEN_SET=C
say "C sweep resume after 2 Dec reboot ($(wc -l < results/shift_exp/sweep/sweep.jsonl) rows)"
$PY overnight7/rev_shift_sweep7.py sweep 12 >> results/shift_exp/logs/sweep_C.log 2>&1 || { say "sweep FAILED"; exit 1; }
$PY overnight7/rev_shift_sweep7.py table >> results/shift_exp/logs/sweep_C.log 2>&1 || { say "table FAILED"; exit 1; }
say "C oracle runs"; $PY overnight7/rev_shift_run7.py all 12 oracle >> results/shift_exp/logs/runs_C.log 2>&1 || say "oracle FAILED"
say "C analysis"; $PY overnight7/rev_shift_analysis7.py > results/shift_exp/logs/analysis_C.log 2>&1 || say "analysis FAILED"
$PD overnight7/rev_shift_writeup7.py >> results/shift_exp/logs/analysis_C.log 2>&1 || say "writeup FAILED (non-fatal)"
say "C done: results/shift_exp/analysis_C/"
