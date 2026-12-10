#!/bin/bash
# logs the UPF pod's cgroup memory from the host every 60 s (memory.current and anon/kernel/file in bytes).
# The pod was OOM-killed at its 8 GiB limit on 14 Oct 2026 19:09, in the middle of a live hour; the in-container
# /sys/fs/cgroup shows the whole machine, so read the pod slice on the host.
NS=$(cd /home/g6/Aly/open5gs-k8s-pcf && python3 -c "import sys;sys.path.insert(0,'scripts/rl');import ps_testbed as P;print(P.NS)")
while true; do
  POD=$(kubectl get pods -n $NS -o name 2>/dev/null | grep upf2 | head -1 | cut -d/ -f2)
  U=$(kubectl get pod -n $NS $POD -o jsonpath='{.metadata.uid}' 2>/dev/null | tr - _)
  D=$(find /sys/fs/cgroup/kubepods.slice -maxdepth 2 -type d -name "*${U}*" 2>/dev/null | head -1)
  echo "$(date +%T) $POD current $(cat $D/memory.current 2>/dev/null) $(grep -E '^(anon|kernel|file) ' $D/memory.stat 2>/dev/null | tr '\n' ' ')" >> /home/g6/Aly/open5gs-k8s-pcf/results/pktsched/phase2d/upf_mem.log
  sleep 60
done
