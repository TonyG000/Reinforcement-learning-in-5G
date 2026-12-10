#!/usr/bin/env python3
"""
set_final_pipeline.py — the FROZEN downlink pipeline on UPF2's N3 link, and the PCF's knob on it.

Frozen design (evidence and decisions: results/STATUS.md, DECISIONS.md D4, D9, D10):
  * queues        one FIFO per flow (Q2), per-flow buffer = class buffer / n (voice 128, gaming 128, best-effort 1500 packets)
  * scheduler     strict priority voice > gaming > best-effort across classes, round robin across a class's flows
  * floor         none by default (a fixed best-effort floor costs guaranteed traffic when gaming is bursty); an
                  SLA-keyed controller may switch the 10 % floor on only while voice/gaming SLAs are already failing
  * admission     per UE an RFC 2698 trTCM (CIR, CBS, PIR, PBS), colour-blind; excess packets are only MARKED (counted)
                  and stay in the flow's own queue — no separate excess queue (it failed the freeze rule)
  * default rates no policing (PIR = CIR = LINE_RATE) until the PCF sets rates

PCF interface (what the RL-PCF agent calls; 3GPP mapping: CIR ~ GFBR, PIR ~ MFBR/MBR of the QoS flow):

    from set_final_pipeline import FrozenPipeline
    fp = FrozenPipeline.attach()                          # discover UE / UPF pods and UE IPs
    fp.apply(link_mbps=60.0)                              # build the frozen tree (idempotent)
    fp.set_rates("10.42.0.37", cir=2.0, cbs=12500, pir=6.0, pbs=37500)   # Mbps (payload), bytes; in place, no rebuild
    fp.clear_rates("10.42.0.37")                          # back to unpoliced
    fp.counters()                                         # per UE: offered, green, excess, red packets (cumulative)

Implementation: each UE's two police actions are NAMED tc actions (index = base + UE number) referenced by its
filters, so set_rates is `tc actions change action police ... index N` — the queue tree and every other flow are
untouched. Rates are app-layer payload Mbps; tc counts the 598-byte N3 frame of a 512-byte payload (measured), so the
policer rates are scaled by 598/512 and bursts likewise.

    python3 set_final_pipeline.py apply 60          # link (app-layer Mbps) -> frozen tree on n3
    python3 set_final_pipeline.py set 10.42.0.37 2 12500 6 37500
    python3 set_final_pipeline.py show
"""
import json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import testbed_eval as t

WIRE = 598.0 / 512.0
LINE_RATE = 10000.0                 # Mbps: "no policing"
IDX_PIR, IDX_CIR = 1000, 2000       # police action index = base + UE number (1-based position in the UE list)
LIMITS = {"voice": 128, "gaming": 128, "be": 1500}
CONF = os.path.join(os.path.dirname(HERE), "..", "results", "testbed_state", "frozen_pipeline.json")


def frozen_pipeline(cell=None):
    """the frozen design as a pl_sim pipeline dict (for the live harness and the simulator twin)."""
    from pl_sim import pcfg
    return dict(pcfg("ADM-0", "Q2", "O-SP", "split"), label="frozen design")


class FrozenPipeline:
    def __init__(self, upf, ips):
        self.upf = upf
        self.ips = ips                                   # {"voice": [...], "gaming": [...], "be": [...]}
        self.all = [ip for c in ("voice", "gaming", "be") for ip in ips.get(c, [])]

    @classmethod
    def attach(cls, ips=None, tunnels=None):
        upf = t.pod(label="nf=upf2") or t.pod(name_sub="upf2")
        if ips is None:
            ue = t.pod(label="app=ueransim,component=ue")
            tl = tunnels if tunnels is not None else t.discover_tunnels(ue)
            allips = t.ue_ips(ue, tl)
            ips = {"voice": allips[:1], "gaming": allips[1:4], "be": allips[4:]}
        return cls(upf, ips)

    def _sh(self, script, timeout=120):
        p = subprocess.run(["kubectl", "exec", "-i", "-n", t.NS, self.upf, "-c", "upf", "--", "sh", "-s"], input=script,
                           capture_output=True, text=True, timeout=timeout)
        return (p.stdout or "") + (p.stderr or "")

    def _police(self, rate_mbps, burst_bytes, conform_exceed, idx, verb="add"):
        r = max(0.008, rate_mbps) * WIRE
        b = max(1600, int(burst_bytes * WIRE))
        return f"tc actions {verb} action police rate {int(r * 1000)}kbit burst {b} conform-exceed {conform_exceed} index {idx}"

    def apply(self, link_mbps):
        """(re)build the frozen tree: htb root at the link (598/512 frame scaling), strict priority classes, per-flow round
        robin, per-UE offered counter and RFC 2698 policers (unpoliced until set_rates)."""
        from pl_sim import build, scenario
        from scheduler import SchedConfig
        sched = SchedConfig("pq", "wrr", order=("voice", "gaming", "be"), buffer="split")
        rate = f"{link_mbps * 598.0 / 512.0:.3f}mbit"            # app-layer link -> n3 wire rate
        script, cmap, _ = t._hier_tc_script(rate, self.ips, sched, LIMITS, count_ips=self.all)
        lines = [l for l in script.splitlines() if not l.startswith('echo "HIER_SUMMARY')]
        # named police actions per UE, then the filters that reference them (prio 2 PIR, prio 3 CIR, prio 4 excess count)
        lines.append("tc actions flush action police 2>/dev/null")
        for n, ip in enumerate(self.all, start=1):
            lines.append("run " + self._police(LINE_RATE, 1_000_000, "drop/continue", IDX_PIR + n))
            lines.append("run " + self._police(LINE_RATE, 1_000_000, "continue/pipe", IDX_CIR + n))
            m = f"u32 match u32 {t._ip_hex(ip)} 0xffffffff at 60"
            lines.append(f"run tc filter add dev n3 parent 1: protocol ip prio 2 {m} action police index {IDX_PIR + n}")
            lines.append(f"run tc filter add dev n3 parent 1: protocol ip prio 3 {m} action police index {IDX_CIR + n} flowid 1:1")
            lines.append(f"run tc filter add dev n3 parent 1: protocol ip prio 4 {m} action ok flowid 1:1")
        lines.append('echo "HIER_SUMMARY ok fail=$FAIL"')
        out = self._sh("\n".join(lines) + "\n")
        if "HIER_SUMMARY ok fail=0" not in out:
            raise RuntimeError("frozen tree not built:\n" + out[-2000:])
        state = dict(link_mbps=link_mbps, tc_rate=rate, ips=self.ips, rates={ip: None for ip in self.all})
        os.makedirs(os.path.dirname(CONF), exist_ok=True)
        json.dump(state, open(CONF, "w"), indent=1)
        return state

    def _idx(self, ip):
        return self.all.index(ip) + 1

    def set_rates(self, ue_ip, cir, cbs, pir, pbs):
        """PCF action: RFC 2698 trTCM for one UE — CIR, PIR in Mbps (payload), CBS, PBS in bytes. In place."""
        if pir < cir:
            raise ValueError("PIR must be >= CIR (RFC 2698)")
        n = self._idx(ue_ip)
        out = self._sh("set -e\n" + self._police(pir, pbs, "drop/continue", IDX_PIR + n, "change") + "\n"
                       + self._police(cir, cbs, "continue/pipe", IDX_CIR + n, "change") + "\necho SET_OK\n")
        if "SET_OK" not in out:
            raise RuntimeError(f"set_rates failed for {ue_ip}: {out[-500:]}")
        st = json.load(open(CONF)) if os.path.exists(CONF) else {"rates": {}}
        st.setdefault("rates", {})[ue_ip] = dict(cir_mbps=cir, cbs_bytes=cbs, pir_mbps=pir, pbs_bytes=pbs)
        json.dump(st, open(CONF, "w"), indent=1)
        return st["rates"][ue_ip]

    def clear_rates(self, ue_ip):
        return self.set_rates(ue_ip, LINE_RATE, 1_000_000, LINE_RATE, 1_000_000)

    def show_actions(self):
        return self._sh("tc -s actions show action police\n")

    def counters(self):
        """per UE, cumulative packets: offered (at the N3 root), red (PIR policer drops), excess (CIR policer exceed), green."""
        o = self._sh("tc -s filter show dev n3 parent 1:\n")
        res, pref, ip = {}, None, None
        for line in o.splitlines():
            m = re.match(r"filter protocol ip pref (\d+)", line)
            if m:
                pref = int(m.group(1))
            m = re.search(r"match ([0-9a-f]{8})/ffffffff at 60", line)
            if m:
                ip = ".".join(str(int(m.group(1)[i:i + 2], 16)) for i in range(0, 8, 2))
            m = re.search(r"Sent (\d+) bytes (\d+) pkt \(dropped (\d+), overlimits (\d+)", line)
            if m and ip:
                b, p, d, ov = map(int, m.groups())
                x = res.setdefault(ip, {})
                if pref == 1:
                    x["offered_pkts"] = p
                elif pref == 2:
                    x["red_pkts"] = d
                elif pref == 3:
                    x["excess_pkts"] = ov; x["cir_seen_pkts"] = p
        for x in res.values():
            if "cir_seen_pkts" in x:
                x["green_pkts"] = x["cir_seen_pkts"] - x.get("excess_pkts", 0)
        return res


def apply_default(link_mbps=None):
    st = json.load(open(CONF)) if os.path.exists(CONF) else {}
    fp = FrozenPipeline.attach(ips=st.get("ips"))
    return fp.apply(link_mbps or st.get("link_mbps", 60.0))


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "show":
        st = json.load(open(CONF)) if os.path.exists(CONF) else {}
        fp = FrozenPipeline.attach(ips=st.get("ips"))
        print(json.dumps(fp.counters(), indent=1)); print(fp.show_actions()[:3000])
    elif a[0] == "apply":
        print(apply_default(float(a[1]) if len(a) > 1 else None))
    elif a[0] == "set":
        st = json.load(open(CONF))
        fp = FrozenPipeline.attach(ips=st["ips"])
        print(fp.set_rates(a[1], float(a[2]), float(a[3]), float(a[4]), float(a[5])))
    elif a[0] == "clear":
        st = json.load(open(CONF))
        print(FrozenPipeline.attach(ips=st["ips"]).clear_rates(a[1]))
