SERVER_IP="65.109.11.95"

GBR_MODE=0  # 0|1|2
NONGBR_MODE=0   # 0|1
TIME_SEC=100


GBR="$GBR_MODE"
NONGBR="$NONGBR_MODE"
T="$TIME_SEC"

declare -a pidsnan
declare -a pids
LOG_DIR="/ueransim/tmp/iperf-logs"
mkdir -p "$LOG_DIR"
cd "$LOG_DIR"

 
# rates based on gbr modes 
voice_media=("40K" "80K" "130K")  
mc_video=("0.09M" "2M" "4.1M")
gaming_pcc=("2M" "15M" "22M")

VOICE_BW="${voice_media[$GBR]}"
GAMING_BW="${gaming_pcc[$GBR]}"


# example non-GBR UDP rate (adjust as you like)
if [[ "$NONGBR" -eq 0 ]]; then
  NONGBR_UDP_BW="20M"
else
  NONGBR_UDP_BW="32M"
fi

declare -a uesimtuns ips

for _ in {1..60}; do
  mapfile -t uesimtuns < <(ip -o link show | awk -F': ' '{print $2}' | grep -E '^uesimtun[0-9]+$')
  ((${#uesimtuns[@]})) && break
  sleep 1
done
echo "found ${#uesimtuns[@]} uesimtun interfaces"
for i in "${!uesimtuns[@]}"; do
  ifc="${uesimtuns[$i]}"
  ip4="$(ip -o -4 addr show dev "$ifc" | awk '{print $4}' | cut -d/ -f1)"
  ips[$i]="$ip4"
done
for i in "${!uesimtuns[@]}"; do
  echo "${uesimtuns[$i]} -> ${ips[$i]:-NO_IP}"
done


declare -a json_files

start_iperf_udp_bg_json() {
  local ifc="$1" srcip="$2" port="$3" bw="$4" label="$5" time="$6"
  local f="${LOG_DIR}/${ifc}_${label}_p${port}.json"
  iperf3 -c "$SERVER_IP" -B "$srcip" -u -b "$bw" -t "$time" -p "$port" --cport "$port" -R -J \
    > "$f" 2>/dev/null &
  pids+=("$!")
  json_files+=("$f")
}
start_iperf_udp_ramp_bg_json() {
  local ifc="$1" srcip="$2" port="$3" bw0="$4" label="$5" total="$6" stepsec="$7"

  # parse "32M" / "45K" / "2G"
  if [[ ! "$bw0" =~ ^([0-9]+)([KMG])$ ]]; then
    echo "Bad bw format: '$bw0' (use like 45K, 32M, 2G)"
    return 1
  fi
  local n="${BASH_REMATCH[1]}"
  local u="${BASH_REMATCH[2]}"

  local steps=$(( (total + stepsec - 1) / stepsec ))

  # pre-register expected json files so your existing summary loop sees them
  for ((seg=0; seg<steps; seg++)); do
    json_files+=("${LOG_DIR}/${ifc}_${label}_p${port}_seg${seg}.json")
  done

  (
    local seg=0 elapsed=0
    while (( elapsed < total )); do
      local t="$stepsec"
      (( elapsed + t > total )) && t=$(( total - elapsed ))

      local f="${LOG_DIR}/${ifc}_${label}_p${port}_seg${seg}.json"

      iperf3 -c "$SERVER_IP" -B "$srcip" -u -b "${n}${u}" -t "$t" \
        -p "$port" --cport "$port" -R -J > "$f" 2>/dev/null || true

      n=$((n + 1))
      seg=$((seg + 1))
      elapsed=$((elapsed + t))
    done
  ) &

  pids+=("$!")
}

declare -a tcp_json_files

start_iperf_tcp_bg_json() {
  local ifc="$1" srcip="$2" port="$3" label="$4" time="$5"
  local f="${LOG_DIR}/${ifc}_${label}_p${port}.json"

  iperf3 -c "$SERVER_IP" -B "$srcip" -t "$time" -p "$port" --cport "$port" -R -J \
    > "$f" 2>/dev/null &
  pids+=("$!")
  tcp_json_files+=("$f")
}
thr_mbps_from_json() {
  local f="$1"
  [[ -s "$f" ]] || { echo "NA"; return; }

  jq -r '
    (
      .end.sum_received.bits_per_second? //
      .end.sum.bits_per_second? //
      .end.sum_sent.bits_per_second? //
      "NA"
    ) as $bps
    | if ($bps == "NA") then "NA"
      else (($bps / 1000000) * 100 | floor) / 100   # Mbps, 2 decimals
      end
  ' "$f" 2>/dev/null
}
# Phase 1: start immediately (60s)
for i in "${!uesimtuns[@]}"; do
  ifc="${uesimtuns[$i]}"
  srcip="${ips[$i]}"
  [[ -z "$srcip" ]] && { echo "skip $ifc (no IPv4)"; continue; }

  voice_port=$((16384 + i))
  game_port=$((27000 + i))
  mc_port=$((50020 + i))

  start_iperf_udp_bg_json "$ifc" "$srcip" "$voice_port" "$VOICE_BW"  "voice_udp_p${voice_port}" 100
  # start_iperf_tcp_bg_json "$ifc" "$srcip" "$mc_port"                  "mc_video_tcp_p${mc_port}" 100
  start_iperf_udp_bg_json "$ifc" "$srcip" "$game_port"  "$GAMING_BW" "gaming_udp_p${game_port}" 80
done

echo "Phase 1 launched at $(date +%T)"

# Phase 2: start 20s later, WITHOUT blocking phase 1 (20s)
# (
#   sleep 30
#   echo "Phase 2 launching at $(date +%T)"
#   for i in "${!uesimtuns[@]}"; do
#     ifc="${uesimtuns[$i]}"
#     srcip="${ips[$i]}"
#     [[ -z "$srcip" ]] && continue

#     nong_port_u=$((6000 + i))
#     # start_iperf_udp_bg_json "$ifc" "$srcip" "$game_port"  "$GAMING_BW" "gaming_udp_p${game_port}" 20
#     # start_iperf_tcp_bg_json "$ifc" "$srcip" "$mc_port"                  "mc_video_tcp_p${mc_port}" 60  
#     # start_iperf_udp_bg_json "$ifc" "$srcip" "$nong_port_u" "$NONGBR_UDP_BW" "nongbr_udp_p${nong_port_u}" 40
#     start_iperf_udp_ramp_bg_json \
#       "$ifc" "$srcip" "$nong_port_u" "$NONGBR_UDP_BW" \
#       "nongbr_udp" 40 3
#   done
#   echo "Phase 2 launched at $(date +%T)"
# ) &


# start_iperf_udp_bg_json "$ifc" "$srcip" "$voice_port" "$VOICE_BW"   "voice_udp_p${voice_port}" 60
# start_iperf_udp_bg_json "$ifc" "$srcip" "$game_port"  "$GAMING_BW"  "gaming_udp_p${game_port}" 60
# start_iperf_udp_bg_json "$ifc" "$srcip" "$nong_port_u"  "$NONGBR_UDP_BW" "nongbr_udp_p${nong_port_u}" 20
# start_iperf_tcp_bg_json "$ifc" "$srcip" "$mc_port"                  "mc_video_tcp_p${mc_port}" 60  
# start_iperf_tcp_bg_json "$ifc" "$srcip" "$nong_port"                 "nongbr_tcp_p${nong_port}" 
# # wait all iperfs

#   # ports = base + UE index
#   voice_port=$((16384 + i))   # within 16384-16484 if i<=100
#   mc_port=$((50020 + i))      # within 50020-50120 if i<=100
#   game_port=$((27000 + i))    # within 27000-27999 if i<=999
#   nong_port_u=$((6000 + i))     # within 6000-6100 if i<=100
#   nong_port=$((45000 + i))     # within 45000-45100 if i<=100
print_tcp_retrans_summary() {
  for f in "${tcp_json_files[@]}"; do
    local base retr txpkts thr
    base="$(basename "$f" .json)"

    thr="$(thr_mbps_from_json "$f")"

    retr="$(jq -r '
      .end.sum_sent.retransmits? //
      .end.sum.retransmits? //
      "NA"
    ' "$f" 2>/dev/null)"

    txpkts="$(jq -r '
      (.end.sum_sent.packets? // .end.sum_sent.segments? ) //
      (if (.end.sum_sent.bytes? and .end.sum_sent.mss?) then
         ((.end.sum_sent.bytes / .end.sum_sent.mss) | floor)
       else
         "NA"
       end)
    ' "$f" 2>/dev/null)"

    echo "$base THR=${thr}Mbps RETRANS=$retr TX_PKTS=$txpkts"
  done
}
for pid in "${pids[@]}"; do
  wait "$pid" || true
done

for f in "${json_files[@]}"; do
  base="$(basename "$f" .json)"

  thr="$(thr_mbps_from_json "$f")"

  loss="$(jq -r '
    .end.sum.lost_percent? //
    .end.sum_received.lost_percent? //
    .end.sum_sent.lost_percent? //
    "NA"
  ' "$f" 2>/dev/null)"

  txpkts="$(jq -r '
    .end.sum.packets? //
    .end.sum_sent.packets? //
    "NA"
  ' "$f" 2>/dev/null)"

  echo "$base THR=${thr}Mbps LOSS=${loss}% TX_PKTS=$txpkts"
done
print_tcp_retrans_summary
echo "Done. Logs: uesimtunX_<pcc>.log"

