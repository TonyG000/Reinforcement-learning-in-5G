#!/bin/bash
# 29 Nov 2026: PC2 health log every 5 min -> results/shift_exp/logs/health.log (temps, fans, load, memory, trainer count, GPU Xid faults, driver state).
cd "$(dirname "$0")/.."; L=results/shift_exp/logs/health.log
while true; do
  cpu=0; dt=0; fans=
  for h in /sys/class/hwmon/hwmon*; do
    case "$(cat $h/name 2>/dev/null)" in
      coretemp) cpu=$(cat $h/temp*_input 2>/dev/null | sort -n | tail -1); cpu=$((cpu/1000));;
      dell_smm) fans=$(cat $h/fan*_input 2>/dev/null | tr '\n' '/'); dt=$(cat $h/temp*_input 2>/dev/null | sort -n | tail -1); dt=$((dt/1000));;
    esac
  done
  gpu=$(nvidia-smi --query-gpu=temperature.gpu,power.draw --format=csv,noheader,nounits 2>/dev/null | tr -d ' ' | tr ',' '/')
  xid=$(journalctl -k --since "-5 min" --no-pager 2>/dev/null | grep -c Xid)
  step=$(grep -h steps results/shift_exp/logs/dqn_pcfbase-*_s0.log 2>/dev/null | awk '{print $3}' | sort -n | tail -1)
  echo "$(date '+%d %H:%M') up=$(uptime | sed 's/.*up \([^,]*\),.*/\1/' | tr -d ' ') load=$(cut -d' ' -f1 /proc/loadavg) cpuC=$cpu dellC=$dt fans=$fans memfreeG=$(free -g | awk '/Mem/{print $7}') trainers=$(pgrep -fc 'dqn7.py pcf') gpuC/W=$gpu xid5m=$xid step=$step driver='$(tail -1 results/shift_exp/logs/driver.log)'" >> $L
  [ "$cpu" -ge 95 ] && echo "$(date '+%d %H:%M') WARNING cpu ${cpu}C" >> $L
  [ "$xid" -gt 0 ] && echo "$(date '+%d %H:%M') WARNING GPU Xid fault in last 5 min (display may freeze; CPU jobs unaffected; do NOT power-cycle, ssh still works)" >> $L
  sleep 300
done
