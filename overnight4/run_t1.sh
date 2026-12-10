#!/bin/bash
# T1 chain: training table for the 48 new UNIFORM mixes, surrogate, 2 curriculum rounds (25 mixes each, training protocol), T-W
cd "$(dirname "$0")/.." || exit 1
export OMP_NUM_THREADS=1
nice -n 19 python3 overnight4/sweep4.py trainU 30 --full > overnight4/logs/t1_trainU.log 2>&1
nice -n 19 python3 overnight4/surrogate.py fit > overnight4/logs/t1_surrogate0.log 2>&1
for k in 1 2; do
  nice -n 19 python3 overnight4/surrogate.py round $k > overnight4/logs/t1_round$k.log 2>&1
  nice -n 19 python3 overnight4/gen4.py states curr 24 >> overnight4/logs/t1_round$k.log 2>&1
  nice -n 19 python3 overnight4/sweep4.py curr 30 --full > overnight4/logs/t1_curr$k.log 2>&1
  nice -n 19 python3 overnight4/surrogate.py fit > overnight4/logs/t1_surrogate$k.log 2>&1
done
nice -n 19 python3 overnight4/surrogate.py tw > overnight4/logs/t1_tw.log 2>&1
nice -n 19 python3 overnight4/gen4.py states tw 24 >> overnight4/logs/t1_tw.log 2>&1
echo "T1 CHAIN DONE" >> overnight4/logs/t1_chain.log
