#!/bin/sh
# 13-14 Oct 2026: everything that remains, in order (log: results/pktsched/testbed2/run_rest.log)
cd /home/g6/Aly/open5gs-k8s-pcf/scripts/rl/ps_agent
L=/home/g6/Aly/open5gs-k8s-pcf/results/pktsched/testbed2/run_rest.log
echo "$(date +%T) waiting for the cost campaign and the exhaustive evaluation" >> $L
while pgrep -f '[t]estbed2.py' >/dev/null || pgrep -f '[p]hase2b_eval.py run' >/dev/null; do sleep 60; done
echo "$(date +%T) phase2b report" >> $L
python3 phase2b_eval.py report >> $L 2>&1
echo "$(date +%T) v3 analysis with the agents" >> $L
(cd ../ps_theory && python3 v3_analysis.py) >> $L 2>&1
echo "$(date +%T) confirmation campaign" >> $L
python3 testbed2.py confirm > /home/g6/Aly/open5gs-k8s-pcf/results/pktsched/testbed2/confirm2.log 2>&1
echo "$(date +%T) live campaign (~3 h)" >> $L
python3 testbed2.py live > /home/g6/Aly/open5gs-k8s-pcf/results/pktsched/testbed2/live.log 2>&1
echo "$(date +%T) summaries" >> $L
python3 -c "
import sys; sys.path.insert(0,'.'); import testbed2_summary as T
T.confirm(); T.coverage('coverage'); T.coverage('coverage_edfv'); T.cost('cost2'); T.live()" >> $L 2>&1
python3 handoff2.py >> $L 2>&1
echo "$(date +%T) ALL DONE" >> $L
