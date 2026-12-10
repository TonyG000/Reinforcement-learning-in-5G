#!/usr/bin/env bash
set -u

SERVER_IP="192.168.100.2"
# before 
# VOICE_BW="${VOICE_BW:-150K}"
# GAMING_BW="${GAMING_BW:-20M}"
# NONGBR_UDP_BW="${NONGBR_UDP_BW:-32M}"
# ACTIVE_UE_COUNT="${ACTIVE_UE_COUNT:-3}"

# VOICE_BW="${VOICE_BW:-150K}"
# GAMING_BW="${GAMING_BW:-30M}"
# NONGBR_UDP_BW="${NONGBR_UDP_BW:-48M}"
# ACTIVE_UE_COUNT="${ACTIVE_UE_COUNT:-3}"

# VOICE_BW="${VOICE_BW:-300K}"
# GAMING_BW="${GAMING_BW:-40M}"
# NONGBR_UDP_BW="${NONGBR_UDP_BW:-64M}"
# ACTIVE_UE_COUNT="${ACTIVE_UE_COUNT:-3}"

VOICE_BW="${VOICE_BW:-120K}"
GAMING_BW="${GAMING_BW:-15M}"
NONGBR_UDP_BW="${NONGBR_UDP_BW:-15M}"
ACTIVE_UE_COUNT="${ACTIVE_UE_COUNT:-3}"
# burst count per write burst; empty means no burst mode
VOICE_BURST="${VOICE_BURST:-}"
GAMING_BURST="${GAMING_BURST:-}"
NONGBR_BURST="${NONGBR_BURST:-}"

PHASE1_TIME=15   # balanced
PHASE2_TIME=15   # gbr_heavy
PHASE3_TIME=40   # nongbr_heavy

VOICE_BASE_PORT=16384
GAMING_BASE_PORT=27000
NONGBR_BASE_PORT=6000
UDP_LEN=512

LOG_DIR="/ueransim/tmp/iperf-logs"
mkdir -p "$LOG_DIR"
cd "$LOG_DIR" || exit 1

declare -a uesimtuns ips
declare -a json_files

echo "VOICE_BW=$VOICE_BW"
echo "GAMING_BW=$GAMING_BW"
echo "NONGBR_UDP_BW=$NONGBR_UDP_BW"
echo "VOICE_BURST=${VOICE_BURST:-none}"
echo "GAMING_BURST=${GAMING_BURST:-none}"
echo "NONGBR_BURST=${NONGBR_BURST:-none}"
echo "ACTIVE_UE_COUNT=$ACTIVE_UE_COUNT"
echo "VOICE_BASE_PORT=$VOICE_BASE_PORT"
echo "GAMING_BASE_PORT=$GAMING_BASE_PORT"
echo "NONGBR_BASE_PORT=$NONGBR_BASE_PORT"
echo "UDP_LEN=$UDP_LEN"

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

make_bw_arg() {
  local bw="$1"
  local burst="$2"

  if [[ -n "$burst" ]]; then
    echo "${bw}/${burst}"
  else
    echo "$bw"
  fi
}

start_iperf_udp_bg_json() {
  local ifc="$1" srcip="$2" port="$3" bw="$4" burst="$5" label="$6" time="$7" pids_name="$8"
  local f="${LOG_DIR}/${ifc}_${label}_p${port}.json"
  local err="${LOG_DIR}/${ifc}_${label}_p${port}.err"
  local bw_arg
  bw_arg="$(make_bw_arg "$bw" "$burst")"

  iperf3 -c "$SERVER_IP" -B "$srcip" -u -b "$bw_arg" -l "$UDP_LEN" -t "$time" -p "$port" --cport "$port" -R -J \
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

  # voice group
  for ((j=0; j<voice_count && j<ACTIVE_UE_COUNT; j++)); do
    local ifc="${uesimtuns[$j]}"
    local srcip="${ips[$j]}"
    [[ -z "$srcip" ]] && continue

    local voice_port=$((VOICE_BASE_PORT + j))
    start_iperf_udp_bg_json "$ifc" "$srcip" "$voice_port" "$VOICE_BW" "$VOICE_BURST" "voice_${phase}" "$duration" phase_pids
  done

  # gaming group
  for ((j=0; j<gaming_count && (voice_count + j)<ACTIVE_UE_COUNT; j++)); do
    local idx=$((voice_count + j))
    local ifc="${uesimtuns[$idx]}"
    local srcip="${ips[$idx]}"
    [[ -z "$srcip" ]] && continue

    local game_port=$((GAMING_BASE_PORT + j))
    start_iperf_udp_bg_json "$ifc" "$srcip" "$game_port" "$GAMING_BW" "$GAMING_BURST" "gaming_${phase}" "$duration" phase_pids
  done

  # non-GBR group
  for ((j=0; j<nongbr_count && (voice_count + gaming_count + j)<ACTIVE_UE_COUNT; j++)); do
    local idx=$((voice_count + gaming_count + j))
    local ifc="${uesimtuns[$idx]}"
    local srcip="${ips[$idx]}"
    [[ -z "$srcip" ]] && continue

    local nong_port=$((NONGBR_BASE_PORT + j))
    start_iperf_udp_bg_json "$ifc" "$srcip" "$nong_port" "$NONGBR_UDP_BW" "$NONGBR_BURST" "nongbr_${phase}" "$duration" phase_pids
  done

  for pid in "${phase_pids[@]}"; do
    wait "$pid" || true
  done

  echo "Phase '$phase' finished at $(date +%T)"
  print_udp_summary_for_phase "$phase"
}

# Phase groupings
# balanced:    even split across all traffic types
PH1_VOICE=$((ACTIVE_UE_COUNT / 3))
PH1_GAMING=$((ACTIVE_UE_COUNT / 3))
PH1_NONGBR=$((ACTIVE_UE_COUNT - PH1_VOICE - PH1_GAMING))

# gbr_heavy:   mostly gaming (GBR), minimal non-GBR
PH2_VOICE=$((ACTIVE_UE_COUNT / 5))
PH2_GAMING=$((ACTIVE_UE_COUNT * 3 / 5))
PH2_NONGBR=$((ACTIVE_UE_COUNT - PH2_VOICE - PH2_GAMING))

# nongbr_heavy: all UEs on non-GBR to trigger PCF congestion control
PH3_VOICE=0
PH3_GAMING=0
PH3_NONGBR=$ACTIVE_UE_COUNT

echo
echo "Phase 1 (balanced):    voice=$PH1_VOICE gaming=$PH1_GAMING nongbr=$PH1_NONGBR"
echo "Phase 2 (gbr_heavy):   voice=$PH2_VOICE gaming=$PH2_GAMING nongbr=$PH2_NONGBR"
echo "Phase 3 (nongbr_heavy):voice=$PH3_VOICE gaming=$PH3_GAMING nongbr=$PH3_NONGBR"

launch_phase_grouped "balanced"     "$PHASE1_TIME" "$PH1_VOICE" "$PH1_GAMING" "$PH1_NONGBR"
launch_phase_grouped "gbr_heavy"    "$PHASE2_TIME" "$PH2_VOICE" "$PH2_GAMING" "$PH2_NONGBR"
launch_phase_grouped "nongbr_heavy" "$PHASE3_TIME" "$PH3_VOICE" "$PH3_GAMING" "$PH3_NONGBR"

echo
echo "Done. Logs stored in: $LOG_DIR"