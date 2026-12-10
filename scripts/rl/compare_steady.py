#!/usr/bin/env python3
"""compare_steady.py — clean STEADY-STATE head-to-head (static / RL-scalar / RL-UPF).
Per scenario per policy: continuous traffic, long settle, then read the live per-class
UPF aggregate (GET /upf) several times and average the non-empty samples. This avoids
the iperf-interval window-edge artifacts and the dlAveThroughput cold-start."""
import json, subprocess, time, statistics

NS = "open5gs"; SRV = "192.168.100.2"
SETTLE = 55; SAMPLES = 6; SAMPLE_GAP = 5
POLICIES = [("static", {"mode": "static"}),
            ("RL-scalar", {"mode": "rl", "model": "minmin"}),
            ("RL-UPF", {"mode": "rl", "model": "minmin_upf"})]
SCENS = {"moderate_1g2BE_tc24": (2, "24mbit"), "congested_1g3BE_tc20": (3, "20mbit")}


def sh(c, t=120):
    return subprocess.run(c, shell=True, capture_output=True, text=True, timeout=t).stdout.strip()


def pod(s):
    return sh(f"kubectl get pods -n {NS} --no-headers | awk '/{s}/&&/Running/{{print $1;exit}}'")


def set_mode(rls, body):
    sh(f"kubectl exec -n {NS} {rls} -- python3 -c \"import urllib.request,json;"
       f"urllib.request.urlopen(urllib.request.Request('http://localhost:8090/mode',"
       f"data=json.dumps({body}).encode(),headers={{'Content-Type':'application/json'}}),timeout=10).read()\"")


def read_upf(rls):
    j = sh(f"kubectl exec -n {NS} {rls} -- python3 -c \"import urllib.request,json;"
           f"u=json.loads(urllib.request.urlopen('http://localhost:8090/upf',timeout=4).read());"
           f"print(u['gaming']['thr_mbps'],u['nongbr']['thr_mbps'])\"")
    try:
        g, n = map(float, j.split()); return g, n
    except Exception:
        return 0.0, 0.0


def run(ue, upf, rls, name, nbe, tc):
    print(f"\n## {name}", flush=True)
    out = {}
    for label, body in POLICIES:
        sh(f"kubectl exec -n {NS} {upf} -- sh -c 'tc class replace dev n3 parent 1: classid 1:1 htb rate {tc} ceil {tc} burst 15k'")
        sh(f"kubectl exec -n {NS} {ue} -c ue -- pkill -f iperf3 2>/dev/null || true", t=30)
        set_mode(rls, body); time.sleep(3)
        dur = SETTLE + SAMPLES * SAMPLE_GAP + 12
        launch = ('G=$(ip -o -4 addr show uesimtun0|awk "{print \\$4}"|cut -d/ -f1); '
                  f'iperf3 -c {SRV} -B $G -u -b 12M -l 512 -t {dur} -p 27000 --cport 27000 -R >/dev/null 2>&1 & ')
        for t in range(1, nbe + 1):
            launch += (f'N{t}=$(ip -o -4 addr show uesimtun{t}|awk "{{print \\$4}}"|cut -d/ -f1); '
                       f'iperf3 -c {SRV} -B $N{t} -u -b 20M -l 512 -t {dur} -p {6000+t} --cport {6000+t} -R >/dev/null 2>&1 & ')
        subprocess.Popen(["kubectl", "exec", "-n", NS, ue, "-c", "ue", "--", "sh", "-c", launch + "wait"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(SETTLE)
        gs, ns = [], []
        for _ in range(SAMPLES):
            g, n = read_upf(rls)
            if g > 0 or n > 0:
                gs.append(g); ns.append(n)
            time.sleep(SAMPLE_GAP)
        g = statistics.median(gs) if gs else float("nan")
        n = statistics.median(ns) if ns else float("nan")
        out[label] = dict(gaming=round(g, 1), besteffort=round(n, 1), n_samples=len(gs))
        print(f"  {label:>10}: gaming {g:5.1f}M | best-effort {n:5.1f}M  (n={len(gs)})", flush=True)
        sh(f"kubectl exec -n {NS} {ue} -c ue -- pkill -f iperf3 2>/dev/null || true", t=30)
    return out


def main():
    ue, upf, rls = pod("ueransim-ue1"), pod("upf2"), pod("rl-policy-server")
    pcfip = sh(f"kubectl get svc -n {NS} pcf-npcf -o jsonpath='{{.spec.clusterIP}}'")
    sh(f"curl -sS -m10 http://{pcfip}:8081/subscribe", t=15)
    res = {n: run(ue, upf, rls, n, nbe, tc) for n, (nbe, tc) in SCENS.items()}
    json.dump(res, open("scripts/rl/upf_vs_scalar.json", "w"), indent=2)
    print("\nsaved scripts/rl/upf_vs_scalar.json\nDONE", flush=True)


if __name__ == "__main__":
    main()
