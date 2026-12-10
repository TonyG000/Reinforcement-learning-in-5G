#!/bin/bash
# Copy PC2 training outputs (curves, checkpoints, logs) back to this host every 10 minutes (4 Nov evening).
# 5 Nov 00:50: --update, so a run that moved to the host and continued here is never overwritten by PC2's older copy
# (that clobbered ppo_pcf_seed1/2 on 4 Nov night); the archive folder old_5nov is skipped.
cd "$(dirname "$0")/.." || exit 1
while true; do
  rsync -a --update --exclude "*.log" --exclude "old_5nov" 192.168.100.2:~/rl7/results/v7/ppo/ results/v7/ppo/ 2>/dev/null
  rsync -a --exclude "old_5nov" 192.168.100.2:~/rl7/overnight7/logs/ overnight7/logs/pc2/ 2>/dev/null
  sleep 600
done
