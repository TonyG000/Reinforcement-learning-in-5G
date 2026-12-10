#!/usr/bin/env python3
"""PCF-to-UPF policy propagation delay on the testbed (4 Nov 2026), two legs from the core's own millisecond logs:
  leg A, N5 -> PCF -> SMF: an application function (this script, nghttp over HTTP/2) posts an Npcf_PolicyAuthorization
         app session for a UE address; the PCF derives a PCC rule and sends the SM policy update to the SMF; the delay is
         the SMF's "[SMF][QosBinding]" log time minus the request's send time (host clock = pod clocks, same machine).
         On this core every PDU session already holds the maximum of 4 QoS flows, so the SMF rejects the new flow
         ("QosFlow Overflow[4]") after the binding; the leg up to the SMF is still timed. Our choice: 30 repetitions.
  leg B, SMF -> UPF -> SMF (N4): pairs of "QoS flow modify request" and "Session modification response" in the SMF log
         (PFCP Session Modification, response sent by the UPF after installing the rules), from every modification the
         SMF has logged since it started (the sessions' dedicated QoS flows at establishment).
Output: results/v7/pcf_latency7.{md,json}. Usage: python3 overnight7/pcf_latency7.py [reps] [ue ip]"""
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "results", "v7")
NS = "open5gs"
TS = re.compile(r"(\d\d)/(\d\d) (\d\d):(\d\d):(\d\d)\.(\d\d\d)")


def pod(prefix):
    o = subprocess.run(["kubectl", "get", "pods", "-n", NS, "--no-headers"], capture_output=True, text=True).stdout
    return next(l.split()[0] for l in o.splitlines() if l.startswith(prefix) and "Running" in l)


def ts(line, year=2026):
    m = TS.search(line)
    if not m:
        return None
    mo, d, h, mi, s, ms = (int(x) for x in m.groups())
    return datetime(year, mo, d, h, mi, s, ms * 1000, tzinfo=timezone.utc).timestamp()


def smf_log(since=None):
    args = ["kubectl", "logs", "-n", NS, pod("open5gs-smf2-")]
    if since:
        args += [f"--since={since}"]
    return subprocess.run(args, capture_output=True, text=True).stdout.splitlines()


def leg_b():
    L = smf_log()
    req = [(ts(l), l) for l in L if "QoS flow modify request" in l]
    resp = [(ts(l), l) for l in L if "Session modification response" in l]
    pairs = []
    j = 0
    for t, _ in req:
        while j < len(resp) and resp[j][0] < t:
            j += 1
        if j < len(resp):
            pairs.append((resp[j][0] - t) * 1e3)
            j += 1
    return pairs


def leg_a(reps, ue_ip, pcf_ip):
    body = {"ascReqData": {"notifUri": "http://127.0.0.1:9999/notify", "suppFeat": "3", "ueIpv4": ue_ip, "dnn": "internet",
            "medComponents": {"1": {"medCompN": 1, "medType": "AUDIO", "fStatus": "ENABLED", "marBwDl": "128 Kbps", "marBwUl": "128 Kbps",
                                    "medSubComps": {"1": {"fNum": 1, "fStatus": "ENABLED", "fDescs": [f"permit out ip from any to {ue_ip}", f"permit in ip from {ue_ip} to any"]}}}}}}
    bf = os.path.join(ROOT, "overnight7", "logs", "n5_body.json")
    open(bf, "w").write(json.dumps(body))
    sends, locs = [], []
    for i in range(reps):
        t0 = time.time()
        o = subprocess.run(["nghttp", "-v", "-H", ":method: POST", "-H", "content-type: application/json", "-d", bf, f"http://{pcf_ip}/npcf-policyauthorization/v1/app-sessions"], capture_output=True, text=True, timeout=20).stdout
        m = re.search(r"location: (\S+)", o)
        sends.append(t0)
        if m:
            locs.append(m.group(1).replace("http://pcf-npcf", f"http://{pcf_ip}"))
        time.sleep(0.5)
    time.sleep(1.0)
    L = smf_log(since="10m")
    binds = [ts(l) for l in L if "[SMF][QosBinding]" in l]
    binds = [b for b in binds if b is not None]
    delays = []
    for t0 in sends:
        after = [b for b in binds if b >= t0 - 0.002]
        if after:
            d = (min(after) - t0) * 1e3
            if d < 2000:
                delays.append(d)
    for loc in locs:                                               # clean up the app sessions on the PCF
        subprocess.run(["nghttp", "-H", ":method: POST", "-H", "content-type: application/json", "-d", "/dev/null", loc + "/delete"], capture_output=True, text=True, timeout=20)
    return delays


def main(reps=30, ue_ip=None):
    pcf_ip = subprocess.run(["kubectl", "get", "svc", "-n", NS, "pcf-npcf", "-o", "jsonpath={.spec.clusterIP}"], capture_output=True, text=True).stdout.strip()
    if ue_ip is None:
        R = json.load(open(os.path.join(ROOT, "results", "pktsched", "testbed2", "roles.json")))
        ue_ip = R["ips"][R["rest"][0]] if R["rest"] else R["ips"][0]
    a = leg_a(reps, ue_ip, pcf_ip)
    b = leg_b()
    st = lambda x: dict(n=len(x), median=float(np.median(x)), p95=float(np.percentile(x, 95)), max=float(np.max(x)), min=float(np.min(x))) if x else dict(n=0)
    J = dict(leg_a_ms=st(a), leg_b_ms=st(b), ue_ip=ue_ip, reps=reps, samples_a=a, samples_b=b, when=time.strftime("%Y-%m-%d %H:%M"))
    json.dump(J, open(os.path.join(OUT, "pcf_latency7.json"), "w"), indent=1)
    L = ["# PCF-to-UPF policy propagation delay on the testbed (4 Nov 2026)", "",
         "Two legs, each from the core's own millisecond log timestamps (all pods and the sending host share one clock; host-side send time includes the HTTP/2 client's process start, a few ms).", "",
         "| leg | what is timed | samples | median | p95 | max |", "|---|---|---|---|---|---|",
         f"| A: N5 request -> PCF -> SMF | application-function POST (host) to the SMF's QoS-flow binding log line | {J['leg_a_ms'].get('n', 0)} | {J['leg_a_ms'].get('median', float('nan')):.1f} ms | {J['leg_a_ms'].get('p95', float('nan')):.1f} ms | {J['leg_a_ms'].get('max', float('nan')):.1f} ms |",
         f"| B: SMF -> UPF -> SMF (N4) | PFCP Session Modification request sent to response received (UPF installs the rules before answering) | {J['leg_b_ms'].get('n', 0)} | {J['leg_b_ms'].get('median', float('nan')):.1f} ms | {J['leg_b_ms'].get('p95', float('nan')):.1f} ms | {J['leg_b_ms'].get('max', float('nan')):.1f} ms |", "",
         "Limits: the stock PCF cannot add a fifth QoS flow to these sessions (the SMF logs `QosFlow Overflow[4]` after the binding), so leg A ends at the SMF's binding and leg B is taken from the modifications the SMF performed when the sessions' dedicated flows were set up; the two legs are therefore measured on different triggers and added, not measured as one chain. The effect in traffic (the UPF applying a new rate) was not measured. The RL-UPF install, for comparison, is the harness's own re-install: 0.12 to 0.13 s per change in the decision logs, plus the queue flush."]
    open(os.path.join(OUT, "pcf_latency7.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L[4:8]))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 30, sys.argv[2] if len(sys.argv) > 2 else None)
