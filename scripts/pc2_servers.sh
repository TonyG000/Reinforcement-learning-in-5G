#!/usr/bin/env bash
# pc2_servers.sh — (re)start the traffic servers the RL-PCF eval drives load against.
# INSTALL AND RUN THIS ON PC2 (g7, 192.168.100.2), not on the k8s host.
# Idempotent: kills old instances, relaunches all iperf3 + UDP-echo servers.
#
#   bash pc2_servers.sh start    # (re)start everything
#   bash pc2_servers.sh status   # show what's listening
#   bash pc2_servers.sh stop     # kill all
#
# Once installed + passwordless SSH is set up, the k8s host can call:
#   ssh g7@192.168.100.2 'bash ~/pc2_servers.sh start'
set -uo pipefail

IPERF_PORTS="$(seq 6000 6010) $(seq 16385 16394) $(seq 27000 27010)"
ECHO_PORTS="16414 27031 6030"

start() {
  stop
  for p in $IPERF_PORTS; do
    iperf3 -s -p "$p" --daemon >/dev/null 2>&1 || nohup iperf3 -s -p "$p" >/dev/null 2>&1 &
  done
  # UDP echo servers (reply payload back to sender:srcport) for the RTT probes
  for p in $ECHO_PORTS; do
    nohup python3 -c "
import socket
s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
s.bind(('0.0.0.0',$p))
while True:
    try:
        d,a=s.recvfrom(2048); s.sendto(d,a)
    except Exception: pass
" >/dev/null 2>&1 &
  done
  sleep 1
  status
}

stop() {
  pkill -f 'iperf3 -s' 2>/dev/null || true
  pkill -f "bind(('0.0.0.0'," 2>/dev/null || true
  pkill -f 'socket.SOCK_DGRAM' 2>/dev/null || true
  # also free the UDP echo ports regardless of how the listener was started
  for p in $ECHO_PORTS; do fuser -k "${p}/udp" 2>/dev/null || true; done
}

status() {
  echo "iperf3 -s instances: $(pgrep -fc 'iperf3 -s' 2>/dev/null || echo 0) (expect $(echo $IPERF_PORTS | wc -w))"
  echo "udp echo instances : $(pgrep -fc 'socket.SOCK_DGRAM' 2>/dev/null || echo 0) (expect $(echo $ECHO_PORTS | wc -w))"
  command -v ss >/dev/null && ss -lun 2>/dev/null | grep -E ":(6000|16385|27000|16414|27031|6030)\b" | head
}

case "${1:-start}" in
  start) start;;
  stop)  stop; echo "stopped";;
  status) status;;
  *) echo "usage: $0 {start|stop|status}"; exit 2;;
esac
