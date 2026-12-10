#!/bin/bash
# 29 Nov 2026 20:10: eval-only fairness fix. Waits for the early pcf_base pass to finish, pauses the 12 trainers, runs T1-T3
# (both agents start on the published default pipeline at voice-video 0.8, then overload) for static / oracle / upf / pcf_default
# with the SAME published checkpoints (120 runs), then analysis -> results/shift_exp/analysis_T/ and write-up -> writeup_T/.
cd "$(dirname "$0")/.."
PY=/home/g6/rl7venv/bin/python; PD=/home/g6/flagship_venv/bin/python; LOG=results/shift_exp/logs/driver_T.log
say() { echo "$(date '+%d %b %H:%M') $*" | tee -a $LOG; }
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 SHIFT_SCEN_SET=T
say "T driver start: waiting for the early pass"
while ! grep -qE "early pass done|FAILED" results/shift_exp/logs/driver_early.log; do sleep 60; done
PAT='dqn7.py pc'; PAT="${PAT}f"
PIDS=$(pgrep -f "$PAT"); KIDS=$(for p in $PIDS; do pgrep -P $p; done)
resume() { kill -CONT $PIDS $KIDS 2>/dev/null; say "trainers resumed"; }
trap resume EXIT
kill -STOP $KIDS $PIDS 2>/dev/null; say "trainers paused; running T1-T3 x {static, oracle, upf, pcf_default} (120 runs)"
$PY overnight7/rev_shift_run7.py all 14 static,oracle,upf,pcf_default >> results/shift_exp/logs/runs_T.log 2>&1 || { say "T runs FAILED"; exit 1; }
say "analysis"; $PY overnight7/rev_shift_analysis7.py > results/shift_exp/logs/analysis_T.log 2>&1 || { say "analysis FAILED"; exit 1; }
$PD overnight7/rev_shift_writeup7.py >> results/shift_exp/logs/analysis_T.log 2>&1 || say "writeup FAILED (non-fatal)"
say "T driver done: results/shift_exp/analysis_T/ and writeup_T/"
