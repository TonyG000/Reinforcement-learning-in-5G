#!/usr/bin/env bash
# provision_be_mbr.sh — set the best-effort (5QI-9, dedicated bearer) MBR in the subscriber DB
# to the sweep point's PEAK transmission rate (plan rev-2 §1.2 / NEXT_PHASE_TODO B4b).
#
#   $0 show              print each subscriber's PCC rules (id, 5QI, MBR) — check what is there
#   $0 set <mbps>        set MBR uplink+downlink of every rule with qos.index==9 to <mbps> (Mbps)
#   $0 set <mbps> <id>   same, but match the rule by its id instead of 5QI 9
#
# RULES (learned the hard way — see memory testbed-incident-ladn):
#   * numeric fields MUST be written with NumberInt(); a bare number becomes a BSON double
#     that open5gs reads as 0 -> SMF assert + PCF 400 + UE OUT_OF_LADN_SERVICE_AREA.
#   * the new MBR only binds after a CLEAN gNB-then-UE bounce (memory
#     throttle-binding-requires-clean-bounce); the QFI->class map changes per bounce.
#   * unit codes: Kbps=1 Mbps=2 (mongo-tools/open5gs.py). We write Mbps (2).
set -euo pipefail
NS=open5gs
MONGO_POD=${MONGO_POD:-mongodb-0}
mongo_eval() { kubectl exec -n "$NS" "$MONGO_POD" -- mongo open5gs --quiet --eval "$1"; }

case "${1:-show}" in
  show)
    mongo_eval 'db.subscribers.find({}, {imsi:1, "slice.session.pcc_rule.id":1, "slice.session.pcc_rule.qos.index":1, "slice.session.pcc_rule.qos.mbr":1, "slice.session.ambr":1}).forEach(function(s){ print("imsi=" + s.imsi); s.slice.forEach(function(sl){ sl.session.forEach(function(se){ print("  session ambr dl=" + JSON.stringify(se.ambr.downlink)); (se.pcc_rule||[]).forEach(function(r){ print("  rule id=" + r.id + " 5QI=" + r.qos.index + " mbr=" + JSON.stringify(r.qos.mbr||null)); }); }); }); })'
    ;;
  set)
    MBPS="${2:?usage: $0 set <mbps> [rule-id]}"
    RULE_ID="${3:-}"
    case "$MBPS" in ''|*[!0-9]*) echo "mbps must be an integer (got '$MBPS'); e.g. 20, 40, 80" ; exit 2;; esac
    if [ -n "$RULE_ID" ]; then FILTER="{\"r.id\": \"$RULE_ID\"}"; else FILTER='{"r.qos.index": 9}'; fi
    echo "[be-mbr] setting MBR(UL/DL) = ${MBPS}/${MBPS} Mbps on rules matching $FILTER (NumberInt, unit Mbps=2)"
    mongo_eval "var res = db.subscribers.updateMany({}, {\$set: {
        'slice.\$[].session.\$[].pcc_rule.\$[r].qos.mbr.downlink.value': NumberInt($MBPS),
        'slice.\$[].session.\$[].pcc_rule.\$[r].qos.mbr.downlink.unit':  NumberInt(2),
        'slice.\$[].session.\$[].pcc_rule.\$[r].qos.mbr.uplink.value':   NumberInt($MBPS),
        'slice.\$[].session.\$[].pcc_rule.\$[r].qos.mbr.uplink.unit':    NumberInt(2)}},
      {arrayFilters: [$FILTER]}); printjson(res);"
    echo "[be-mbr] verify types (must be NumberInt, i.e. bsonType int):"
    mongo_eval 'var s = db.subscribers.findOne(); s.slice.forEach(function(sl){ sl.session.forEach(function(se){ (se.pcc_rule||[]).forEach(function(r){ if (r.qos.index==9 && r.qos.mbr) print("  " + r.id + " dl=" + r.qos.mbr.downlink.value + " (" + typeof r.qos.mbr.downlink.value + (r.qos.mbr.downlink.value instanceof NumberInt ? ", NumberInt" : ", CHECK: not NumberInt") + ")"); }); }); })'
    cat <<MSG
[be-mbr] DONE in the DB. The running PDU sessions still carry the OLD MBR:
         1) kubectl rollout restart deployment/open5gs-smf2 -n $NS   (optional; PFCP unchanged)
         2) bounce gNB, wait until it registers, THEN bounce the UE (clean order — else the
            dedicated bearers come up without downlink and the throttle never binds)
         3) re-discover tunnels + QFI map (testbed_eval does this per point)
         Record MBPS=$MBPS in the run manifest (testbed_eval --sweep does: be_mbr_mbps).
MSG
    ;;
  *) echo "usage: $0 {show|set <mbps> [rule-id]}"; exit 2;;
esac
