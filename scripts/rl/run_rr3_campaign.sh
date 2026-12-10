#!/usr/bin/env bash
# run_rr3_campaign.sh — testbed campaign for the three-queue round-robin design (rr3).
#
# Every experiment uses the STATIC policy (best-effort never throttled), so the n3
# queue design is the only thing that changes between runs. Results land in
# sla_compare_rr3/<experiment>/testbed_results.json (+ one manifest per run).
#
#   E1 across_rr3      rr3, Sweep A rho 1.0/1.2/1.4, 5 reps  -> compare with E5 (same day, same fix)
#   E2 weights_g2      rr3 with gaming weight 2, rho 1.4, 3 reps   -> the weight lever steers the link
#   E3 within_rr3      rr3, best-effort flows 4M + 20M, 30 Mbit link, 3 reps
#   E4 within_rr3fifo  same load, rr3fifo (one shared queue per class), 3 reps -> isolates per-flow round robin
#   E5 across_strict2  strict2, Sweep A rho 1.0/1.2/1.4, 5 reps -> the baseline RE-MEASURED after the
#                      UPF socket-buffer fix (net.core.wmem_default 8 MB), so E1 vs E5 differ ONLY in queue
#                      design. Runs LAST so the testbed is left on the default strict2 queue.
#
# Prerequisites (checked by hand before launching, see memory b7a-queue-validation-2026-09):
#   best-effort MBR provisioned WITH HEADROOM (25M for 20M offered), clean gNB->UE bounce,
#   PC2 traffic servers up, no disk-pressure taint, AND host net.core.wmem_default >= 8388608 with the
#   UPF restarted afterwards (its GTP-U socket must show tb>=8388608, else packets die before tc).
#
#   nohup bash scripts/rl/run_rr3_campaign.sh > /tmp/rr3_campaign.log 2>&1 &
#   nohup bash scripts/rl/run_rr3_campaign.sh within_rr3fifo across_strict2 > ... &   # run only these
set -u
ONLY=" $* "
cd "$(dirname "$0")"
OUT=../../sla_compare_rr3
mkdir -p "$OUT"
MIN_FREE_GB=21          # kubelet evicts at 5% of 410.6 GB = 20.5 GB; stop before that

disk_ok() {
  local free_gb
  free_gb=$(df -B1 / | awk 'NR==2{printf "%.1f", $4/1e9}')
  if awk -v f="$free_gb" -v m="$MIN_FREE_GB" 'BEGIN{exit !(f < m)}'; then
    echo "[campaign] ABORT: only ${free_gb} GB free (< ${MIN_FREE_GB} GB) — disk-pressure eviction would poison the run"
    return 1
  fi
  echo "[campaign] disk ok: ${free_gb} GB free"
}

upf=$(kubectl get pods -n open5gs -l nf=upf --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}')
tb=$(kubectl exec -n open5gs "$upf" -c upf -- ss -uamn 2>/dev/null | grep -A1 ":2152" | grep -o "tb[0-9]*" | tr -dc 0-9)
echo "[campaign] UPF GTP-U socket send buffer: ${tb:-unknown} bytes"
[ "${tb:-0}" -ge 8388608 ] || { echo "[campaign] ABORT: UPF socket send buffer too small (see header)"; exit 1; }
echo "[campaign] discovering working tunnels once for all experiments"
TUNNELS=$(python3 - <<'PY'
import sys; sys.path.insert(0, ".")
import testbed_eval as t
ue = t.pod(label="app=ueransim,component=ue")
print(" ".join(str(x) for x in t.discover_tunnels(ue)))
PY
)
echo "[campaign] working tunnels: $TUNNELS"
[ "$(echo "$TUNNELS" | wc -w)" -ge 5 ] || { echo "[campaign] ABORT: fewer than 5 working tunnels"; exit 1; }

run() {
  local name="$1"; shift
  if [ "$ONLY" != "  " ] && [[ "$ONLY" != *" $name "* ]]; then echo "[campaign] skip $name (not selected)"; return; fi
  disk_ok || exit 2
  echo; echo "================ [campaign] START $name $(date '+%H:%M:%S') ================"
  python3 -u testbed_eval.py --policies static --tunnels "$TUNNELS" --out "$OUT/$name" "$@"
  local rc=$?
  echo "================ [campaign] END $name rc=$rc $(date '+%H:%M:%S') ================"
}

run across_rr3      --sweep A --values 1.0 1.2 1.4 --queue rr3 --reps 5
run weights_g2      --sweep A --values 1.4 --queue rr3 --rr-weights 1 2 1 --reps 3
run within_rr3      --sweep A --values 1.4 --tc 30mbit --nbw 4M,20M --queue rr3 --reps 3
run within_rr3fifo  --sweep A --values 1.4 --tc 30mbit --nbw 4M,20M --queue rr3fifo --reps 3
run across_strict2  --sweep A --values 1.0 1.2 1.4 --queue strict2 --reps 5

echo; echo "[campaign] ALL DONE $(date '+%H:%M:%S')"
