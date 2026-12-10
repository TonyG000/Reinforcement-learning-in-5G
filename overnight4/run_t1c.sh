#!/bin/bash
# T1c chain: masks for curr and tw, then policy training on UNIFORM and UNIFORM+CURRICULUM
cd "$(dirname "$0")/.." || exit 1
export OMP_NUM_THREADS=2
nice -n 19 python3 overnight4/masks4.py curr tw > overnight4/logs/t1_masks2.log 2>&1
nice -n 19 python3 overnight4/train4.py uniform > overnight4/logs/t1_train_uniform.log 2>&1
nice -n 19 python3 overnight4/train4.py curr > overnight4/logs/t1_train_curr.log 2>&1
echo "T1C DONE $(date)" >> overnight4/logs/t1c_chain.log
