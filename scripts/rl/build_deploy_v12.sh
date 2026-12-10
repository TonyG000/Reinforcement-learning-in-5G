#!/usr/bin/env bash
# build_deploy_v12.sh — build the v12 UPF image (non-GBR MBR fix + per-QER drop
# counters), import to the node's containerd, then roll the NFs that embed it.
# Build ONLY to alyelaswad (never fatemeshafiee). upf2 is rolled first and gated
# on the binding smoke test before pcf/smf.
set -euo pipefail

SRC=/home/g6/Aly/open5gs-pcf-main
DF=/home/g6/Aly/o5g-build-v10.Dockerfile
IMG=ghcr.io/alyelaswad/open5gs:pcf_policy_rl_v14
REPO=/home/g6/Aly/open5gs-k8s-pcf
NS=open5gs

case "${1:-build}" in
  build)   # docker works without sudo (user in docker group); save tar for import
    echo "[v12] docker build $IMG"
    docker build -f "$DF" -t "$IMG" "$SRC"
    echo "[v12] save -> /tmp/o5g_v14.tar"
    docker save "$IMG" -o /tmp/o5g_v14.tar
    echo "[v12] build+save done. NEXT (needs sudo): $0 import"
    ;;
  import)  # ctr requires sudo/root
    sudo ctr -n k8s.io images import /tmp/o5g_v14.tar
    sudo ctr -n k8s.io images ls | grep pcf_policy_rl_v14 || true
    ;;
  tag)   # bump v11 -> v12 in the three deployment YAMLs
    sed -i 's#pcf_policy_rl_v11#pcf_policy_rl_v14#g' \
      "$REPO/open5gs/common/pcf/pcf-deployment.yaml" \
      "$REPO/open5gs/slices/slice2/upf2/upf-deployment.yaml" \
      "$REPO/open5gs/slices/slice2/smf2/smf-deployment.yaml"
    grep -rn pcf_policy_rl_v14 "$REPO/open5gs/common/pcf" "$REPO/open5gs/slices/slice2/upf2" "$REPO/open5gs/slices/slice2/smf2"
    ;;
  roll-upf)
    kubectl apply -f "$REPO/open5gs/slices/slice2/upf2/upf-deployment.yaml" -n "$NS"
    kubectl rollout status deployment/open5gs-upf2 -n "$NS" --timeout=180s
    ;;
  roll-rest)
    kubectl apply -f "$REPO/open5gs/common/pcf/pcf-deployment.yaml" -n "$NS"
    kubectl apply -f "$REPO/open5gs/slices/slice2/smf2/smf-deployment.yaml" -n "$NS"
    kubectl rollout status deployment/open5gs-pcf -n "$NS" --timeout=180s
    kubectl rollout status deployment/open5gs-smf2 -n "$NS" --timeout=180s
    kubectl rollout restart deployment/upf-subscriber deployment/nwdaf-sbi -n "$NS"
    ;;
  *) echo "usage: $0 {build|tag|roll-upf|roll-rest}"; exit 2;;
esac
