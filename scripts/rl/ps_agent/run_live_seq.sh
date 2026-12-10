#!/bin/sh
# 14 Oct 2026: testbed sequence after the adaptive agent passed its checks. One campaign at a time (they share the UPF).
cd /home/g6/Aly/open5gs-k8s-pcf/scripts/rl/ps_agent
R=/home/g6/Aly/open5gs-k8s-pcf/results/pktsched
L=$R/live_cont/seq.log
AG=$R/phase2c/ppo_s0_shield.zip
BEST=$(python3 -c "import json; print(json.load(open('$R/phase2c/phase2c_results.json'))['policies']['best single safe configuration in hindsight'][0]['cfg'])")
BASE="1pc|-|SP|FIFO|tail|none"
echo "$(date +%T) live run 1: agent + shield s0" >> $L
python3 live_cont.py run "agent:$AG" 1 >> $L 2>&1
echo "$(date +%T) live run 2: best single safe configuration ($BEST)" >> $L
python3 live_cont.py run "fixed:$BEST" 1 >> $L 2>&1
echo "$(date +%T) live run 3: baseline" >> $L
python3 live_cont.py run "fixed:$BASE" 1 >> $L 2>&1
echo "$(date +%T) live report" >> $L
python3 live_cont.py report >> $L 2>&1
echo "$(date +%T) confirm campaign" >> $L
python3 testbed2.py confirm > $R/testbed2/confirm2.log 2>&1
echo "$(date +%T) cost campaign (rest)" >> $L
python3 testbed2.py cost2 >> $R/testbed2/cost2.log 2>&1
echo "$(date +%T) SEQUENCE DONE" >> $L
