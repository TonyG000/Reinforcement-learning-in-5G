#!/usr/bin/env python3
"""
test_admission_police.py — TESTBED check of the admission stage: a token-bucket POLICER in front of
the rr3 queue, on the real UPF, against the simulator's admission model (admission.py).

The policer is `tc ... action police` on the UPF's n3 root, matched on the best-effort UE's inner IP,
so it runs before the round-robin queue exactly like a UPF QER bucket would (rate + burst depth,
conform = pass, exceed = drop). No UPF rebuild needed. Shaping cannot be done this way (tc cannot put
a per-flow shaper in series before a shared DRR on one interface), so shaping stays simulator-only.

Cell: 1 voice + 2 gaming + 2 best-effort UEs, rho 1.4 on the 1:2:2 mix (tc 45.8 Mbit), static policy.
  A  constant best-effort 20 Mbps per UE (iperf3, the harness):     none | police r=residual b=1.2 s
  B  on/off best-effort, ON 40 Mbps for 1 s, OFF 1 s (Python UDP): none | police r=residual b=0.05 s | b=1.2 s
The on/off generator is a client-initiated UDP stream (the UEs sit behind the UPF's NAT): a receiver
in the UE pod sends a hello to PC2, the PC2 sender streams the schedule back to the mapped address and
the receiver counts bytes per second. The two flows burst IN PHASE (80 Mbps aggregate for 1 s, then
nothing), the demanding case; the simulator is run with the same phases. The policer rate is
0.95 x residual, not 1.0 x, because at exactly the residual the link sits at rho = 1.0 where the
fluid model's delay depends on the transient.

    python3 scripts/rl/test_admission_police.py --reps 3 --dur 40
Writes sla_compare_rr3/admission_police/admission_police.json.
"""
import argparse, json, os, re, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import numpy as np
import testbed_eval as t
from admission import Cell, AdmissionConfig, make_admission, run_cell, ENCAP
from admission_testbed import OgstunAdmission, N3Colour, UpfAdmission

PC2 = "g6@192.168.100.2"
ON_RATE, ON_S, OFF_S = 40.0, 1.0, 1.0
PORT0 = 7000
GAMING_PORT0 = 27800     # inside the gaming SDF (27000-27999), clear of the PC2 iperf3 servers (27000-27029) and the RTT probe (27500)
# tc's policer counts the Ethernet frame on n3: 14 + 20 + 8 + 8 (GTP-U) + 20 + 8 + 512 = 590 bytes per 512-byte payload.
# The admission model works in app-layer Mbps, so the tc rate and burst are scaled by this factor.
WIRE_PER_APP = 590.0 / 512.0

SENDER = r'''
import socket, sys, time
port, rate_mbps, on_s, off_s, dur = int(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5])
plen = int(sys.argv[6]) if len(sys.argv) > 6 else 512
sched = None                                      # optional: rate schedule (Mbps per bin), replayed and looped
bin_s = float(sys.argv[8]) if len(sys.argv) > 8 else 1.0
if len(sys.argv) > 7 and sys.argv[7] not in ("", "-"):
    sched = [float(x) for x in open(sys.argv[7]).read().split()]
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("0.0.0.0", port)); s.settimeout(30)
data, addr = s.recvfrom(64)                       # hello from the UE: learn the NAT-mapped address
payload = b"x" * plen
pps = rate_mbps * 1e6 / (plen * 8)
sent = 0; budget = 0.0; t0 = time.perf_counter(); period = on_s + off_s
while True:
    now = time.perf_counter() - t0
    if now >= dur: break
    if sched is not None:
        r = sched[int(now / bin_s) % len(sched)]
        if r <= 0.01:
            time.sleep(min(0.005, bin_s)); continue
        pps = r * 1e6 / (plen * 8); phase = 0.0
    else:
        phase = now % period
    if phase < on_s:
        # send in 1 ms batches at the target rate (fractional budget carried over), busy-wait paced
        budget += pps * 0.001
        n = int(budget); budget -= n
        for _ in range(n):
            s.sendto(payload, addr); sent += 1
        target = t0 + now + 0.001
        while time.perf_counter() < target: pass
    else:
        time.sleep(min(0.005, on_s + off_s - phase))
print("SENT_PKTS", sent, "SENT_BYTES", sent * plen, "DUR", time.perf_counter() - t0)
'''

RECEIVER = r'''
import socket, sys, time, threading
ip, pc2, port, dur, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind((ip, port)); s.settimeout(0.5)
s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 8 << 20)
stop = False
def hello():
    while not stop:
        try: s.sendto(b"hello", (pc2, port))
        except Exception: pass
        time.sleep(0.5)
threading.Thread(target=hello, daemon=True).start()
t0 = time.time(); counts = {}
while time.time() - t0 < dur + 3:
    try:
        d, a = s.recvfrom(2048)
    except socket.timeout:
        continue
    if len(d) < 64: continue                        # ignore the hello echo, keep stream packets (>= 128 B)
    sec = int((time.time() - t0) * 4) / 4.0; counts[sec] = counts.get(sec, 0) + len(d)     # 0.25 s bins
stop = True
with open(out, "w") as f:
    for k in sorted(counts): f.write(f"{k} {counts[k]}\n")
print("RECV_BYTES", sum(counts.values()))
'''


def sh(cmd, timeout=600):
    return t.sh(cmd, timeout=timeout)


def set_police(upf, ips, rate_mbps, depth_s):
    """rate_mbps and depth_s are APP-layer; converted to wire terms for tc (see WIRE_PER_APP)."""
    rate_wire = rate_mbps * WIRE_PER_APP
    burst = int(depth_s * rate_wire * 1e6 / 8)
    cmds = []
    for ip in ips:
        cmds.append(f"tc filter add dev n3 parent 1: protocol ip prio 1 u32 match u32 {t._ip_hex(ip)} 0xffffffff at 60 "
                    f"action police rate {int(rate_wire * 1000)}kbit burst {burst} conform-exceed drop flowid 1:1")
    cmds.append("tc filter show dev n3 parent 1: | grep -c police")
    rc, o, e = sh(f"kubectl exec -n {t.NS} {upf} -c upf -- sh -c \"{'; '.join(cmds)}\"")
    n = int(o.strip().splitlines()[-1]) if o.strip() else 0
    if n < len(ips):
        raise RuntimeError(f"policer not installed: {n} police filters, wanted {len(ips)}. {e.strip()}")
    return dict(rate_mbps=rate_mbps, rate_wire_mbps=rate_wire, depth_s=depth_s, burst_bytes=burst)


def clear_police(upf):
    sh(f"kubectl exec -n {t.NS} {upf} -c upf -- sh -c 'tc filter del dev n3 parent 1: prio 1 2>/dev/null; true'")


def police_stats(upf):
    """-> {ip_hex: (sent_pkts, dropped_pkts)} from the police actions' counters."""
    rc, o, e = sh(f"kubectl exec -n {t.NS} {upf} -c upf -- tc -s filter show dev n3 parent 1:")
    out, cur = {}, None
    for line in o.splitlines():
        m = re.search(r"match ([0-9a-f]{8})/ffffffff at 60", line)
        if m:
            cur = m.group(1)
        m = re.search(r"Sent (\d+) bytes (\d+) pkt \(dropped (\d+)", line)
        if m and cur:
            out[cur] = (int(m.group(2)), int(m.group(3)))
            cur = None
    return out


def kill_generators(ue):
    """Stale generator processes from a previous case would hold the ports (a flood can leave them alive)."""
    subprocess.run(["kubectl", "exec", "-n", t.NS, ue, "-c", "ue", "--", "sh", "-c", "pkill -f /tmp/ev/recv.py; true"], capture_output=True)
    subprocess.run(["ssh", "-o", "BatchMode=yes", PC2, "pkill -f /tmp/onoff_send.py; true"], capture_output=True)
    time.sleep(0.5)


def run_onoff_flows(ue, ips, dur, offsets, on_rate=None, on_s=None, off_s=None, plen=512, schedules=None,
                    port0=PORT0, bin_s=1.0, tag="onoff", clean=True):
    """Start receivers in the UE pod and senders on PC2; returns per-flow (sent_bytes, recv_bytes, per_sec).
    schedules: optional list (per flow) of Mbps-per-bin lists (bin_s seconds each), replayed and looped by the
    sender (trace mode). port0: the UE-side port decides the QoS flow (7000+ -> default/best-effort bearer,
    27500+ -> the gaming SDF 27000-27999). tag names the per-flow files so two generators can run together."""
    if clean:
        kill_generators(ue)
    subprocess.run(["kubectl", "exec", "-i", "-n", t.NS, ue, "-c", "ue", "--", "sh", "-c", "mkdir -p /tmp/ev; cat > /tmp/ev/recv.py"],
                   input=RECEIVER, text=True, check=True)
    rc, o, e = sh(f"kubectl exec -n {t.NS} {ue} -c ue -- wc -c /tmp/ev/recv.py")
    if int(o.split()[0]) < 500:
        raise RuntimeError(f"receiver script not written in the UE pod: {o.strip()}")
    subprocess.run(["ssh", "-o", "BatchMode=yes", PC2, "cat > /tmp/onoff_send.py"], input=SENDER, text=True, check=True)
    if schedules:
        for j, sc in enumerate(schedules):
            subprocess.run(["ssh", "-o", "BatchMode=yes", PC2, f"cat > /tmp/{tag}_sched_{j}.txt"],
                           input=" ".join(f"{x:.3f}" for x in sc), text=True, check=True)
    recvs, sends = [], []
    for j, ip in enumerate(ips):
        port = port0 + j
        recvs.append(subprocess.Popen(["kubectl", "exec", "-n", t.NS, ue, "-c", "ue", "--", "python3", "/tmp/ev/recv.py",
                                       ip, "192.168.100.2", str(port), str(dur + offsets[j]), f"/tmp/ev/{tag}_{j}.txt"],
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))
    time.sleep(1.0)
    for j, ip in enumerate(ips):
        port = port0 + j
        time.sleep(offsets[j] - (offsets[j - 1] if j else 0.0))
        sends.append(subprocess.Popen(["ssh", "-o", "BatchMode=yes", PC2, "python3", "/tmp/onoff_send.py", str(port),
                                       str(on_rate or ON_RATE), str(on_s or ON_S), str(off_s or OFF_S), str(dur), str(plen),
                                       f"/tmp/{tag}_sched_{j}.txt" if schedules else "-", str(bin_s)],
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))
    res = []
    for j in range(len(ips)):
        so, se = sends[j].communicate(timeout=dur + 60)
        ro, re_ = recvs[j].communicate(timeout=dur + 60)
        m = re.search(r"SENT_BYTES (\d+)", so)
        sent = int(m.group(1)) if m else 0
        m = re.search(r"RECV_BYTES (\d+)", ro)
        recv = int(m.group(1)) if m else 0
        rc, o, e = sh(f"kubectl exec -n {t.NS} {ue} -c ue -- cat /tmp/ev/{tag}_{j}.txt")
        per_sec = [float(l.split()[1]) * 8 / 1e6 / 0.25 for l in o.splitlines() if l.strip()]   # Mbps per 0.25 s bin
        res.append(dict(sent_bytes=sent, recv_bytes=recv, per_sec_mbps=per_sec, sender_out=so.strip()[-200:],
                        sender_err=se.strip()[-200:], recv_err=re_.strip()[-200:]))
    return res


def gaming_from_flows(flows, rtt):
    g = [(thr, loss) for cls, idx, thr, loss in flows if cls == "gaming"]
    return dict(thr_per_ue=float(np.mean([x[0] for x in g])) if g else float("nan"),
                loss=float(np.mean([x[1] for x in g])) / 100.0 if g else float("nan"),
                rtt_ms=float(rtt.get("gaming", float("nan"))),
                n=len(g))


def parse_kind(adm_kind, per_ue):
    """none | b<depth> (police) | police<depth> | shape<depth> | lowprio<depth> | lowpriop<depth>
    -> AdmissionConfig, mode, depth. lowprio = three colours with the yellow tier in a lowest-priority queue
    (excess shape: yellow FIFO of 1 s; lowpriop: 4 packets), the stage admission_testbed.N3Colour builds."""
    if adm_kind == "none":
        return AdmissionConfig(rate_mbps=None), "none", None
    if adm_kind.startswith("lowprio"):
        police = adm_kind.startswith("lowpriop")
        d = float(adm_kind[8:] if police else adm_kind[7:])
        return (AdmissionConfig(rate_mbps=per_ue, depth_s=d, gate="lowprio", excess="police" if police else "shape", shaper_s=1.0),
                "lowpriop" if police else "lowprio", d)
    if adm_kind.startswith("shape"):
        d = float(adm_kind[5:])
        return AdmissionConfig(rate_mbps=per_ue, depth_s=d, excess="shape", shaper_s=1.0), "shape", d
    d = float(adm_kind[6:] if adm_kind.startswith("police") else adm_kind[1:])
    return AdmissionConfig(rate_mbps=per_ue, depth_s=d), "police", d


def gaming_schedule(kind, mean_mbps=12.0, seconds=60, seed=0):
    """The gaming generator's Mbps-per-bin schedule: onoff -> (rate per 0.25 s bin, ON 12 for 0.5 s of every 1 s);
    trace -> the cloud-gaming pcap replay at 10 ms exactly as admission.Source draws it (mean 12, peaks <= 60)."""
    from admission import Source, SourceSpec
    if kind == "onoff":
        return [mean_mbps, mean_mbps, 0.0, 0.0] * seconds, 0.25
    spec = SourceSpec("trace", mean_mbps, trace="gaming", peak_cap_mbps=60.0)
    src = Source(spec, np.random.default_rng(seed))            # seed also picks WHICH session (PSNow / Stadia)
    # A `seconds` window of one session whose mean is close to the session mean (the sessions have loading
    # screens and menus at ~0.5 Mbps), then rescaled exactly to mean_mbps so the cell's average holds.
    n = int(seconds / src.dt_trace)
    best = None
    starts = list(range(0, len(src.series) - n, max(1, n // 4)))
    np.random.default_rng(seed + 7).shuffle(starts)                 # different seeds -> different windows
    for start in starts:
        m = float(src.series[start:start + n].mean())
        if best is None or abs(m - mean_mbps) < abs(best[0] - mean_mbps) - 0.3:   # the first window within 0.3 Mbps wins
            best = (m, start)
    w = src.series[best[1]:best[1] + n] * (mean_mbps / max(1e-9, best[0]))
    w = np.minimum(w, 60.0)
    return [float(x) for x in w], float(src.dt_trace)


def sim_prediction(be_source, adm_kind, cell_kw, seeds=8, rate_frac=0.95):
    c = Cell(**cell_kw)
    per_ue = c.residual_mbps() / c.mix[2] * rate_frac
    adm, _, _ = parse_kind(adm_kind, per_ue)
    bursty = be_source != "constant" or cell_kw.get("gaming_source", "constant") != "constant"
    ss = [run_cell(c, adm, seed=s, seconds=45, warmup_s=5)["summary"] for s in (range(seeds) if bursty else [0])]
    return dict(rate_mbps=adm.rate_mbps, depth_s=adm.depth_s,
                gaming_thr=float(np.mean([s["gaming_thr_per_ue"] for s in ss])),
                gaming_loss=float(np.mean([s["gaming_loss"] for s in ss])),
                gaming_rtt=float(np.mean([s["gaming_delay_rtt_ms"] for s in ss])),
                be_frac=float(np.mean([s["be_frac"] for s in ss])),
                be_goodput=float(np.mean([s["be_goodput_mbps"] for s in ss])),
                be_drop_adm=float(np.mean([s["be_drop_admission_frac"] for s in ss])),
                be_drop_q=float(np.mean([s["be_drop_queue_frac"] for s in ss])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--dur", type=int, default=40)
    ap.add_argument("--cases", nargs="+", default=["A_none", "A_b1.2", "B_none", "B_b0.05", "B_b1.2"])
    ap.add_argument("--rate-frac", type=float, default=0.95)
    ap.add_argument("--stage", choices=["n3", "ogstun", "n3colour", "upf"], default="n3",
                    help="n3: tc police on the N3 root (policing only); ogstun: HTB/police tree on the UPF's ogstun (police or "
                         "shape); n3colour: three colours on the rr3 queue itself (lowprio kinds: yellow tier in a lowest-priority DRR class); "
                         "upf: inside the UPF process via adm.conf (v17 patch; police or shape)")
    ap.add_argument("--gaming-source", choices=["constant", "onoff", "trace"], default="constant",
                    help="constant: iperf3 12 Mbps per gaming UE; onoff / trace: the Python generator on the gaming SDF ports "
                         "(ON 12 Mbps for 0.5 s of every 1 s / the cloud-gaming pcap replay at 10 ms, mean 12)")
    ap.add_argument("--rho", type=float, default=1.4)
    ap.add_argument("--out", default=os.path.join(ROOT, "sla_compare_rr3", "admission_police"))
    a = ap.parse_args()

    cell_kw = dict(mix=(1, 2, 2), rho=a.rho, gaming_source=a.gaming_source)
    c = Cell(**cell_kw)
    tc_rate = f"{c.capacity_mbps():.2f}mbit"
    residual_per_ue = c.residual_mbps() / 2 * a.rate_frac
    ue = t.pod(label="app=ueransim,component=ue")
    upf = t.pod(label="nf=upf2") or t.pod(name_sub="upf2")
    rls = t.pod(name_sub="rl-policy-server")
    tuns = t.discover_tunnels(ue)[:5]
    ips = {"voice": t.ue_ips(ue, tuns[:1]), "gaming": t.ue_ips(ue, tuns[1:3]), "be": t.ue_ips(ue, tuns[3:5])}
    print(f"ue={ue} upf={upf} tunnels={tuns} tc={tc_rate} residual per BE UE={residual_per_ue:.2f} Mbps")
    print("policy server:", t.set_server_mode(rls, "static"))
    print("tc:", t.set_tc(upf, tc_rate, ips["voice"] + ips["gaming"], queue="rr3", voice_ips=ips["voice"],
                          gaming_ips=ips["gaming"], be_ips=ips["be"]))
    clear_police(upf)
    og = OgstunAdmission(upf)
    og.clear()
    n3c = N3Colour(upf)
    n3c.clear()
    upfa = UpfAdmission(upf)
    if a.stage == "upf":
        upfa.clear(ips["be"])
    t._clean_iperf(ue)
    kill_generators(ue)
    g_sched = gaming_schedule(a.gaming_source, seconds=a.dur) if a.gaming_source != "constant" else None

    results = {}
    for case in a.cases:
        kind, adm_kind = case.split("_", 1)
        _, mode, depth = parse_kind(adm_kind, residual_per_ue)
        be_source = "constant" if kind == "A" else "onoff"
        kw = dict(cell_kw, be_source=be_source, be_phases=(0.0, 0.0) if be_source == "onoff" else None,
                  gaming_phases=(0.0, 0.0) if a.gaming_source == "onoff" else None)   # both generators start their flows together
        pred = sim_prediction(be_source, adm_kind, kw, rate_frac=a.rate_frac)
        reps = []
        for rep in range(a.reps):
            clear_police(upf)
            og.clear()
            n3c.clear()
            pol = None
            upf_stat0 = None
            if mode != "none":
                if a.stage == "upf":
                    if mode not in ("police", "shape"):
                        raise SystemExit("--stage upf takes police<depth> / shape<depth> kinds")
                    pol = dict(stage="upf", mode=mode, rate_mbps=residual_per_ue, depth_s=depth, shaper_s=1.0,
                               **upfa.apply({ip: dict(mode=mode, rate_mbps=residual_per_ue, depth_s=depth, shaper_s=1.0) for ip in ips["be"]}))
                    time.sleep(6.0)                                   # a [ADM][STAT] line (every 5 s) with the new mode
                    upf_stat0 = upfa.stats()
                elif a.stage == "n3colour":
                    if not mode.startswith("lowprio"):
                        raise SystemExit("--stage n3colour takes lowprio<depth> / lowpriop<depth> kinds")
                    pol = dict(stage="n3colour", mode=mode, **n3c.apply(ips["be"], residual_per_ue, depth,
                                                                        excess="police" if mode == "lowpriop" else "shape", shaper_s=1.0))
                elif a.stage == "ogstun":
                    og.apply({ip: dict(mode=mode, rate_mbps=residual_per_ue, depth_s=depth, shaper_s=1.0) for ip in ips["be"]})
                    pol = dict(stage="ogstun", mode=mode, rate_mbps=residual_per_ue, depth_s=depth, shaper_s=1.0)
                else:
                    if mode == "shape":
                        raise SystemExit("shaping needs --stage ogstun")
                    pol = dict(stage="n3", **set_police(upf, ips["be"], residual_per_ue, depth))
            tc0 = t.tc_stats(upf)
            gflows = None
            ng_iperf = 2 if a.gaming_source == "constant" else 0
            if be_source == "constant" and ng_iperf:
                flows, rtt, tcd, out, err = t.run_one(ue, upf, 1, 2, 2, "120K", "12M", "20M", a.dur, tuns)
                be = [(thr, loss) for cls, idx, thr, loss in flows if cls == "nongbr"]
                be_goodput = float(sum(x[0] for x in be))
                be_frac = be_goodput / 40.0
                onoff = None
            else:
                holder = {}
                nn_iperf = 2 if be_source == "constant" else 0
                th = threading.Thread(target=lambda: holder.update(r=t.run_one(ue, upf, 1, ng_iperf, nn_iperf, "120K", "12M", "20M", a.dur, tuns)))
                th.start()
                time.sleep(2.0)
                kill_generators(ue)
                gth = None
                if g_sched is not None:                     # gaming by the generator, on the gaming SDF ports
                    gh = {}
                    gth = threading.Thread(target=lambda: gh.update(r=run_onoff_flows(
                        ue, ips["gaming"], a.dur - 6, offsets=[0.0, 0.0], plen=512, schedules=[g_sched[0], g_sched[0]],
                        port0=GAMING_PORT0, bin_s=g_sched[1], tag="gam", clean=False)))
                    gth.start()
                    time.sleep(1.5)
                if be_source == "constant":
                    onoff = None
                else:
                    onoff = run_onoff_flows(ue, ips["be"], a.dur - 6, offsets=[0.0, 0.0], clean=False)
                if gth is not None:
                    gth.join(); gflows = gh["r"]
                th.join()
                flows, rtt, tcd, out, err = holder["r"]
                if onoff is not None:
                    sent = sum(x["sent_bytes"] for x in onoff)
                    recv = sum(x["recv_bytes"] for x in onoff)
                    be_goodput = recv * 8 / 1e6 / (a.dur - 6)
                    be_frac = recv / sent if sent else float("nan")
                else:
                    be = [(thr, loss) for cls, idx, thr, loss in flows if cls == "nongbr"]
                    be_goodput = float(sum(x[0] for x in be))
                    be_frac = be_goodput / 40.0
            if pol and a.stage == "upf":
                time.sleep(6.0)
                ps = {k: v for k, v in UpfAdmission.delta(upf_stat0, upfa.stats()).items() if v["mode"] != 0}
            else:
                ps = ({"n3colour": n3c.stats()} if a.stage == "n3colour" else og.stats() if a.stage == "ogstun" else police_stats(upf)) if pol else {}
            g = gaming_from_flows(flows, rtt)
            if gflows is not None:                          # gaming throughput / loss from the generator's receivers
                gs = sum(x["sent_bytes"] for x in gflows); gr = sum(x["recv_bytes"] for x in gflows)
                g.update(thr_per_ue=gr * 8 / 1e6 / (a.dur - 6) / max(1, len(gflows)), loss=(1.0 - gr / gs) if gs else float("nan"),
                         n=len(gflows), sent_bytes=gs, recv_bytes=gr)
            hidden = tcd.get("hidden_socket_drops_pkts", None)
            rec = dict(rep=rep, policer=pol, gaming=g, be_goodput_mbps=be_goodput, be_frac=be_frac,
                       police_stats=ps, onoff=onoff, gaming_flows=gflows, tc_dropped_pkts=tcd.get("dropped_pkts"),
                       upf_sndbuf_errors=tcd.get("upf_sndbuf_errors"))
            reps.append(rec)
            if ps and "n3colour" in ps:
                y = ps["n3colour"]["yellow"]; gsum = sum(v["sent_pkts"] for v in ps["n3colour"]["green"].values())
                adm_drop = y["dropped_pkts"] / max(1, gsum + y["sent_pkts"] + y["dropped_pkts"])
            elif ps and isinstance(next(iter(ps.values())), dict):
                adm_drop = sum(v["dropped_pkts"] for v in ps.values()) / max(1, sum(v["sent_pkts"] + v["dropped_pkts"] for v in ps.values()))
            else:
                adm_drop = sum(d for s_, d in ps.values()) / max(1, sum(s_ + d for s_, d in ps.values())) if ps else 0.0
            print(f"  {case} rep{rep}: gaming {g['thr_per_ue']:.2f} Mbps loss {g['loss']*100:.1f}% RTT {g['rtt_ms']:.1f} | "
                  f"BE {be_goodput:.2f} Mbps ({be_frac*100:.0f}% of sent) policer-drop {adm_drop*100:.0f}% | "
                  f"model: gaming {pred['gaming_thr']:.2f} loss {pred['gaming_loss']*100:.1f}% RTT {pred['gaming_rtt']:.1f} BE {pred['be_frac']*100:.0f}%")
        clear_police(upf)
        og.clear()
        n3c.clear()
        if a.stage == "upf":
            upfa.clear(ips["be"])
        m = lambda k: float(np.mean([r["gaming"][k] for r in reps]))
        key = case if a.stage == "n3" else case + "@" + a.stage
        if a.gaming_source != "constant":
            key += f"_g-{a.gaming_source}"
        if a.rho != 1.4:
            key += f"_rho{a.rho:g}"
        if a.rate_frac != 0.95:
            key += f"_r{a.rate_frac:g}"
        results[key] = dict(be_source=be_source, gaming_source=a.gaming_source, rho=a.rho, admission=adm_kind, stage=a.stage,
                            reps=reps, model=pred, cell=cell_kw, tc=tc_rate, residual_per_ue=residual_per_ue, rate_frac=a.rate_frac,
                             measured=dict(gaming_thr=m("thr_per_ue"), gaming_loss=m("loss"), gaming_rtt=m("rtt_ms"),
                                           be_goodput=float(np.mean([r["be_goodput_mbps"] for r in reps])),
                                           be_frac=float(np.mean([r["be_frac"] for r in reps]))))
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, "admission_police.json")
    prev = json.load(open(path))["results"] if os.path.exists(path) else {}
    prev.update(results)
    results = prev
    with open(path, "w") as f:
        json.dump(dict(cell=cell_kw, tc=tc_rate, residual_per_ue=residual_per_ue, rate_frac=a.rate_frac, wire_per_app=WIRE_PER_APP,
                       on_rate=ON_RATE, on_s=ON_S, off_s=OFF_S, dur=a.dur, reps=a.reps, results=results,
                       timestamp_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())), f, indent=1)
    print("\ncase       gaming thr  meas/model   loss meas/model   RTT meas/model   BE% meas/model")
    for case, r in results.items():
        me, mo = r["measured"], r["model"]
        print(f"{case:10s} {me['gaming_thr']:5.2f}/{mo['gaming_thr']:5.2f}   {me['gaming_loss']*100:5.1f}/{mo['gaming_loss']*100:5.1f}   "
              f"{me['gaming_rtt']:5.1f}/{mo['gaming_rtt']:5.1f}   {me['be_frac']*100:4.0f}/{mo['be_frac']*100:4.0f}")
    print("saved", os.path.relpath(os.path.join(a.out, "admission_police.json"), ROOT))


if __name__ == "__main__":
    main()
