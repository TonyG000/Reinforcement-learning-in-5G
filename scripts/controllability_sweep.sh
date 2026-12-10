#!/usr/bin/env bash
#
# controllability_sweep.sh — the decisive test for the RL premise.
#
# Question: does lowering the non-GBR session-AMBR actually protect the GBR flow
# (gaming)? We hold the offered load fixed, step the non-GBR DL AMBR down, and
# measure the gaming flow's throughput/loss at each level.
#
#   GBR improves as non-GBR AMBR drops  -> the action controls the objective ✅
#                                          (calibrate the simulator's enforcement)
#   GBR flat                            -> no lever; fix UPF GBR scheduling first 🔧
#
# SAFETY: the current AMBR is backed up and RESTORED on exit (even on Ctrl-C), so
# your 22-day-stable subscriber config is left untouched. The core is NOT
# redeployed; only the non-GBR AMBR is edited in Mongo and the UE is bounced.
#
# Usage:
#   bash scripts/controllability_sweep.sh --pilot          # validate mechanics, no mutation
#   bash scripts/controllability_sweep.sh                  # full sweep (mutates AMBR, then restores)
#
set -uo pipefail

NS=open5gs
MONGO_POD=mongodb-0
UE_LABEL="app=ueransim,component=ue"
SERVER_IP=192.168.100.2
OUT_DIR="${OUT_DIR:-collected_data_sweep}"
DURATION="${DURATION:-30}"            # seconds of steady load per level
GAMING_BW="${GAMING_BW:-12M}"         # the GBR flow we want to protect
NONGBR_BW="${NONGBR_BW:-15M}"         # per non-GBR UE flood
N_GAMING="${N_GAMING:-2}"
N_NONGBR="${N_NONGBR:-6}"
LEVELS=(${LEVELS:-15 13 11 9 7})      # non-GBR DL AMBR (Mbps) to sweep
PILOT=0
[[ "${1:-}" == "--pilot" ]] && PILOT=1

mongo_eval() { kubectl exec -n "$NS" "$MONGO_POD" -- mongo open5gs --quiet --eval "$1"; }

get_ue_pod() { kubectl get pods -n "$NS" -l "$UE_LABEL" -o jsonpath='{.items[0].metadata.name}'; }

# ── backup / restore ─────────────────────────────────────────────────────────
ORIG_AMBR="$(mongo_eval 'db.subscribers.findOne().slice[0].session[0].ambr.downlink.value' | tr -d '[:space:]')"
echo "Current non-GBR DL AMBR = ${ORIG_AMBR} Mbps (will be restored on exit)"

restore() {
  echo; echo "Restoring non-GBR DL AMBR to ${ORIG_AMBR} Mbps ..."
  # NumberInt() is REQUIRED: a bare number is stored as a BSON double, which
  # open5gs reads via bson_iter_int32() as 0 → AMBR=0 → SMF crash. (Hard lesson.)
  mongo_eval "db.subscribers.updateMany({}, {\$set: {'slice.0.session.0.ambr.downlink.value': NumberInt(${ORIG_AMBR})}})" >/dev/null
  echo "Restored."
}
trap restore EXIT INT TERM

mkdir -p "$OUT_DIR"
RESULTS="$OUT_DIR/sweep_results.csv"
echo "ambr_mbps,gaming_thr_mbps,gaming_loss_pct,nongbr_thr_mbps,nongbr_loss_pct" > "$RESULTS"

set_ambr() {   # $1 = Mbps
  # NumberInt() is mandatory — a bare number becomes a BSON double that open5gs
  # reads as 0, which crashes the SMF on session setup. Never use a bare number.
  mongo_eval "db.subscribers.updateMany({}, {\$set: {'slice.0.session.0.ambr.downlink.value': NumberInt($1)}})" >/dev/null
}

bounce_ue() {
  echo "  bouncing UE to re-establish PDU sessions with new AMBR ..."
  kubectl rollout restart deploy -n "$NS" -l "$UE_LABEL" >/dev/null 2>&1 \
    || kubectl delete pod -n "$NS" -l "$UE_LABEL" >/dev/null 2>&1
  kubectl rollout status deploy -n "$NS" -l "$UE_LABEL" --timeout=120s >/dev/null 2>&1 || sleep 30
  sleep 15
}

run_load_and_measure() {   # $1 = ambr label for logging
  local ambr="$1"
  local ue_pod; ue_pod="$(get_ue_pod)"
  echo "  running ${DURATION}s steady load in $ue_pod (gaming x$N_GAMING @ $GAMING_BW, nongbr x$N_NONGBR @ $NONGBR_BW)"

  kubectl exec -n "$NS" "$ue_pod" -c ue -- bash -lc "
    set -u; cd /tmp; rm -f sweep_*.json
    # policy-based-routing fix: bind-to-IP needs one rule per uesimtun so packets
    # from each UE's source IP exit via its own tunnel (else iperf3 control fails).
    pbr_t=100
    for ifc in \$(ip -o link show | awk -F': ' '/uesimtun[0-9]+:/ {print \$2}'); do
      src=\$(ip -o -4 addr show \"\$ifc\" | awk '{print \$4}' | cut -d/ -f1)
      [ -z \"\$src\" ] && continue
      ip rule add from \"\$src\" table \$pbr_t 2>/dev/null || true
      ip route replace 192.168.100.0/30 dev \"\$ifc\" src \"\$src\" table \$pbr_t 2>/dev/null || true
      pbr_t=\$((pbr_t+1))
    done
    mapfile -t IFCS < <(ip -o link show | awk -F': ' '/uesimtun[0-9]+:/ {print \$2}')
    pids=()
    idx=0
    for ((j=0; j<$N_GAMING && idx<\${#IFCS[@]}; j++, idx++)); do
      ifc=\${IFCS[\$idx]}; src=\$(ip -o -4 addr show \"\$ifc\" | awk '{print \$4}' | cut -d/ -f1)
      [ -z \"\$src\" ] && continue
      iperf3 -c $SERVER_IP -B \"\$src\" -u -b $GAMING_BW -l 512 -t $DURATION -p \$((27000+j)) --cport \$((27000+j)) -R -J > /tmp/sweep_gaming_\$j.json 2>/dev/null &
      pids+=(\$!)
    done
    for ((j=0; j<$N_NONGBR && idx<\${#IFCS[@]}; j++, idx++)); do
      ifc=\${IFCS[\$idx]}; src=\$(ip -o -4 addr show \"\$ifc\" | awk '{print \$4}' | cut -d/ -f1)
      [ -z \"\$src\" ] && continue
      iperf3 -c $SERVER_IP -B \"\$src\" -u -b $NONGBR_BW -l 1200 -t $DURATION -p \$((6000+j)) --cport \$((6000+j)) -R -J > /tmp/sweep_nongbr_\$j.json 2>/dev/null &
      pids+=(\$!)
    done
    for p in \"\${pids[@]}\"; do wait \$p || true; done
  " || true

  # pull JSONs and aggregate with jq on the host
  local tmp; tmp="$(mktemp -d)"
  kubectl cp -n "$NS" "${ue_pod}:/tmp" "$tmp/ue" -c ue >/dev/null 2>&1 || true
  _agg() {  # $1 = glob
    local files=("$tmp"/ue/$1)
    [[ -e "${files[0]}" ]] || { echo "0 0"; return; }
    local thr loss n=0 tsum=0 lsum=0
    for f in "${files[@]}"; do
      thr=$(jq -r '(.end.sum_received.bits_per_second // .end.sum.bits_per_second // 0)/1e6' "$f" 2>/dev/null)
      loss=$(jq -r '(.end.sum.lost_percent // .end.sum_received.lost_percent // 0)' "$f" 2>/dev/null)
      [[ -z "$thr" || "$thr" == "null" ]] && continue
      tsum=$(echo "$tsum + $thr" | bc -l); lsum=$(echo "$lsum + $loss" | bc -l); n=$((n+1))
    done
    [[ $n -eq 0 ]] && { echo "0 0"; return; }
    echo "$(echo "scale=3; $tsum" | bc -l) $(echo "scale=3; $lsum/$n" | bc -l)"
  }
  read -r g_thr g_loss < <(_agg "sweep_gaming_*.json")
  read -r n_thr n_loss < <(_agg "sweep_nongbr_*.json")
  rm -rf "$tmp"
  echo "  -> gaming: ${g_thr} Mbps / ${g_loss}% loss   nongbr: ${n_thr} Mbps / ${n_loss}% loss"
  echo "${ambr},${g_thr},${g_loss},${n_thr},${n_loss}" >> "$RESULTS"
}

# ── main ─────────────────────────────────────────────────────────────────────
if [[ $PILOT -eq 1 ]]; then
  echo; echo "=== PILOT (no mutation) — validating load + measurement at current AMBR ==="
  run_load_and_measure "$ORIG_AMBR"
  echo; echo "Pilot done. Results: $RESULTS"
  exit 0
fi

echo; echo "=== CONTROLLABILITY SWEEP — levels: ${LEVELS[*]} Mbps ==="
for X in "${LEVELS[@]}"; do
  echo; echo "── non-GBR DL AMBR = ${X} Mbps ──"
  set_ambr "$X"
  bounce_ue
  run_load_and_measure "$X"
done

echo; echo "=== SWEEP COMPLETE ==="
column -s, -t "$RESULTS"
echo
echo "Read: if gaming_thr rises / gaming_loss falls as ambr_mbps drops -> CONTROLLABLE."
