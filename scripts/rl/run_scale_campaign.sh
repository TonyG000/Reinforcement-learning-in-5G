#!/usr/bin/env bash
# run_scale_campaign.sh — SYSTEM-SCALE axis of the stress campaign (static policy only).
#
#   Sweep S: 5 / 10 / 20 / 30 UEs in the baseline 1:2:2 proportions, N3 capacity fixed at the
#   anchor C_B (rho 1.2), per-UE rate scaled by 5/N so the offered load is the same at every
#   point. What grows with N is sessions and packets per second, i.e. load on the gNB, UE and
#   UPF, not on the queue. Two arms: rr3 (the new queue) and strict2 (legacy baseline).
#
#   Prerequisite: scripts/rl/measure_gnb_ceiling.py has run and C_B (53.4 Mbit) is BELOW the
#   measured ceiling; otherwise pass TC=<rate> to lower the capacity for every point.
#
#   usage:  nohup bash scripts/rl/run_scale_campaign.sh > /tmp/scale_campaign.log 2>&1 &
#           bash scripts/rl/run_scale_campaign.sh scale_rr3            # one arm only
#           TC=40mbit REPS=3 bash scripts/rl/run_scale_campaign.sh     # override capacity / reps
set -u
ONLY=" $* "
cd "$(dirname "$0")"
OUT=../../sla_compare_rr3
mkdir -p "$OUT"
MIN_FREE_GB=21
REPS=${REPS:-5}
TC=${TC:-}
TC_ARG=(); [ -n "$TC" ] && TC_ARG=(--tc "$TC")

disk_ok() {
  local free_gb
  free_gb=$(df -B1 / | awk 'NR==2{printf "%.1f", $4/1e9}')
  if awk -v f="$free_gb" -v m="$MIN_FREE_GB" 'BEGIN{exit !(f < m)}'; then
    echo "[scale] ABORT: only ${free_gb} GB free (< ${MIN_FREE_GB} GB) — eviction would poison the run"
    return 1
  fi
  echo "[scale] disk ok: ${free_gb} GB free"
}

upf=$(kubectl get pods -n open5gs -l nf=upf --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}')
tb=$(kubectl exec -n open5gs "$upf" -c upf -- ss -uamn 2>/dev/null | grep -A1 ":2152" | grep -o "tb[0-9]*" | tr -dc 0-9)
echo "[scale] UPF GTP-U socket send buffer: ${tb:-unknown} bytes"
[ "${tb:-0}" -ge 8388608 ] || { echo "[scale] ABORT: UPF socket send buffer too small (re-apply the wmem sysctl + restart the UPF)"; exit 1; }

echo "[scale] discovering working tunnels once"
TUNNELS=$(python3 - <<'PY'
import sys; sys.path.insert(0, ".")
import testbed_eval as t
ue = t.pod(label="app=ueransim,component=ue")
print(" ".join(str(x) for x in t.discover_tunnels(ue)))
PY
)
NTUN=$(echo "$TUNNELS" | wc -w)
echo "[scale] working tunnels: $NTUN ($TUNNELS)"
VALUES=""
for n in 5 10 20 30; do [ "$n" -le "$NTUN" ] && VALUES="$VALUES $n"; done
echo "[scale] UE counts this run:$VALUES"
[ -n "$VALUES" ] || { echo "[scale] ABORT: fewer than 5 working tunnels"; exit 1; }

run() {
  local name="$1"; shift
  if [ "$ONLY" != "  " ] && [[ "$ONLY" != *" $name "* ]]; then echo "[scale] skip $name (not selected)"; return; fi
  disk_ok || exit 2
  echo; echo "================ [scale] START $name $(date '+%H:%M:%S') ================"
  python3 -u testbed_eval.py --policies static --tunnels "$TUNNELS" --out "$OUT/$name" "${TC_ARG[@]}" "$@"
  local rc=$?
  echo "================ [scale] END $name rc=$rc $(date '+%H:%M:%S') ================"
}

# shellcheck disable=SC2086
run scale_rr3     --sweep S --values $VALUES --queue rr3     --reps "$REPS"
# shellcheck disable=SC2086
run scale_strict2 --sweep S --values $VALUES --queue strict2 --reps "$REPS"
echo; echo "[scale] ALL DONE $(date '+%H:%M:%S')"
