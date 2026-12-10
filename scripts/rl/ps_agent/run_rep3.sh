#!/bin/bash
# repetition 3 (new traffic, same 12 mixes): final agent, best single safe configuration, strict priority, no scheduler.
cd /home/g6/Aly/open5gs-k8s-pcf/scripts/rl/ps_agent
R=/home/g6/Aly/open5gs-k8s-pcf/results/pktsched
L=$R/phase2d/live_r3.log
Z=$R/phase2d/ppo_s0_shield_nominal.zip
echo "$(date +%T) rep 3: final agent" >> $L
LIVE_OBS_MODE=session LIVE_SESSION_RESET=1 LIVE_SESSION_PICK=1 python3 live_cont.py run "agent:$Z" 3 >> $L 2>&1
echo "$(date +%T) rep 3: best single" >> $L
python3 live_cont.py run "fixed:1pf|OHOL|WFQ-pdb|FIFO|late|none" 3 >> $L 2>&1
echo "$(date +%T) rep 3: strict priority" >> $L
python3 live_cont.py run "fixed:1pc|-|SP|FIFO|tail|none" 3 >> $L 2>&1
echo "$(date +%T) rep 3: no scheduler" >> $L
python3 live_cont.py run "fixed:1q|-|-|FIFO|tail|none" 3 >> $L 2>&1
python3 live_cont.py report 3 >> $L 2>&1
echo "$(date +%T) R3 DONE" >> $L
