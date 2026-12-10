#!/bin/sh
# 14 Oct 2026: stock-UPF baseline (one shared queue). Frozen same-traffic predictions first, then the testbed:
# confirm points (g0.90, g1.10 x seeds 1-3), live rep 1 and rep 2 (one hour each), then the reports.
cd /home/g6/Aly/open5gs-k8s-pcf/scripts/rl/ps_agent
R=/home/g6/Aly/open5gs-k8s-pcf/results/pktsched
L=$R/baseline_1q/seq.log
C="fixed:1q|-|-|FIFO|tail|none"
echo "$(date +%T) predictions" >> $L
python3 live_sim.py "$C" 16 1 >> $L 2>&1
python3 live_sim.py "$C" 16 2 >> $L 2>&1
echo "$(date +%T) PREDICTIONS SAVED" >> $L
echo "$(date +%T) confirm points" >> $L
python3 testbed2.py confirm_1q >> $L 2>&1
echo "$(date +%T) live rep 1" >> $L
python3 live_cont.py run "$C" 1 >> $L 2>&1
echo "$(date +%T) live rep 2" >> $L
python3 live_cont.py run "$C" 2 >> $L 2>&1
python3 live_cont.py report 1 >> $L 2>&1
python3 live_cont.py report 2 >> $L 2>&1
echo "$(date +%T) 1Q DONE" >> $L
