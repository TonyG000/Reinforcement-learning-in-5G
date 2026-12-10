#!/bin/bash
# 2 Dec 2026 evening: resume what was deferred for the 17:00 deadline. Order: (1) resume the paused RL-PCF 4pc-tail trainers;
# (2) finish the 3 C-set sweep cells (voice-video 1.2, gaming-heavy 0.8, video-heavy 0.8), table, oracle runs, analysis_C, writeup_C;
# (3) stress-cell sweeps (E); (4) when the trainers finish: ramp-score their checkpoints and run the pcf_base arm on S1-S4 is NOT
# automatic (base differs per scenario) -> handled next day by hand.
cd "$(dirname "$0")/.."
PY=/home/g6/rl7venv/bin/python; PD=/home/g6/flagship_venv/bin/python; LOG=results/shift_exp/logs/driver_resume.log
say() { echo "$(date '+%d %b %H:%M') $*" | tee -a $LOG; }
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
say "resume: trainers CONT"; kill -CONT $(cat results/shift_exp/logs/paused_trainers_2dec.txt) 2>/dev/null
export SHIFT_SCEN_SET=C
say "C sweep resume ($(wc -l < results/shift_exp/sweep/sweep.jsonl) rows)"
$PY overnight7/rev_shift_sweep7.py sweep 12 >> results/shift_exp/logs/sweep_C.log 2>&1 || { say "sweep FAILED"; exit 1; }
$PY overnight7/rev_shift_sweep7.py table >> results/shift_exp/logs/sweep_C.log 2>&1 || { say "table FAILED"; exit 1; }
say "C oracle runs"; $PY overnight7/rev_shift_run7.py all 12 oracle >> results/shift_exp/logs/runs_C.log 2>&1 || say "oracle FAILED"
say "C analysis"; $PY overnight7/rev_shift_analysis7.py > results/shift_exp/logs/analysis_C.log 2>&1 || say "analysis FAILED"
$PD overnight7/rev_shift_writeup7.py >> results/shift_exp/logs/analysis_C.log 2>&1 || say "writeup FAILED (non-fatal)"
say "C done: results/shift_exp/analysis_C/"
unset SHIFT_SCEN_SET
mkdir -p results/shift_exp/sweep_stress
say "stress sweep"; SWEEP_OUT=results/shift_exp/sweep_stress SWEEP_CELLS="balanced-heavy3:1.2,manyflows:1.2,video-heavy:1.4" $PY overnight7/rev_shift_sweep7.py sweep 12 >> results/shift_exp/logs/sweep_E.log 2>&1 || say "stress sweep FAILED"
say "resume driver done"
