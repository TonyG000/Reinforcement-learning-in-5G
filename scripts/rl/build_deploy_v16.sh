#!/usr/bin/env bash
# build_deploy_v16.sh — build the v16 open5gs image (UPF per-flow INGRESS rate
# `dlIngressThroughput` = transmission rate before QER enforcement, plan §3.3),
# import it into the node's containerd, tag the three NF deployments, roll them.
#
#   $0 build      docker build + save tar (needs ~6 GB free disk; NOT while the node is
#                 under disk pressure — free space first, see NEXT_PHASE_TODO)
#   $0 import     passwordless: sudo /usr/local/sbin/o5g-ctr-import /tmp/o5g_v16.tar
#   $0 tag        pcf v15 / upf v14 / smf v12  ->  v16 in the deployment YAMLs
#   $0 roll-upf   apply upf2 first; then verify the new field:
#                   kubectl logs -n open5gs deploy/rl-policy-server | grep -c dlIngress   (or GET /upf)
#   $0 roll-rest  apply pcf + smf2, restart upf-subscriber + nwdaf-sbi (re-subscribe)
set -euo pipefail
SRC=/home/g6/Aly/open5gs-pcf-main
DF=/home/g6/Aly/o5g-build-v10.Dockerfile
IMG=ghcr.io/alyelaswad/open5gs:pcf_policy_rl_v16
TAR=/tmp/o5g_v16.tar
REPO=/home/g6/Aly/open5gs-k8s-pcf
NS=open5gs

case "${1:-build}" in
  build)
    free_gb=$(df --output=avail -BG / | tail -1 | tr -dc '0-9')
    if [ "${free_gb}" -lt 45 ]; then
      echo "[v16] only ${free_gb} GB free on / — the node is at/near kubelet's disk-pressure line (10%);"
      echo "      a build here would evict more pods. Free disk first (NEXT_PHASE_TODO)."; exit 3
    fi
    echo "[v16] docker build $IMG"; docker build -f "$DF" -t "$IMG" "$SRC"
    echo "[v16] save -> $TAR"; docker save "$IMG" -o "$TAR"
    echo "[v16] build+save done. NEXT: $0 import";;
  import)
    sudo /usr/local/sbin/o5g-ctr-import "$TAR"
    sudo -n ctr -n k8s.io images ls 2>/dev/null | grep pcf_policy_rl_v16 || true;;
  tag)
    sed -i 's#pcf_policy_rl_v15#pcf_policy_rl_v16#g' "$REPO/open5gs/common/pcf/pcf-deployment.yaml"
    sed -i 's#pcf_policy_rl_v14#pcf_policy_rl_v16#g' "$REPO/open5gs/slices/slice2/upf2/upf-deployment.yaml"
    sed -i 's#pcf_policy_rl_v12#pcf_policy_rl_v16#g' "$REPO/open5gs/slices/slice2/smf2/smf-deployment.yaml"
    grep -rn "pcf_policy_rl_v" "$REPO/open5gs/common/pcf/pcf-deployment.yaml" \
      "$REPO/open5gs/slices/slice2/upf2/upf-deployment.yaml" "$REPO/open5gs/slices/slice2/smf2/smf-deployment.yaml";;
  roll-upf)
    kubectl apply -f "$REPO/open5gs/slices/slice2/upf2/upf-deployment.yaml" -n "$NS"
    kubectl rollout status deployment/open5gs-upf2 -n "$NS" --timeout=180s;;
  roll-rest)
    kubectl apply -f "$REPO/open5gs/common/pcf/pcf-deployment.yaml" -n "$NS"
    kubectl apply -f "$REPO/open5gs/slices/slice2/smf2/smf-deployment.yaml" -n "$NS"
    kubectl rollout status deployment/open5gs-pcf -n "$NS" --timeout=180s
    kubectl rollout status deployment/open5gs-smf2 -n "$NS" --timeout=180s
    kubectl rollout restart deployment/upf-subscriber deployment/nwdaf-sbi deployment/rl-policy-server -n "$NS";;
  *) echo "usage: $0 {build|import|tag|roll-upf|roll-rest}"; exit 2;;
esac
