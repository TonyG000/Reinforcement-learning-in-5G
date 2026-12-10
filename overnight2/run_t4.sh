#!/bin/bash
# T4 driver: waits for the LinUCB alpha selection, then runs the main, long and ablation job lists on 31 processes.
cd "$(dirname "$0")/.." || exit 1
until [ -f results/online/linucb_alpha.json ]; do sleep 15; done
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
for w in main long ablate; do
  python3 overnight2/online_jobs.py $w
  nice -n 19 python3 overnight2/online.py run results/online/jobs_$w.json 31
done
echo "T4 ALL DONE"
