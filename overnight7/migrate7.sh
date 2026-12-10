#!/bin/bash
# Move DQN runs from PC2 to the host as host memory frees up (rewritten 5 Nov 00:50 after the clean DQN restart): a run
# is stopped on PC2 right after one of its checkpoints, its checkpoint + replay buffer + curve are copied here, its PC2
# files are archived (so the sync can never bring them back), the PC2 finisher forgets it and the host finisher adopts
# it (rl_extend7 resumes the epsilon schedule and the replay buffer with the run's own number of environments).
cd "$(dirname "$0")/.." || exit 1
HOST_TAGS="ppo_upf_seed0 ppo_upf_seed1 ppo_upf_seed2 ppo_pcf_seed1 ppo_pcf_seed2 dqn_upf_seed0"
PC2_TAGS="dqn_upf_seed1 dqn_upf_seed2 dqn_pcf_seed0 dqn_pcf_seed1 dqn_pcf_seed2"
for spec in "dqn_pcf_seed0 9" "dqn_pcf_seed1 9" "dqn_pcf_seed2 9" "dqn_upf_seed1 10" "dqn_upf_seed2 10"; do
  set -- $spec; tag=$1; need=$2
  until [ "$(free -g | awk '/Mem/ {print $7}')" -ge $need ]; do sleep 300; done
  [ -f results/v7/ppo/${tag}_final.json ] && continue
  ssh -o BatchMode=yes 192.168.100.2 "test -f ~/rl7/results/v7/ppo/${tag}_final.json" && continue
  agent=$(echo $tag | cut -d_ -f2); seed=${tag##*seed}
  # wait for a fresh checkpoint (the curve file is written right after the checkpoint and the replay buffer)
  until ssh -o BatchMode=yes 192.168.100.2 "test -f ~/rl7/results/v7/ppo/${tag}_replay.pkl && [ \$(( \$(date +%s) - \$(stat -c %Y ~/rl7/results/v7/ppo/${tag}_curve.json) )) -lt 240 ]"; do sleep 60; done
  PC2_TAGS=$(echo $PC2_TAGS | sed "s/\b$tag\b//")
  ssh -o BatchMode=yes 192.168.100.2 "cd ~/rl7; for p in \$(ps -eo pid,args | awk '\$3==\"overnight7/dqn7.py\" && \$4==\"$agent\" && \$5==\"$seed\" {print \$1}' ); do for k in \$(ps -eo pid,ppid | awk -v p=\$p '\$2==p {print \$1}'); do kill \$k 2>/dev/null; done; kill \$p 2>/dev/null; done; for p in \$(ps -eo pid,args | awk '\$3==\"overnight7/rl_extend7.py\" && \$4==\"$tag\" {print \$1}'); do for k in \$(ps -eo pid,ppid | awk -v p=\$p '\$2==p {print \$1}'); do kill \$k 2>/dev/null; done; kill \$p 2>/dev/null; done; for pid in \$(ps -eo pid,args | awk '\$3==\"overnight7/rl_finish7.sh\" {print \$1}'); do kill \$pid; done; sleep 3; NENV=2 MAXEXT=2 nohup overnight7/rl_finish7.sh /home/g6/rl7venv/bin/python $PC2_TAGS >> overnight7/logs/rl_finish7.log 2>&1 < /dev/null & disown"
  sleep 3
  rsync -a 192.168.100.2:~/rl7/results/v7/ppo/${tag}* results/v7/ppo/
  rsync -a 192.168.100.2:~/rl7/overnight7/logs/${tag}.log overnight7/logs/pc2/ 2>/dev/null
  ssh -o BatchMode=yes 192.168.100.2 "cd ~/rl7; mkdir -p results/v7/ppo/old_5nov; mv results/v7/ppo/${tag}* results/v7/ppo/old_5nov/"
  HOST_TAGS="$HOST_TAGS $tag"
  for pid in $(ps -eo pid,args | awk '$3=="overnight7/rl_finish7.sh" {print $1}'); do kill $pid; done
  NENV=4 MAXEXT=8 nohup overnight7/rl_finish7.sh python3 $HOST_TAGS >> overnight7/logs/rl_finish7.log 2>&1 < /dev/null & disown
  echo "$(date) migrated $tag to the host (from $(python3 -c "import json; print(json.load(open('results/v7/ppo/${tag}_curve.json'))['curve'][-1]['steps'])") steps)"
  sleep 900
done
echo "$(date) migration done"
