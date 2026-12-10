#!/usr/bin/env bash
# run using:
#./collect_data_qos.sh /home/f2shafie/open5gs-k8s-pcf/pcf-active-data
set -euo pipefail

namespace="open5gs"
OUT_DIR="${1:-collected_data}"
SLEEP_BETWEEN_RUNS=20

mkdir -p "$OUT_DIR"

# -----------------------------
# Helpers
# -----------------------------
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
  echo "Waiting for all pods in namespace '$namespace' to disappear..."
  while true; do
    local pods
    pods=$(kubectl get pods -n "$namespace" -o jsonpath='{.items[*].metadata.name}' 2>/dev/null || true)
    if [[ -z "$pods" ]]; then
      echo "No pods remain."
      break
    fi
    echo "Pods still present: $pods"
    sleep 5
  done
}

get_first_pod_by_label() {
  local label="$1"
  kubectl get pods -n "$namespace" -l "$label" -o jsonpath='{.items[0].metadata.name}'
}

get_first_pod_by_name_substr() {
  local substr="$1"
  local pod

  echo "Trying to find NWDAF database pod..." >&2

  pod="$(kubectl get pods -n "$namespace" --no-headers | awk -v s="$substr" '$1 ~ s {print $1; exit}')"

  if [[ -z "$pod" ]]; then
    echo "No pod found containing '$substr'" >&2
    return 1
  fi

  echo "$pod"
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
  kubectl apply -k NWDAF/ -n "$namespace"
  sleep 30
  ./triger_congestion.sh
}

undeploy_all() {
  echo "Undeploying NWDAF..."
  kubectl delete -k NWDAF/ -n "$namespace" --ignore-not-found=true || true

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

run_scenario_in_ue() {
  local ue_pod="$1"
  local voice_bw="$2"
  local gaming_bw="$3"
  local nongbr_bw="$4"
  local ue_count="$5"
  local mix_type="$6"
  local local_script="./run_scenario.sh"
  local remote_script="/tmp/run_scenario.sh"

  echo "Copying scenario script to UE pod '$ue_pod'..."
  kubectl cp -n "$namespace" "$local_script" "${ue_pod}:${remote_script}" -c ue

  echo "Running scenario in UE pod '$ue_pod'..."
  kubectl exec -n "$namespace" "$ue_pod" -c ue -- bash -lc "
    chmod +x '$remote_script' && \
    VOICE_BW='$voice_bw' \
    GAMING_BW='$gaming_bw' \
    NONGBR_UDP_BW='$nongbr_bw' \
    ACTIVE_UE_COUNT='$ue_count' \
    MIX_TYPE='$mix_type' \
    '$remote_script'
  "
    echo "Finished running the scenario in UE pod"
}

export_nwdaf_data() {
  local db_pod="$1"
  local scenario_name="$2"
  local remote_file="/tmp/${scenario_name}.jsonl"
  local local_file="${OUT_DIR}/${scenario_name}.jsonl"

  echo "Exporting NWDAF data from pod '$db_pod'..."
  kubectl exec -n "$namespace" "$db_pod" -- bash -lc "
    mongoexport \
      --host localhost --port 27017 \
      --db congesion \
      --collection reports \
      --type=json \
      --out '$remote_file'
  "

  kubectl cp -n "$namespace" "${db_pod}:${remote_file}" "$local_file"
  echo "Saved to $local_file"
}

# -----------------------------
# Scenario space: 27 runs
# 3 UE counts x 3 rate profiles x 3 mixes
# -----------------------------
UE_COUNTS=(8 12 15)
RATE_TAGS=(low medium high)
MIX_TYPES=(balanced gbr_heavy nongbr_heavy)

voice_rate_for() {
  case "$1" in
    low) echo "40K" ;;
    medium) echo "70K" ;;
    high) echo "200K" ;;
  esac
}

gaming_rate_for() {
  case "$1" in
    low) echo "13M" ;;
    medium) echo "17M" ;;
    high) echo "22M" ;;
  esac
}

nongbr_rate_for() {
  case "$1" in
    low) echo "15M" ;;
    medium) echo "20M" ;;
    high) echo "30M" ;;
  esac
}

# -----------------------------
# Main loop
# -----------------------------
for ue_count in "${UE_COUNTS[@]}"; do
  for rate_tag in "${RATE_TAGS[@]}"; do
    for mix_type in "${MIX_TYPES[@]}"; do
      scenario_name="mix_${mix_type}_ue${ue_count}_rate_${rate_tag}"

      voice_bw="$(voice_rate_for "$rate_tag")"
      gaming_bw="$(gaming_rate_for "$rate_tag")"
      nongbr_bw="$(nongbr_rate_for "$rate_tag")"

      echo
      echo "=================================================="
      echo "Starting scenario: $scenario_name"
      echo "VOICE_BW=$voice_bw GAMING_BW=$gaming_bw NONGBR_UDP_BW=$nongbr_bw ACTIVE_UE_COUNT=$ue_count"
      echo "=================================================="

      deploy_all

      echo "Deployed all the pods"

      

      UE_POD="$(get_first_pod_by_label "app=ueransim,component=ue")"
      echo "Finished finding the UE pod"
      DB_POD="$(get_first_pod_by_name_substr "nwdaf-database")"
      echo "Finiding NWDAF database pod"

      if [[ -z "$UE_POD" ]]; then
        echo "Could not find UE pod"
        exit 1
      fi

      if [[ -z "$DB_POD" ]]; then
        echo "Could not find NWDAF database pod"
        exit 1
      fi

      run_scenario_in_ue "$UE_POD" "$voice_bw" "$gaming_bw" "$nongbr_bw" "$ue_count" "$mix_type"
      export_nwdaf_data "$DB_POD" "$scenario_name"

      # undeploy_all

      echo "Sleeping ${SLEEP_BETWEEN_RUNS}s before next scenario..."
      sleep "$SLEEP_BETWEEN_RUNS"
    done
  done
done

echo
echo "All scenarios completed. Output directory: $OUT_DIR"