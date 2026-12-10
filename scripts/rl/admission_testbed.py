#!/usr/bin/env python3
"""
admission_testbed.py — the admission stage on the real UPF, in its kernel data path, settable live.

Downlink packets reach the UPF process through the `ogstun` TUN device's EGRESS (kernel routes the UE subnet to
ogstun, the UPF reads from it), so a tc tree on ogstun inside the UPF pod runs BEFORE the QER and before the N3
queue. Per best-effort UE it implements:

  police : u32 match on the UE's IP  ->  action police rate R burst B [pkts_rate P pkts_burst Q] conform-exceed drop
           (a token bucket in bytes, optionally a second one in packets; excess dropped at the gate)
  shape  : an HTB class rate = ceil = R, burst = B, with a pfifo of S packets as the shaper FIFO
           (a token bucket whose excess WAITS and is released as tokens arrive; the FIFO overflow is dropped)

Everything else (voice, gaming, unmatched) goes through an unshaped class with today's 500-packet FIFO. Rates and
depths are given in APP-layer Mbps / seconds and converted for tc, which counts the 540-byte IP packet (512-byte
payload + 28) on ogstun. The stage is changed live with `apply()` (classes are changed in place where possible).

    from admission_testbed import OgstunAdmission
    adm = OgstunAdmission(upf_pod)
    adm.apply({ip: dict(mode="shape", rate_mbps=7.9, depth_s=0.05, shaper_s=1.0)}, ...)
    adm.stats()   -> per UE: sent / dropped packets at the stage
    adm.clear()
"""
import re, sys, os, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import testbed_eval as t

IP_PER_APP = 540.0 / 512.0       # bytes on ogstun per byte of iperf/UDP payload (IP + UDP headers)
PKT_BYTES = 540


def _classid(j):
    return f"1:{0x10 + j:x}"


class OgstunAdmission:
    def __init__(self, upf):
        self.upf = upf
        self.cfg = {}

    def _sh(self, cmds, timeout=120):
        script = "; ".join(cmds)
        return t.sh(f"kubectl exec -n {t.NS} {self.upf} -c upf -- sh -c \"{script}\"", timeout=timeout)

    def clear(self):
        self._sh(["tc qdisc del dev ogstun root 2>/dev/null; true"])
        self.cfg = {}

    def apply(self, flows: dict):
        """flows: {ue_ip: dict(mode='police'|'shape', rate_mbps, depth_s, shaper_s=1.0, pps=None, pps_burst=None)}.
        Rebuilds the tree (cheap, < 100 ms of commands) unless only rates/depths changed on existing shape classes,
        in which case `tc class change` is used so queued packets are kept."""
        same_shape = self.cfg and set(self.cfg) == set(flows) and all(
            self.cfg[ip]["mode"] == f["mode"] == "shape" for ip, f in flows.items())
        cmds = []
        if same_shape:
            for j, (ip, f) in enumerate(sorted(flows.items())):
                r = f["rate_mbps"] * IP_PER_APP
                b = max(1600, int(f["depth_s"] * r * 1e6 / 8))
                cmds.append(f"tc class change dev ogstun parent 1: classid {_classid(j)} htb rate {int(r * 1000)}kbit ceil {int(r * 1000)}kbit burst {b} cburst {b}")
        else:
            cmds += ["tc qdisc del dev ogstun root 2>/dev/null",
                     "tc qdisc add dev ogstun root handle 1: htb default 1",
                     "tc class add dev ogstun parent 1: classid 1:1 htb rate 10gbit ceil 10gbit quantum 60000",
                     "tc qdisc add dev ogstun parent 1:1 handle 10: pfifo limit 500"]
            for j, (ip, f) in enumerate(sorted(flows.items())):
                r = f["rate_mbps"] * IP_PER_APP
                b = max(1600, int(f["depth_s"] * r * 1e6 / 8))
                if f["mode"] == "shape":
                    S = max(10, int(f.get("shaper_s", 1.0) * r * 1e6 / 8 / PKT_BYTES))
                    cmds.append(f"tc class add dev ogstun parent 1: classid {_classid(j)} htb rate {int(r * 1000)}kbit ceil {int(r * 1000)}kbit burst {b} cburst {b}")
                    cmds.append(f"tc qdisc add dev ogstun parent {_classid(j)} handle {0x10 + j:x}: pfifo limit {S}")
                    cmds.append(f"tc filter add dev ogstun parent 1: protocol ip prio 1 u32 match ip dst {ip}/32 flowid {_classid(j)}")
                else:
                    # bytes bucket, then (optionally) a packets bucket: a packet must conform to both.
                    # (tc allows either rate or pkts_rate per police action, so two actions are chained: drop/pipe.)
                    if f.get("pps"):
                        pb = int(f.get("pps_burst") or max(1, f["pps"] * f["depth_s"]))
                        cmds.append(f"tc filter add dev ogstun parent 1: protocol ip prio 1 u32 match ip dst {ip}/32 "
                                    f"action police rate {int(r * 1000)}kbit burst {b} conform-exceed drop/pipe "
                                    f"action police pkts_rate {int(f['pps'])} pkts_burst {pb} conform-exceed drop flowid 1:1")
                    else:
                        cmds.append(f"tc filter add dev ogstun parent 1: protocol ip prio 1 u32 match ip dst {ip}/32 "
                                    f"action police rate {int(r * 1000)}kbit burst {b} conform-exceed drop flowid 1:1")
        cmds.append("tc -s class show dev ogstun | grep -c 'class htb'")
        rc, o, e = self._sh(cmds)
        n = int(o.strip().splitlines()[-1]) if o.strip() else 0
        want = 1 + sum(1 for f in flows.values() if f["mode"] == "shape")
        if n < want:
            raise RuntimeError(f"ogstun admission not applied: {n} htb classes, wanted {want}. {e.strip()[-300:]}")
        self.cfg = {ip: dict(f) for ip, f in flows.items()}
        return dict(classes=n, flows=len(flows))

    def stats(self):
        """-> {ip: dict(sent_pkts, dropped_pkts)} from the shaper leaf (shape) or the police action (police)."""
        rc, o, e = self._sh(["tc -s class show dev ogstun", "echo ===FILTERS===", "tc -s filter show dev ogstun parent 1:"])
        out = {}
        order = sorted(self.cfg)
        cls_part, _, flt_part = o.partition("===FILTERS===")
        # shape: per-class stats
        for m in re.finditer(r"class htb 1:([0-9a-f]+) .*?Sent (\d+) bytes (\d+) pkt \(dropped (\d+)", cls_part, re.S):
            cid = int(m.group(1), 16) - 0x10
            if 0 <= cid < len(order) and self.cfg[order[cid]]["mode"] == "shape":
                out[order[cid]] = dict(sent_pkts=int(m.group(3)), dropped_pkts=int(m.group(4)))
        # police: per-filter action stats; the bytes bucket is action 1, the packets bucket action 2
        cur, order_n = None, 0
        for line in flt_part.splitlines():
            mm = re.search(r"match ([0-9a-f]{8})/ffffffff at 16", line)
            if mm:
                cur = ".".join(str(int(mm.group(1)[i:i + 2], 16)) for i in range(0, 8, 2))
                order_n = 0
            mm = re.search(r"Sent (\d+) bytes (\d+) pkt \(dropped (\d+)", line)
            if mm and cur:
                order_n += 1
                d = out.setdefault(cur, dict(sent_pkts=0, dropped_pkts=0, dropped_bytes_bucket=0, dropped_pkts_bucket=0))
                if order_n == 1:
                    d["sent_pkts"] = int(mm.group(2)); d["dropped_pkts"] = int(mm.group(3)); d["dropped_bytes_bucket"] = int(mm.group(3))
                else:
                    d["dropped_pkts_bucket"] = int(mm.group(3)); d["dropped_pkts"] += int(mm.group(3))
        return out


WIRE_PER_APP = 590.0 / 512.0     # bytes on n3 per byte of payload (Ethernet + IP + UDP + GTP-U + IP + UDP)
WIRE_PKT_BYTES = 590
YELLOW_CLASSID, YELLOW_HANDLE = "2:4", "24"
YELLOW_QUANTUM = 2               # bytes per DRR round vs 1514 for the classes (~1e-3, as admission.YELLOW_WEIGHT): served only when the others are empty


class N3Colour:
    """The three-colour admission stage ON THE N3 QUEUE, with stock tc, live on top of the rr3 tree
    (testbed_eval.set_tc queue='rr3'): the hardware form of admission.AdmissionConfig(gate='lowprio').

        drr 2: (rr3's round robin across classes)
          class 2:1 voice / 2:2 gaming / 2:3 best-effort   (untouched)
          class 2:4 YELLOW  quantum 64 B  -> pfifo limit S        (new: strict lowest priority, work-conserving)
        filters at parent 2:, per best-effort UE (u32 on the inner IP at GTP-U offset 60):
          prio 2: action police rate R burst B conform-exceed continue/pipe  flowid 2:3   (GREEN tier)
          prio 3:                                                             flowid 2:4   (the excess: YELLOW)

    A packet inside the bucket goes to best-effort's round-robin queue as before; a packet that exceeds it
    `continue`s to the next filter and lands in 2:4, which DRR visits every round but credits only 64 bytes,
    so it sends only while voice, gaming and green best-effort have nothing queued. S is the yellow FIFO:
    shaper_s seconds at R for excess='shape', 4 packets for excess='police'. Rates in APP Mbps (tc counts
    the 590-byte frame on n3). Nothing here rebuilds rr3; clear() removes only what apply() added."""

    def __init__(self, upf):
        self.upf = upf
        self.cfg = None

    def _sh(self, cmds, timeout=120):
        return t.sh(f"kubectl exec -n {t.NS} {self.upf} -c upf -- sh -c \"{'; '.join(cmds)}\"", timeout=timeout)

    def clear(self):
        self._sh(["tc filter del dev n3 parent 2: prio 2 2>/dev/null", "tc filter del dev n3 parent 2: prio 3 2>/dev/null",
                  f"tc class del dev n3 classid {YELLOW_CLASSID} 2>/dev/null", "true"])
        self.cfg = None

    def apply(self, ips, rate_mbps, depth_s, excess="shape", shaper_s=1.0):
        """Per best-effort UE: green rate `rate_mbps` (app Mbps), bucket `depth_s` seconds at it, and the yellow
        queue of shaper_s seconds (shape) or 4 packets (police). Re-applying changes rate/depth in place (filters
        are replaced) and keeps the yellow FIFO unless its size changes."""
        r = rate_mbps * WIRE_PER_APP
        burst = max(1600, int(depth_s * r * 1e6 / 8))
        S = max(4, int(shaper_s * r * 1e6 / 8 / WIRE_PKT_BYTES)) if excess == "shape" else 4
        cmds = ["tc filter del dev n3 parent 2: prio 2 2>/dev/null", "tc filter del dev n3 parent 2: prio 3 2>/dev/null"]
        if self.cfg is None or self.cfg["S"] != S:
            cmds += [f"tc class del dev n3 classid {YELLOW_CLASSID} 2>/dev/null",
                     f"tc class add dev n3 parent 2: classid {YELLOW_CLASSID} drr quantum {YELLOW_QUANTUM}",
                     f"tc qdisc add dev n3 parent {YELLOW_CLASSID} handle {YELLOW_HANDLE}: pfifo limit {S}"]
        for ip in ips:
            cmds.append(f"tc filter add dev n3 parent 2: protocol ip prio 2 u32 match u32 {t._ip_hex(ip)} 0xffffffff at 60 "
                        f"action police rate {int(r * 1000)}kbit burst {burst} conform-exceed continue/pipe flowid 2:3")
            cmds.append(f"tc filter add dev n3 parent 2: protocol ip prio 3 u32 match u32 {t._ip_hex(ip)} 0xffffffff at 60 "
                        f"flowid {YELLOW_CLASSID}")
        # no $(...) here: the local shell would expand it before kubectl exec
        cmds += ["echo N3C", "tc filter show dev n3 parent 2: | grep -c police", "tc class show dev n3 | grep -c 'class drr 2:4'"]
        rc, o, e = self._sh(cmds)
        m = re.search(r"N3C\s+(\d+)\s+(\d+)", o)
        if not m or int(m.group(1)) < len(ips) or int(m.group(2)) < 1:
            raise RuntimeError(f"n3 colour stage not applied: {o.strip()[-200:]} {e.strip()[-300:]}")
        self.cfg = dict(ips=list(ips), rate_mbps=rate_mbps, depth_s=depth_s, excess=excess, shaper_s=shaper_s, S=S,
                        rate_wire_mbps=r, burst_bytes=burst)
        return dict(self.cfg)

    def stats(self):
        """-> dict(green={ip: sent/dropped at the policer (dropped = sent on to yellow)}, yellow=dict(sent_pkts,
        dropped_pkts, backlog_pkts) of the yellow queue)."""
        rc, o, e = self._sh(["tc -s filter show dev n3 parent 2: prio 2", "echo ===Y===",
                             f"tc -s class show dev n3 classid {YELLOW_CLASSID}", "tc -s qdisc show dev n3 | grep -A2 'pfifo 24:'"])
        flt, _, ypart = o.partition("===Y===")
        green, cur = {}, None
        for line in flt.splitlines():
            mm = re.search(r"match ([0-9a-f]{8})/ffffffff at 60", line)
            if mm:
                cur = ".".join(str(int(mm.group(1)[i:i + 2], 16)) for i in range(0, 8, 2))
            mm = re.search(r"Sent (\d+) bytes (\d+) pkt \(dropped (\d+), overlimits (\d+)", line)
            if mm and cur:
                green[cur] = dict(sent_pkts=int(mm.group(2)), exceed_pkts=int(mm.group(4)))
                cur = None
        ym = re.search(r"class drr 2:4.*?Sent (\d+) bytes (\d+) pkt \(dropped (\d+)", ypart, re.S)
        yq = re.search(r"pfifo 24:.*?Sent (\d+) bytes (\d+) pkt \(dropped (\d+).*?backlog (\d+)b (\d+)p", ypart, re.S)
        yellow = dict(sent_pkts=int(ym.group(2)) if ym else 0, dropped_pkts=int(yq.group(3)) if yq else (int(ym.group(3)) if ym else 0),
                      backlog_pkts=int(yq.group(5)) if yq else 0)
        return dict(green=green, yellow=yellow)


ADM_CONF_HOST = "/home/g6/Aly/open5gs-pcf-adm/runtime/adm.conf"   # hostPath -> /open5gs/adm/adm.conf in the v17 overlay
BE_MBR_DEFAULT_MBPS = 40.0                                          # the best-effort QER's provisioned MBR (restored by clear)


class UpfAdmission:
    """The admission stage INSIDE the UPF (the v17 patch, open5gs-pcf-adm): adm.conf lines are picked up live
    (<= 10 Hz) by adm_ctl_poll and re-parametrise the best-effort QER's own downlink bucket:

        ue=<ip> mode=police|shape rate_mbps=<app Mbps> depth_s=<s> [shaper_s=<s>] [pps=<pkt/s> pps_depth=<pkts>] [gate=0|1]

    police: excess dropped at the QER; shape: excess held in a per-QER FIFO (shaper_s at rate) drained by a 2 ms
    timer through the normal PDR path; pps: a second bucket in packets (multi-resource); gate=0 makes the QER's
    3-colour logic see `congestion` (the yellow tier closes). The UPF converts app Mbps to IP bytes itself.
    stats(): cumulative per-QER counters from the UPF log ([ADM][STAT], every 5 s) — pass/drop/pktdrop/held/
    released/shaper_drop — keyed by SEID; use deltas between two calls."""

    def __init__(self, upf, conf=ADM_CONF_HOST, ue=None):
        self.upf, self.conf = upf, conf
        self.ue = ue or t.pod(label="app=ueransim,component=ue")
        self.cfg = {}

    def _poke(self, ips):
        """adm_ctl_poll runs in the downlink packet path, so a quiet UPF never re-reads adm.conf: send a few
        echo requests from each UE to PC2 so the replies traverse the UPF downlink."""
        cmd = "; ".join(f"ping -c 3 -i 0.2 -W 1 -I {ip} {t.SRV_IP} >/dev/null 2>&1" for ip in ips) + "; true"
        t.sh(f"kubectl exec -n {t.NS} {self.ue} -c ue -- sh -c '{cmd}'", timeout=60)

    def _write(self, lines):
        with open(self.conf, "w") as f:
            f.write("# written by admission_testbed.UpfAdmission\n" + "\n".join(lines) + "\n")

    QFI_CACHE = "/home/g6/Aly/open5gs-pcf-adm/runtime/nongbr_qfis.json"

    def nongbr_qfis(self, refresh=False):
        """The best-effort QFIs of a session: the default bearer (id 1, GBR 0) and the dedicated non-GBR bearer, whose
        [QER][CREATE] carries GBR 0 or the 10 Gbps sentinel and is neither voice (64 kbps GBR) nor gaming (10 Mbps GBR).
        QFI numbering is per session and changes every bounce.

        GOTCHA (found 2026-09-23, two layers). (1) kubectl's container log ring is finite; on a UPF pod that has
        been running for hours the [QER][CREATE] lines from session establishment rotate out, and this used to
        fall back to {1} silently -- under-covering the dedicated bearer and making the stage look far more
        aggressive than it is (best-effort crushed to a few % instead of the modelled ~40%, because most measured
        traffic rides the dedicated bearer that was never matched at all). (2) The ring rotates within MINUTES
        under sustained load (not hours), not just across a long-lived pod -- so re-deriving from logs before
        every apply() is not enough either: a multi-case campaign can go stale mid-run. Fix: derive ONCE right
        after a bounce and CACHE it to disk (`QFI_CACHE`, a hostPath both PC1 and the campaign process can read),
        reused for the rest of the session; pass refresh=True (or delete the cache file) right after a fresh
        bounce to force a re-derivation. A cache miss with nothing derivable still fails loudly instead of
        guessing (see the RuntimeError below) -- it must never silently fall back to {1}."""
        if not refresh and os.path.exists(self.QFI_CACHE):
            import json
            try:
                cached = json.load(open(self.QFI_CACHE))
                if cached.get("upf") == self.upf and len(cached.get("qfis", [])) >= 2:
                    return cached["qfis"]
            except Exception:
                pass
        rc, o, e = t.sh(f"kubectl logs -n {t.NS} {self.upf} -c upf | grep -F '[QER][CREATE]'", timeout=60)
        qfis = {1}
        for m in re.finditer(r"id=(\d+) QFI=(\d+) MBR\(UL/DL\)=\((\d+)/(\d+)\) GBR\(UL/DL\)=\((\d+)/(\d+)\)", o):
            qfi, gbr_dl = int(m.group(2)), int(m.group(6))
            if gbr_dl == 0 or gbr_dl >= 1_000_000_000:
                qfis.add(qfi)
        if len(qfis) < 2:
            raise RuntimeError(
                "nongbr_qfis(): no dedicated non-GBR [QER][CREATE] line found in the UPF's retained log "
                "(0 [QER][CREATE] lines total = the ring has rotated past session establishment, or it never "
                "rotated in because this is stale from before a bounce). Applying an admission bucket now would "
                "only cover the default bearer (QFI 1) and silently under-throttle or mis-measure best-effort "
                "traffic riding the dedicated bearer. Do a fresh gNB-then-UE bounce and call "
                "nongbr_qfis(refresh=True) immediately after, before any load runs (see "
                "throttle-binding-requires-clean-bounce).")
        out = sorted(qfis)
        import json
        os.makedirs(os.path.dirname(self.QFI_CACHE), exist_ok=True)
        json.dump(dict(upf=self.upf, qfis=out, cached_at=time.time()), open(self.QFI_CACHE, "w"))
        return out

    def apply(self, flows: dict, wait_s=1.5, qfis=None):
        """flows: {ue_ip: dict(mode='police'|'shape', rate_mbps, depth_s, shaper_s=1.0, pps=None, pps_depth=None, gate=1)}.
        One adm.conf line per (UE, best-effort QFI): the default bearer carries the generator's flows (port 7000+), the
        dedicated non-GBR bearer carries iperf's (6000+); both are the UE's best-effort traffic."""
        qfis = qfis or self.nongbr_qfis()
        lines = []
        for ip, f in sorted(flows.items()):
            for q in qfis:
                ln = (f"ue={ip} qfi={q} mode={f['mode']} rate_mbps={f['rate_mbps']:.3f} depth_s={f['depth_s']:.4f} "
                      f"shaper_s={f.get('shaper_s', 1.0):.3f} gate={int(f.get('gate', 1))}")
                if f.get("pps"):
                    ln += f" pps={float(f['pps']):.0f}" + (f" pps_depth={float(f['pps_depth']):.0f}" if f.get("pps_depth") else "")
                lines.append(ln)
        self._write(lines)
        self._poke(list(flows))
        time.sleep(wait_s)
        rc, o, e = t.sh(f"kubectl logs -n {t.NS} {self.upf} -c upf --since=20s | grep -F '[ADM] ue='", timeout=60)
        seen = {m.group(1) for m in re.finditer(r"\[ADM\] ue=(\S+) qfi", o)}
        missing = [ip for ip in flows if ip not in seen]
        if missing:
            raise RuntimeError(f"UPF did not apply adm.conf for {missing}: {o.strip()[-300:]} {e.strip()[-200:]}")
        self.cfg = {ip: dict(f) for ip, f in flows.items()}
        return dict(applied=sorted(seen), qfis=qfis, lines=lines)

    def clear(self, ips=None):
        """Back to the QER's provisioned bucket: police at the BE MBR with the UPF's 1.2 s depth, gate open."""
        ips = list(ips or self.cfg)
        if ips:
            self._write([f"ue={ip} qfi={q} mode=police rate_mbps={BE_MBR_DEFAULT_MBPS:.1f} depth_s=1.2 gate=1" for ip in ips for q in self.nongbr_qfis()])
            self._poke(ips)
            time.sleep(0.5)
        self.cfg = {}

    def stats(self, since="120s"):
        """-> {seid: dict(qfi, mode, pass, drop, pktdrop, held, released, shaper_drop, backlog)} from the LAST [ADM][STAT]
        line per SEID/QFI in the window."""
        rc, o, e = t.sh(f"kubectl logs -n {t.NS} {self.upf} -c upf --since={since} | grep -F '[ADM][STAT]'", timeout=60)
        out = {}
        for m in re.finditer(r"seid=(\d+) qfi=(\d+) mode=(\d+) pass=(\d+) drop=(\d+) pktdrop=(\d+) held=(\d+) released=(\d+) shaper_drop=(\d+) backlog=(\d+)", o):
            out[f"{m.group(1)}/{m.group(2)}"] = dict(qfi=int(m.group(2)), mode=int(m.group(3)), pass_pkts=int(m.group(4)), drop=int(m.group(5)),
                                                    pktdrop=int(m.group(6)), held=int(m.group(7)), released=int(m.group(8)),
                                                    shaper_drop=int(m.group(9)), backlog_bytes=int(m.group(10)))
        return out

    @staticmethod
    def delta(before: dict, after: dict) -> dict:
        """Per-QER counter deltas (only QERs present after), summed into sent/dropped for the police-style summary."""
        out = {}
        for k, a in after.items():
            b = before.get(k, {})
            d = {f: a[f] - b.get(f, 0) for f in ("pass_pkts", "drop", "pktdrop", "held", "released", "shaper_drop")}
            d["qfi"], d["mode"] = a["qfi"], a["mode"]
            d["sent_pkts"] = d["pass_pkts"] + d["released"]
            d["dropped_pkts"] = d["drop"] + d["pktdrop"] + d["shaper_drop"]
            out[k] = d
        return out


if __name__ == "__main__":
    upf = t.pod(label="nf=upf2") or t.pod(name_sub="upf2")
    a = OgstunAdmission(upf)
    print(a.apply({"10.42.0.6": dict(mode="shape", rate_mbps=7.9, depth_s=0.05), "10.42.0.5": dict(mode="police", rate_mbps=7.9, depth_s=0.05, pps=2000)}))
    print(a.stats())
    a.clear()
    print("cleared")
