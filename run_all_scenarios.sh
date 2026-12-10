#!/usr/bin/env bash
# Chain scenarios 5 + 30 after the in-flight scenario-3 run, with PCF FD-leak
# recovery only when needed. Hands-free; logs to /tmp/eval_all.log.
set -u
NS=open5gs
cd /home/g6/Aly/open5gs-k8s-pcf
S3_PID="${1:-782328}"

recover_if_needed() {
  PCF=$(kubectl get pods -n $NS -l nf=pcf --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}')
  fds=$(kubectl exec -n $NS "$PCF" -- sh -c 'ls /proc/1/fd|wc -l' 2>/dev/null | tr -dc 0-9)
  echo "[recover] PCF=$PCF FDs=${fds:-?}"
  if [ "${fds:-0}" -gt 700 ]; then
    echo "[recover] FDs high -> restart PCF + re-subscribe"
    kubectl rollout restart deployment/open5gs-pcf -n $NS >/dev/null 2>&1
    kubectl rollout status deployment/open5gs-pcf -n $NS --timeout=120s 2>&1 | tail -1
    sleep 5
    PCF=$(kubectl get pods -n $NS -l nf=pcf --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}')
    PCF_IP=$(kubectl get svc -n $NS pcf-npcf -o jsonpath='{.spec.clusterIP}')
    curl -sS -m10 "http://$PCF_IP:8081/subscribe" 2>&1; echo
    # verify congestion path resumes with a short load
    UE=$(kubectl get pods -n $NS -l app=ueransim,component=ue -o jsonpath='{.items[0].metadata.name}')
    kubectl exec -n $NS "$UE" -c ue -- sh -c '
      G=$(ip -o -4 addr show uesimtun1|awk "{print \$4}"|cut -d/ -f1)
      N=$(ip -o -4 addr show uesimtun2|awk "{print \$4}"|cut -d/ -f1)
      iperf3 -c 192.168.100.2 -B $G -u -b 12M -l 512 -t 22 -p 27000 --cport 27000 -R >/dev/null 2>&1 &
      iperf3 -c 192.168.100.2 -B $N -u -b 20M -l 512 -t 22 -p 6000  --cport 6000  -R >/dev/null 2>&1 &
      echo nudged' 2>&1 | grep -v Defaulted
    n=0; until kubectl logs -n $NS "$PCF" --since=25s 2>/dev/null | grep -q RL_DECISION; do sleep 3; n=$((n+1)); [ $n -gt 12 ] && break; done
    cnt=$(kubectl logs -n $NS "$PCF" --since=30s 2>/dev/null | grep -c RL_DECISION)
    echo "[recover] RL_DECISION resumed: $cnt (must be >0)"
  fi
}

echo "===== waiting for scenario-3 (pid $S3_PID) ====="
while kill -0 "$S3_PID" 2>/dev/null; do sleep 15; done
echo "===== scenario-3 done $(date +%T) ====="

recover_if_needed
echo "===== SCENARIO 5 $(date +%T) ====="
python3 scripts/rl/testbed_eval.py --scenarios 5 \
  --policies static heuristic rl_concave rl_convex \
  --dur 40 --reps 3 --out sla_compare_v1/testbed_s5

recover_if_needed
echo "===== SCENARIO 30 $(date +%T) ====="
python3 scripts/rl/testbed_eval.py --scenarios 30 \
  --policies static heuristic rl_concave rl_convex \
  --dur 40 --reps 3 --out sla_compare_v1/testbed_s30

echo "===== ALL SCENARIOS DONE $(date +%T) ====="
