#!/bin/bash
# Phase 3: eight FQI runs in parallel (RL-UPF and RL-PCF x 3 seeds at gamma 0.9; gamma 0 ablation x 1 seed each), 4 workers
# each (32 cores / 8). Logs in overnight7/logs/fqi_<tag>.log; models and curves in results/v7/fqi/.
cd "$(dirname "$0")/.." || exit 1
export OMP_NUM_THREADS=2
CAP=${1:-300}
for s in 0 1 2; do
  nohup nice -n 10 python3 overnight7/fqi7.py upf $s 0.9 3 $CAP > overnight7/logs/fqi_upf_g0.9_seed$s.log 2>&1 &
  nohup nice -n 10 python3 overnight7/fqi7.py pcf $s 0.9 3 $CAP > overnight7/logs/fqi_pcf_g0.9_seed$s.log 2>&1 &
done
nohup nice -n 10 python3 overnight7/fqi7.py upf 0 0 3 $CAP > overnight7/logs/fqi_upf_g0_seed0.log 2>&1 &
nohup nice -n 10 python3 overnight7/fqi7.py pcf 0 0 3 $CAP > overnight7/logs/fqi_pcf_g0_seed0.log 2>&1 &
sleep 2
echo "launched: $(pgrep -fc 'fqi7.p[y]') processes"
