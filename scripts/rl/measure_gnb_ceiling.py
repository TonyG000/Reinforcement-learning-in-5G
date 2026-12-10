#!/usr/bin/env python3
"""
measure_gnb_ceiling.py — TESTBED characterisation: how much downlink can the emulated
radio (UERANSIM gNB + UE) actually carry?  Plan item B5, prerequisite of the stress campaign.

The UPF's N3 shaper is opened wide (2000 Mbit, so it is NOT the bottleneck) and all-best-effort
UDP downlink is offered from N UEs (--counts, default 5 10 20 30) at --rate per UE, kept under
the 25 Mbps best-effort MBR so the UPF's rate limiter passes everything.  Per point, --reps runs
of --dur s.  Recorded per run:

  * delivered goodput per UE at the UE (sum = aggregate), loss, Jain's fairness across UEs
  * what the UPF actually sent on N3 (tc counters; the shaper must show 0 drops)
  * CPU used by the gNB, UE and UPF containers (cgroup v2 cpu.stat, cores averaged over the run)
  * UDP socket error counters of all three pods (RcvbufErrors, SndbufErrors, InErrors)

Where aggregate goodput stops growing with N, or a pod's RcvbufErrors start climbing, is the
ceiling; the CPU and error columns say WHICH component hit it.  Everything after this must keep
the N3 tc rate below that ceiling, or the UPF queue we control is no longer the bottleneck.

    python3 scripts/rl/measure_gnb_ceiling.py                    # 5 10 20 30 UEs, 2 reps x 30 s
    python3 scripts/rl/measure_gnb_ceiling.py --counts 10 20 --reps 3 --dur 40

Writes sla_compare_rr3/gnb_ceiling/gnb_ceiling.json and figures/rr3/fig7_gnb_ceiling_{light,dark}.png.
Leaves the 2000 Mbit shaper in place: every experiment applies its own tc before running.
"""
import argparse, json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import numpy as np
import testbed_eval as t

ENCAP = 512.0 / 576.0
PODS = {"gnb": ("app=ueransim,component=gnb", "gnb"), "ue": ("app=ueransim,component=ue", "ue")}


def cpu_usec(pod, container):
    rc, o, e = t.sh(f"kubectl exec -n {t.NS} {pod} -c {container} -- cat /sys/fs/cgroup/cpu.stat", timeout=30)
    m = re.search(r"usage_usec (\d+)", o)
    return int(m.group(1)) if m else None


def udp_counters(pod, container):
    rc, o, e = t.sh(f"kubectl exec -n {t.NS} {pod} -c {container} -- cat /proc/net/snmp", timeout=30)
    lines = [l for l in o.splitlines() if l.startswith("Udp:")]
    if len(lines) < 2:
        return {}
    return dict(zip(lines[0].split()[1:], map(int, lines[1].split()[1:])))


def link_counters(pod, container):
    """Per-interface packet and drop counters (`ip -s link`) -> {"<if>_rx_pkts", "<if>_rx_dropped",
    "<if>_tx_pkts", "<if>_tx_dropped"}. In the UPF pod: eth0 = N6 ingress from the servers,
    ogstun = the TUN device the UPF process reads (TX dropped = the process did not keep up),
    n3 = what left toward the gNB."""
    rc, o, e = t.sh(f"kubectl exec -n {t.NS} {pod} -c {container} -- ip -s link", timeout=30)
    out, name, lines = {}, None, o.splitlines()
    for i, l in enumerate(lines):
        m = re.match(r"\d+: ([^:@]+)", l)
        if m:
            name = m.group(1)
        if name and i + 1 < len(lines):
            f = lines[i + 1].split()
            if l.strip().startswith("RX:") and len(f) >= 4:
                out[f"{name}_rx_pkts"], out[f"{name}_rx_dropped"] = int(f[1]), int(f[3])
            elif l.strip().startswith("TX:") and len(f) >= 4:
                out[f"{name}_tx_pkts"], out[f"{name}_tx_dropped"] = int(f[1]), int(f[3])
    return out


def snapshot(pods):
    return {name: dict(cpu=cpu_usec(p, c), udp=udp_counters(p, c), links=link_counters(p, c)) for name, (p, c) in pods.items()}


def delta(a, b, dur):
    out = {}
    for name in a:
        cpu = (b[name]["cpu"] - a[name]["cpu"]) / 1e6 / dur if a[name]["cpu"] is not None else float("nan")
        udp = {k: b[name]["udp"].get(k, 0) - a[name]["udp"].get(k, 0) for k in ("InDatagrams", "InErrors", "RcvbufErrors", "SndbufErrors")}
        links = {k: b[name]["links"].get(k, 0) - a[name]["links"].get(k, 0) for k in a[name]["links"]}
        out[name] = dict(cpu_cores=cpu, **{f"udp_{k}": v for k, v in udp.items()}, **{f"link_{k}": v for k, v in links.items()})
    return out


def upf_packets(d):
    """Packet accounting through the UPF for one run: arrived on N6 (eth0), forwarded to N3, dropped at the TUN."""
    u = d.get("upf", {})
    return dict(arrived_n6=u.get("link_eth0_rx_pkts", 0), forwarded_n3=u.get("link_n3_tx_pkts", 0),
                dropped_tun=u.get("link_ogstun_tx_dropped", 0), n6_rx_dropped=u.get("link_eth0_rx_dropped", 0))


def jain(xs):
    xs = np.asarray(xs, dtype=float)
    return float(xs.sum() ** 2 / (len(xs) * (xs ** 2).sum())) if len(xs) and (xs ** 2).sum() > 0 else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--counts", type=int, nargs="+", default=[5, 10, 20, 30])
    ap.add_argument("--rate", default="22M", help="per-UE offered rate; keep under the 25M best-effort MBR")
    ap.add_argument("--dur", type=int, default=30)
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--tc", default="2000mbit", help="N3 shaper rate: wide open so the UPF is not the bottleneck")
    ap.add_argument("--out", default=os.path.join(ROOT, "sla_compare_rr3", "gnb_ceiling"))
    a = ap.parse_args()

    ue = t.pod(label="app=ueransim,component=ue")
    gnb = t.pod(label="app=ueransim,component=gnb")
    upf = t.pod(label="nf=upf2") or t.pod(name_sub="upf2")
    rls = t.pod(name_sub="rl-policy-server")
    pods = {"gnb": (gnb, "gnb"), "ue": (ue, "ue"), "upf": (upf, "upf")}
    tuns = t.discover_tunnels(ue)
    print(f"ue={ue} gnb={gnb} upf={upf} working tunnels={len(tuns)}")
    counts = [n for n in a.counts if n <= len(tuns)]
    if counts != a.counts:
        print(f"[WARN] only {len(tuns)} tunnels work; running counts {counts}")
    print("policy server:", t.set_server_mode(rls, "static"))
    print("tc:", t.set_tc(upf, a.tc, [], queue="strict2"))
    rate_mbps = t._one_rate_mbps(a.rate)
    t._clean_iperf(ue)

    runs = []
    for n in counts:
        for rep in range(a.reps):
            tuns_n = tuns[:n]
            before = snapshot(pods)
            t0 = time.time()
            flows, rtt, tcd, out, err = t.run_one(ue, upf, 0, 0, n, "120K", "12M", a.rate, a.dur, tuns_n)
            elapsed = time.time() - t0
            after = snapshot(pods)
            if not flows:
                print(f"  N={n} rep={rep}: NO FLOWS (timeout or error) -> discarded. stderr: {err[-300:]}")
                continue
            per_ue = [(idx, thr, loss) for cls, idx, thr, loss in flows if cls == "nongbr"]
            thr = [x[1] for x in per_ue]
            loss = [x[2] for x in per_ue]
            d = delta(before, after, a.dur)
            sent_mbps = tcd.get("sent_bytes", 0) * 8 / a.dur / 1e6
            up = upf_packets(d)
            rec = dict(n=n, rep=rep, offered_mbps=n * rate_mbps, delivered_mbps=float(sum(thr)),
                       per_ue_mbps=thr, per_ue_loss_pct=loss, loss_pct_mean=float(np.mean(loss)),
                       jain=jain(thr), upf_sent_mbps_wire=sent_mbps, upf_sent_mbps_payload=sent_mbps * ENCAP,
                       upf_tc_dropped_pkts=tcd.get("dropped_pkts", 0), elapsed_s=elapsed, dur_s=a.dur,
                       flows_reported=len(per_ue), upf_packets=up, forwarded_pps=up["forwarded_n3"] / a.dur,
                       **{f"{k}_{m}": v for k, dd in d.items() for m, v in dd.items()})
            runs.append(rec)
            print(f"  N={n:2d} rep={rep}: offered {rec['offered_mbps']:6.1f}  delivered {rec['delivered_mbps']:6.1f} Mbps  "
                  f"loss {rec['loss_pct_mean']:5.1f}%  jain {rec['jain']:.3f} | UPF sent {sent_mbps * ENCAP:6.1f} tc-drop {rec['upf_tc_dropped_pkts']} | "
                  f"UPF pkts in {up['arrived_n6']} fwd {up['forwarded_n3']} tun-drop {up['dropped_tun']} | "
                  f"cores gnb {d['gnb']['cpu_cores']:.2f} ue {d['ue']['cpu_cores']:.2f} upf {d['upf']['cpu_cores']:.2f} | "
                  f"rcvbuf gnb {d['gnb']['udp_RcvbufErrors']} ue {d['ue']['udp_RcvbufErrors']} sndbuf upf {d['upf']['udp_SndbufErrors']}")

    os.makedirs(a.out, exist_ok=True)
    summary = {}
    for n in counts:
        rs = [r for r in runs if r["n"] == n]
        if not rs:
            continue
        agg = lambda k: float(np.mean([r[k] for r in rs]))
        summary[n] = dict(reps=len(rs), offered_mbps=n * rate_mbps, delivered_mbps=agg("delivered_mbps"),
                          delivered_ci95=t.ci([r["delivered_mbps"] for r in rs])[1] if hasattr(t, "ci") else float("nan"),
                          loss_pct=agg("loss_pct_mean"), jain=agg("jain"), upf_sent_mbps_payload=agg("upf_sent_mbps_payload"),
                          upf_tc_dropped_pkts=agg("upf_tc_dropped_pkts"),
                          upf_packets={k: float(np.mean([r["upf_packets"][k] for r in rs])) for k in rs[0]["upf_packets"]},
                          forwarded_pps=agg("forwarded_pps"),
                          cores=dict(gnb=agg("gnb_cpu_cores"), ue=agg("ue_cpu_cores"), upf=agg("upf_cpu_cores")),
                          rcvbuf_errors=dict(gnb=agg("gnb_udp_RcvbufErrors"), ue=agg("ue_udp_RcvbufErrors")),
                          sndbuf_errors=dict(gnb=agg("gnb_udp_SndbufErrors"), ue=agg("ue_udp_SndbufErrors"), upf=agg("upf_udp_SndbufErrors")),
                          in_errors=dict(gnb=agg("gnb_udp_InErrors"), ue=agg("ue_udp_InErrors"), upf=agg("upf_udp_InErrors")))
    result = dict(rate_per_ue=a.rate, dur_s=a.dur, reps=a.reps, tc=a.tc, working_tunnels=len(tuns),
                  sysctl_note="host net.core.wmem_default raised to 8 MB (UPF fix); rmem_default at kernel default 212992",
                  runs=runs, summary=summary, timestamp_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    with open(os.path.join(a.out, "gnb_ceiling.json"), "w") as f:
        json.dump(result, f, indent=1)
    print("\n N   offered  delivered  loss%   jain  UPF-sent  fwd kpps  UPF in/fwd/tun-drop (k pkts)  cores gnb/ue/upf   rcvbuf gnb/ue")
    for n, s_ in summary.items():
        up = s_["upf_packets"]
        print(f"{n:2d}  {s_['offered_mbps']:7.1f}  {s_['delivered_mbps']:9.1f}  {s_['loss_pct']:5.1f}  {s_['jain']:.3f}  "
              f"{s_['upf_sent_mbps_payload']:8.1f}  {s_['forwarded_pps'] / 1000:8.1f}  "
              f"{up['arrived_n6'] / 1000:6.0f}/{up['forwarded_n3'] / 1000:6.0f}/{up['dropped_tun'] / 1000:6.0f}          "
              f"{s_['cores']['gnb']:.2f}/{s_['cores']['ue']:.2f}/{s_['cores']['upf']:.2f}   "
              f"{s_['rcvbuf_errors']['gnb']:.0f}/{s_['rcvbuf_errors']['ue']:.0f}")
    print("saved", os.path.relpath(os.path.join(a.out, "gnb_ceiling.json"), ROOT))
    print("NOTE: the N3 shaper is left at", a.tc, "- every experiment applies its own tc before running.")


if __name__ == "__main__":
    main()
