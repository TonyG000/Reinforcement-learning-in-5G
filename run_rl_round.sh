#!/usr/bin/env bash
# run_rl_round.sh — run one (or more) RL-PCF rounds.
#
# Wraps run-end2end-iperf.sh: flips the live PCF Deployment's RL_MODE env var,
# waits for the PCF + rl-policy-server to be Ready, then delegates to the
# existing data-collection pipeline. After each round it extracts the new
# [PCF][RL_DECISION] log lines into a per-round CSV.
#
# Usage:
#   ./run_rl_round.sh <out_dir> [RL_MODE=shadow|live|off] [RUNS=1] [UE_COUNT=10]
#
# Examples:
#   ./run_rl_round.sh collected_data_rl_shadow1 shadow 1
#   RUNS=3 ./run_rl_round.sh collected_data_rl_live1 live 3
set -euo pipefail

NS="open5gs"
OUT_DIR="${1:?out_dir required}"
RL_MODE="${2:-shadow}"
RUNS="${RUNS:-${3:-1}}"
UE_COUNT="${UE_COUNT:-10}"

case "$RL_MODE" in
  off|shadow|live|static) ;;
  *) echo "ERR: RL_MODE must be off|shadow|live|static (got: $RL_MODE)"; exit 2;;
esac

echo "[rl-round] OUT_DIR=$OUT_DIR RL_MODE=$RL_MODE RUNS=$RUNS UE_COUNT=$UE_COUNT"

# 1. Set RL_MODE on the live PCF Deployment + wait for rollout.
echo "[rl-round] setting RL_MODE=$RL_MODE on deployment/open5gs-pcf"
kubectl set env -n "$NS" deployment/open5gs-pcf "RL_MODE=$RL_MODE"
kubectl rollout status -n "$NS" deployment/open5gs-pcf --timeout=120s

# 2. Verify the policy server is reachable from inside the cluster.
echo "[rl-round] checking rl-policy-server readiness"
if ! kubectl wait -n "$NS" --for=condition=available deployment/rl-policy-server --timeout=60s; then
  echo "[rl-round] WARN: rl-policy-server not Available — PCF will fall back to ladder"
fi

# 3. Stamp the output dir with the mode so we can tell rounds apart later.
mkdir -p "$OUT_DIR"
echo "$RL_MODE" > "$OUT_DIR/RL_MODE.txt"

# 4. Delegate to the existing data-collection pipeline (one round per RUNS).
#    SKIP_UNDEPLOY=1 stops the script from deleting the namespace at round end.
#    Without that, every shadow round wipes mongodb/NF/UEs/NWDAF and the next
#    round has to wait minutes for a fresh deploy + has a stale data plane.
RUNS="$RUNS" UE_COUNT="$UE_COUNT" SKIP_UNDEPLOY=1 ./run-end2end-iperf.sh "$OUT_DIR"

# 5. Post-process: extract [PCF][RL_DECISION] lines per round into a CSV.
echo "[rl-round] extracting RL decision logs"
for run_dir in "$OUT_DIR"/round_*; do
  [[ -d "$run_dir" ]] || continue
  run_name="$(basename "$run_dir")"
  full_log="$run_dir/${run_name}_pcf_full.log"
  [[ -f "$full_log" ]] || continue

  out_csv="$run_dir/${run_name}_pcf_rl_decisions.csv"
  echo "ts_ms,mode,cong,conf,ladder,agent,applied,src,got_agent,lat_ms,total,fallbacks" > "$out_csv"
  grep -F '[PCF][RL_DECISION]' "$full_log" | awk '
    {
      for (i=1; i<=NF; i++) {
        n = split($i, kv, "=");
        if (n == 2) v[kv[1]] = kv[2];
      }
      printf "%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s\n",
             v["ts"], v["mode"], v["cong"], v["conf"],
             v["ladder"], v["agent"], v["applied"], v["src"],
             v["got_agent"], v["lat_ms"], v["total"], v["fallbacks"];
    }' >> "$out_csv" || true

  total=$(tail -n +2 "$out_csv" | wc -l)
  agent_used=$(tail -n +2 "$out_csv" | awk -F, '$8=="agent"' | wc -l)
  fallbacks=$(tail -n +2 "$out_csv" | awk -F, '$9==0' | wc -l)
  echo "[rl-round] $run_name decisions=$total agent_applied=$agent_used fallbacks=$fallbacks"
done

echo "[rl-round] done. Data in $OUT_DIR"
