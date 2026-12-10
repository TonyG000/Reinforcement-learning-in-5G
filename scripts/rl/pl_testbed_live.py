#!/usr/bin/env python3
"""
pl_testbed_live.py — closed-loop controllers and the two-/three-colour ablation ON THE REAL TESTBED, with raw per-second,
per-flow measurements (no whole-run aggregates are needed to compute anything).

Per run (one scenario x one controller or ablation arm x one rep, RUN_S seconds of scored time):
  * tc tree on UPF2 n3 = the pipeline the controller picks (testbed_eval.set_tc(queue="hier", sched=..., adm=...,
    count_ips=every UE)), rebuilt whenever the controller changes it (the rebuild time is logged);
  * traffic = the scenario's flows as in pl_testbed.py (iperf for constant sources, the on/off / trace generators);
  * METER (UE pod, python, 1 line per second): per flow, bytes/packets received on its own UE tunnel (sysfs), and a
    20 Hz RTT probe sent from the flow's own tunnel IP to PC2's UDP echo (so it crosses the flow's own queue); the probe
    bytes are subtracted from the flow's delivered bytes;
  * TC SAMPLER (UPF pod, 1 dump per second, wall-clock stamped on the same host clock): per UE the OFFERED counter (a
    `u32 ... action continue` filter at the htb root, i.e. every packet that reached n3, before any policer or queue),
    the policer counters (two-colour: red drops; three-colour: CIR exceed, PIR red drops, excess marked) and every qdisc's
    sent / dropped / backlog;
  * per second and flow a record in the simulator's format (tx = offered, srv = delivered, delay = probe mean RTT on the
    RTT basis the model uses), so the SAME controller code (pl_s6.make_ctrl / pl_rl.AgentController) and the SAME
    metric code (pl_metrics.compute) run on hardware as in the simulator.

Raw outputs per run: results/raw/testbed_live/<run>/{persecond_flows.csv, persecond_tc.csv, decisions.csv, meta.json,
iperf.tgz}; one summary row per run in results/csv/testbed_live.csv (computed FROM the raw per-second records).

    python3 pl_testbed_live.py controllers --reps 3
    python3 pl_testbed_live.py colour --reps 3
"""
import argparse, csv, json, os, re, subprocess, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np

import testbed_eval as t
import pl_testbed as PT
import pl_gaps
import pl_colour
from pl_config import CFG, ROOT, config_hash, code_version
from pl_metrics import compute, scenario_stats
from pl_sim import pcfg, pipeline_label, scenario
from test_admission_police import run_onoff_flows, kill_generators, gaming_schedule, GAMING_PORT0
from test_scheduler_hw import schedules_for, VOICE_BW, VOICE_MBPS

t.THR_SRC = "intervals"
t.NO_PROBE = True
RUN_S = CFG["run_seconds"]                       # scored seconds, as the simulator (65, the first 5 are warm-up)
PERIOD = CFG["decision_period_s"]
RAW = os.path.join(ROOT, "results", "raw", "testbed_live")
OUT = os.path.join(ROOT, "results", "csv")
PROBE_HZ = 20
PROBE_IP_BYTES = 11 + 28                        # payload "Q%02d%08d" + IP/UDP
PAY = 512.0
PKT_IP = PAY + 28                               # a data packet on the UE tunnel (IP + UDP + 512 B payload)
WIRE = 598.0                                    # the same packet as tc counts it on n3, MEASURED 2026-09-29 (Ethernet + outer
                                                # IP/UDP + GTP-U with its 8-byte extension header + inner IP/UDP): 86 B overhead
N3_OVH = WIRE - PAY
PROBE_N3 = 11 + N3_OVH                          # a probe reply on n3
PSPORT0 = 40100                                 # probe source ports (one per flow)

SENDER = r'''
# one downlink flow from PC2: NAT punch (the UE's hello), then from the common start time t_start (PC2 clock) packets of
# plen bytes whose header carries (sender second, sequence number, send time in ns since t_start). Rate: constant,
# on/off, or a schedule (Mbps per bin, looped). Prints one "S <sec> <packets>" line per second, then "DONE".
import json, socket, struct, sys, time
c = json.loads(sys.argv[1]) if sys.argv[1].startswith("{") else json.load(open(sys.argv[1]))
port, plen, dur, t_start = c["port"], c["plen"], c["dur"], c["t_start"]
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("0.0.0.0", port)); s.settimeout(max(5.0, t_start - time.time() + 5))
s.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 8 << 20)
data, addr = s.recvfrom(64)
while time.time() < t_start: pass
pad = b"x" * (plen - 16)
sched = c.get("sched"); bin_s = c.get("bin_s", 1.0)
def rate(tt):
    if c["kind"] == "const": return c["rate"]
    if c["kind"] == "onoff": return c["rate"] if (tt % (c["on_s"] + c["off_s"])) < c["on_s"] else 0.0
    return sched[int(tt / bin_s) % len(sched)]
seq = 0; budget = 0.0; per = {}; last_rep = -1
t0 = t_start; t0n = time.perf_counter() - (time.time() - t_start)
while True:
    now = time.perf_counter() - t0n
    if now >= dur: break
    sec = int(now)
    if sec != last_rep and last_rep >= 0:
        print("S", last_rep, per.get(last_rep, 0), flush=True)
    last_rep = sec
    budget += rate(now) * 1e6 / (plen * 8) * 0.001
    n = int(budget); budget -= n
    for _ in range(n):
        ns = int((time.perf_counter() - t0n) * 1e9)
        try: s.sendto(struct.pack("!IIQ", sec, seq, ns) + pad, addr)
        except Exception: pass
        seq += 1; per[sec] = per.get(sec, 0) + 1
    target = t0n + now + 0.001
    while time.perf_counter() < target: pass
print("S", last_rep, per.get(last_rep, 0), flush=True)
print("DONE", json.dumps(per), flush=True)
'''

METER = r'''
# UE side: one receiver PROCESS per flow (bound to the flow's UE-tunnel IP and port, NAT-punching to PC2), counting
# packets by SENDER second (from the header) with their one-way delay (arrival - send, incl. the constant clock offset);
# the parent prints a JSON line per second with each flow's updated seconds, then a FINAL line with everything.
import json, os, socket, struct, sys, time, threading
from multiprocessing import Process, Queue
cfg = json.loads(sys.argv[1]); dur = float(cfg["dur"]); t_start = float(cfg["t_start"]); pc2 = cfg["srv"]
def recv(f, q):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 8 << 20)
    s.bind((f["ip"], f["port"])); s.settimeout(0.2)
    got = [False]
    def hello():
        while not got[0] and time.time() < t_start + 5:
            try: s.sendto(b"hello", (pc2, f["port"]))
            except Exception: pass
            time.sleep(0.2)
    threading.Thread(target=hello, daemon=True).start()
    B = {}; dirty = set(); last = time.time(); end = t_start + dur + 4; mx = [-1]
    while time.time() < end:
        try: d = s.recv(2048)
        except socket.timeout: d = None
        except Exception: d = None
        if d and len(d) >= 16:
            got[0] = True
            sec, seq, ns = struct.unpack_from("!IIQ", d)
            owd = (time.time() - t_start) * 1000.0 - ns / 1e6
            b = B.get(sec)
            if b is None: b = B[sec] = [0, 0, seq, seq, [], 0, 0]
            b[0] += 1; b[1] += len(d); b[2] = min(b[2], seq); b[3] = max(b[3], seq); b[4].append(owd)
            if seq < mx[0]:                              # reordered (RFC 4737); extent = how far behind the highest seq
                b[5] += 1
                if mx[0] - seq >= 3: b[6] += 1
            else:
                mx[0] = seq
            dirty.add(sec)
        if time.time() - last >= 0.5:
            q.put((f["name"], {k: summ(B[k]) for k in dirty})); dirty = set(); last = time.time()
    q.put((f["name"], {k: summ(v) for k, v in B.items()})); q.put((f["name"], "END"))
def summ(b):
    o = sorted(b[4]); n = len(o)
    qs = [o[min(n - 1, int(p * n))] for p in (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99)] + [o[-1]]
    return [b[0], b[1], b[2], b[3], sum(o) / n] + qs + [b[5], b[6]]
q = Queue()
ps = [Process(target=recv, args=(f, q), daemon=True) for f in cfg["flows"]]
for p in ps: p.start()
ended = 0; nxt = time.time() + 1.0; acc = {}
def ctr(ifn):
    try: return int(open(f"/sys/class/net/{ifn}/statistics/rx_bytes").read())
    except Exception: return 0
tun = {f["name"]: ctr(f["ifname"]) for f in cfg["flows"]}
final = {f["name"]: {} for f in cfg["flows"]}
while ended < len(ps):
    try: name, d = q.get(timeout=0.2)
    except Exception: name = None
    if name is not None:
        if d == "END": ended += 1
        else:
            final[name].update(d); acc.setdefault(name, {}).update(d)
    if time.time() >= nxt:
        rx = {f["name"]: ctr(f["ifname"]) for f in cfg["flows"]}
        print(json.dumps({"wall": time.time(), "upd": acc, "tun_rx": {k: rx[k] - tun[k] for k in rx}}), flush=True)
        tun = rx; acc = {}; nxt += 1.0
print(json.dumps({"FINAL": final}), flush=True)
'''

TCSAMPLER = r'''
end=$(( $(date +%s) + DURATION ))
while [ $(date +%s) -lt $end ]; do
  echo "@@T $(date +%s.%N)"
  tc -s filter show dev n3 parent 1:
  echo "@@Q"
  tc -s qdisc show dev n3
  echo "@@E"
  sleep 1
done
'''


def hexip(h):
    return ".".join(str(int(h[i:i + 2], 16)) for i in range(0, 8, 2))


def parse_tc_block(txt):
    """-> dict(ts, filt={ip: {offered_b, offered_p, cir_p, cir_over, cir_drop, pir_p, pir_drop, mark_b, mark_p}}, qd={handle: [...]})"""
    head, _, rest = txt.partition("\n")
    ts = float(head.split()[1])
    ftxt, _, qtxt = rest.partition("@@Q")
    filt = {}
    pref = ip = None; order = 0
    for line in ftxt.splitlines():
        m = re.match(r"filter protocol ip pref (\d+)", line)
        if m:
            pref = int(m.group(1))
        m = re.search(r"match ([0-9a-f]{8})/ffffffff at 60", line)
        if m:
            ip = hexip(m.group(1)); order = 0
        m = re.search(r"action order (\d+):\s*(\w+)", line)
        if m:
            order, kind = int(m.group(1)), m.group(2)
        m = re.search(r"Sent (\d+) bytes (\d+) pkt \(dropped (\d+), overlimits (\d+)", line)
        if m and ip is not None and pref is not None:
            b, p, d, o = map(int, m.groups())
            x = filt.setdefault(ip, {})
            if pref == 1:
                x.update(offered_b=b, offered_p=p)
            elif pref == 2:
                x.update(cir_p=p, cir_over=o, cir_drop=d)
            elif pref == 3 and order == 1:
                x.update(pir_p=p, pir_drop=d)
            elif pref == 3 and order == 2:
                x.update(mark_b=b, mark_p=p)
            if pref >= 2:
                x[f"p{pref}o{order}_sent_p"] = p; x[f"p{pref}o{order}_drop"] = d; x[f"p{pref}o{order}_over"] = o
    qd = {}
    cur = None
    for line in qtxt.splitlines():
        m = re.match(r"qdisc (\w+) ([0-9a-f]+):", line)
        if m:
            cur = f"{m.group(1)} {m.group(2)}:"
        m = re.search(r"Sent (\d+) bytes (\d+) pkt \(dropped (\d+), overlimits (\d+)", line)
        if m and cur:
            qd.setdefault(cur, {}).update(sent_b=int(m.group(1)), sent_p=int(m.group(2)), drop_p=int(m.group(3)))
        m = re.search(r"backlog (\d+)b (\d+)p", line)
        if m and cur:
            qd.setdefault(cur, {}).update(backlog_b=int(m.group(1)), backlog_p=int(m.group(2)))
    return dict(ts=ts, filt=filt, qd=qd)


def stream(cmd, stdin_text, sink, stop):
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
    p.stdin.write(stdin_text); p.stdin.close()
    for line in p.stdout:
        sink(line)
        if stop.is_set():
            break
    try:
        p.kill()
    except Exception:
        pass


def hw_pipeline(cell, p):
    """pipeline dict (pl_sim pcfg, possibly with an 'adm3' ablation arm) -> (SchedConfig, adm dict or None)."""
    if p.get("adm2698"):
        import pl_colour2
        a = p["adm2698"]
        adm = pl_colour2.bucket(a["kind"], a["cir"], a["pir"]); sc = pl_gaps.build_ext(cell, p)[1]
    else:
        adm, sc = pl_colour.build_colour(cell, p) if p.get("adm3") else pl_gaps.build_ext(cell, p)
    if adm.rate_mbps is None:
        return sc, None
    if adm.gate in ("lowprio", "shared") and adm.trtcm == "rfc2698":
        return sc, dict(mode="rfc2698", cir_mbps=adm.rate_mbps, cbs_s=adm.depth_s, pir_mbps=adm.pir_mbps, pbs_s=adm.pir_depth_s,
                        excess="shared" if adm.gate == "shared" else "queue", excess_s=adm.shaper_s)
    if adm.gate in ("lowprio", "shared"):
        return sc, dict(mode="trtcm", cir_mbps=adm.rate_mbps, cbs_s=adm.depth_s, pir_mbps=adm.pir_mbps, pbs_s=adm.pir_depth_s,
                        excess="shared" if adm.gate == "shared" else "queue", excess_s=adm.shaper_s)
    if adm.excess != "police":
        raise ValueError("only police (two-colour) and the three-colour marker are built on hardware")
    return sc, dict(mode="police", cir_mbps=adm.rate_mbps, cbs_s=adm.depth_s)


def plabel(p):
    if p.get("label"):
        return p["label"]
    return pl_colour.label(p) if p.get("adm3") else pl_gaps.label(p)


class Live:
    """One closed-loop (or fixed) run on the testbed. Every flow is a sequenced UDP stream PC2 -> UE (SENDER / METER), so
    per flow and SENDER second the offered packets, the received packets (exact loss) and every packet's one-way delay
    are known; tc counters (offered at n3, policer colours, qdisc drops/backlog) are sampled once a second alongside."""
    PORT0 = {"voice": 17000, "gaming": 27800, "be": 7000}      # the UE-side port picks the QoS flow (SDF ranges)

    def __init__(self, cell, model, seed, ctrl, ctrl_name, rep, ue, upf, tunnels, run_id):
        self.cell, self.model, self.seed, self.ctrl, self.name, self.rep = cell, model, seed, ctrl, ctrl_name, rep
        self.ue, self.upf, self.tunnels, self.run_id = ue, upf, tunnels, run_id
        nv, ng, nn = cell.mix
        tv, tg, tb = tunnels[:nv], tunnels[nv:nv + ng], tunnels[nv + ng:nv + ng + nn]
        self.tun = {"voice": tv, "gaming": tg, "be": tb}
        self.ips = {"voice": t.ue_ips(ue, tv), "gaming": t.ue_ips(ue, tg), "be": t.ue_ips(ue, tb)}
        self.flows = []                                  # (sim key, class, tunnel index, ip, port)
        for c, sk in (("voice", "voice"), ("gaming", "gaming"), ("be", "nongbr")):
            for j, (ti, ip) in enumerate(zip(self.tun[c], self.ips[c])):
                self.flows.append((f"{sk}:{j}", c, ti, ip, self.PORT0[c] + j))
        self.all_ips = [f[3] for f in self.flows]
        self.tc_samples, self.meter, self.sent = [], {}, {}
        self.final = None
        self.tun_rx = []                                 # (wall, {flow: tunnel rx bytes in the last wall second})
        self.decisions, self.rebuilds = [], []
        self.lock = threading.Lock()
        self.cur_label = None
        self.t0 = None

    # ---------------------------------------------------------------- traffic specification (the scenario's sources)
    def source_cfgs(self, dur):
        cell, rep = self.cell, self.rep
        nv, ng, nn = cell.mix
        sch = schedules_for(cell, rep, dur)
        out = {}
        for key, c, ti, ip, port in self.flows:
            j = int(key.split(":")[1])
            sk = ({"voice": "voice", "gaming": "gaming", "be": "nongbr"}[c], j)
            if cell.schedules and sk in cell.schedules and not (c == "gaming" and cell.gaming_source == "trace") \
                    and not (c == "be" and cell.be_source.startswith("trace_")):
                ser, dt = cell.schedules[sk]
                out[key] = dict(kind="sched", sched=[float(x) for x in ser], bin_s=dt, port=port, plen=512, dur=dur)
                continue
            if c == "voice":
                sc = dict(kind="const", rate=VOICE_MBPS)
            elif c == "gaming":
                if cell.gaming_source == "constant":
                    sc = dict(kind="const", rate=12.0)
                elif cell.gaming_source == "trace":
                    ser, dt = sch[("gaming", j)]
                    sc = dict(kind="sched", sched=[float(x) for x in ser], bin_s=dt)
                else:
                    ser, dt = gaming_schedule("onoff", seconds=dur + 5)
                    sc = dict(kind="sched", sched=[float(x) for x in ser], bin_s=dt)
            else:
                if cell.be_source == "constant":
                    sc = dict(kind="const", rate=20.0)
                elif cell.be_source == "onoff":
                    sc = dict(kind="onoff", rate=40.0, on_s=1.0, off_s=1.0)
                else:
                    ser, dt = sch[("nongbr", j)]
                    sc = dict(kind="sched", sched=[float(x) for x in ser], bin_s=dt)
            out[key] = dict(sc, port=port, plen=512, dur=dur)
        return out

    def apply(self, p, t_rel):
        sc, adm = hw_pipeline(self.cell, p)
        w0 = time.time()
        msg = t.set_tc(self.upf, f"{self.cell.capacity_mbps() * WIRE / 576.0:.2f}mbit", None, queue="hier",
                       voice_ips=self.ips["voice"], gaming_ips=self.ips["gaming"], be_ips=self.ips["be"], sched=sc, adm=adm,
                       count_ips=self.all_ips)
        self.rebuilds.append(dict(t=t_rel, wall_start=w0, wall_end=time.time(), pipeline=plabel(p), adm=json.dumps(adm), tc=msg))
        self.cur_label = plabel(p)

    def _tc_sink(self):
        buf = []
        def sink(line):
            if line.startswith("@@T"):
                buf.clear(); buf.append(line)
            elif line.startswith("@@E"):
                try:
                    blk = parse_tc_block("".join(buf))
                    with self.lock:
                        self.tc_samples.append(blk)
                except Exception:
                    pass
                buf.clear()
            elif buf:
                buf.append(line)
        return sink

    def _meter_sink(self, line):
        try:
            d = json.loads(line)
        except Exception:
            return
        with self.lock:
            if "FINAL" in d:
                self.final = d["FINAL"]
            else:
                for n, secs in d.get("upd", {}).items():
                    self.meter.setdefault(n, {}).update(secs)
                self.tun_rx.append((d["wall"], d.get("tun_rx", {})))

    def _sender_sink(self, key):
        def sink(line):
            m = re.match(r"S (\d+) (\d+)", line)
            if m:
                with self.lock:
                    self.sent.setdefault(key, {})[int(m.group(1))] = int(m.group(2))
        return sink

    def counter_delta(self, ip, key, w0, w1):
        with self.lock:
            S = list(self.tc_samples)
        off, last, xs, ys = 0, None, [], []
        for s_ in S:
            v = s_["filt"].get(ip, {}).get(key)
            if v is None:
                continue
            if last is not None and v < last:
                off += last
            last = v
            xs.append(s_["ts"]); ys.append(v + off)
        if not xs:
            return 0.0
        return float(np.interp(w1, xs, ys) - np.interp(w0, xs, ys))

    def records(self, upto=None, final=False):
        """per SENDER second s (0 .. RUN_S-1): a record in pl_sim.second_record's format. tx = packets sent in s, srv =
        packets of s received (whenever they arrive), delay = one-way queueing delay of those packets: OWD minus the
        run's minimum OWD over all flows (= the propagation + clock-offset floor) plus the model's 1.5 ms floor."""
        with self.lock:
            M = {k: dict(v) for k, v in (self.final if (final and self.final) else self.meter).items()}
            SENT = {k: dict(v) for k, v in self.sent.items()}
        floor = min((float(v[5]) for secs in M.values() for v in secs.values() if v[0] > 0), default=0.0)
        recs = []
        for sec in range(RUN_S if upto is None else upto):
            fl, gs, bs = {}, [], []
            for key, c, ti, ip, port in self.flows:
                n_tx = SENT.get(key, {}).get(sec, 0)
                v = M.get(key, {}).get(str(sec)) or M.get(key, {}).get(sec)
                n_rx = v[0] if v else 0
                tx = n_tx * 512 * 8 / 1e6
                srv = min(n_rx, n_tx) * 512 * 8 / 1e6 if n_tx else n_rx * 512 * 8 / 1e6
                if v:
                    mean_owd, qs = float(v[4]), [float(x) for x in v[5:18]]
                    ooo, ooo3 = (int(v[18]), int(v[19])) if len(v) > 19 else (0, 0)
                    delay = mean_owd - floor + CFG["propagation_floor_ms"]
                    dq = [x - floor + CFG["propagation_floor_ms"] for x in qs]
                    p95 = dq[11]
                else:
                    delay, dq, p95 = float("nan"), [], float("nan"); ooo = ooo3 = 0
                w0 = (self.t0 or 0) + sec; w1 = w0 + 1
                if self.mode_at(w0 + 0.5) == "rfc2698":     # pref 2 = PIR policer (drop = red), pref 4 = excess filter
                    red_p = self.counter_delta(ip, "p2o1_drop", w0, w1)
                    exc_p = self.counter_delta(ip, "p4o1_sent_p", w0, w1)
                else:
                    red_p = self.counter_delta(ip, "cir_drop", w0, w1) + self.counter_delta(ip, "pir_drop", w0, w1)
                    mark_p = self.counter_delta(ip, "mark_p", w0, w1)
                    exc_p = mark_p if mark_p > 0 else max(0.0, self.counter_delta(ip, "pir_p", w0, w1) - self.counter_delta(ip, "pir_drop", w0, w1))
                red = red_p * 512 * 8 / 1e6
                fl[key] = dict(tx=tx, srv=srv, drop_a=min(red, tx), drop_q=max(0.0, tx - srv - min(red, tx)), delay=delay,
                               delay_p95=p95, n_tx=n_tx, n_rx=n_rx, lost=max(0, n_tx - n_rx), q=dq, excess=exc_p * 512 * 8 / 1e6,
                               red=red, offered_n3=self.counter_delta(ip, "offered_p", w0, w1), reordered=ooo, reordered_ext3=ooo3)
                if dq and srv > 0:
                    w_ = srv / 10.0
                    gsamp = [(x, w_) for x in dq[1:11]]     # deciles 10..90 % and p95, byte-weighted, as the model's samples
                    (gs if c == "gaming" else bs if c == "be" else []).extend(gsamp)
            be = [d for k, d in fl.items() if k.startswith("nongbr:")]
            recs.append(dict(t=sec, pipeline=self.label_at((self.t0 or 0) + sec + 0.5), flows=fl, be_tx=sum(d["tx"] for d in be),
                             be_srv=sum(d["srv"] for d in be), gaming_delay_samples=gs, be_delay_samples=bs))
        return recs

    def root_rates(self):
        """(t, Mbit/s) sent by the htb root on n3 between tc samples: the enforcement point, never above the tc rate."""
        xs = [(s_["ts"], s_["qd"].get("htb 1:", {}).get("sent_b")) for s_ in self.tc_samples]
        xs = [(a, b) for a, b in xs if b is not None]
        out = []
        for (w0, b0), (w1, b1) in zip(xs[:-1], xs[1:]):
            if b1 >= b0 and w1 > w0:
                out.append((w1 - self.t0, (b1 - b0) * 8 / 1e6 / (w1 - w0)))
        return out

    def mode_at(self, w):
        m = None
        for r in self.rebuilds:
            if r["wall_end"] <= w:
                a = json.loads(r["adm"]) if r["adm"] not in (None, "null") else None
                m = a["mode"] if a else None
        return m

    def label_at(self, w):
        lab = None
        for r in self.rebuilds:
            if r["wall_end"] <= w:
                lab = r["pipeline"]
        return lab or (self.rebuilds[0]["pipeline"] if self.rebuilds else None)

    def run(self):
        cell = self.cell
        kill_generators(self.ue)
        subprocess.run(["ssh", "-o", "BatchMode=yes", f"g6@{t.SRV_IP}", "pkill -f live_send.py; true"], capture_output=True)
        subprocess.run(["kubectl", "exec", "-n", t.NS, self.ue, "-c", "ue", "--", "sh", "-c", "pkill -f live_meter; true"], capture_output=True)
        rcv0 = PT.ue_radio_stats(self.ue)
        upf_rs0 = upf_restarts(self.upf)
        if hasattr(self.ctrl, "reset"):
            self.ctrl.reset(cell)
        p0 = self.ctrl.act(cell, [])
        self.apply(p0, -1)
        stop = threading.Event()
        dur = RUN_S + 2
        pc2_now = float(subprocess.run(["ssh", "-o", "BatchMode=yes", f"g6@{t.SRV_IP}", "date +%s.%N"], capture_output=True, text=True).stdout)
        loc_now = time.time()
        t_start = pc2_now + 12.0                     # PC2 clock; PC1 and PC2 agree to ~1 ms (checked), logged as clock_offset
        self.clock_offset = pc2_now - loc_now
        self.t0 = t_start - self.clock_offset
        srcs = self.source_cfgs(dur)
        subprocess.run(["ssh", "-o", "BatchMode=yes", f"g6@{t.SRV_IP}", "cat > /tmp/live_send.py"], input=SENDER, text=True, check=True)
        subprocess.run(["kubectl", "exec", "-i", "-n", t.NS, self.ue, "-c", "ue", "--", "sh", "-c", "cat > /tmp/live_meter.py"],
                       input=METER, text=True, check=True)
        mcfg = dict(dur=dur, t_start=t_start, srv=t.SRV_IP,
                    flows=[dict(name=k, ifname=f"uesimtun{ti}", ip=ip, port=port) for k, c, ti, ip, port in self.flows])
        th = [threading.Thread(target=stream, args=(["kubectl", "exec", "-i", "-n", t.NS, self.upf, "-c", "upf", "--", "sh", "-s"],
                                                    TCSAMPLER.replace("DURATION", str(int(dur + 16))), self._tc_sink(), stop), daemon=True),
              threading.Thread(target=stream, args=(["kubectl", "exec", "-i", "-n", t.NS, self.ue, "-c", "ue", "--", "python3", "-u",
                                                     "/tmp/live_meter.py", json.dumps(mcfg)], "", self._meter_sink, stop), daemon=True)]
        for x in th:
            x.start()
        time.sleep(0.5)
        for key, sc in srcs.items():
            fn = "/tmp/live_cfg_" + key.replace(":", "_") + ".json"          # long trace schedules do not fit on a command line
            subprocess.run(["ssh", "-o", "BatchMode=yes", f"g6@{t.SRV_IP}", f"cat > {fn}"], input=json.dumps(dict(sc, t_start=t_start)),
                           text=True, check=True)
            th.append(threading.Thread(target=stream, args=(["ssh", "-o", "BatchMode=yes", f"g6@{t.SRV_IP}", "python3", "-u",
                                                             "/tmp/live_send.py", fn], "", self._sender_sink(key), stop), daemon=True))
            th[-1].start()
        errs = {}
        from pl_rl import window_stats
        for k in range(PERIOD, RUN_S, PERIOD):
            while time.time() < self.t0 + k + 1.5:     # packets of sender second k-1 are in (GBR delay << 1 s)
                time.sleep(0.1)
            recs = self.records(upto=k)
            win = recs[k - PERIOD:k]
            try:
                np_ = self.ctrl.act(cell, win)
            except Exception as e:
                np_ = None; errs[f"ctrl@{k}"] = repr(e)[:200]
            lab = plabel(np_) if np_ is not None else self.cur_label
            ws = window_stats(win) if win else {}
            self.decisions.append(dict(t=k, chosen=lab, switched=lab != self.cur_label,
                                       **{f"ws_{x}": ws.get(x) for x in ("sla_frac", "voice_frac", "gaming_frac", "be_share", "worst_be",
                                                                         "starved", "g_p95")}))
            if np_ is not None and lab != self.cur_label:
                try:
                    self.apply(np_, k)
                except Exception as e:
                    self.decisions[-1].update(switched=False, unsupported=repr(e)[:200])
        deadline = self.t0 + dur + 20
        while time.time() < deadline and self.final is None:
            time.sleep(0.3)
        stop.set()
        rcv1 = PT.ue_radio_stats(self.ue)
        upf_rs1 = upf_restarts(self.upf)
        recs = self.records(final=True)
        return recs, dict(radio_rcvbuf_drops=(rcv1 - rcv0) if min(rcv0, rcv1) >= 0 else None,
                          radio_link_failures=PT.ue_rlf_count(self.ue, RUN_S + 60), errors=errs, clock_offset_s=self.clock_offset,
                          meter_final=self.final is not None, upf_restarts=(upf_rs0, upf_rs1),
                          # divide by the ACTUAL tick interval (the meter's ticks drift 0.8-1.2 s under load)
                          wall_rx_mbps=[(w1 - self.t0, sum(v1.values()) * 8 / 1e6 / max(1e-3, w1 - w0))
                                        for (w0, _), (w1, v1) in zip(self.tun_rx[:-1], self.tun_rx[1:])],
                          tc_root_mbps=self.root_rates(), senders_reported={k: len(v) for k, v in self.sent.items()},
                          n_tc=len(self.tc_samples), tc_last_t=(self.tc_samples[-1]["ts"] - self.t0) if self.tc_samples else None)

    def write_raw(self, recs, info):
        d = os.path.join(RAW, self.run_id)
        os.makedirs(d, exist_ok=True)
        from pl_metrics import flow_second_ok
        inf = {k: (c, ti, ip, port) for k, c, ti, ip, port in self.flows}
        with open(os.path.join(d, "persecond_flows.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["t", "pipeline", "flow", "class", "tunnel", "ue_ip", "ue_port", "packets_sent", "packets_received", "packets_lost",
                        "offered_mbps", "delivered_mbps", "loss_pct", "delay_mean_ms", "delay_p50_ms", "delay_p95_ms", "delay_p99_ms",
                        "delay_max_ms", "n3_offered_pkts", "red_dropped_mbps", "excess_mbps", "sla_ok", "starved",
                        "packets_reordered", "packets_reordered_ext3"])
            for r in recs:
                for k, x in r["flows"].items():
                    c, ti, ip, port = inf[k]
                    ok = flow_second_ok(c, x) if c in ("voice", "gaming") and x["tx"] > 1e-9 else ""
                    st = (x["srv"] / x["tx"] < CFG["starvation_threshold"]) if c == "be" and x["tx"] > 1e-9 else ""
                    q = x["q"]
                    w.writerow([r["t"], r["pipeline"], k, c, ti, ip, port, x["n_tx"], x["n_rx"], x["lost"], f"{x['tx']:.4f}", f"{x['srv']:.4f}",
                                f"{100.0 * x['lost'] / x['n_tx']:.3f}" if x["n_tx"] else "",
                                "" if x["delay"] != x["delay"] else f"{x['delay']:.3f}",
                                f"{q[5]:.3f}" if q else "", f"{q[10]:.3f}" if q else "", f"{q[11]:.3f}" if q else "", f"{q[12]:.3f}" if q else "",
                                f"{x['offered_n3']:.0f}", f"{x['red']:.4f}", f"{x['excess']:.4f}", ok, st,
                                x.get("reordered", 0), x.get("reordered_ext3", 0)])
        with open(os.path.join(d, "persecond_tc.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["wall", "t", "kind", "id", "field", "value"])
            for s_ in self.tc_samples:
                tr = s_["ts"] - self.t0 if self.t0 else float("nan")
                for ip, x in s_["filt"].items():
                    for k, v in x.items():
                        w.writerow([f"{s_['ts']:.3f}", f"{tr:.3f}", "filter", ip, k, v])
                for h, x in s_["qd"].items():
                    for k, v in x.items():
                        w.writerow([f"{s_['ts']:.3f}", f"{tr:.3f}", "qdisc", h, k, v])
        with open(os.path.join(d, "decisions.csv"), "w", newline="") as f:
            cols = sorted({k for r in self.decisions for k in r}) or ["t"]
            w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(self.decisions)
        json.dump(dict(run=self.run_id, scenario=self.model, seed=self.seed, controller=self.name, rep=self.rep, mix=self.cell.mix,
                       rho=self.cell.rho, capacity_mbps=self.cell.capacity_mbps(), tc_rate_mbit=self.cell.capacity_mbps() * WIRE / 576,
                       flows=[dict(key=k, cls=c, tunnel=ti, ip=ip, port=port) for k, c, ti, ip, port in self.flows], rebuilds=self.rebuilds,
                       t0_wall=self.t0, sources=self.source_cfgs(RUN_S + 2), info=info, code=code_version()),
                  open(os.path.join(d, "meta.json"), "w"), indent=1, default=str)
        return os.path.relpath(d, ROOT)


def upf_restarts(upf):
    """container restart count of the UPF pod (-1 if unknown): a UPF OOM-kill mid-run (seen 2026-09-30, 8 Gi limit, ~3 h
    under load) wipes and rebuilds tc with the pod, so the run looks valid except for a total outage of every flow."""
    p = subprocess.run(["kubectl", "get", "pod", "-n", t.NS, upf, "-o", "jsonpath={.status.containerStatuses[0].restartCount}"],
                       capture_output=True, text=True)
    try:
        return int(p.stdout.strip())
    except ValueError:
        return -1


def validity(recs, info, cell):
    bad = []
    rs = info.get("upf_restarts")
    if rs and (rs[0] < 0 or rs[1] != rs[0]):
        bad.append(f"UPF container restarted during the run (restart count {rs[0]} -> {rs[1]})")
    tl = info.get("tc_last_t")
    if tl is not None and tl < RUN_S - 1:            # the UPF-side sampler died: the UPF container went away mid-run
        bad.append(f"tc sampler stopped at t={tl:.0f} s (UPF exec lost)")
    if not info["meter_final"]:
        bad.append("meter did not finish")
    miss = [k for k, n in info["senders_reported"].items() if n < RUN_S - 2]
    if len(info["senders_reported"]) < sum(cell.mix) or miss:
        bad.append(f"senders incomplete {miss or info['senders_reported']}")
    if info["radio_link_failures"]:
        bad.append(f"radio link failure x{info['radio_link_failures']}")
    if abs(info["clock_offset_s"]) > 0.05:
        bad.append(f"PC1/PC2 clock offset {info['clock_offset_s']:.3f} s")
    for k in (recs[0]["flows"] if recs else {}):
        ntx = sum(r["flows"][k]["n_tx"] for r in recs if r["t"] >= CFG["warmup_seconds"])
        nrx = sum(r["flows"][k]["n_rx"] for r in recs if r["t"] >= CFG["warmup_seconds"])
        if ntx == 0:
            bad.append(f"no offered traffic on {k}")
        elif nrx == 0 and not k.startswith("nongbr"):
            bad.append(f"{k} received nothing (dead tunnel?)")
    # link-capacity check on WALL-clock delivery (UE tunnel bytes per second, inner IP incl. 28 B headers): delivery by
    # SENDER second may legitimately exceed a second of capacity (a burst queued and drained later)
    cap_ip = cell.capacity_mbps() * PKT_IP / 576.0
    agg = [v for tt, v in info["wall_rx_mbps"] if CFG["warmup_seconds"] <= tt < RUN_S]
    # NOT a validity criterion (2026-09-30, DECISIONS.md D9): the UE-side wall-clock rate can exceed the link when
    # UERANSIM's userspace gNB/UE buffer and then release a burst; the enforcement point is the tc root on n3, checked
    # below. The UE-side rates stay in meta.json (wall_rx_mbps) as data.
    # the enforcement point itself: the htb root on n3 must never send above the tc rate (else tc was not in force)
    tcr = cell.capacity_mbps() * WIRE / 576.0
    root = [v for tt, v in info.get("tc_root_mbps", []) if CFG["warmup_seconds"] <= tt < RUN_S]
    if root and sum(v > 1.03 * tcr for v in root) >= 2:
        bad.append(f"n3 root sent above the tc rate in {sum(v > 1.03 * tcr for v in root)} s (max {max(root):.1f} vs {tcr:.1f})")
    return bad


def node_ok(min_free_gb=21.0, max_load_per_core=0.35):
    """-> (ok, message): free disk on / >= min_free_gb, no disk-pressure taint (the taint silently breaks the data path),
    and the node's 1-minute load average below max_load_per_core x cores (UERANSIM's userspace radio buffers every flow
    when the host is CPU-starved: ~550 ms uniform delay at load 40 on 32 cores, DECISIONS.md D10)."""
    st = os.statvfs("/")
    free = st.f_bavail * st.f_frsize / 1e9
    o = subprocess.run(["kubectl", "describe", "nodes"], capture_output=True, text=True).stdout
    taint = "disk-pressure" in o
    load = os.getloadavg()[0]; cores = os.cpu_count() or 1
    ok = free >= min_free_gb and not taint and load <= max_load_per_core * cores
    return ok, f"free {free:.1f} GB, disk-pressure taint {'ON' if taint else 'off'}, load {load:.1f} on {cores} cores"


def wait_node_ok():
    ok, msg = node_ok()
    if ok:
        return
    print(f"   PAUSE: {msg} -- waiting (runs under disk pressure are invalid)", flush=True)
    while not ok:
        time.sleep(60)
        ok, msg = node_ok()
    print(f"   RESUME: {msg}", flush=True)


def controllers():
    """The controllers of pl_gaps.run_controllers (same specs: pre-registered H7 set + two fixed references)."""
    import pl_s6
    from pl_rl import MENU, MENU_LABELS
    R = os.path.join(ROOT, "results", "csv")
    pr = json.load(open(os.path.join(R, "s6_prereg_h7.json")))
    p1 = json.load(open(os.path.join(R, "s6_prereg.json")))
    ch = json.load(open(os.path.join(R, "s6_choice.json")))
    lab = dict(zip(MENU_LABELS, MENU))
    sk, sr = pr["sla_keyed_rule"], pr["spec_simple_rule"]
    return {"RL, model-selected": ("rl", pr["rl_checkpoint"]),
            "SLA-keyed rule (th=0.5, fl=0.1)": ("slakeyed", lab[sk["base"]], sk["threshold"], sk["floor"]),
            "spec simple rule (th=0.2, fl=0.1)": ("rule", lab[sr["base"]], sr["threshold"], sr["floor"]),
            f"tuned simple rule (th={ch['rule_threshold']:g}, fl={ch['rule_floor']:g})": ("rule", lab[sr["base"]], ch["rule_threshold"], ch["rule_floor"]),
            "best fixed infeasible (" + p1["best_fixed_infeasible"] + ")": ("fixed", lab[p1["best_fixed_infeasible"]]),
            "no-starvation fixed (" + p1["no_starvation_fixed"] + ")": ("fixed", lab[p1["no_starvation_fixed"]])}


class Fixed:
    def __init__(self, p):
        self.p = p

    def reset(self, cell):
        pass

    def act(self, cell, window):
        return self.p


def arm2698(cell, arm, cf, pf):
    """spec A7 arm with the RFC 2698 trTCM (as pl_colour2.ARMS): CIR = cf x residual/BE flow, PIR = pf x it, in Mbps."""
    import pl_colour2
    R = max(1e-3, max(0.0, cell.residual_mbps()) / max(1, cell.mix[2]))
    kind, q = pl_colour2.ARMS[arm]
    k = {"two-c": "two", "two-p": "two"}.get(kind, kind)
    cir, pir = (pf * R if kind == "two-p" else cf * R), pf * R
    return dict(pcfg("ADM-0", q, "O-SP"), adm2698=dict(kind=k, cir=cir, pir=pir), label=arm)


def contention_arm(cell, kind, q, o):
    """D3 arm: CIR = residual / 5, PIR = 2 CIR per best-effort flow (Mbps); two-colour at CIR = PIR."""
    resid = max(1e-3, cell.capacity_mbps() * 512 / 576 - cell.average_offered()["voice"] - cell.average_offered()["gaming"])
    cir = resid / 5.0; pir = 2 * cir
    return dict(pcfg("ADM-0", q, o), adm2698=dict(kind=kind, cir=pir if kind == "two" else cir, pir=pir), label=f"{kind}|{q}|{o}")


def e2e_arm(cell, kind, q, o):
    """D16 arm: per best-effort flow CIR = residual / n_BE, PIR = 2 CIR (Mbps); two-colour at PIR; = D3 when n_BE = 5."""
    if o == "O-FIFO":
        return dict(pcfg("ADM-0", "Q1", "O-FIFO"), label="none|Q1|O-FIFO")
    resid = max(1e-3, cell.capacity_mbps() * 512 / 576 - cell.average_offered()["voice"] - cell.average_offered()["gaming"])
    cir = resid / max(1, cell.mix[2]); pir = 2 * cir
    p = pcfg("ADM-0", q, o)
    if kind != "none":
        p = dict(p, adm2698=dict(kind=kind, cir=pir if kind == "two" else cir, pir=pir))
    return dict(p, label=f"{kind}|{q}|{o}")


E2E_UNITS = [f"{k}|{q}|{o}" for o in ("O-SP", "O-SPF", "O-WRR") for q in ("Q1", "Q2") for k in ("none", "two", "rfc-shared", "rfc-queue")] \
    + ["none|Q1|O-FIFO"]


def scenarios_for(kind):
    if kind == "contention":
        import pl_colour2
        return [("colour contention, tight", 0, pl_colour2.contention_cell(0.92, "constant", 0)[0]),
                ("colour contention, moderate", 0, pl_colour2.contention_cell(0.80, "constant", 0)[0])]
    if kind == "floortrace":                             # D11 hardware check: the floor with bursty (trace) gaming
        import pl_colour2
        return [("colour contention, tight, gaming trace", 0, pl_colour2.contention_cell(0.92, "trace", 0)[0])]
    if kind == "e2e":                                   # D16: light -> stress
        import pl_colour2
        light = [x for x in PT.pick_scenarios(30) if x[0] == "light load, bursty"][:1]
        return light + [("colour contention, moderate", 0, pl_colour2.contention_cell(0.80, "constant", 0)[0]),
                        ("colour contention, tight", 0, pl_colour2.contention_cell(0.92, "constant", 0)[0]),
                        ("colour contention, tight, gaming trace", 0, pl_colour2.contention_cell(0.92, "trace", 0)[0])]
    if kind == "final":
        return PT.pick_scenarios(30)
    base = PT.pick_scenarios(30)
    if kind == "colour":                               # the arms only differ where there is residual capacity (feasible)
        extra = []
        for m in ("best-effort-heavy, downloads", "balanced, bursty"):
            for s in range(200):
                c = scenario(m, s, "seen")
                if c.heavy or c.be_source not in PT.SUPPORTED_BE or c.gaming_source not in PT.SUPPORTED_G or sum(c.mix) > 20:
                    continue
                if scenario_stats(c, [])["feasibility"] != "feasible":
                    continue
                extra.append((m, s, c)); break
        return [x for x in base if scenario_stats(x[2], [])["feasibility"] == "feasible"] + extra
    return base


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["controllers", "colour", "colour2698", "contention", "final", "floortrace", "e2e"])
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--only", nargs="*", default=None, help="substring filter on controller / arm names")
    ap.add_argument("--scen", nargs="*", default=None, help="substring filter on scenario names")
    ap.add_argument("--out", default="testbed_live")
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args()
    import pl_s6
    ue = t.pod(label="app=ueransim,component=ue"); upf = t.pod(label="nf=upf2") or t.pod(name_sub="upf2")
    tunnels = t.discover_tunnels(ue)
    scen = scenarios_for("colour" if a.what == "colour2698" else a.what)
    if a.scen:
        scen = [x for x in scen if any(f in x[0] for f in a.scen)]
    if a.what == "controllers":
        units = [(n, (lambda cell, spec=spec: pl_s6.make_ctrl(spec))) for n, spec in controllers().items()]
    elif a.what == "colour":
        arms = [pl_colour.arm_cfg("T0", 1.0)] + [pl_colour.arm_cfg(x, 0.5) for x in ("T1", "T2", "T2-Q2", "T3", "T4", "T4-Q1")]
        units = [(pl_colour.label(p), (lambda cell, p=p: Fixed(p))) for p in arms]
    elif a.what == "colour2698":
        units = [(arm, (lambda cell, arm=arm: Fixed(arm2698(cell, arm, 0.5, 1.0)))) for arm in ("T0", "T1", "T2", "T2-Q2", "T3", "T4", "T4-Q1")]
    elif a.what == "floortrace":
        units = [(f"none|Q2|{o}", (lambda cell, o=o: Fixed(contention_arm(cell, "none", "Q2", o)))) for o in ("O-SP", "O-SPF")]
    elif a.what == "e2e":
        units = [(u, (lambda cell, u=u: Fixed(e2e_arm(cell, *u.split("|"))))) for u in E2E_UNITS]
    elif a.what == "contention":
        units = [(f"{k}|{q}|{o}", (lambda cell, k=k, q=q, o=o: Fixed(contention_arm(cell, k, q, o))))
                 for o in ("O-SP", "O-SPF") for q in ("Q1", "Q2") for k in ("none", "two", "rfc-shared", "rfc-queue")]
    else:
        import set_final_pipeline as F
        units = [("frozen design", (lambda cell: Fixed(F.frozen_pipeline(cell))))]
    if a.only:
        units = [u for u in units if any(f in u[0] for f in a.only)]
    extra = dict(script=f"pl_testbed_live.py {a.what}", units=[u[0] for u in units], scenarios=[(m, s) for m, s, _ in scen],
                 reps=a.reps, run_s=RUN_S, period=PERIOD, probe_hz=PROBE_HZ)
    h = config_hash(extra)
    cv = code_version()
    path = os.path.join(OUT, f"{a.out}_{a.what}.csv")
    rows, done = [], set()
    if a.resume and os.path.exists(path):
        import pandas as pd
        old = pd.read_csv(path)
        old = old[old.hw_error.isna()] if "hw_error" in old else old
        rows = old.to_dict("records"); done = {(r["traffic_model"], r["unit"], int(r["rep"])) for r in rows}
    if a.what == "e2e":                                 # D16: cells already measured by the D3 campaigns are reused, not re-run
        import pandas as pd
        for f in ("testbed_live_contention.csv", "testbed_live_floortrace.csv"):
            if os.path.exists(os.path.join(OUT, f)):
                o_ = pd.read_csv(os.path.join(OUT, f))
                o_ = o_[o_.hw_error.isna()] if "hw_error" in o_ else o_
                done |= {(r.traffic_model, r.unit, int(r.rep)) for r in o_.itertuples()}
    print(f"ue={ue} upf={upf} {len(tunnels)} tunnels; {len(scen)} scenarios x {len(units)} units x {a.reps} reps", flush=True)
    for m, s, cell in scen:
        print(f"\n== {m} seed {s}: mix {cell.mix} rho {cell.rho:.2f} be {cell.be_source} gaming {cell.gaming_source} "
              f"({scenario_stats(cell, [])['feasibility']})", flush=True)
        for rep in range(a.reps):
            for name, mk in units:
                if (m, name, rep) in done:
                    continue
                if "moderate" in m and "O-SPF" in name:     # the 10 % floor never binds at the moderate load (D3 note)
                    continue
                row = None
                for attempt in range(3):
                    wait_node_ok()
                    if len(tunnels) < sum(cell.mix):
                        ue = PT.clean_bounce(); tunnels = t.discover_tunnels(ue)
                        print(f"   bounce: {len(tunnels)} working tunnels", flush=True)
                    safe = "".join(ch if ch.isalnum() else "_" for ch in f"{m}_s{s}_{name}_rep{rep}_a{attempt}")
                    L = Live(cell, m, s, mk(cell), name, rep, ue, upf, tunnels, safe)
                    try:
                        recs, info = L.run()
                        bad = validity(recs, info, cell)
                        rawp = L.write_raw(recs, dict(info, invalid=bad))
                    except Exception as e:
                        bad, recs, rawp = [f"FAILED {e!r}"[:300]], [], None
                    if bad:
                        print(f"   {name} rep{rep} attempt {attempt + 1} invalid: {bad}", flush=True)
                        if any(("no offered" in b) or ("stall" in b) or ("radio" in b) for b in bad):
                            tunnels = t.discover_tunnels(ue)
                        continue
                    met = compute(dict(records=recs, switches=sum(1 for d in L.decisions if d["switched"]), cell=cell))
                    cn = pl_gaps.counts(pl_gaps.per_flow(recs, {}))
                    used = " > ".join(dict.fromkeys(r["pipeline"] for r in L.rebuilds))
                    row = dict(traffic_model=m, seed=s, feasibility=scenario_stats(cell, [])["feasibility"], unit=name, rep=rep,
                               attempts=attempt + 1, pipelines_used=used, n_switches=sum(1 for d in L.decisions if d["switched"]),
                               raw_dir=rawp, radio_rcvbuf_drops=info["radio_rcvbuf_drops"], **met, **cn, config_hash=h, **cv)
                    print(f"   {name[:34]:34s} rep{rep}: worst-flow {met['sla_worst_flow']:.1f} gaming {met['sla_mean_gaming']:.1f} "
                          f"BE {met['be_delivered']:.1f}% starved {met['starvation_rate']:.1f}% switches {row['n_switches']} | {used[:80]}", flush=True)
                    break
                if row is None:
                    row = dict(traffic_model=m, seed=s, unit=name, rep=rep, hw_error="; ".join(bad), config_hash=h, **cv)
                rows.append(row)
                cols = sorted({k for r in rows for k in r})
                with open(path, "w", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
    json.dump(dict(config=CFG, extra=extra, config_hash=h, code_version=cv), open(path.replace(".csv", ".meta.json"), "w"),
              indent=1, default=str)
    print("saved", path)


if __name__ == "__main__":
    main()
