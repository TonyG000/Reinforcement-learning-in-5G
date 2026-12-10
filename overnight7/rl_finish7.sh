#!/bin/bash
# Runs on each training machine: whenever a deep RL run's process has exited and it has no final verdict yet, run the
# convergence check / extension (overnight7/rl_extend7.py), at most 3 at a time. Usage: rl_finish7.sh <python> <tag>...
cd "$(dirname "$0")/.." || exit 1
PY=$1; shift
while true; do
  for tag in "$@"; do
    [ -f results/v7/ppo/${tag}_final.json ] && continue
    [ -f results/v7/ppo/${tag}_curve.json ] || continue
    algo=${tag%%_*}; rest=${tag#*_}; agent=${rest%%_*}; seed=${rest##*seed}
    case $algo in ppo) scr=ppo7.py;; ppowarm) scr=ppo_warm7.py;; dqn) scr=dqn7.py;; esac
    if ps -eo args | grep -q "overnight7/$scr $agent $seed\( \|$\)"; then
      if $PY overnight7/rl_check7.py results/v7/ppo/${tag}_curve.json; then
        for pid in $(ps -eo pid,args | awk -v s="overnight7/$scr" -v a="$agent" -v d="$seed" '$3==s && $4==a && $5==d {print $1}'); do
          for k in $(ps -eo pid,ppid | awk -v p=$pid '$2==p {print $1}'); do kill $k 2>/dev/null; done; kill $pid 2>/dev/null; done
        sleep 5; $PY overnight7/rl_extend7.py $tag ${NENV:-2} >> overnight7/logs/extend_${tag}.log 2>&1
        echo "$(date) $tag converged while running: stopped, verdict written"
      fi
      continue
    fi
    ps -eo args | grep -q "rl_extend7.py $tag\( \|$\)" && continue
    [ "$(ps -eo args | grep -v grep | grep -c "rl_extend7.py ")" -ge ${MAXEXT:-3} ] && continue
    nohup nice -n 5 $PY overnight7/rl_extend7.py $tag ${NENV:-2} >> overnight7/logs/extend_${tag}.log 2>&1 &
    echo "$(date) extend $tag pid $!"
  done
  sleep 300
done
