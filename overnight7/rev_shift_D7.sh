#!/bin/bash
# 2 Dec 2026, follow-up tests for Prof. Limam's TODOs, run after the C driver: (a) l.420 state-aware non-learning lookup baseline on
# S1-S4, T1-T3, C0-C3 (nearest swept cell -> its best static configuration); (b) l.378 buffer sensitivity: static re-run of the
# 8 published RL-PCF configurations, their drop-late twins, the fixed baseline and every cell's B* with buffers sized by the local
# deadline (BUF_MODE=budget) -> results/shift_exp/sweep_budget/.
cd "$(dirname "$0")/.."
PY=/home/g6/rl7venv/bin/python; LOG=results/shift_exp/logs/driver_D.log
say() { echo "$(date '+%d %b %H:%M') $*" | tee -a $LOG; }
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
say "D driver start: waiting for the C driver"
# only lines after the last "(re)start" count (the first launch failed on an eager oracle lookup, already fixed)
cstat() { sed -n '/C driver (re)start/,$p' results/shift_exp/logs/driver_C.log; }
while ! cstat | grep -qE "C driver done|FAILED"; do sleep 60; done
cstat | grep -q "C driver done" || { say "C driver failed; D aborts"; exit 1; }
say "lookup arm: S, T, C sets"
$PY overnight7/rev_shift_run7.py all 15 lookup >> results/shift_exp/logs/runs_D.log 2>&1 || say "lookup S FAILED"
SHIFT_SCEN_SET=T $PY overnight7/rev_shift_run7.py all 15 lookup >> results/shift_exp/logs/runs_D.log 2>&1 || say "lookup T FAILED"
SHIFT_SCEN_SET=C $PY overnight7/rev_shift_run7.py all 15 lookup >> results/shift_exp/logs/runs_D.log 2>&1 || say "lookup C FAILED"
say "buffer sensitivity sweep"
CIDS=$($PY - <<'PYEOF'
import json
b=json.load(open("results/shift_exp/sweep/best.json"))
c={v["cid"] for v in b.values()} | {"1pf|OHOL|WFQ-pdb|FIFO|late|none"}
for o in ("SP","WFQ-gbr","WFQ-prio","WFQ-pdb"):
    for tb in ("none","flow"):
        for d in ("tail","late"): c.add(f"1pc|-|{o}|FIFO|{d}|{tb}")
print(",".join(sorted(c)))
PYEOF
)
say "configs: $(echo $CIDS | tr ',' '\n' | wc -l)"
mkdir -p results/shift_exp/sweep_budget results/shift_exp/sweep_pdbref
# reference with the default buffers (same configurations, same seeds) so the comparison is paired and does not depend on the old rows
SWEEP_OUT=results/shift_exp/sweep_pdbref SWEEP_CIDS="$CIDS" $PY overnight7/rev_shift_sweep7.py sweep 15 >> results/shift_exp/logs/sweep_D.log 2>&1 || say "pdbref sweep FAILED"
BUF_MODE=budget SWEEP_OUT=results/shift_exp/sweep_budget SWEEP_CIDS="$CIDS" $PY overnight7/rev_shift_sweep7.py sweep 15 >> results/shift_exp/logs/sweep_D.log 2>&1 || say "budget sweep FAILED"
say "D driver done"
