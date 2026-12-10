#!/bin/bash
# 2 Dec 2026: stress-cell static sweeps (diagnostic: does any fixed queue layout / drop rule fall far from the optimum?). Waits for D.
cd "$(dirname "$0")/.."
PY=/home/g6/rl7venv/bin/python; LOG=results/shift_exp/logs/driver_E.log
say() { echo "$(date '+%d %b %H:%M') $*" | tee -a $LOG; }
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
say "E driver start: waiting for the D driver"
while ! tail -n 1 results/shift_exp/logs/driver_D.log | grep -qE "D driver done|aborts"; do sleep 120; done
mkdir -p results/shift_exp/sweep_stress
say "stress sweep: balanced-heavy3 1.2, manyflows 1.2, video-heavy 1.4 (528 x 5 seeds each)"
SWEEP_OUT=results/shift_exp/sweep_stress SWEEP_CELLS="balanced-heavy3:1.2,manyflows:1.2,video-heavy:1.4" $PY overnight7/rev_shift_sweep7.py sweep 15 >> results/shift_exp/logs/sweep_E.log 2>&1 || { say "stress sweep FAILED"; exit 1; }
say "E driver done"
