#!/bin/bash
# T2 chain: after T1, the test sweeps with halving (T-A, T-W, T-B) and V1 (grid on seeds 16-25)
cd "$(dirname "$0")/.." || exit 1
until grep -q "T1 CHAIN DONE" overnight4/logs/t1_chain.log 2>/dev/null; do sleep 20; done
until [ -f FROZEN/manifest.md ]; do sleep 20; done
export OMP_NUM_THREADS=1
for t in ta tw tb; do
  nice -n 19 python3 overnight4/sweep4.py $t 30 > overnight4/logs/t2_$t.log 2>&1
  echo "$t DONE $(date)" >> overnight4/logs/t2_chain.log
done
nice -n 19 python3 overnight4/sweep4.py gridv 30 --full --seeds 16-25 > overnight4/logs/t2_gridv.log 2>&1
echo "T2 CHAIN DONE $(date)" >> overnight4/logs/t2_chain.log
