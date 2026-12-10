#!/bin/bash
# 25 Nov 2026: move the whole project to PC2 over the direct link (enp3s0, 192.168.100.1 -> 192.168.100.2) after the host's CPU fan died.
# Waits until PC2 answers, then rsyncs the repository (results included), the kubectl config and the assistant's memory notes.
# Resumable: rerun at any time; --partial keeps half-copied files. Target: PC2:~/rl7 (the existing mirror; newer host files win).
PC2=${PC2:-192.168.100.2}; DST=${DST:-"~/rl7"}
cd "$(dirname "$0")/.." || exit 1
until ping -c 1 -W 1 $PC2 > /dev/null 2>&1 && ssh -o BatchMode=yes -o ConnectTimeout=5 g6@$PC2 true 2>/dev/null; do echo "$(date +%T) waiting for PC2"; sleep 30; done
echo "$(date +%T) PC2 up, starting rsync"
rsync -a --partial --info=progress2 --exclude "__pycache__" ./ g6@$PC2:$DST/ && \
rsync -a ~/.kube/config g6@$PC2:$DST/host_kube_config && \
rsync -a ~/.claude/projects/-home-g6/memory/ g6@$PC2:$DST/claude_memory/ && \
ssh g6@$PC2 "cd $DST && du -sh . && ls PICKUP_PC2.md && date" && echo "$(date +%T) transfer complete"
