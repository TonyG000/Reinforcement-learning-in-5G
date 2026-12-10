#!/bin/bash

if [ "$#" -lt 1 ] || [ "$#" -gt 2 ]; then
  echo "Usage: $0 <directory_name> [with-subscriber: yes|no]"
  exit 1
fi

directory_name=$1
with_subscriber=${2:-yes}   # default = yes

# -------- time knobs (edit these) ----------
T=420
DURATION_SECS=420
PING_INTERVAL=0.5
MONITOR_GRACE=80
DATAGRAM_BYTES=1200  
# -------------------------------------------

namespace="open5gs"
#nuc5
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
# 200 400  800 1000
for M in 600 ; do
    echo "----------------------"
    echo "Starting experiment with iperf bandwidth: ${M}M"
    echo "----------------------"
    
    # Deploy core + UEs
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
    
    sleep 10
    mkdir -p "${directory_name}/experiment_${M}"

    if [ "$with_subscriber" = "yes" ]; then
        echo "[INFO] Deploying UPF subscriber..."
        kubectl apply -f test_upf/upf_subscriber_deployment.yaml -n "$namespace"
        check_pods_running "upf-subscriber"
        sleep 10
        subscriber_log_file="${directory_name}/experiment_${M}/upf_subscriber.log"
        stdbuf -oL kubectl logs deploy/upf-subscriber -n "$namespace" -f > "$subscriber_log_file" 2>&1 &
        subscriber_log_pid=$!
    fi

    # UE1 iperf3
    ue_1=$(kubectl get pods -n "$namespace" -l "app=ueransim,component=ue,name=ue1" -o jsonpath='{.items[0].metadata.name}')
    INTERFACE="uesimtun0"
    UE_IP_1=$(kubectl exec "$ue_1" -n "$namespace" -- bash -c "ip -4 addr show $INTERFACE | grep -oP '(?<=inet\\s)10\\.42\\.\\d+\\.\\d+' | head -n 1")
    TOTAL_BYTES=$(( ((M * 1000000) / 8) * DURATION_SECS ))
    PKTS=$(( (TOTAL_BYTES + DATAGRAM_BYTES - 1) / DATAGRAM_BYTES ))
    echo "[INFO] M=${M}M, bytes=${TOTAL_BYTES}, pkt_size=${DATAGRAM_BYTES}, packets≈${PKTS}"
    tcp_log_filename="${directory_name}/experiment_${M}/iperf3_from_ue1.json"
    kubectl exec "$ue_1" -n "$namespace" -- \
    iperf3 -c "$server_ip" -u -b "${M}M" -l ${DATAGRAM_BYTES} \
            -n ${TOTAL_BYTES} --repeating-payload \
            --cport 40000 -B "$UE_IP_1" -p 5203 -A 2 \
            -J > "$tcp_log_filename" 2>&1 &
    iperf_pid=$!

    # UE2 ping
    ue_2=$(kubectl get pods -n "$namespace" -l "app=ueransim,component=ue,name=ue2" -o jsonpath='{.items[0].metadata.name}')
    UE_IP_2=$(kubectl exec "$ue_2" -n "$namespace" -- bash -c "ip -4 addr show $INTERFACE | grep -oP '(?<=inet\\s)10\\.42\\.\\d+\\.\\d+' | head -n 1")
    ping_log_filename="${directory_name}/experiment_${M}/ping_from_ue2.log"
    kubectl exec "$ue_2" -n "$namespace" -- \
      bash -c "ping -I $UE_IP_2 -i $PING_INTERVAL -w $T $server_ip" > "$ping_log_filename" 2>&1 &
    ping_pid=$!
    sleep 15
    # Monitor UPF
    resource_log_filename="${directory_name}/experiment_${M}/upf_resource_usage.log"
    (
      second=1
      end=$(( $(date +%s) + T + MONITOR_GRACE ))
      while [ "$(date +%s)" -lt "$end" ] && kill -0 $iperf_pid 2>/dev/null && kill -0 $ping_pid 2>/dev/null; do 
        echo "$(date +"%Y-%m-%d %H:%M:%S") - Monitoring cycle $second" >> "$resource_log_filename"
        kubectl top pod -n "$namespace" | grep "upf2" >> "$resource_log_filename"
        second=$((second+1))
        sleep 1
      done
    ) &
    monitor_pid=$!

    echo "Experiment with ${M}M bandwidth initiated."

    # Wait for experiment
    wait $iperf_pid
    wait $ping_pid
    wait $monitor_pid

    if [ "$with_subscriber" = "yes" ]; then
        kill "$subscriber_log_pid" >/dev/null 2>&1 || true
        wait "$subscriber_log_pid" 2>/dev/null || true
    fi

    ./undeploy.sh
    wait_for_no_resources
    sleep 240
done

echo "All experiments completed."