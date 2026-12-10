#!/usr/bin/env python3
"""UPF-side overhead of the deep RL controller on the testbed (5 Nov 2026; the paper's overhead figure, in the style of
the NWDAF paper's Fig. 6): UPF pod CPU in millicores and UE-to-sender RTT/2, with and without the agent, at three load
levels, five minutes each, on the balanced distribution.

Without the agent: the fixed configuration installed once, no scheduler sampling, no decisions (the sampler is set to
one sample per run). With the agent: the DQN RL-UPF policy as deployed (scheduler read every 0.5 s through one exec,
a decision every 10 s, installs when the policy asks). UPF CPU = delta of cpu.stat usage_usec of the pod's cgroup on the
host every 5 s; RTT = ping from the first UE tunnel to the traffic sender every second (the data path in reverse:
UE -> gNB -> UPF -> N6 -> sender). The first 20 s of each run are excluded from the summary.
Output: results/v7/overhead_upf7.{json,md}; per-run series in the run folders (upf_cpu.jsonl, ping.txt).
Usage: python3 overnight7/overhead_upf7.py [rhos...]"""
import json
import os
import subprocess
import sys
import threading
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p_ in ("scripts/rl", "scripts/rl/ps_agent", "scripts/rl/ps_theory"):
    sys.path.insert(0, os.path.join(ROOT, p_))
sys.path.insert(0, ROOT)
import ps_testbed as P                                             # noqa: E402
import overnight7.live7 as L7                                      # noqa: E402

SEG = 300.0
DIST = "balanced"
PING_TARGET = "192.168.100.2"
OUT = os.path.join(ROOT, "results", "v7")
UE_POD = subprocess.run(["kubectl", "get", "pod", "-n", P.NS, "-o", "name"], capture_output=True, text=True).stdout
UE_POD = [p.split("/")[1] for p in UE_POD.split() if "ueransim-ue1" in p][0]


def pod_cgroup(pod):
    uid = subprocess.run(["kubectl", "get", "pod", "-n", P.NS, pod, "-o", "jsonpath={.metadata.uid}"], capture_output=True, text=True).stdout.strip()
    o = subprocess.run(["find", "/sys/fs/cgroup/kubepods.slice", "-maxdepth", "2", "-type", "d", "-name", f"*pod{uid.replace('-', '_')}*"], capture_output=True, text=True).stdout.split()
    return o[0]


def usage_usec(cg):
    for ln in open(os.path.join(cg, "cpu.stat")):
        if ln.startswith("usage_usec"):
            return int(ln.split()[1])


class Samplers:
    def __init__(self, cg, dur):
        self.cg, self.dur, self.cpu, self.stop = cg, dur, [], False
        self.ping = subprocess.Popen(["kubectl", "exec", "-n", P.NS, UE_POD, "-c", "ue", "--", "ping", "-I", "uesimtun0", "-i", "1", "-w", str(int(dur)), PING_TARGET],
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.t = threading.Thread(target=self.loop, daemon=True); self.t.start()

    def loop(self):
        u0, t0 = usage_usec(self.cg), time.time()
        while not self.stop:
            time.sleep(5.0)
            u1, t1 = usage_usec(self.cg), time.time()
            self.cpu.append(dict(t=t1, millicores=1000.0 * (u1 - u0) / ((t1 - t0) * 1e6), load=os.getloadavg()[0]))
            u0, t0 = u1, t1

    def finish(self, d):
        self.stop = True; self.t.join(timeout=10)
        try:
            out, _ = self.ping.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            self.ping.kill(); out, _ = self.ping.communicate()
        open(os.path.join(d, "ping.txt"), "w").write(out)
        with open(os.path.join(d, "upf_cpu.jsonl"), "w") as f:
            for r in self.cpu:
                f.write(json.dumps(r) + "\n")
        rtt = [float(ln.split("time=")[1].split()[0]) for ln in out.splitlines() if "time=" in ln]
        return self.cpu, rtt


def summarise(cpu, rtt, t_start):
    c = np.array([r["millicores"] for r in cpu if r["t"] > t_start + 20])
    h = np.array(rtt[20:]) / 2.0 if len(rtt) > 25 else np.array(rtt) / 2.0
    s = lambda a: dict(n=int(len(a)), mean=float(a.mean()), p50=float(np.percentile(a, 50)), p95=float(np.percentile(a, 95)), max=float(a.max())) if len(a) else {}
    return dict(upf_millicores=s(c), rtt_half_ms=s(h), ping_sent=len(rtt))


def main():
    rhos = [float(x) for x in sys.argv[1:]] or [0.8, 1.0, 1.2]
    upf = L7.P.upf_pod() if hasattr(L7.P, "upf_pod") else None
    if upf is None:
        upf = [p.split("/")[1] for p in subprocess.run(["kubectl", "get", "pod", "-n", P.NS, "-o", "name"], capture_output=True, text=True).stdout.split() if "upf" in p and "subscriber" not in p][0]
    cg = pod_cgroup(upf)
    bss = L7.frozen()["bss"]
    sel = json.load(open(os.path.join(OUT, "ppo", "selected.json")))
    arms = {"no agent": f"fixed:{bss}", "telemetry only": f"fixed:{bss}", "DQN RL-UPF agent": sel["UPF"]["arm"]}   # 14:15: 'telemetry only' = the fixed configuration with the controller loop running (scheduler read every 0.5 s, a decision every 10 s that always keeps), to separate the controller's own cost from the cost of the configuration it installs
    L7.SEG_S = SEG
    jp = os.path.join(OUT, "overhead_upf7.json")
    res = json.load(open(jp)) if os.path.exists(jp) else []                       # cells already measured are kept and skipped
    for rho in rhos:
        for cond, arm in arms.items():
            if any(r["rho"] == rho and r["condition"] == cond for r in res):
                continue
            segs = L7.story(DIST, rhos=[rho], seg_s=SEG)
            L7.SAMPLE_S = 1e6 if cond == "no agent" else 0.5
            dur = L7.PRE + SEG + 8
            t0 = time.time()
            S = Samplers(cg, dur + 15)
            tag = f"overhead_{cond.split()[0]}_r{rho:.1f}"
            d = L7.run_one(arm, DIST, 1, segs=segs, tag=tag)
            cpu, rtt = S.finish(d or OUT)
            if cond == "no agent":                                  # the sampler shell is still sleeping inside the pod
                subprocess.run(["kubectl", "exec", "-n", P.NS, upf, "-c", "upf", "--", "sh", "-c", "pkill -f 'sleep 1000000' || true"], capture_output=True)
            m = json.load(open(os.path.join(d, "metrics7.json"))) if d else {}
            r = dict(rho=rho, condition=cond, arm=arm, run=os.path.basename(d) if d else None, score=m.get("total", {}).get("mean_score"), installs=m.get("n_reinstall"), **summarise(cpu, rtt, t0))
            res.append(r); print(json.dumps(r), flush=True)
            json.dump(res, open(os.path.join(OUT, "overhead_upf7.json"), "w"), indent=1)
    L_ = ["# UPF-side overhead of the deep RL controller (balanced distribution, 5 minutes per cell, first 20 s excluded)", "",
          "UPF pod CPU from the pod cgroup's cpu.stat on the host (5-s deltas); RTT from the first UE tunnel to the traffic sender (1 Hz), halved. 'No agent' = the fixed configuration installed once, no scheduler sampling, no decisions; 'telemetry only' = the same fixed configuration with the controller loop running (scheduler read every 0.5 s, a decision every 10 s that keeps the configuration), i.e. the controller's own cost; 'agent' = the DQN RL-UPF policy as deployed (its reads, decisions and installs, and the configurations it chooses).", "",
          "| intensity | condition | UPF CPU mean (millicores) | UPF CPU p95 | RTT/2 mean (ms) | RTT/2 p50 | RTT/2 p95 | RTT/2 max | pings | installs | run score |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    order = {"no agent": 0, "telemetry only": 1, "DQN RL-UPF agent": 2}
    res.sort(key=lambda r: (r["rho"], order.get(r["condition"], 9)))
    for r in res:
        c, h = r["upf_millicores"], r["rtt_half_ms"]
        L_.append(f"| {r['rho']:.1f} | {r['condition']} | {c.get('mean', float('nan')):.0f} | {c.get('p95', float('nan')):.0f} | {h.get('mean', float('nan')):.2f} | {h.get('p50', float('nan')):.2f} | {h.get('p95', float('nan')):.2f} | {h.get('max', float('nan')):.2f} | {r['ping_sent']} | {r['installs']} | {r['score'] if r['score'] is None else round(r['score'], 1)} |")
    open(os.path.join(OUT, "overhead_upf7.md"), "w").write("\n".join(L_) + "\n")
    print("\n".join(L_))


if __name__ == "__main__":
    main()
