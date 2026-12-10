#!/bin/bash
# 5 Nov 15:55: the overhead cells measured so far ran with the host at load 17 to 25 (trainings and the factorial), and the
# 'telemetry only' cells came out with LESS UPF CPU than 'no agent' and higher RTT, which is host contention, not the
# controller. Rerun all nine cells and the telemetry timing on a quiet host: wait for the factorial, pause the host
# trainers (SIGSTOP; their environment workers idle on the pipe), measure, resume.
cd /home/g6/Aly/open5gs-k8s-pcf
LOG=overnight7/logs/driver7.log
echo "OVERHEAD-QUIET WAIT $(date)" >> $LOG
while ! grep -q "FACTORIAL-ALL DONE" $LOG; do sleep 120; done
mv results/v7/overhead_upf7.json results/v7/overhead_upf7_loadedhost.json 2>/dev/null
mv results/v7/overhead_upf7.md results/v7/overhead_upf7_loadedhost.md 2>/dev/null
mv results/v7/overhead_cpu7.md results/v7/overhead_cpu7_loadedhost.md 2>/dev/null
mv results/v7/overhead_cpu7.json results/v7/overhead_cpu7_loadedhost.json 2>/dev/null
PIDS=$(ps -eo pid,args | awk '/python3 overnight7\/(rl_extend7|dqn7|ppo7)\.py/ && !/awk/ {print $1}')
echo "OVERHEAD-QUIET pausing trainers: $PIDS $(date)" >> $LOG
for p in $PIDS; do kill -STOP $p; done
sleep 90
echo "OVERHEAD-QUIET START load $(cut -d' ' -f1 /proc/loadavg) $(date)" >> $LOG
nice -n 19 python3 overnight7/overhead_upf7.py 0.8 1.0 1.2 > overnight7/logs/overhead_upf7_quiet.log 2>&1
nice -n 10 python3 overnight7/overhead_cpu7.py --telemetry > overnight7/logs/overhead_cpu7_quiet.log 2>&1
for p in $PIDS; do kill -CONT $p; done
echo "OVERHEAD-QUIET DONE (trainers resumed) $(date)" >> $LOG
