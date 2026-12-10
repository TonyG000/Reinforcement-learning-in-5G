#!/usr/bin/env python3
"""One N5 (Npcf_PolicyAuthorization) application session for a UE address through the port-forward on 127.0.0.1:18080:
POST app-sessions (new PCC rule -> SM policy update -> PFCP modification), optional hold, then delete. Prints wall-clock
timestamps (host clock = pod clocks) for the SMF/PCF log comparison. Usage: n5_probe.py <ue ip> [hold s]"""
import json, sys, time
import httpx
ue_ip = sys.argv[1]; hold = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
body = {"ascReqData": {"notifUri": "http://127.0.0.1:9999/notify", "suppFeat": "3", "ueIpv4": ue_ip, "dnn": "internet",
        "medComponents": {"1": {"medCompN": 1, "medType": "AUDIO", "fStatus": "ENABLED", "marBwDl": "128 Kbps", "marBwUl": "128 Kbps",
                                "medSubComps": {"1": {"fNum": 1, "fStatus": "ENABLED", "fDescs": [f"permit out ip from any to {ue_ip}", f"permit in ip from {ue_ip} to any"]}}}}}}
with httpx.Client(http2=True, timeout=10.0) as c:
    t0 = time.time()
    r = c.post("http://127.0.0.1:18080/npcf-policyauthorization/v1/app-sessions", json=body)
    t1 = time.time()
    print(json.dumps(dict(post_status=r.status_code, t0=t0, t1=t1, rtt_ms=round((t1 - t0) * 1e3, 1), location=r.headers.get("location"), body=r.text[:300])))
    loc = r.headers.get("location")
    if loc and r.status_code in (200, 201):
        time.sleep(hold)
        t2 = time.time()
        r2 = c.post(loc + "/delete", json={})
        t3 = time.time()
        print(json.dumps(dict(delete_status=r2.status_code, t2=t2, t3=t3, rtt_ms=round((t3 - t2) * 1e3, 1), body=r2.text[:200])))
