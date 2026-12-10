#!/bin/bash
set -e


if [ "$#" -ne 1 ]; then
  echo "Usage: $0 <directory_name>"
  exit 1
fi
directory_name=$1
namespace="open5gs"
INTERFACE="uesimtun0"
PING_INTERVAL=1
server_ip="129.97.168.65"
T=300
# ==== Image sets for each round ====
NWDAF_IMAGES=(
  "fatemehshafieiardestani/nwdaf-sbi:UPF_Per_1"
  "fatemehshafieiardestani/nwdaf-sbi:UPF_Per_3"
  "fatemehshafieiardestani/nwdaf-sbi:UPF_Per_5"
  "fatemehshafieiardestani/nwdaf-sbi:UPF_Per_10"
)

SMF_IMAGES=(
  "ghcr.io/fatemeshafiee/open5gs:ees_optimal_smf_1"
  "ghcr.io/fatemeshafiee/open5gs:ees_optimal_smf_3"
  "ghcr.io/fatemeshafiee/open5gs:ees_optimal_smf_5"
  "ghcr.io/fatemeshafiee/open5gs:ees_optimal_smf_10"
)

check_pods_running() {
  local label=$1
  echo "Checking if all pods with label '$label' in namespace '$namespace' are running..."
  while true; do
    local non_running_pods
    non_running_pods=$(kubectl get pods -l "$label" -n "$namespace" \
    --field-selector=status.phase!=Running -o jsonpath='{.items[*].metadata.name}')
    if [ -z "$non_running_pods" ]; then
      echo "All pods with label '$label' are running."
      break
    else
      echo "Non-running pods: $non_running_pods"
      sleep 5
    fi
  done
}

wait_for_no_resources() {
  echo "Waiting for all pods in namespace '$namespace' to be removed (excluding mlflow and postgresql)..."
  while true; do
    local pods
    pods=$(kubectl get pods -n "$namespace" --no-headers | grep -vE "mlflow|postgresql" | awk '{print $1}')
    if [ -z "$pods" ]; then
      echo "All non-mlflow and non-postgresql pods removed in namespace '$namespace'."
      break
    else
      echo "Pods still present (excluding mlflow and postgresql): $pods"
      sleep 5
    fi
  done
}

ROUNDS=${#NWDAF_IMAGES[@]}
for ((i=0; i<ROUNDS; i++)); do
  echo "=============================================="
  echo ">>> Round $((i+1))"
  echo "Using:"
  echo "  NWDAF-SBI image: ${NWDAF_IMAGES[i]}"
  echo "  SMF image:       ${SMF_IMAGES[i]}"
  echo "=============================================="

  sed -i "s|image: fatemehshafieiardestani/nwdaf-sbi:.*|image: ${NWDAF_IMAGES[i]}|" NWDAF/nwdaf-sbi/sbi-deployment.yaml
  sed -i "s|image: ghcr.io/fatemeshafiee/open5gs:.*|image: ${SMF_IMAGES[i]}|" open5gs/slices/slice2/smf2/smf-deployment.yaml



  kubectl apply -k mongodb -n "$namespace"
  sleep 10
  check_pods_running "app=mongodb"

  kubectl apply -k open5gs -n "$namespace"
  check_pods_running "app=open5gs"

  kubectl apply -k ueransim/ueransim-gnb/ -n "$namespace"
  check_pods_running "app=gnb"

  kubectl apply -k NWDAF/MLflow/ -n open5gs
  check_pods_running "app=mlflow"
  sleep 23
  ./log_model_v2.sh
  sleep 5
  kubectl apply -k NWDAF/ -n "$namespace"
  sleep 15
  mkdir -p "${directory_name}/experiment_${i}"
  log_dir="${directory_name}/experiment_${i}/logs"
  mkdir -p "$log_dir"
  ping_log_filename="${directory_name}/experiment_${i}/ping_from_ue1.log"
  resource_log_filename="${directory_name}/experiment_${i}/resource_usage.log"

  ue_path="ueransim/ueransim-ue/ue1"
  kubectl apply -k "$ue_path" -n "$namespace"
  check_pods_running "app=ueransim,component=ue,name=ue1"
  ue_1=$(kubectl get pods -n "$namespace" -l "app=ueransim,component=ue,name=ue1" -o jsonpath='{.items[0].metadata.name}')
  UE_IP_1=$(kubectl exec "$ue_1" -n "$namespace" -- bash -c "ip -4 addr show $INTERFACE | grep -oP '(?<=inet\\s)10\\.42\\.\\d+\\.\\d+' | head -n 1")
  kubectl exec "$ue_1" -n "$namespace" -- \
      bash -c "ping -I $UE_IP_1 -i $PING_INTERVAL -w $T $server_ip" > "$ping_log_filename" 2>&1 &
  ping_pid=$!

  ./sub_smf.sh

  # Start resource monitoring (background)
  (
    for ((second=1; second<=T; second++)); do
      echo "$(date +"%Y-%m-%d %H:%M:%S") - Monitoring cycle $second" >> "$resource_log_filename"
      kubectl top pod -n "$namespace" | grep -E "mlflow|nwdaf-database|nwdaf-engine|nwdaf-nbi-events|nwdaf-sbi|nbi-gateway|upf|smf" >> "$resource_log_filename"
      sleep 1
    done
  ) &
  monitor_pid=$!
  wait $monitor_pid
  kill $ping_pid 2>/dev/null || true
  
  ./undeploy.sh
  wait_for_no_resources 

  echo "Resources undeployed for experiment ${i}. Waiting before next iteration..."
  sleep 120
done

echo "🎉 All experiments completed."
