#!/bin/bash
# 5 Nov 18:20: every 20 min evaluate new training checkpoints (host and the PC2 mirror, all betas) on the selection ramps
cd "$(dirname "$0")/.."
while true; do
  OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 nice -n 15 python3 overnight7/rev_conv_eval7.py 2 results/rev_nov5/train/beta*/ckpt results/rev_nov5/pc2/train/beta*/ckpt >> results/rev_nov5/logs/conv_eval.log 2>&1
  sleep 1200
done
