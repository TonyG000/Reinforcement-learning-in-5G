#!/bin/sh
# 14 Oct 2026: queueing theory on the testbed, after the live-run sequence (they share the UPF)
cd /home/g6/Aly/open5gs-k8s-pcf/scripts/rl/qtheory
L=/home/g6/Aly/open5gs-k8s-pcf/results/pktsched/qtheory/testbed/run.log
while ! grep -q "SEQUENCE DONE" /home/g6/Aly/open5gs-k8s-pcf/results/pktsched/live_cont/seq.log 2>/dev/null; do sleep 60; done
echo "$(date +%T) testbed theory campaign" >> $L
python3 testbed_theory.py run >> $L 2>&1
echo "$(date +%T) analysis" >> $L
python3 testbed_theory.py analyse >> $L 2>&1
echo "$(date +%T) THEORY TESTBED DONE" >> $L
