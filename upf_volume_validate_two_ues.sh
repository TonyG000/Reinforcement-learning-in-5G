#!/bin/bash
set -euo pipefail

if [ "$#" -ne 1 ]; then
  echo "Usage: $0 <directory_name>"
  exit 1
fi

directory_name=$1
namespace="open5gs"
server_ip="129.97.168.65"

# Prepare top-level output directory and results file
mkdir -p "$directory_name"
results_file="${directory_name}/results_summary.txt"
{
  echo "Run started: $(date -u +"%Y-%m-%dT%H:%M:%SZ")"
  echo "Bandwidth | UE | UPF_pkts | iPerf_pkts | PktErr(%) | UPF_bytes | iPerf_bytes | ByteErr(%)"
  echo "-----------------------------------------------------------------------------------------"
  echo "CSV_HEADER,Bandwidth,UE,UPF_pkts,iPerf_pkts,PktErrPct,UPF_bytes,iPerf_bytes,ByteErrPct"
} > "$results_file"

check_pods_running() {
  local label=$1
  echo "Checking if all pods with label '$label' in namespace '$namespace' are running..."
  while true; do
    local non_running_pods
    non_running_pods=$(kubectl get pods -l "$label" -n "$namespace" --field-selector=status.phase!=Running -o jsonpath='{.items[*].metadata.name}')
    if [ -z "$non_running_pods" ]; then
      echo "All pods with label '$label' are running."
      break
    else
      echo "Non-running pods: $non_running_pods"
      echo "Waiting for all pods with label '$label' to be running..."
      sleep 5
    fi
  done
}

wait_for_no_resources() {
  echo "Waiting for all pods in namespace '$namespace' to be removed..."
  while true; do
    local pods
    pods=$(kubectl get pods -n "$namespace" -o jsonpath='{.items[*].metadata.name}')
    if [ -z "$pods" ]; then
      echo "No pods remain in namespace '$namespace'."
      break
    else
      echo "Pods still present: $pods"
      sleep 5
    fi
  done
}

# Parse iperf3 receiver stats from the UE-produced JSON file.
# Some kubectl execs prepend a non-JSON line; we strip until first JSON '{'.
extract_iperf_rx() {
  local f="$1"
  local tmp_clean
  tmp_clean=$(mktemp)
  # Keep from first line that looks like JSON onward
  sed -n '/^{/,$p' "$f" > "$tmp_clean"

  if jq -e '.end.sum_received? // empty' "$tmp_clean" >/dev/null 2>&1; then
    jq -r '.end.sum_received | "\(.packets) \(.bytes)"' "$tmp_clean"
  elif jq -e '.end.sum? // empty' "$tmp_clean" >/dev/null 2>&1; then
    jq -r '.end.sum | "\(.packets) \(.bytes)"' "$tmp_clean"
  else
    # Fallback: parse iperf server text if JSON blocks not present
    local txt pkts mbytes
    txt=$(jq -r '.server_output_text // empty' "$tmp_clean" 2>/dev/null || echo "")
    pkts=$(printf "%s" "$txt" | grep -Eo '[0-9]+/[0-9]+ \([0-9.]+%\)|[0-9]+[[:space:]]+packets' | tail -1 | awk -F'/' '{print $2}' | awk '{print $1}')
    if [ -z "$pkts" ]; then
      pkts=$(printf "%s" "$txt" | grep -Eo '[0-9]+[[:space:]]+packets' | tail -1 | awk '{print $1}')
    fi
    mbytes=$(printf "%s" "$txt" | grep -Eo '[0-9]+(\.[0-9]+)?[[:space:]]+MBytes' | tail -1 | awk '{print $1}')
    if [ -z "$pkts" ] || [ -z "$mbytes" ]; then
      echo "0 0"
    else
      # Convert MBytes (decimal) -> bytes
      bytes=$(python3 - <<'PY'
import sys; print(int(float(sys.argv[1])*1_000_000))
PY
"$mbytes")
      echo "$pkts $bytes"
    fi
  fi

  rm -f "$tmp_clean"
}

# Compute UL delta from UPF subscriber JSONL for one UE & DN IP & source port within a time window.
# Use (max - min) across the window to handle any resets or out-of-order lines.
compute_upf_delta() {
  local jsonl="$1" ue_ip="$2" dn_ip="$3" src_port="$4" t_start_iso="$5" t_end_iso="$6"

  # Only pass clean JSON lines to jq (each line must be a valid JSON object)
  grep -E '^\{' "$jsonl" \
  | jq -r -R --arg ue "$ue_ip" --arg dn "$dn_ip" --arg ts "$t_start_iso" --arg te "$t_end_iso" --argjson sp "$src_port" '
      fromjson? | select(. != null)
      | (.notificationItems // [])[]
      | select(.ueIpv4Addr==$ue and .timeStamp >= $ts and .timeStamp <= $te)
      | (.userDataUsageMeasurements // [])[]
      | select(.flowInfo.packFiltId)
      | . as $m
      | (try (.flowInfo.packFiltId | fromjson) catch empty)
      | select(.SrcIp==$ue and .DstIp==$dn and (.SrcPort==$sp))
      | $m.volumeMeasurement
      | "\(.ulNbOfPackets) \(.ulVolume)"
    ' \
  | awk '
      # strip trailing B on bytes column; track min/max
      {
        gsub(/B$/,"",$2)
        if(NR==1){minp=$1; maxp=$1; minb=$2; maxb=$2}
        if($1<minp)minp=$1; if($1>maxp)maxp=$1;
        if($2<minb)minb=$2; if($2>maxb)maxb=$2;
      }
      END{
        if(NR==0){print "0 0"} else {print (maxp-minp)" "(maxb-minb)}
      }'
}

# Pretty & CSV log helpers
log_human() {
  local bw="$1" ue="$2" up_pk="$3" ip_pk="$4" perr="$5" up_by="$6" ip_by="$7" berr="$8"
  printf "%sM | %s | UPF pkts=%s  iPerf pkts=%s  PktErr=%s%% | UPF bytes=%s  iPerf bytes=%s  ByteErr=%s%%\n" \
    "$bw" "$ue" "$up_pk" "$ip_pk" "$perr" "$up_by" "$ip_by" "$berr" | tee -a "$results_file"
}

log_csv() {
  local bw="$1" ue="$2" up_pk="$3" ip_pk="$4" perr="$5" up_by="$6" ip_by="$7" berr="$8"
  echo "CSV_ROW,${bw},${ue},${up_pk},${ip_pk},${perr},${up_by},${ip_by},${berr}" >> "$results_file"
}

# Main sweep
for M in 100 200 300 400 500; do
  echo "----------------------"
  echo "Starting experiment with iperf bandwidth: ${M}M"
  echo "----------------------"

  kubectl apply -k mongodb -n "$namespace"
  check_pods_running "app=mongodb"

  kubectl apply -k open5gs -n "$namespace"
  check_pods_running "app=open5gs"

  kubectl apply -k ueransim/ueransim-gnb/ -n "$namespace"
  check_pods_running "app=gnb"

  kubectl apply -k ueransim/ueransim-ue/ue1 -n "$namespace"
  check_pods_running "app=ueransim,component=ue,name=ue1"

  kubectl apply -k ueransim/ueransim-ue/ue2 -n "$namespace"
  check_pods_running "app=ueransim,component=ue,name=ue2"

  kubectl apply -f test_upf/upf_subscriber_deployment.yaml -n "$namespace"
  check_pods_running "upf-subscriber"

  sleep 5
  mkdir -p "${directory_name}/experiment_${M}"

  # UE1
  ue_1=$(kubectl get pods -n "$namespace" -l "app=ueransim,component=ue,name=ue1" -o jsonpath='{.items[0].metadata.name}')
  if [ -z "$ue_1" ]; then
    echo "No pod found with label 'name=ue1'"
    exit 1
  fi
  echo "UE1 pod: $ue_1"

  INTERFACE="uesimtun0"
  UE_IP_1=$(kubectl exec "$ue_1" -n "$namespace" -- bash -c "ip -4 addr show $INTERFACE | grep -oP '(?<=inet\\s)10\\.42\\.\\d+\\.\\d+' | head -n 1")
  echo "Detected UE1 IP: $UE_IP_1"

  # UE2
  ue_2=$(kubectl get pods -n "$namespace" -l "app=ueransim,component=ue,name=ue2" -o jsonpath='{.items[0].metadata.name}')
  UE_IP_2=$(kubectl exec "$ue_2" -n "$namespace" -- bash -c "ip -4 addr show $INTERFACE | grep -oP '(?<=inet\\s)10\\.42\\.\\d+\\.\\d+' | head -n 1")
  echo "Detected UE2 IP: $UE_IP_2"

  # Save UPF notifications as compact JSONL (filter out non-JSON lines)
  upf_jsonl="${directory_name}/experiment_${M}/upf_notify.jsonl"
  : > "$upf_jsonl"
  stdbuf -oL kubectl logs deploy/upf-subscriber -n "$namespace" -f \
    | awk '/^\{.*\}\s*$/{print}' >> "$upf_jsonl" &
  upf_tail_pid=$!
  sleep 5

  # ===== RUN TEST WINDOW =====
  t_start_iso=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

  iperf1_json="${directory_name}/experiment_${M}/iperf3_ue1.json"
  kubectl exec "$ue_1" -n "$namespace" -- \
    iperf3 -c "$server_ip" -u -b "${M}M" -l 1200 -t 60 \
           --repeating-payload --cport 40000 -B "$UE_IP_1" -p 5203 -A 2 \
           -J --get-server-output > "$iperf1_json" 2>&1 &
  iperf1_pid=$!

  # UE2 iperf (second flow on another cport)
  iperf2_json="${directory_name}/experiment_${M}/iperf3_ue2.json"
  kubectl exec "$ue_2" -n "$namespace" -- \
    iperf3 -c "$server_ip" -u -b "${M}M" -l 1200 -t 60 \
           --repeating-payload --cport 40002 -B "$UE_IP_2" -p 5204 -A 2 \
           -J --get-server-output > "$iperf2_json" 2>&1 &
  iperf2_pid=$!

  echo "Experiment with ${M}M bandwidth initiated."

  # Wait for both iperf to finish
  wait $iperf1_pid
  wait $iperf2_pid

  # give subscriber 2 report periods (~6s) to push the final cumulative
  sleep 6
  t_end_iso=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

  # stop tailing and wait it out cleanly (avoid partial line)
  kill "$upf_tail_pid" >/dev/null 2>&1 || true
  wait "$upf_tail_pid" 2>/dev/null || true

  # ===== COMPARE (minimal logic) =====

  # UPF deltas (UL only) during [t_start_iso, t_end_iso] — restrict by source ports
  read -r upf1_pk upf1_by < <(compute_upf_delta "$upf_jsonl" "$UE_IP_1" "$server_ip" 40000 "$t_start_iso" "$t_end_iso")
  read -r upf2_pk upf2_by < <(compute_upf_delta "$upf_jsonl" "$UE_IP_2" "$server_ip" 40002 "$t_start_iso" "$t_end_iso")

  # iPerf receiver truth
  read -r rx1_pk rx1_by < <(extract_iperf_rx "$iperf1_json")
  read -r rx2_pk rx2_by < <(extract_iperf_rx "$iperf2_json")

  # percent error (packets are the main claim; bytes only if layers match)
  perr() { python3 - "$@" <<'PY'
import sys
a,b=map(float,sys.argv[1:3]); print("0.000" if b==0 else f"{abs(a-b)*100.0/b:.3f}")
PY
}
  e1p=$(perr "$upf1_pk" "$rx1_pk"); e1b=$(perr "$upf1_by" "$rx1_by")
  e2p=$(perr "$upf2_pk" "$rx2_pk"); e2b=$(perr "$upf2_by" "$rx2_by")

  echo "---- ${M}M results (UL) ----" | tee -a "$results_file"
  printf "%sM | UE1 | UPF pkts=%s  iPerf pkts=%s  PktErr=%s%% | UPF bytes=%s  iPerf bytes=%s  ByteErr=%s%%\n" \
         "$M" "$upf1_pk" "$rx1_pk" "$e1p" "$upf1_by" "$rx1_by" "$e1b" | tee -a "$results_file"
  printf "%sM | UE2 | UPF pkts=%s  iPerf pkts=%s  PktErr=%s%% | UPF bytes=%s  iPerf bytes=%s  ByteErr=%s%%\n" \
         "$M" "$upf2_pk" "$rx2_pk" "$e2p" "$upf2_by" "$rx2_by" "$e2b" | tee -a "$results_file"
  echo "CSV_ROW,${M},UE1,${upf1_pk},${rx1_pk},${e1p},${upf1_by},${rx1_by},${e1b}" >> "$results_file"
  echo "CSV_ROW,${M},UE2,${upf2_pk},${rx2_pk},${e2p},${upf2_by},${rx2_by},${e2b}" >> "$results_file"

  # Undeploy resources for the current experiment
  ./undeploy.sh
  wait_for_no_resources

  echo "Resources undeployed for experiment ${M}. Waiting before next iteration..."
  sleep 10
done

echo "All experiments completed."
echo "Run finished: $(date -u +"%Y-%m-%dT%H:%M:%SZ")" >> "$results_file"