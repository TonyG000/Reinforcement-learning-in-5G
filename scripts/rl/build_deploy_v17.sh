#!/usr/bin/env bash
# build_deploy_v17.sh — build the v17 open5gs image (UPF runtime admission control: adm.conf with
# per-UE rate / depth / police|shape / packet bucket / yellow gate, src/upf/adm_ctl.c) from the
# patched tree /home/g6/Aly/open5gs-pcf-adm, import it into containerd, roll the UPF only.
#
#   $0 build      docker build + save tar. Needs >= 36 GB free on / (the build's layers ~10 GB above
#                 the kubelet eviction line at 20.5 GB); refuses otherwise.
#   $0 import     passwordless: sudo /usr/local/sbin/o5g-ctr-import /tmp/o5g_v17.tar
#   $0 roll-upf   tag upf2 -> v17 and roll it; then restart nwdaf-sbi + upf-subscriber and do the
#                 clean gNB-then-UE bounce (throttle-binding-requires-clean-bounce).
#   $0 rollback   tag upf2 back to v14 and roll.
#
#   NO-DOCKER PATH (what was actually used, 2026-09-22; PC1 has no root and 22 GB free, PC2 no docker):
#   $0 pod-build  build ONLY the UPF daemon + its libogs* libs inside a k8s pod started from the v14 image
#                 (build-essential + meson + the -dev packages installed in the pod; ~1 GB; libmicrohttpd 1.0.1
#                 rebuilt from source because jammy's -dev is 0.9.75), staged into $SRC/stage2/.
#   $0 overlay    apply upf-deployment-v17overlay.yaml (hostPath mounts of the staged binary/libs over the
#                 image's files, ADM_CONF on a hostPath), restart nwdaf-sbi + upf-subscriber, clean bounce.
#   $0 rollback   also restores upf-deployment.yaml (the plain v14 image).
set -euo pipefail
SRC=/home/g6/Aly/open5gs-pcf-adm
DF=/home/g6/Aly/o5g-build-v10.Dockerfile
IMG=ghcr.io/alyelaswad/open5gs:pcf_policy_rl_v17
TAR=/tmp/o5g_v17.tar
REPO=/home/g6/Aly/open5gs-k8s-pcf
NS=open5gs
case "${1:-build}" in
  build)
    free_gb=$(df --output=avail -BG / | tail -1 | tr -dc '0-9')
    if [ "${free_gb}" -lt 36 ]; then
      echo "[v17] only ${free_gb} GB free on /; the build needs >= 36 GB (eviction line 20.5 GB + ~10 GB layers + tar)."; exit 3
    fi
    echo "[v17] docker build $IMG"; docker build -f "$DF" -t "$IMG" "$SRC"
    echo "[v17] save -> $TAR"; docker save "$IMG" -o "$TAR"; docker image rm "$IMG" || true
    echo "[v17] NEXT: $0 import";;
  import)
    sudo /usr/local/sbin/o5g-ctr-import "$TAR" && rm -f "$TAR";;
  roll-upf)
    sed -i 's#pcf_policy_rl_v1[0-9]#pcf_policy_rl_v17#' "$REPO/open5gs/slices/slice2/upf2/upf-deployment.yaml"
    kubectl apply -f "$REPO/open5gs/slices/slice2/upf2/upf-deployment.yaml" -n "$NS"
    kubectl rollout status deployment/open5gs-upf2 -n "$NS" --timeout=180s
    kubectl rollout restart deployment/upf-subscriber deployment/nwdaf-sbi -n "$NS"
    echo "[v17] now do the clean gNB-then-UE bounce, then: kubectl logs -n $NS deploy/open5gs-upf2 -c upf | grep '\[ADM\]'";;
  pod-build)
    kubectl apply -f "$REPO/scripts/rl/upf-build-pod.yaml"
    kubectl -n "$NS" wait --for=condition=Ready pod/upf-adm-build --timeout=120s
    kubectl -n "$NS" exec upf-adm-build -- sh -c 'sh /src/build_in_pod.sh > /src/build_pod.log 2>&1; sh /src/build_in_pod_2.sh >> /src/build_pod.log 2>&1; sh /src/build_in_pod_3.sh >> /src/build_pod.log 2>&1'
    grep -q BUILD_OK "$SRC/build_pod.log" || { echo "[v17] build failed, see $SRC/build_pod.log"; exit 5; }
    mkdir -p "$SRC/stage2/bin" "$SRC/stage2/lib" "$SRC/runtime"
    cp "$SRC/build/src/upf/open5gs-upfd" "$SRC/stage2/bin/" && cp "$SRC"/build/lib/*/libogs*.so.2.7.5 "$SRC/stage2/lib/"
    kubectl -n "$NS" delete pod upf-adm-build --grace-period=5
    echo "[v17] staged: $(ls "$SRC/stage2/bin" "$SRC/stage2/lib" | tr '\n' ' ')";;
  overlay)
    touch "$SRC/runtime/adm.conf"
    kubectl apply -f "$REPO/open5gs/slices/slice2/upf2/upf-deployment-v17overlay.yaml" -n "$NS"
    kubectl rollout status deployment/open5gs-upf2 -n "$NS" --timeout=180s
    kubectl rollout restart deployment/upf-subscriber deployment/nwdaf-sbi -n "$NS"
    echo "[v17] clean bounce: gNB then UE"
    kubectl rollout restart deployment/ueransim-gnb -n "$NS"; kubectl rollout status deployment/ueransim-gnb -n "$NS" --timeout=120s; sleep 15
    kubectl rollout restart deployment/ueransim-ue1 -n "$NS"; kubectl rollout status deployment/ueransim-ue1 -n "$NS" --timeout=150s; sleep 45
    UPF=$(kubectl get pods -n "$NS" --field-selector=status.phase=Running -o name | grep upf2 | head -1 | cut -d/ -f2)
    kubectl logs -n "$NS" "$UPF" -c upf | grep -F '[ADM]' | head -3
    kubectl exec -n "$NS" "$UPF" -c upf -- sh -c 'ldd /open5gs/install/bin/open5gs-upfd | grep -c "not found"; md5sum /open5gs/install/bin/open5gs-upfd'
    echo "[v17] overlay live on $UPF";;
  rollback)
    kubectl apply -f "$REPO/open5gs/slices/slice2/upf2/upf-deployment.yaml" -n "$NS"
    kubectl rollout status deployment/open5gs-upf2 -n "$NS" --timeout=180s
    kubectl rollout restart deployment/upf-subscriber deployment/nwdaf-sbi -n "$NS"
    echo "[v17] back on the plain v14 image; do the clean gNB-then-UE bounce"
    exit 0;;
  rollback-image)
    sed -i 's#pcf_policy_rl_v17#pcf_policy_rl_v14#' "$REPO/open5gs/slices/slice2/upf2/upf-deployment.yaml"
    kubectl apply -f "$REPO/open5gs/slices/slice2/upf2/upf-deployment.yaml" -n "$NS"
    kubectl rollout status deployment/open5gs-upf2 -n "$NS" --timeout=180s;;
  *) echo "usage: $0 {build|import|roll-upf|rollback}"; exit 2;;
esac
