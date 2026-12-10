#!/bin/bash
# 2 Dec 2026 (Prof. Limam TODO l.451): C0 load-only + C1-C3 composition-only shifts, same start as T. Agent/static arms first (published
# checkpoints, no training), then the 3 missing sweep cells (voice-video 1.2, gaming-heavy 0.8, video-heavy 0.8) for the oracle, then oracle,
# analysis -> results/shift_exp/analysis_C/, write-up -> writeup_C/.
cd "$(dirname "$0")/.."
PY=/home/g6/rl7venv/bin/python; PD=/home/g6/flagship_venv/bin/python; LOG=results/shift_exp/logs/driver_C.log
say() { echo "$(date '+%d %b %H:%M') $*" | tee -a $LOG; }
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 SHIFT_SCEN_SET=C
say "C driver (re)start (uptime $(uptime -p))"
$PY overnight7/rev_shift_run7.py all 15 static,static_late,upf,pcf_default >> results/shift_exp/logs/runs_C.log 2>&1 || { say "C agent runs FAILED"; exit 1; }
say "agent/static runs done; sweep of 3 new cells"
$PY overnight7/rev_shift_sweep7.py sweep 15 >> results/shift_exp/logs/sweep_C.log 2>&1 || { say "sweep FAILED"; exit 1; }
$PY overnight7/rev_shift_sweep7.py table >> results/shift_exp/logs/sweep_C.log 2>&1 || { say "table FAILED"; exit 1; }
say "sweep done; oracle runs"
$PY overnight7/rev_shift_run7.py all 15 oracle >> results/shift_exp/logs/runs_C.log 2>&1 || { say "oracle runs FAILED"; exit 1; }
say "analysis"; $PY overnight7/rev_shift_analysis7.py > results/shift_exp/logs/analysis_C.log 2>&1 || { say "analysis FAILED"; exit 1; }
$PD overnight7/rev_shift_writeup7.py >> results/shift_exp/logs/analysis_C.log 2>&1 || say "writeup FAILED (non-fatal)"
say "C driver done: results/shift_exp/analysis_C/ and writeup_C/"
