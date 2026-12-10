#!/bin/bash
# 5 Nov 18:45: one health report of the revision retrains (both machines); run by a background loop every hour
cd "$(dirname "$0")/.."
date; uptime | sed 's/.*load/host load/'; free -g | sed -n 2p
echo "host trainers: $(ps -C python3 -o cmd | grep -c 'dqn7.py\|ppo7.py')  queue left: $(wc -l < results/rev_nov5/queue.txt)"
for f in results/rev_nov5/logs/dqn_b*.log results/rev_nov5/logs/ppo_b*.log; do [ -f "$f" ] && printf "  %s: %s\n" "$(basename $f .log)" "$(grep -o 'steps [0-9]*.*penalty [0-9.]*' $f | tail -1 | cut -c1-60)"; done 2>/dev/null
echo "host tracebacks: $(grep -l Traceback results/rev_nov5/logs/dqn_b*.log results/rev_nov5/logs/ppo_b*.log 2>/dev/null | grep -v '_s1.log$' | tr '\n' ' ')"
ssh 192.168.100.2 'cd ~/rl7; echo "PC2 load $(cut -d" " -f1-3 /proc/loadavg)"; free -g | sed -n 2p; echo "PC2 trainers: $(ps -o cmd -C python | grep -c "dqn7.py\|ppo7.py")"; for f in results/rev_nov5/logs/*_b*.log; do printf "  %s: %s\n" "$(basename $f .log)" "$(grep -o "steps [0-9]*.*penalty [0-9.]*" $f | tail -1 | cut -c1-60)"; done; echo "PC2 tracebacks: $(grep -l Traceback results/rev_nov5/logs/*.log 2>/dev/null | tr "\n" " ")"' 2>/dev/null
echo "eval cache: $(python3 -c "import json,os; p='results/rev_nov5/conv/eval_cache.json'; print(len(json.load(open(p))) if os.path.exists(p) else 0)") checkpoints; eval loop alive: $(pgrep -fc rev_eval_loop7.sh); queue loop alive: $(pgrep -fc rev_queue7.sh)"
