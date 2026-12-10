  #!/usr/bin/env bash
  set -u

  namespace="open5gs"
  interval=1
  log_file="upf_rusage_qos.log"

  cleanup() {
    echo "" >> "$log_file"
    echo "Stopped at $(date '+%Y-%m-%d %H:%M:%S')" >> "$log_file"
    echo "Saved resource usage to $log_file"
    exit 0
  }

  trap cleanup INT

  : > "$log_file"
  echo "UPF resource monitoring started at $(date '+%Y-%m-%d %H:%M:%S')" >> "$log_file"
  echo "namespace=$namespace interval=${interval}s" >> "$log_file"
  echo "" >> "$log_file"

  while true; do
    {
      echo "[$(date '+%Y-%m-%d %H:%M:%S')]"
      kubectl top pod -n "$namespace" --no-headers 2>/dev/null | awk '/upf/ {print}'
      echo ""
    } >> "$log_file"

    sleep "$interval"
  done
