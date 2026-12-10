#!/usr/bin/env bash
# run_everything.sh — FULLY AUTONOMOUS testbed evaluation. Launch once and walk
# away. It (1) does a CLEAN gNB-then-UE bounce so every PDU session re-establishes
# WITH its dedicated 5QI-1/3/9 downlink bearers (a UE-only restart leaves them
# missing -> the non-GBR throttle silently no-ops); (2) gates on a dedicated-bearer
# binding check + a live NWDAF->PCF actuation check; (3) runs the full
# {scenarios}x{policies}x{reps} matrix in ONE process (tunnels discovered once,
# PCF never restarted mid-run so its SM-policy pool is preserved); (4) builds the
# figures and the Markdown/PDF report.
#
# Launch hands-free:
#   nohup bash scripts/rl/run_everything.sh > /tmp/run_everything.log 2>&1 &
#   tail -f /tmp/run_everything.log
#
# Tunables via env: SCEN="3 5 30"  REPS=3  DUR=45  OUT=<dir>  SKIP_BOUNCE=1
set -uo pipefail
NS=open5gs
REPO=/home/g6/Aly/open5gs-k8s-pcf
OUT="${OUT:-$REPO/sla_compare_testbed}"
REPS="${REPS:-3}"; DUR="${DUR:-45}"
SCEN_STR="${SCEN:-3 5 30}"
SRV=192.168.100.2
FIG="$REPO/figures"; REP="$REPO/report"

log(){ echo "[$(date +%H:%M:%S)] $*"; }
pcf_pod(){ kubectl get pods -n $NS -l nf=pcf --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}' 2>/dev/null; }
ue_pod(){  kubectl get pods -n $NS -l app=ueransim,component=ue --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}' 2>/dev/null; }
upf_pod(){ kubectl get pods -n $NS --no-headers 2>/dev/null | awk '/upf2/&&/Running/{print $1;exit}'; }
pcf_ip(){  kubectl get svc -n $NS pcf-npcf -o jsonpath='{.spec.clusterIP}' 2>/dev/null; }

clean_bounce(){   # gNB first, then UE -> clean simultaneous re-registration
  log "clean bounce: gNB then UE (re-establish dedicated downlink bearers)"
  kubectl rollout restart deployment/ueransim-gnb -n $NS >/dev/null 2>&1
  kubectl rollout status  deployment/ueransim-gnb -n $NS --timeout=120s >/dev/null 2>&1
  sleep 15
  kubectl rollout restart deployment/ueransim-ue1 -n $NS >/dev/null 2>&1
  kubectl rollout status  deployment/ueransim-ue1 -n $NS --timeout=150s >/dev/null 2>&1
  log "waiting 45s for PDU sessions + dedicated bearers to settle"
  sleep 45
}

dedicated_binding_ok(){   # drive gaming load; UPF must log a dedicated-bearer match
  local ue upf; ue=$(ue_pod); upf=$(upf_pod)
  [ -z "$ue" ] || [ -z "$upf" ] && return 1
  kubectl exec -n $NS "$ue" -c ue -- sh -c '
    for t in 0 1 2 3 4; do
      G=$(ip -o -4 addr show uesimtun$t 2>/dev/null|awk "{print \$4}"|cut -d/ -f1)
      [ -n "$G" ] && iperf3 --connect-timeout 4000 -c '"$SRV"' -B $G -u -b 12M -l 512 -t 8 -p 27000 --cport 27000 -R >/dev/null 2>&1 &
    done; wait' >/dev/null 2>&1
  local n; n=$(kubectl logs -n $NS "$upf" --since=14s 2>/dev/null | grep -cF '[UPF][QoS][DEDICATED]')
  [ "${n:-0}" -gt 0 ]
}

loop_live(){   # drive a short congested load; PCF must actuate AND reach SMF (psi)
  local pcf ue; pcf=$(pcf_pod); ue=$(ue_pod)
  [ -z "$pcf" ] || [ -z "$ue" ] && return 1
  kubectl exec -n $NS "$ue" -c ue -- sh -c '
    G=$(ip -o -4 addr show uesimtun0|awk "{print \$4}"|cut -d/ -f1)
    N=$(ip -o -4 addr show uesimtun1|awk "{print \$4}"|cut -d/ -f1)
    iperf3 --connect-timeout 4000 -c '"$SRV"' -B $G -u -b 12M -l 512 -t 20 -p 27000 --cport 27000 -R >/dev/null 2>&1 &
    iperf3 --connect-timeout 4000 -c '"$SRV"' -B $N -u -b 20M -l 512 -t 20 -p 6000  --cport 6000  -R >/dev/null 2>&1 &' >/dev/null 2>&1
  local n=0
  until kubectl logs -n $NS "$pcf" --since=24s 2>/dev/null | grep -q 'sent to SMF'; do
    sleep 3; n=$((n+1)); [ $n -gt 8 ] && return 1; done
  return 0
}

ensure_ready(){   # bounce (unless skipped) + binding gate + actuation gate
  if [ "${SKIP_BOUNCE:-0}" != "1" ]; then clean_bounce; fi
  local a
  for a in 1 2 3; do
    if dedicated_binding_ok; then log "dedicated downlink bearers OK"; break; fi
    log "dedicated bearers NOT bound (attempt $a) -> re-bounce"
    clean_bounce
    [ $a -eq 3 ] && log "WARN: dedicated bearers still not confirmed; continuing"
  done
  # re-subscribe NWDAF->PCF + refresh UPF reporting (traffic-driven)
  kubectl rollout restart deployment/upf-subscriber deployment/nwdaf-sbi -n $NS >/dev/null 2>&1
  kubectl rollout status  deployment/nwdaf-sbi -n $NS --timeout=90s >/dev/null 2>&1
  sleep 5
  curl -sS -m10 "http://$(pcf_ip):8081/subscribe" >/dev/null 2>&1
  for a in 1 2 3; do
    if loop_live; then log "NWDAF->PCF->SMF actuation loop live"; return 0; fi
    log "loop not live (attempt $a) -> re-subscribe (NO PCF restart: preserve session pool)"
    curl -sS -m10 "http://$(pcf_ip):8081/subscribe" >/dev/null 2>&1
    kubectl rollout restart deployment/upf-subscriber deployment/nwdaf-sbi -n $NS >/dev/null 2>&1
    kubectl rollout status  deployment/nwdaf-sbi -n $NS --timeout=90s >/dev/null 2>&1; sleep 5
  done
  log "WARN: actuation loop not confirmed; the harness will retry per-policy"; return 1
}

mkdir -p "$OUT"
log "=== RUN EVERYTHING: scenarios=[$SCEN_STR] reps=$REPS dur=$DUR out=$OUT ==="
# archive any STALE results so the figure/report merge (recursive glob) sees only
# this run's fresh data.
if ls "$OUT"/testbed_results.json "$OUT"/s*/testbed_results.json >/dev/null 2>&1; then
  ARCH="${OUT}_stale/$(date +%Y%m%d_%H%M%S)"; mkdir -p "$ARCH"   # OUTSIDE $OUT
  mv "$OUT"/testbed_results.json "$ARCH"/ 2>/dev/null || true
  mv "$OUT"/s[0-9]* "$ARCH"/ 2>/dev/null || true
  log "archived stale results -> $ARCH"
fi
ensure_ready

# single process -> tunnels discovered once, scenarios share the working set, PCF
# pool preserved across the whole matrix.
log "----- running matrix (single process) -----"
python3 "$REPO/scripts/rl/testbed_eval.py" --scenarios $SCEN_STR \
  --policies static heuristic rl_concave rl_convex \
  --reps "$REPS" --dur "$DUR" --out "$OUT" \
  && log "matrix done" || log "matrix ERRORED (continuing to figures with whatever was written)"

log "=== generating figures ==="
python3 "$REPO/scripts/rl/make_testbed_figures.py" "$OUT" "$FIG" || log "figures FAILED"
log "=== generating report (Markdown + PDF) ==="
python3 "$REPO/scripts/rl/gen_report.py" "$OUT" "$FIG" "$REP/testbed_report.md" || log "report FAILED"
log "=== ALL DONE ==="
log "report : $REP/testbed_report.md (+ .pdf)"
log "figures: $FIG/fig_testbed_*.png"
log "data   : $OUT/testbed_results.json"
