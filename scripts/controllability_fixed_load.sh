#!/usr/bin/env bash
#
# controllability_fixed_load.sh — SAFE controllability test (the go/no-go gate).
#
# Question: as the PCF throttles the non-GBR MBR, does the GBR flow (gaming)
# actually improve? Held under FIXED load so MBR is the only thing changing.
#
# SAFE BY DESIGN — none of the things that broke the testbed last time:
#   • NO Mongo edits (no BSON-double trap)         • NO UE pod bouncing
#   • NO redeploy                                   • UE stays attached
# It only: runs steady iperf load on the already-attached UE, lets the PCF's own
# congestion control ramp the non-GBR MBR down via the live QER path, and reads
# the MBR timeline (PCF log) + per-second gaming/non-GBR throughput (iperf JSON).
#
# Usage:
#   bash scripts/controllability_fixed_load.sh --pilot   # 15s, verify mechanics
#   bash scripts/controllability_fixed_load.sh           # full ~90s run + analysis
#
set -uo pipefail
NS=open5gs
SERVER_IP=192.168.100.2
OUT_DIR="${OUT_DIR:-collected_data_controllability}"
DURATION="${DURATION:-90}"
GAMING_BW="${GAMING_BW:-12M}"   ; N_GAMING="${N_GAMING:-2}"   # the GBR flow to protect
NONGBR_BW="${NONGBR_BW:-15M}"   ; N_NONGBR="${N_NONGBR:-6}"   # the load that triggers congestion
PILOT=0; [[ "${1:-}" == "--pilot" ]] && { PILOT=1; DURATION=15; }

get_pod() { kubectl get pods -n "$NS" -l "$1" -o jsonpath='{.items[0].metadata.name}' 2>/dev/null; }
UE_POD="$(get_pod 'app=ueransim,component=ue')"
PCF_POD="$(kubectl get pods -n $NS --no-headers 2>/dev/null | awk '/pcf/{print $1;exit}')"
[[ -n "$UE_POD" && -n "$PCF_POD" ]] || { echo "UE or PCF pod not found"; exit 1; }

mkdir -p "$OUT_DIR"
echo "UE=$UE_POD  PCF=$PCF_POD  duration=${DURATION}s"

# make sure the PCF is subscribed to NWDAF congestion (idempotent, harmless)
bash ./triger_congestion.sh >/dev/null 2>&1 || true

START=$(date +%s)
echo "$START" > "$OUT_DIR/experiment_start_unix.txt"

echo "Running steady load (gaming x$N_GAMING @ $GAMING_BW, nongbr x$N_NONGBR @ $NONGBR_BW)..."
kubectl exec -n "$NS" "$UE_POD" -c ue -- bash -lc "
  set -u; cd /tmp; rm -f cl_*.json
  # policy-based-routing so each UE's bound iperf exits its own tunnel
  pbr=100
  for ifc in \$(ip -o link show | awk -F': ' '/uesimtun[0-9]+:/ {print \$2}'); do
    s=\$(ip -o -4 addr show \"\$ifc\" | awk '{print \$4}' | cut -d/ -f1); [ -z \"\$s\" ] && continue
    ip rule add from \"\$s\" table \$pbr 2>/dev/null||true
    ip route replace 192.168.100.0/30 dev \"\$ifc\" src \"\$s\" table \$pbr 2>/dev/null||true
    pbr=\$((pbr+1))
  done
  mapfile -t IFCS < <(ip -o link show | awk -F': ' '/uesimtun[0-9]+:/ {print \$2}')
  pids=(); idx=0
  for ((j=0;j<$N_GAMING&&idx<\${#IFCS[@]};j++,idx++)); do
    s=\$(ip -o -4 addr show \"\${IFCS[\$idx]}\" | awk '{print \$4}' | cut -d/ -f1); [ -z \"\$s\" ] && continue
    iperf3 -c $SERVER_IP -B \"\$s\" -u -b $GAMING_BW -l 512  -t $DURATION -p \$((27000+j)) --cport \$((27000+j)) -R -J > /tmp/cl_gaming_\$j.json 2>/dev/null & pids+=(\$!)
  done
  for ((j=0;j<$N_NONGBR&&idx<\${#IFCS[@]};j++,idx++)); do
    s=\$(ip -o -4 addr show \"\${IFCS[\$idx]}\" | awk '{print \$4}' | cut -d/ -f1); [ -z \"\$s\" ] && continue
    iperf3 -c $SERVER_IP -B \"\$s\" -u -b $NONGBR_BW -l 1200 -t $DURATION -p \$((6000+j))  --cport \$((6000+j))  -R -J > /tmp/cl_nongbr_\$j.json 2>/dev/null & pids+=(\$!)
  done
  for p in \"\${pids[@]}\"; do wait \$p||true; done
" || true

echo "Collecting iperf JSON + PCF congestion log..."
tmp="$(mktemp -d)"; kubectl cp -n "$NS" "${UE_POD}:/tmp" "$tmp/ue" -c ue >/dev/null 2>&1 || true
cp "$tmp"/ue/cl_*.json "$OUT_DIR"/ 2>/dev/null || true
rm -rf "$tmp"
kubectl logs -n "$NS" "$PCF_POD" --since="$((DURATION+30))s" 2>/dev/null \
  | grep -F '[PCF][Congestion] psi=' > "$OUT_DIR/pcf_congestion.log" || true

n_json=$(ls "$OUT_DIR"/cl_*.json 2>/dev/null | wc -l)
n_cong=$(wc -l < "$OUT_DIR/pcf_congestion.log" 2>/dev/null || echo 0)
echo "  iperf json files: $n_json   PCF congestion lines: $n_cong"

if [[ $PILOT -eq 1 ]]; then
  echo "PILOT: a quick gaming throughput sample (should be > 0 if load flows):"
  for f in "$OUT_DIR"/cl_gaming_*.json; do
    [ -e "$f" ] || continue
    jq -r '"  "+(input_filename)+": "+(((.end.sum_received.bits_per_second // .end.sum.bits_per_second // 0)/1e6)|tostring)+" Mbps"' "$f" 2>/dev/null
  done
  echo "Pilot done (no analysis). If throughput > 0 and congestion lines > 0, run the full sweep."
  exit 0
fi

echo; echo "===== ANALYSIS: does gaming improve as non-GBR MBR drops? ====="
python3 scripts/analyze_controllability.py "$OUT_DIR"
