#!/bin/bash

if [ "$#" -ne 1 ]; then
  echo "Usage: $0 <directory_name>"
  exit 1
fi
# -------- time knobs (edit these) ----------
T=600
DURATION_SECS=600
PING_INTERVAL=0.5
MONITOR_GRACE=20
DATAGRAM_BYTES=1200  
TOTAL_TPUT_MBIT=200 
# -------------------------------------------
directory_name=$1
namespace="open5gs"
# server_ip="129.97.168.51"
#hpc2
server_ip="129.97.168.65"

check_pods_running() {
  local label=$1
  echo "Checking if all pods with label '$label' in namespace '$namespace' are running..."
  while true; do
    local non_running_pods
    non_running_pods=$(kubectl get pods -l $label -n "$namespace" --field-selector=status.phase!=Running -o jsonpath='{.items[*].metadata.name}')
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

any_pid_running() {
  for pid in "$@"; do
    if kill -0 "$pid" 2>/dev/null; then
      return 0
    fi
  done
  return 1
}
# Loop over different numbers of UEs from 1 to 10
for num_ues in 50 100 150 200 ; do
  echo "----------------------"
  echo "Starting experiment with ${num_ues} UE(s) (Total throughput fixed at ${TOTAL_TPUT_MBIT} Mbit/s)"
  echo "----------------------"

  ssh -i ~/.ssh/id_ue_exp f2shafie@129.97.168.65 -C "pkill iperf3 "
  ssh -i ~/.ssh/id_ue_exp f2shafie@129.97.168.65 -C "./200-iperf-server.sh"

  # Core + DB
  kubectl apply -k mongodb -n "$namespace"
  # check_pods_running "app=mongodb"
  sleep 20
  echo "deleting the old subscibers"
  source venv/bin/activate
  python3 mongo-tools/delete-subscribers.py

  kubectl apply -k open5gs -n "$namespace"
  check_pods_running "app=open5gs"

  TOTAL_AUTO_SUBS=$num_ues ./setup-multi-ue.sh
  ./deploy-ran.sh
  sleep 10
  ./ping-test-multiple.sh 

  mkdir -p "${directory_name}/experiment_${num_ues}"

  # UPF subscriber pod 
  kubectl apply -f test_upf/upf_subscriber_deployment.yaml -n "$namespace"
  check_pods_running "app=upf-subscriber"
  sleep 10

  # Totals over the whole test window
  TOTAL_BYTES=$(( ((TOTAL_TPUT_MBIT * 1000000) / 8) * DURATION_SECS ))
  PKTS=$(( (TOTAL_BYTES + DATAGRAM_BYTES - 1) / DATAGRAM_BYTES ))

  # Per-UE targets
  BYTES_PER_UE=$(( TOTAL_BYTES / num_ues ))
  PKTS_PER_UE=$(( PKTS / num_ues ))
  # Each UE == one interface/flow in this setup
  MBIT_PER_UE=$(echo "scale=2; $TOTAL_TPUT_MBIT/$num_ues" | bc)

  echo "Per-UE targets: ${MBIT_PER_UE} Mbit/s, ${BYTES_PER_UE} bytes (~${PKTS_PER_UE} pkts)"

  # Find UE pods
  ue_1=$(kubectl get pods -n "$namespace" -l "app=ueransim,component=ue,name=ue1" -o jsonpath='{.items[0].metadata.name}')
  ue_2=$(kubectl get pods -n "$namespace" -l "app=ueransim,component=ue,name=ue2" -o jsonpath='{.items[0].metadata.name}')

  # Number of interfaces per pod
  num_interface=$(( num_ues / 2 ))

  iperf_pids=()

  for (( i=0; i<num_interface; i++ )); do
    
    INTERFACE="uesimtun$i"
    echo "interface $INTERFACE"

    # Get UE IPs per interface (avoid grep -P; busybox often lacks it)
    ue1_ip=$(kubectl exec "$ue_1" -n "$namespace" -- sh -c "ip -4 addr show $INTERFACE | awk '/inet /{print \$2}' | cut -d/ -f1 | head -n1")
    ue2_ip=$(kubectl exec "$ue_2" -n "$namespace" -- sh -c "ip -4 addr show $INTERFACE | awk '/inet /{print \$2}' | cut -d/ -f1 | head -n1")

    echo "ue1_ip $ue1_ip"

    # Skip if interface not present yet
    [ -z "$ue1_ip" ] && echo "ue1 $INTERFACE not up yet; skipping" && continue
    [ -z "$ue2_ip" ] && echo "ue2 $INTERFACE not up yet; skipping" && continue

    iperf_log_filename_1="${directory_name}/experiment_${num_ues}/iperf3_from_ue1_interface${i}.log"
    iperf_log_filename_2="${directory_name}/experiment_${num_ues}/iperf3_from_ue2_interface${i}.log"

    port_1=$((5302 + i))
    port_2=$((5402 + i))
    # cport_1=$((40000 + i))
    # cport_2=$((41000 + i))

    # One flow per interface with per-UE rate and byte quota
    kubectl exec "$ue_1" -n "$namespace" -- \
      iperf3 -c "$server_ip" -u -b "${MBIT_PER_UE}M" -l ${DATAGRAM_BYTES} \
             -n ${BYTES_PER_UE} --repeating-payload \
             -B "$ue1_ip" -p ${port_1} -i 1 > "$iperf_log_filename_1" 2>&1 & 
    iperf_pids+=($!)

    kubectl exec "$ue_2" -n "$namespace" -- \
      iperf3 -c "$server_ip" -u -b "${MBIT_PER_UE}M" -l ${DATAGRAM_BYTES} \
             -n ${BYTES_PER_UE} --repeating-payload \
             -B "$ue2_ip" -p ${port_2} -i 1 > "$iperf_log_filename_2" 2>&1 &
    iperf_pids+=($!)
    sleep 0.05
  done

  # Monitor UPF CPU
  resource_log_filename="${directory_name}/experiment_${num_ues}/upf_resource_usage.log"
  start_ts=$(date +%s)
  (
    while true; do
      now=$(date +%s)
      elapsed=$(( now - start_ts ))

      # EXACT original log format preserved:
      echo "$(date +"%Y-%m-%d %H:%M:%S") - elapsed ${elapsed}s" >> "$resource_log_filename"
      kubectl top pod -n "$namespace" | grep "upf2" >> "$resource_log_filename" || true

      # Exit only when:
      # 1) elapsed >= DURATION_SECS + MONITOR_GRACE
      # 2) all iperf jobs finished
      if (( elapsed >= (DURATION_SECS + MONITOR_GRACE) )); then
        if ! any_pid_running "${iperf_pids[@]}"; then
          echo "$(date '+%Y-%m-%d %H:%M:%S') - monitor done." >> "$resource_log_filename"
          break
        fi
      fi

      sleep 1
    done
  ) &
  monitor_pid=$!

  # Wait for traffic to finish
  for pid in "${iperf_pids[@]}"; do
    wait "$pid"
  done
  wait "$monitor_pid"

  echo "Experiment with ${num_ues} UE(s) completed."

  # Cleanup
  ./undeploy.sh
  wait_for_no_resources
  echo "Resources undeployed for experiment with ${num_ues} UE(s). Waiting before next iteration..."
  sleep 10
done


