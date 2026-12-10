#!/bin/bash
# monitoring/deploy.sh
# Deploy or tear down the isolated Grafana + Prometheus monitoring stack.
# Does NOT touch the open5gs namespace or any existing resources.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

usage() {
    echo "Usage: $0 [up|down|status|urls]"
    echo ""
    echo "  up      Deploy Prometheus + Grafana into the 'monitoring' namespace"
    echo "  down    Delete the 'monitoring' namespace and all its resources"
    echo "  status  Show pod/service status in the monitoring namespace"
    echo "  urls    Print the NodePort URLs for Grafana and Prometheus"
    exit 1
}

get_node_ip() {
    kubectl get nodes -o jsonpath='{.items[0].status.addresses[?(@.type=="InternalIP")].address}' 2>/dev/null || echo "localhost"
}

case "${1:-up}" in
  up)
    echo "==> Deploying monitoring stack..."
    kubectl apply -k "$SCRIPT_DIR"
    echo ""
    echo "==> Waiting for Prometheus to be ready..."
    kubectl rollout status deployment/prometheus -n monitoring --timeout=120s
    echo ""
    echo "==> Waiting for Grafana to be ready..."
    kubectl rollout status deployment/grafana -n monitoring --timeout=120s
    echo ""
    NODE_IP=$(get_node_ip)
    echo "Grafana   : http://${NODE_IP}:30300  (admin / open5gs)"
    echo "Prometheus: http://${NODE_IP}:30090"
    ;;

  down)
    echo "==> Removing monitoring namespace and all resources..."
    kubectl delete namespace monitoring --ignore-not-found
    echo "Done."
    ;;

  status)
    echo "==> Pods:"
    kubectl get pods -n monitoring
    echo ""
    echo "==> Services:"
    kubectl get services -n monitoring
    ;;

  urls)
    NODE_IP=$(get_node_ip)
    echo "Grafana   : http://${NODE_IP}:30300  (admin / open5gs)"
    echo "Prometheus: http://${NODE_IP}:30090"
    ;;

  *)
    usage
    ;;
esac
