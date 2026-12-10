#!/bin/bash
# 25 Nov 2026: the host's processor fan reads 0 rpm and the package hits 100 C under load (three hard resets today). Tony: run anyway.
# Every 5 s: log the package temperature; above HOT stop (SIGSTOP) my compute jobs, below COOL resume them.
HOT=${HOT:-97000}; COOL=${COOL:-85000}; LOG=results/rev_nov5/logs/thermal.log; mkdir -p results/rev_nov5/logs
PAT='rev_tb3_sweep7|safe_dqn7|dqn7.py|ppo7.py|rev_conv_eval7'
stopped=0
while true; do
  t=$(cat /sys/class/thermal/thermal_zone6/temp); f=$(cat /sys/class/hwmon/hwmon*/fan1_input 2>/dev/null | head -1)
  pids=$(pgrep -f "$PAT" | while read p; do c=$(ps -o comm= -p $p); case "$c" in python*) echo $p;; esac; done)
  if [ "$t" -ge "$HOT" ] && [ $stopped = 0 ] && [ -n "$pids" ]; then kill -STOP $pids; stopped=1; echo "$(date +%T) $t fan $f STOP $(echo $pids | wc -w) jobs" >> $LOG;
  elif [ "$t" -le "$COOL" ] && [ $stopped = 1 ]; then kill -CONT $pids 2>/dev/null; stopped=0; echo "$(date +%T) $t fan $f CONT" >> $LOG;
  elif [ $(( $(date +%s) % 60 )) -lt 5 ]; then echo "$(date +%T) $t fan $f load $(cut -d' ' -f1 /proc/loadavg) stopped $stopped" >> $LOG; fi
  sleep 5
done
