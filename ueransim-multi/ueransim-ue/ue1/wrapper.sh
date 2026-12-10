#!/bin/bash

mkdir /dev/net
mknod /dev/net/tun c 10 200

/ueransim/nr-ue -c /ueransim/config/ue1.yaml -n 15
#  &

# SERVER_IP="65.109.11.95"

# GBR_MODE=1       # 0|1|2
# NONGBR_MODE=1    # 0|1
# TIME_SEC=300


# GBR="$GBR_MODE"
# NONGBR="$NONGBR_MODE"
# T="$TIME_SEC"

# declare -a pids
# LOG_DIR="/ueransim/tmp/iperf-logs"
# mkdir -p "$LOG_DIR"
# cd "$LOG_DIR"

 
# # rates based on gbr modes 
# voice_media=("45K" "80K" "130K")  
# mc_video=("150K" "2000K" "4100K")
# gaming_pcc=("9M" "15M" "22M")

# VOICE_BW="${voice_media[$GBR]}"
# GAMING_BW="${gaming_pcc[$GBR]}"


# # example non-GBR UDP rate (adjust as you like)
# if [[ "$NONGBR" -eq 0 ]]; then
#   NONGBR_UDP_BW="25M"
# else
#   NONGBR_UDP_BW="35M"
# fi

# declare -a uesimtuns ips

# for _ in {1..60}; do
#   mapfile -t uesimtuns < <(ip -o link show | awk -F': ' '{print $2}' | grep -E '^uesimtun[0-9]+$')
#   ((${#uesimtuns[@]})) && break
#   sleep 1
# done
# echo "found ${#uesimtuns[@]} uesimtun interfaces"
# for i in "${!uesimtuns[@]}"; do
#   ifc="${uesimtuns[$i]}"
#   ip4="$(ip -o -4 addr show dev "$ifc" | awk '{print $4}' | cut -d/ -f1)"
#   ips[$i]="$ip4"
# done
# for i in "${!uesimtuns[@]}"; do
#   echo "${uesimtuns[$i]} -> ${ips[$i]:-NO_IP}"
# done

# start_iperf_udp() {
#   local ifc="$1" srcip="$2" port="$3" bw="$4" label="$5"
#   iperf3 -c "$SERVER_IP" -B "$srcip" -u -b "$bw" -t "$T" -p "$port" --cport "$port" -R -J \
#     > "${ifc}_${label}.log" 2>&1 &
#   pids+=("$!")
# }

# start_iperf_tcp() {
#   local ifc="$1" srcip="$2" port="$3" label="$4"
#   iperf3 -c "$SERVER_IP" -B "$srcip" -t "$T" -p "$port"  --cport "$port" -R -J \
#     > "${ifc}_${label}.log" 2>&1 &
#   pids+=("$!")
# }

# for i in "${!uesimtuns[@]}"; do
#   ifc="${uesimtuns[$i]}"
#   srcip="${ips[$i]}"

#   [[ -z "$srcip" ]] && { echo "skip $ifc (no IPv4)"; continue; }

#   # ports = base + UE index
#   voice_port=$((16384 + i))   # within 16384-16484 if i<=100
#   mc_port=$((50020 + i))      # within 50020-50120 if i<=100
#   game_port=$((27000 + i))    # within 27000-27999 if i<=999
#   nong_port_u=$((6000 + i))     # within 6000-6100 if i<=100
#   nong_port=$((45000 + i))     # within 45000-45100 if i<=100
  

#   start_iperf_udp "$ifc" "$srcip" "$voice_port" "$VOICE_BW"   "voice_udp_p${voice_port}"
#   start_iperf_tcp "$ifc" "$srcip" "$mc_port"                  "mc_video_tcp_p${mc_port}"
#   start_iperf_udp "$ifc" "$srcip" "$game_port"  "$GAMING_BW"  "gaming_udp_p${game_port}"
#   start_iperf_udp "$ifc" "$srcip" "$nong_port_u"  "$NONGBR_UDP_BW" "nongbr_udp_p${nong_port_u}"
#   start_iperf_tcp "$ifc" "$srcip" "$nong_port"                 "nongbr_tcp_p${nong_port}"
# done

# # wait all iperfs
# for pid in "${pids[@]}"; do
#   wait "$pid" || true
# done

# echo "Done. Logs: uesimtunX_<pcc>.log"

# tail -f /dev/null
