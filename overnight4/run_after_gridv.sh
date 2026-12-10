#!/bin/bash
cd "$(dirname "$0")/.." || exit 1
until grep -q "gridv DONE" overnight4/logs/t2_chain.log 2>/dev/null; do sleep 30; done
OMP_NUM_THREADS=2 nice -n 19 python3 overnight4/masks4.py gridv > overnight4/logs/t6_masks.log 2>&1
OMP_NUM_THREADS=2 nice -n 19 python3 overnight4/validate6.py > overnight4/logs/t6_validate.log 2>&1
echo "VALIDATE DONE $(date)" >> overnight4/logs/t2_chain.log
