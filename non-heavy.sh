#!/usr/bin/env bash
set -u

SERVER_IP="129.97.168.127"

VOICE_BW="${VOICE_BW:-150K}"
GAMING_BW="${GAMING_BW:-20M}"
NONGBR_UDP_BW="${NONGBR_UDP_BW:-32M}"
ACTIVE_UE_COUNT="${ACTIVE_UE_COUNT:-30}"

PHASE_TIME=60

VOICE_BASE_PORT=16384
GAMING_BASE_PORT=27000
NONGBR_BASE_PORT=6000

LOG_DIR="/ueransim/tmp/iperf-logs"
mkdir -p "$LOG_DIR"
cd "$LOG_DIR" || exit 1

declare -a uesimtuns ips
declare -a json_files

echo "VOICE_BW=$VOICE_BW"
echo "GAMING_BW=$GAMING_BW"
echo "NONGBR_UDP_BW=$NONGBR_UDP_BW"
echo "ACTIVE_UE_COUNT=$ACTIVE_UE_COUNT"
echo "VOICE_BASE_PORT=$VOICE_BASE_PORT"
echo "GAMING_BASE_PORT=$GAMING_BASE_PORT"
echo "NONGBR_BASE_PORT=$NONGBR_BASE_PORT"

wait_for_ue_tunnels() {
  local expected="$1"
  local timeout="${2:-120}"
  local elapsed=0

  while (( elapsed < timeout )); do
    mapfile -t uesimtuns < <(ip -o link show | awk -F': ' '{print $2}' | grep -E '^uesimtun[0-9]+$')
    ips=()
    local ready_count=0

    for i in "${!uesimtuns[@]}"; do
      local ifc="${uesimtuns[$i]}"
      local ip4
      ip4="$(ip -o -4 addr show dev "$ifc" | awk '{print $4}' | cut -d/ -f1)"
      ips[$i]="$ip4"
      [[ -n "$ip4" ]] && ((ready_count++))
    done

    echo "UE tunnel readiness: $ready_count / $expected"

    if (( ready_count >= expected )); then
      return 0
    fi

    sleep 2
    ((elapsed+=2))
  done

  echo "Timed out waiting for $expected ready UE tunnels"
  return 1
}

wait_for_ue_tunnels "$ACTIVE_UE_COUNT" 120 || exit 1
sleep 10

echo "found ${#uesimtuns[@]} uesimtun interfaces"

if (( ACTIVE_UE_COUNT > ${#uesimtuns[@]} )); then
  ACTIVE_UE_COUNT="${#uesimtuns[@]}"
fi

echo "Using first $ACTIVE_UE_COUNT UEs:"
for ((i=0; i<ACTIVE_UE_COUNT; i++)); do
  echo "${uesimtuns[$i]} -> ${ips[$i]:-NO_IP}"
done

start_iperf_udp_bg_json() {
  local ifc="$1" srcip="$2" port="$3" bw="$4" label="$5" time="$6" pids_name="$7"
  local f="${LOG_DIR}/${ifc}_${label}_p${port}.json"
  local err="${LOG_DIR}/${ifc}_${label}_p${port}.err"

  iperf3 -c "$SERVER_IP" -B "$srcip" -u -b "$bw" -t "$time" -p "$port" --cport "$port" -R -J \
    > "$f" 2> "$err" &

  local pid=$!
  eval "$pids_name+=(\"$pid\")"
  json_files+=("$f")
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
      else (($bps / 1000000) * 100 | floor) / 100
      end
  ' "$f" 2>/dev/null
}

print_udp_summary_for_phase() {
  local phase="$1"
  echo "===== Summary for $phase ====="
  for f in "${json_files[@]}"; do
    [[ "$f" != *"_${phase}_"* ]] && continue

    local base thr loss txpkts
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
}

launch_phase_grouped() {
  local phase="$1"
  local duration="$2"
  local voice_count="$3"
  local gaming_count="$4"
  local nongbr_count="$5"

  declare -a phase_pids=()

  echo
  echo "Launching phase '$phase' at $(date +%T)"
  echo "  voice_count=$voice_count gaming_count=$gaming_count nongbr_count=$nongbr_count"

  # voice group: first voice_count UEs use ports from VOICE_BASE_PORT
  for ((j=0; j<voice_count && j<ACTIVE_UE_COUNT; j++)); do
    local ifc="${uesimtuns[$j]}"
    local srcip="${ips[$j]}"
    [[ -z "$srcip" ]] && continue

    local voice_port=$((VOICE_BASE_PORT + j))
    start_iperf_udp_bg_json "$ifc" "$srcip" "$voice_port" "$VOICE_BW" "voice_${phase}" "$duration" phase_pids
  done

  # gaming group: next gaming_count UEs use ports from GAMING_BASE_PORT
  for ((j=0; j<gaming_count && (voice_count + j)<ACTIVE_UE_COUNT; j++)); do
    local idx=$((voice_count + j))
    local ifc="${uesimtuns[$idx]}"
    local srcip="${ips[$idx]}"
    [[ -z "$srcip" ]] && continue

    local game_port=$((GAMING_BASE_PORT + j))
    start_iperf_udp_bg_json "$ifc" "$srcip" "$game_port" "$GAMING_BW" "gaming_${phase}" "$duration" phase_pids
  done

  # non-GBR group: remaining UEs use ports from NONGBR_BASE_PORT
  for ((j=0; j<nongbr_count && (voice_count + gaming_count + j)<ACTIVE_UE_COUNT; j++)); do
    local idx=$((voice_count + gaming_count + j))
    local ifc="${uesimtuns[$idx]}"
    local srcip="${ips[$idx]}"
    [[ -z "$srcip" ]] && continue

    local nong_port=$((NONGBR_BASE_PORT + j))
    start_iperf_udp_bg_json "$ifc" "$srcip" "$nong_port" "$NONGBR_UDP_BW" "nongbr_${phase}" "$duration" phase_pids
  done

  for pid in "${phase_pids[@]}"; do
    wait "$pid" || true
  done

  echo "Phase '$phase' finished at $(date +%T)"
  print_udp_summary_for_phase "$phase"
}

# non-GBR-heavy only
PH_VOICE=$((ACTIVE_UE_COUNT / 5))
PH_GAMING=$((ACTIVE_UE_COUNT / 5))
PH_NONGBR=$((ACTIVE_UE_COUNT - PH_VOICE - PH_GAMING))

echo
echo "Computed grouping:"
echo "  voice   = $PH_VOICE UEs  -> ports ${VOICE_BASE_PORT}..$((VOICE_BASE_PORT + PH_VOICE - 1))"
echo "  gaming  = $PH_GAMING UEs -> ports ${GAMING_BASE_PORT}..$((GAMING_BASE_PORT + PH_GAMING - 1))"
echo "  nongbr  = $PH_NONGBR UEs -> ports ${NONGBR_BASE_PORT}..$((NONGBR_BASE_PORT + PH_NONGBR - 1))"

launch_phase_grouped "nongbr_heavy" "$PHASE_TIME" "$PH_VOICE" "$PH_GAMING" "$PH_NONGBR"

echo
echo "Done. Logs stored in: $LOG_DIR"