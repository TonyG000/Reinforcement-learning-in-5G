#!/usr/bin/env bash
set -euo pipefail
set -x
trap 'echo "FAILED: line $LINENO: $BASH_COMMAND"' ERR
namespace="open5gs"
OUT_DIR="${1:-collected_data}"
SLEEP_BETWEEN_RUNS=20
RUNS="${RUNS:-5}"
UE_COUNT="${UE_COUNT:-10}"
METRICS_INTERVAL="${METRICS_INTERVAL:-1}"

mkdir -p "$OUT_DIR"

check_pods_running() {
  local label="$1"
  echo "Checking pods with label '$label' in namespace '$namespace'..."
  while true; do
    local non_running
    non_running=$(kubectl get pods -n "$namespace" -l "$label" \
      --field-selector=status.phase!=Running \
      -o jsonpath='{.items[*].metadata.name}')
    if [[ -z "$non_running" ]]; then
      echo "All pods with label '$label' are running."
      break
    fi
    echo "Still waiting on: $non_running"
    sleep 5
  done
}

wait_for_no_resources() {
  echo "Waiting for mongodb to disappear (signals all deployed pods are gone)..."
  while true; do
    local pods
    pods=$(kubectl get pods -n "$namespace" -l "app=mongodb" -o jsonpath='{.items[*].metadata.name}' 2>/dev/null || true)
    if [[ -z "$pods" ]]; then
      echo "Deployed pods removed."
      break
    fi
    echo "MongoDB still terminating: $pods"
    sleep 5
  done
}

get_first_pod_by_label() {
  local label="$1"
  kubectl get pods -n "$namespace" -l "$label" -o jsonpath='{.items[0].metadata.name}'
}

get_first_pod_by_name_substr() {
  local substr="$1"
  kubectl get pods -n "$namespace" --no-headers | awk -v s="$substr" '$1 ~ s {print $1; exit}'
}

deploy_all() {
  echo "Deploying mongodb..."
  kubectl apply -k mongodb -n "$namespace"
  sleep 10

  echo "Deploying open5gs..."
  kubectl apply -k open5gs -n "$namespace"
  check_pods_running "app=open5gs"

  echo "Deploying gNB..."
  kubectl apply -k ueransim/ueransim-gnb/ -n "$namespace"
  check_pods_running "app=ueransim,component=gnb"

  echo "Deploying UE..."
  kubectl apply -k ueransim/ueransim-ue/ -n "$namespace"
  check_pods_running "app=ueransim,component=ue"

  echo "Deploying NWDAF..."
  kubectl apply -k NWDAF -n "$namespace"
  sleep 40
  if ! ./triger_congestion.sh; then
    echo "triger_congestion.sh failed - continuing anyway"
  fi
}

undeploy_all() {
  echo "Undeploying NWDAF..."
  kubectl delete -k NWDAF -n "$namespace" --ignore-not-found=true || true

  echo "Undeploying UE..."
  kubectl delete -k ueransim/ueransim-ue/ -n "$namespace" --ignore-not-found=true || true

  echo "Undeploying gNB..."
  kubectl delete -k ueransim/ueransim-gnb/ -n "$namespace" --ignore-not-found=true || true

  echo "Undeploying open5gs..."
  kubectl delete -k open5gs -n "$namespace" --ignore-not-found=true || true

  echo "Undeploying mongodb..."
  kubectl delete -k mongodb -n "$namespace" --ignore-not-found=true || true

  wait_for_no_resources
}

start_metrics_monitor() {
  local run_name="$1"
  local scenario_dir="${OUT_DIR}/${run_name}"

  mkdir -p "$scenario_dir"

  local metrics_file="${scenario_dir}/${run_name}_resource_usage.txt"

  (
    local second=1
    while true; do
      {
        echo "$(date '+%Y-%m-%d %H:%M:%S') - Monitoring cycle $second"
        kubectl top pods -n "$namespace" 2>/dev/null | grep -E 'upf2|smf2|pcf|nwdaf-engine-congestion' || true
        echo
      } >> "$metrics_file"

      second=$((second + 1))
      sleep "$METRICS_INTERVAL"
    done
  ) &

  METRICS_PID=$!
}
stop_metrics_monitor() {
  if [[ -n "${METRICS_PID:-}" ]]; then
    kill "$METRICS_PID" 2>/dev/null || true
    wait "$METRICS_PID" 2>/dev/null || true
    unset METRICS_PID
  fi
}

run_in_ue_and_collect() {
  local ue_pod="$1"
  local run_name="$2"
  local ue_count="$3"
  local scenario_dir="${OUT_DIR}/${run_name}"

  mkdir -p "$scenario_dir"

  echo "Running sender.py and iperf-test.sh in pod '$ue_pod'..."
  date +%s > "${scenario_dir}/experiment_start_unix.txt"

  # Timeout covers: 10s tunnel warmup + 15s balanced + 15s gbr_heavy + 40s nongbr_heavy + margin
  timeout 120 kubectl exec -n "$namespace" "$ue_pod" -c ue -- bash -lc "
    set -euo pipefail
    mkdir -p /tmp/exp
    rm -f /tmp/exp/*

    cd /ueransim/config

    DST=192.168.100.2
    SRC_IP=\$(ip -o -4 addr show uesimtun0 2>/dev/null | awk '{print \$4}' | cut -d/ -f1)

    # Route fix: bind-to-IP without -I doesn't pick uesimtun0; install one PBR
    # rule per uesimtunX so packets from each UE's source IP exit via its own
    # tunnel instead of the pod's default eth0 route.
    pbr_t=100
    for ifc in \$(ip -o link show | awk -F': ' '/uesimtun[0-9]+:/ {print \$2}'); do
      src=\$(ip -o -4 addr show \"\$ifc\" | awk '{print \$4}' | cut -d/ -f1)
      [ -z \"\$src\" ] && continue
      ip rule add from \"\$src\" table \$pbr_t 2>/dev/null || true
      ip route replace 192.168.100.0/30 dev \"\$ifc\" src \"\$src\" table \$pbr_t 2>/dev/null || true
      pbr_t=\$((pbr_t+1))
    done

    # 4000 probes × 0.02s = 80s — covers all three iperf phases
    python3 sender.py \$DST 27031 4000 0.02 0.6 /tmp/exp/gaming_rtt.csv \$SRC_IP 128 &
    gaming_pid=\$!

    python3 sender.py \$DST 16414 4000 0.02 0.6 /tmp/exp/voice_rtt.csv \$SRC_IP 160 &
    voice_pid=\$!

    # Per-flow non-GBR latency probe (QFI=1). Gives the non-GBR flow RTT/jitter
    # parity with voice/gaming in the per-flow dataset. ON by default; set
    # NONGBR_RTT_PROBE=0 to disable. Requires the DN at \$DST to echo this UDP
    # port (6030) — run scripts/verify_nongbr_probe.py after a round to confirm
    # the echo actually came back. process_round.py auto-detects the resulting
    # {round}_nongbr_rtt*.csv files.
    nongbr_pid=''
    if [ '${NONGBR_RTT_PROBE:-1}' = '1' ]; then
      python3 sender.py \$DST 6030 4000 0.02 0.6 /tmp/exp/nongbr_rtt.csv \$SRC_IP 128 &
      nongbr_pid=\$!
    fi

    ACTIVE_UE_COUNT='$ue_count' VOICE_BW='${VOICE_BW:-120K}' GAMING_BW='${GAMING_BW:-15M}' NONGBR_UDP_BW='${NONGBR_UDP_BW:-15M}' bash /ueransim/config/iperf-test.sh > /tmp/exp/iperf.log 2>&1 &
    iperf_pid=\$!

    wait \$gaming_pid || true
    wait \$voice_pid || true
    [ -n \"\$nongbr_pid\" ] && wait \$nongbr_pid || true
    wait \$iperf_pid || true
  " || true

  echo "Copying UE results for $run_name ..."
  # _per_second.csv"
  kubectl cp -n "$namespace" "${ue_pod}:/tmp/exp/gaming_rtt.csv"             "${scenario_dir}/${run_name}_gaming_rtt.csv"             -c ue || true
  kubectl cp -n "$namespace" "${ue_pod}:/tmp/exp/gaming_rtt_per_second.csv"  "${scenario_dir}/${run_name}_gaming_rtt_per_second.csv"  -c ue || true
  kubectl cp -n "$namespace" "${ue_pod}:/tmp/exp/voice_rtt.csv"              "${scenario_dir}/${run_name}_voice_rtt.csv"              -c ue || true
  kubectl cp -n "$namespace" "${ue_pod}:/tmp/exp/voice_rtt_per_second.csv"   "${scenario_dir}/${run_name}_voice_rtt_per_second.csv"   -c ue || true

  # Per-flow non-GBR latency probe output (only present when NONGBR_RTT_PROBE=1).
  kubectl cp -n "$namespace" "${ue_pod}:/tmp/exp/nongbr_rtt.csv"              "${scenario_dir}/${run_name}_nongbr_rtt.csv"              -c ue || true
  kubectl cp -n "$namespace" "${ue_pod}:/tmp/exp/nongbr_rtt_per_second.csv"   "${scenario_dir}/${run_name}_nongbr_rtt_per_second.csv"   -c ue || true

  kubectl cp -n "$namespace" "${ue_pod}:/tmp/exp/iperf.log"                  "${scenario_dir}/${run_name}_iperf.log"                  -c ue || true
  kubectl cp -n "$namespace" "${ue_pod}:/ueransim/tmp/iperf-logs"            "${scenario_dir}/${run_name}_iperf-logs"                 -c ue || true

  echo "Saved UE results in $scenario_dir"
}

collect_component_logs() {
  # Copies full logs from the UPF and PCF pods and extracts focused sub-logs
  # used as dataset inputs.
  #
  # Output files:
  #
  #   {run}_upf_full.log
  #     Raw UPF pod log. Source for all upf_* sub-logs below.
  #
  #   {run}_upf_qer_updates.log
  #     One line per QER update pushed to the UPF data plane by the SMF after
  #     a PCF policy change. Each line contains the QFI, and the new MBR/GBR
  #     values (bps) for that flow. All three QFIs are updated together:
  #       QFI=1  nongbr  (5QI 7, no GBR)
  #       QFI=2  voice   (5QI 2, GBR 64/128 Kbps)
  #       QFI=3  gaming  (5QI 3, GBR 5/10 Mbps)
  #     Pattern: [QER][UPDATE]
  #
  #   {run}_pcf_full.log
  #     Raw PCF pod log. Source for all pcf_* sub-logs below.
  #
  #   {run}_pcf_actions.log
  #     One line per PCF policy change actually sent to the SMF.
  #     Contains the UTC timestamp and the reduction rate applied to nongbr MBR.
  #     Pattern: [PCF][Congestion] change sent to SMF at
  #
  #   {run}_pcf_congestion_events.log
  #     One entry per NWDAF notification cycle (every ~5 s), regardless of
  #     whether the PCF acted or not. Each entry contains:
  #       psi              PDU session index
  #       prev_level       congestion level from the previous cycle (0-100)
  #       new_level        congestion level reported in this cycle (0-100)
  #       prev_reduction   MBR reduction rate that was active before this cycle
  #       new_reduction    MBR reduction rate decided for this cycle
  #       improvement_count  consecutive cycles where congestion improved
  #       recovery_enabled   whether the PCF recovery logic is active
  #     Includes both action events and no-op events ("target policy unchanged").
  #     Pattern: [PCF][Congestion] psi=
  #
  #   {run}_pcf_nwdaf_notifications.log
  #     One line per NWDAF notification received by the PCF, with millisecond
  #     timestamp. Use this to verify the 5-second notification period and to
  #     align PCF decisions with the NWDAF reporting cadence.
  #     Pattern: [Notif_Latency] notification received

  local run_name="$1"
  local scenario_dir="${OUT_DIR}/${run_name}"

  mkdir -p "$scenario_dir"

  local upf_pod pcf_pod
  upf_pod="$(get_first_pod_by_name_substr 'upf2' || true)"
  pcf_pod="$(get_first_pod_by_name_substr 'pcf' || true)"

  if [[ -n "${upf_pod:-}" ]]; then
    kubectl logs -n "$namespace" "$upf_pod" \
      > "${scenario_dir}/${run_name}_upf_full.log" 2>&1 || true

    # Actual MBR/GBR values pushed to the data plane per QFI per session.
    # Previously this grep pattern matched nothing ([UPF][QoS] report window
    # egress drops does not exist in this version of open5gs).
    grep -F '[QER][UPDATE]' \
      "${scenario_dir}/${run_name}_upf_full.log" \
      > "${scenario_dir}/${run_name}_upf_qer_updates.log" || true
  fi

  if [[ -n "${pcf_pod:-}" ]]; then
    kubectl logs -n "$namespace" "$pcf_pod" \
      > "${scenario_dir}/${run_name}_pcf_full.log" 2>&1 || true

    # Policy changes sent to SMF (subset of congestion events where action was taken).
    grep -F '[PCF][Congestion] change sent to SMF at' \
      "${scenario_dir}/${run_name}_pcf_full.log" \
      > "${scenario_dir}/${run_name}_pcf_actions.log" || true

    # All NWDAF notification cycles: congestion level, reduction decision,
    # improvement count, recovery state. Includes no-op cycles.
    grep -F '[PCF][Congestion] psi=' \
      "${scenario_dir}/${run_name}_pcf_full.log" \
      > "${scenario_dir}/${run_name}_pcf_congestion_events.log" || true

    # NWDAF notification arrival timestamps (millisecond precision).
    grep -F '[Notif_Latency] notification received' \
      "${scenario_dir}/${run_name}_pcf_full.log" \
      > "${scenario_dir}/${run_name}_pcf_nwdaf_notifications.log" || true
  fi
}

for run_idx in $(seq 1 "$RUNS"); do
  run_name="round_${run_idx}"

  echo
  echo "=================================================="
  echo "Starting $run_name"
  echo "UE_COUNT=$UE_COUNT"
  echo "=================================================="

  deploy_all

  UE_POD="$(get_first_pod_by_label "app=ueransim,component=ue")"
  [[ -n "$UE_POD" ]] || { echo "Could not find UE pod"; exit 1; }

  start_metrics_monitor "$run_name"
  run_in_ue_and_collect "$UE_POD" "$run_name" "$UE_COUNT"
  stop_metrics_monitor

  collect_component_logs "$run_name"

  # Build per-round dataset CSVs immediately after collection.
  echo "Building dataset for $run_name ..."
  "${PYTHON3:-python3}" "$(cd "$(dirname "$0")" && pwd)/scripts/process_round.py" "${OUT_DIR}/${run_name}" || \
    echo "[WARN] process_round.py failed for $run_name — raw logs still saved"

  if [[ "${SKIP_UNDEPLOY:-0}" == "1" ]]; then
    echo "Skipping undeploy_all (SKIP_UNDEPLOY=1)"
  else
    undeploy_all
  fi

  echo "Sleeping ${SLEEP_BETWEEN_RUNS}s before next run..."
  sleep "$SLEEP_BETWEEN_RUNS"
done

# Combine all per-round datasets into one full dataset.
echo
echo "Combining all rounds into full dataset ..."
"${PYTHON3:-python3}" "$(cd "$(dirname "$0")" && pwd)/scripts/process_round.py" combine "$OUT_DIR" || \
  echo "[WARN] combine step failed — per-round CSVs still available"

echo
echo "All runs completed. Output directory: $OUT_DIR"