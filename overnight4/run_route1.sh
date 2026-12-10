#!/bin/bash
cd "$(dirname "$0")/.." || exit 1
export OMP_NUM_THREADS=1
nice -n 19 python3 overnight4/online4.py tune > overnight4/logs/t4_tune.log 2>&1
nice -n 19 python3 overnight4/online4.py run S1 10 > overnight4/logs/t4_run_S1.log 2>&1
echo "ROUTE1 S1 DONE $(date)" >> overnight4/logs/t4_chain.log
