#!/bin/bash
# 27 Nov 2026: unattended driver for the same-start + shift experiment on PC2. Waits for the 528-config sweep, builds the B* table,
# retrains RL-PCF on every distinct non-default base (3 seeds), runs the four test-only arms meanwhile, then scores the new
# checkpoints on the selection ramps, runs the RL-PCF (B*-base) arm and the analysis. Log: results/shift_exp/logs/driver.log
cd "$(dirname "$0")/.."
PY=/home/g6/rl7venv/bin/python; LOG=results/shift_exp/logs/driver.log; mkdir -p results/shift_exp/logs
say() { echo "$(date '+%d %b %H:%M') $*" | tee -a $LOG; }
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
say "driver start"
while pgrep -f "rev_shift_sweep7.py sweep" >/dev/null; do sleep 300; done
N=$(wc -l < results/shift_exp/sweep/sweep.jsonl); say "sweep stopped with $N rows"
if [ "$N" -lt 13200 ]; then say "sweep incomplete, relaunching"; nohup $PY overnight7/rev_shift_sweep7.py sweep 8 >> results/rev_nov5/logs/shift_sweep.log 2>&1 & sleep 120; while pgrep -f "rev_shift_sweep7.py sweep" >/dev/null; do sleep 300; done; fi
$PY overnight7/rev_shift_sweep7.py table | tee -a $LOG
BASES=$($PY - <<'PYEOF'
import json, overnight7.rev_shift_sweep7 as S
b = json.load(open("results/shift_exp/sweep/best.json")); seen = []
for s, (pre, post) in S.SCENARIOS.items():
    cid = b[f"{pre[0]}|{pre[1]}"]["cid"]; p = cid.split("|"); base = (p[0], p[1], p[4])
    if base != ("1pc", "-", "tail") and base not in seen: seen.append(base)
for L, I, D in seen: print(f"{L}|{I}|SP|FIFO|{D}|none")
PYEOF
)
say "distinct non-default bases: $(echo "$BASES" | wc -w)"; echo "$BASES" | tee -a $LOG
for B in $BASES; do for S in 0 1 2; do bash overnight7/rev_shift_train7.sh $PY "$B" $S 3; done; done
say "running test-only arms"; $PY overnight7/rev_shift_run7.py all 4 static,oracle,upf,pcf_default >> results/shift_exp/logs/runs_testonly.log 2>&1; say "test-only arms done"
while pgrep -f "dqn7.py pcf" >/dev/null; do sleep 600; done; say "training finished"
DIRS=$(ls -d results/shift_exp/train/beta0.2_pcfbase-*/ckpt 2>/dev/null)
if [ -n "$DIRS" ]; then say "scoring new checkpoints on the ramps"; $PY overnight7/rev_conv_eval7.py 8 $DIRS >> results/shift_exp/logs/conv_eval_pcfbase.log 2>&1; fi
say "running RL-PCF (B*-base) arm"; $PY overnight7/rev_shift_run7.py all 6 pcf_base >> results/shift_exp/logs/runs_pcfbase.log 2>&1
say "analysis"; $PY overnight7/rev_shift_analysis7.py > results/shift_exp/logs/analysis.log 2>&1; say "driver done: results/shift_exp/analysis/"
