#!/bin/bash
# 5 Nov 10:40: overhead measurements for the paper, after the testbed queue (driver7_deeprl.sh then driver7_dqnpcf.sh):
# (1) UPF pod CPU and RTT/2 with and without the agent at rho 0.8 / 1.0 / 1.2, 5 min each (overhead_upf7.py);
# (2) telemetry read timing inside the UPF pod and the exec round trip (overhead_cpu7.py --telemetry), testbed idle.
cd /home/g6/Aly/open5gs-k8s-pcf
LOG=overnight7/logs/driver7.log
echo "OVERHEAD WAIT $(date)" >> $LOG
while ! grep -q "DQNPCF DONE" $LOG; do sleep 120; done
nice -n 19 python3 overnight7/overhead_upf7.py 0.8 1.0 1.2 > overnight7/logs/overhead_upf7.log 2>&1
echo "OVERHEAD UPF DONE $(date)" >> $LOG
nice -n 10 python3 overnight7/overhead_cpu7.py --telemetry > overnight7/logs/overhead_cpu7.log 2>&1
echo "OVERHEAD DONE $(date)" >> $LOG
