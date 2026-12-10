#!/bin/bash
cd "$(dirname "$0")/.." || exit 1
export OMP_NUM_THREADS=1
mkdir -p results/v4/route3a
nice -n 19 python3 overnight4/route3a.py tune > overnight4/logs/t5_tune.log 2>&1
nice -n 19 python3 overnight4/route3a.py train-ppo 6 > overnight4/logs/t5_train.log 2>&1
echo "ROUTE3A TRAIN DONE $(date)" >> overnight4/logs/t5_chain.log
