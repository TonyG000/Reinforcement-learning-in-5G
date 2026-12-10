#!/usr/bin/env bash
# run_testbed_pipeline.sh — drive the full testbed matrix scenario-by-scenario,
# recovering the NWDAF->PCF congestion loop between scenarios (PCF FD-leak
# hygiene) and gating each scenario on a live-loop verify before recording.
#
# Usage: run_testbed_pipeline.sh [OUTDIR] [REPS] [DUR] [SCENARIOS...]
set -uo pipefail
NS=open5gs
REPO=/home/g6/Aly/open5gs-k8s-pcf
OUT="${1:-$REPO/sla_compare_testbed}"; shift || true
REPS="${1:-3}"; shift || true
DUR="${1:-50}"; shift || true
SCEN=("${@:-3 5 30}"); [ ${#SCEN[@]} -eq 1 ] && read -ra SCEN <<< "${SCEN[0]}"

pcf_ip(){ kubectl get svc -n $NS pcf-npcf -o jsonpath='{.spec.clusterIP}'; }
pcf_pod(){ kubectl get pods -n $NS -l nf=pcf --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}'; }
ue_pod(){ kubectl get pods -n $NS -l app=ueransim,component=ue -o jsonpath='{.items[0].metadata.name}'; }

verify_loop(){   # short load + assert [PCF][RL_DECISION] src=agent appears
  local pcf ue; pcf=$(pcf_pod); ue=$(ue_pod)
  kubectl exec -n $NS "$ue" -c ue -- sh -c '
    G=$(ip -o -4 addr show uesimtun1|awk "{print \$4}"|cut -d/ -f1)
    N=$(ip -o -4 addr show uesimtun2|awk "{print \$4}"|cut -d/ -f1)
    iperf3 -c 192.168.100.2 -B $G -u -b 12M -l 512 -t 20 -p 27000 --cport 27000 -R >/dev/null 2>&1 &
    iperf3 -c 192.168.100.2 -B $N -u -b 20M -l 512 -t 20 -p 6000  --cport 6000  -R >/dev/null 2>&1 &' >/dev/null 2>&1
  local n=0
  until kubectl logs -n $NS "$pcf" --since=25s 2>/dev/null | grep -q 'RL_DECISION.*src=agent'; do
    sleep 3; n=$((n+1)); [ $n -gt 12 ] && return 1
  done
  return 0
}

recover(){       # clear PCF FD leak + re-subscribe NWDAF->PCF, then verify loop
  echo "[recover] restart PCF + re-subscribe"
  kubectl rollout restart deployment/open5gs-pcf -n $NS >/dev/null 2>&1
  kubectl rollout status deployment/open5gs-pcf -n $NS --timeout=120s >/dev/null 2>&1
  sleep 4
  for attempt in 1 2 3; do
    curl -sS -m10 "http://$(pcf_ip):8081/subscribe" >/dev/null 2>&1
    if verify_loop; then echo "[recover] loop live (attempt $attempt)"; return 0; fi
    echo "[recover] loop not live, retry $attempt: restart upf-subscriber+nwdaf-sbi"
    kubectl rollout restart deployment/upf-subscriber deployment/nwdaf-sbi -n $NS >/dev/null 2>&1
    kubectl rollout status deployment/nwdaf-sbi -n $NS --timeout=90s >/dev/null 2>&1
    sleep 4
  done
  echo "[recover] FAILED to bring the congestion loop live — aborting scenario"
  return 1
}

mkdir -p "$OUT"
for sc in "${SCEN[@]}"; do
  echo "===== SCENARIO $sc @ $(date +%T) ====="
  if ! recover; then echo "SKIP scenario $sc (loop dead)"; continue; fi
  python3 "$REPO/scripts/rl/testbed_eval.py" --scenarios "$sc" \
    --policies static heuristic rl_concave rl_convex \
    --reps "$REPS" --dur "$DUR" --out "$OUT/s$sc"
done
echo "===== PIPELINE DONE @ $(date +%T). Per-scenario JSON in $OUT/s*/testbed_results.json ====="
