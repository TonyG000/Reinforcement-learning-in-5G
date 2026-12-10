#!/bin/sh
# 14 Oct 2026: live repetition 2 (new traffic). Plan: vault "Plan 14 Oct 2026 — simulator offset and live repetition 2".
cd /home/g6/Aly/open5gs-k8s-pcf/scripts/rl/ps_agent
R=/home/g6/Aly/open5gs-k8s-pcf/results/pktsched
L=$R/live_cont/seq_r2.log
echo "$(date +%T) rep 2 run 1: original agent + shield s0" >> $L
python3 live_cont.py run "agent:$R/phase2c/ppo_s0_shield.zip" 2 >> $L 2>&1
echo "$(date +%T) rep 2 run 2: best single safe configuration" >> $L
python3 live_cont.py run "fixed:1pf|OHOL|WFQ-pdb|FIFO|late|none" 2 >> $L 2>&1
echo "$(date +%T) rep 2 run 3: baseline" >> $L
python3 live_cont.py run "fixed:1pc|-|SP|FIFO|tail|none" 2 >> $L 2>&1
echo "$(date +%T) rep 2 run 4: corrected agent + shield s0" >> $L
python3 live_cont.py run "agent:$R/phase2c_off065/ppo_s0_shield.zip" 2 >> $L 2>&1
echo "$(date +%T) report" >> $L
python3 live_cont.py report 2 >> $L 2>&1
echo "$(date +%T) R2 DONE" >> $L
