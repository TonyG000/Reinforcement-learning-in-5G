#!/usr/bin/env python3
"""compare_upf_vs_scalar.py — FAIR head-to-head: static vs scalar-obs RL (minmin,
congestion scalar) vs UPF-obs RL (minmin_upf, live per-flow). Traffic runs
CONTINUOUSLY per scenario (so the UPF dlAveThroughput measurement stays warm and no
agent is penalised by a cold-start); policies are switched in place via /mode. Each
policy gets a SETTLE window then a MEASURE window; goodput is taken from the iperf
per-second intervals in the measure window (actual delivered, not the slow average)."""
import json, subprocess, sys, time

NS = "open5gs"; SRV = "192.168.100.2"
SETTLE = 38; MEASURE = 30                       # per policy
POLICIES = [("static", {"mode": "static"}),
            ("RL-scalar", {"mode": "rl", "model": "minmin"}),
            ("RL-UPF", {"mode": "rl", "model": "minmin_upf"})]
SCENS = {"congested_1g3BE_tc20": (3, "20mbit"), "moderate_1g2BE_tc24": (2, "24mbit")}


def sh(c, t=120):
    return subprocess.run(c, shell=True, capture_output=True, text=True, timeout=t).stdout.strip()


def pod(s):
    return sh(f"kubectl get pods -n {NS} --no-headers | awk '/{s}/&&/Running/{{print $1;exit}}'")


def set_mode(rls, body):
    sh(f"kubectl exec -n {NS} {rls} -- python3 -c \"import urllib.request,json;"
       f"urllib.request.urlopen(urllib.request.Request('http://localhost:8090/mode',"
       f"data=json.dumps({body}).encode(),headers={{'Content-Type':'application/json'}}),timeout=10).read()\"")


def goodput_window(j, t_start, t_end):
    """mean goodput (Mbps, loss-discounted) over interval seconds [t_start,t_end)."""
    try:
        d = json.loads(j); iv = d["intervals"]
        sel = [i for i in iv if t_start <= i["sum"].get("start", 0) < t_end]
        if not sel:
            return float("nan")
        bps = sum(i["sum"]["bits_per_second"] for i in sel) / len(sel)
        lost = sum(i["sum"].get("lost_packets", 0) for i in sel)
        pk = sum(i["sum"].get("packets", 0) for i in sel) or 1
        return bps / 1e6 * (1 - lost / pk)
    except Exception:
        return float("nan")


def run_scenario(ue, upf, rls, name, nbe, tc):
    print(f"\n## {name}", flush=True)
    sh(f"kubectl exec -n {NS} {upf} -- sh -c 'tc class replace dev n3 parent 1: classid 1:1 htb rate {tc} ceil {tc} burst 15k'")
    sh(f"kubectl exec -n {NS} {ue} -c ue -- pkill -f iperf3 2>/dev/null || true", t=30)
    time.sleep(3)
    total = 25 + len(POLICIES) * (SETTLE + MEASURE) + 10   # 25s warm-up + per-policy windows
    launch = ('G=$(ip -o -4 addr show uesimtun0|awk "{print \\$4}"|cut -d/ -f1); '
              f'iperf3 -c {SRV} -B $G -u -b 12M -l 512 -t {total} -p 27000 --cport 27000 -R -J >/tmp/cmp_g.json 2>/dev/null & ')
    for t in range(1, nbe + 1):
        launch += (f'N{t}=$(ip -o -4 addr show uesimtun{t}|awk "{{print \\$4}}"|cut -d/ -f1); '
                   f'iperf3 -c {SRV} -B $N{t} -u -b 20M -l 512 -t {total} -p {6000+t} --cport {6000+t} -R -J >/tmp/cmp_n{t}.json 2>/dev/null & ')
    set_mode(rls, {"mode": "static"})
    subprocess.Popen(["kubectl", "exec", "-n", NS, ue, "-c", "ue", "--", "sh", "-c", launch + "wait"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(25)                                          # warm the measurement
    windows = {}
    base = 25
    for i, (label, body) in enumerate(POLICIES):
        set_mode(rls, body)
        t_meas0 = base + i * (SETTLE + MEASURE) + SETTLE
        windows[label] = (t_meas0, t_meas0 + MEASURE)
        time.sleep(SETTLE + MEASURE)
    time.sleep(12)
    g_json = sh(f"kubectl exec -n {NS} {ue} -c ue -- cat /tmp/cmp_g.json 2>/dev/null", t=30)
    n_jsons = [sh(f"kubectl exec -n {NS} {ue} -c ue -- cat /tmp/cmp_n{t}.json 2>/dev/null", t=30) for t in range(1, nbe + 1)]
    out = {}
    for label, (a, b) in windows.items():
        g = goodput_window(g_json, a, b)
        be = sum(goodput_window(j, a, b) for j in n_jsons)
        out[label] = dict(gaming=round(g, 1), besteffort=round(be, 1))
        print(f"  {label:>10}: gaming {g:5.1f}M | best-effort {be:5.1f}M  (window {a}-{b}s)", flush=True)
    sh(f"kubectl exec -n {NS} {ue} -c ue -- pkill -f iperf3 2>/dev/null || true", t=30)
    return out


def main():
    ue, upf, rls = pod("ueransim-ue1"), pod("upf2"), pod("rl-policy-server")
    pcfip = sh(f"kubectl get svc -n {NS} pcf-npcf -o jsonpath='{{.spec.clusterIP}}'")
    sh(f"curl -sS -m10 http://{pcfip}:8081/subscribe", t=15)
    res = {n: run_scenario(ue, upf, rls, n, nbe, tc) for n, (nbe, tc) in SCENS.items()}
    json.dump(res, open("scripts/rl/upf_vs_scalar.json", "w"), indent=2)
    print("\nsaved scripts/rl/upf_vs_scalar.json\nDONE", flush=True)


if __name__ == "__main__":
    main()
