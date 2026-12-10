#!/bin/bash
# T2 chain (started before the tag; no result is read before FROZEN/manifest.md exists): T-A, T-W, T-B halving, then V1
cd "$(dirname "$0")/.." || exit 1
export OMP_NUM_THREADS=1
for t in ta tw tb; do
  nice -n 19 python3 overnight4/sweep4.py $t 24 > overnight4/logs/t2_$t.log 2>&1
  echo "$t DONE $(date)" >> overnight4/logs/t2_chain.log
done
nice -n 19 python3 overnight4/sweep4.py gridv 24 --full --seeds 16-25 > overnight4/logs/t2_gridv.log 2>&1
echo "T2 CHAIN DONE $(date)" >> overnight4/logs/t2_chain.log
