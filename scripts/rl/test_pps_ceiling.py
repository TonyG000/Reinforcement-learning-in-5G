#!/usr/bin/env python3
"""
test_pps_ceiling.py — TESTBED: bit-rate admission is blind to the user plane's packet-rate ceiling.

The UPF's forwarding loop tops out near 55 k packets/s (measure_gnb_ceiling.py); 3GPP MBR/GBR are bit rates.
Same best-effort BIT rate, three packet sizes, gaming present, N3 shaper opened wide (2000 Mbit) so the link is
never the bottleneck:

  P=1400  best-effort 4 x 15 Mbps  ~  5 k pkt/s  -> nothing happens
  P=512   best-effort 4 x 15 Mbps  ~ 15 k pkt/s  -> under the ceiling
  P=128   best-effort 4 x 15 Mbps  ~ 59 k pkt/s  -> above the UPF's loop: every flow suffers, gaming included
  P=128 + bytes bucket 15 Mbps     conformant, changes nothing
  P=128 + packet bucket 6 k pkt/s per UE (24 k total, under the ceiling) -> gaming recovers

Gaming and voice are iperf3 at 512 B as always and start first; best-effort is the client-initiated Python UDP
generator (test_admission_police.run_onoff_flows, constant mode) with payload P, which has no TCP control channel
for a flood to wedge. Records gaming throughput / loss /
RTT, best-effort goodput, the UPF's TUN drops and CPU, and the ogstun stage's drops (bytes vs packets bucket).

    python3 scripts/rl/test_pps_ceiling.py --reps 2 --dur 30
Writes sla_compare_rr3/pps_ceiling/pps_ceiling.json
"""
import argparse, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import numpy as np
import testbed_eval as t
from admission_testbed import OgstunAdmission
from measure_gnb_ceiling import snapshot, delta, upf_packets

BE_RATE = "60M"          # kept for the iperf variant; the Python generator uses N_BE senders at PY_RATE each
N_BE, PY_RATE = 4, 15.0  # 4 x 15 Mbps: at 128 B that is 4 x 14.6 kpps = 59 kpps, above the UPF's ~55 kpps loop


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--dur", type=int, default=30)
    ap.add_argument("--pps", type=float, default=6000.0, help="packet bucket per best-effort UE for the last case (4 x 6 k = 24 k < ceiling)")
    ap.add_argument("--cases", nargs="+", default=["P1400", "P512", "P128", "P128_bytes", "P128_pkts"])
    ap.add_argument("--out", default=os.path.join(ROOT, "sla_compare_rr3", "pps_ceiling"))
    a = ap.parse_args()

    ue = t.pod(label="app=ueransim,component=ue")
    gnb = t.pod(label="app=ueransim,component=gnb")
    upf = t.pod(label="nf=upf2") or t.pod(name_sub="upf2")
    rls = t.pod(name_sub="rl-policy-server")
    pods = {"gnb": (gnb, "gnb"), "ue": (ue, "ue"), "upf": (upf, "upf")}
    tuns = t.discover_tunnels(ue)[:3 + N_BE]
    ips = {"voice": t.ue_ips(ue, tuns[:1]), "gaming": t.ue_ips(ue, tuns[1:3]), "be": t.ue_ips(ue, tuns[3:3 + N_BE])}
    from test_admission_police import run_onoff_flows
    print(f"ue={ue} upf={upf} tunnels={tuns}")
    print("policy server:", t.set_server_mode(rls, "static"))
    print("tc:", t.set_tc(upf, "2000mbit", ips["voice"] + ips["gaming"], queue="rr3", voice_ips=ips["voice"],
                          gaming_ips=ips["gaming"], be_ips=ips["be"]))
    og = OgstunAdmission(upf)
    og.clear()
    t._clean_iperf(ue)
    be_mbps = t._one_rate_mbps(BE_RATE)

    results = {}
    for case in a.cases:
        P = int(case.split("_")[0][1:])
        stage = case.split("_")[1] if "_" in case else None
        t.PKT_LEN["nongbr"] = P
        reps = []
        for rep in range(a.reps):
            # a small-packet flood wedges iperf3 servers (a server stays bound to a dead client); relaunch them
            import subprocess
            subprocess.run(["ssh", "-o", "BatchMode=yes", "g6@192.168.100.2", "bash ~/pc2_servers.sh >/dev/null 2>&1; pgrep -fc 'iperf3 -s'"],
                           capture_output=True, text=True, timeout=120)
            t._clean_iperf(ue)
            og.clear()
            # settle: a flood leaves the emulated gNB draining a multi-second backlog; wait until a short
            # gaming-only run shows a sane RTT before starting the next rep (max 4 tries)
            for attempt in range(4):
                time.sleep(8)
                fl, rt, _, _, _ = t.run_one(ue, upf, 1, 2, 0, "120K", "12M", BE_RATE, 8, tuns)
                g0 = [thr for cls, idx, thr, loss in fl if cls == "gaming"]
                if g0 and min(g0) > 11.0 and rt.get("gaming", 1e9) < 20.0:
                    break
                print(f"    settle attempt {attempt}: gaming {g0} RTT {rt.get('gaming')}")
            t._clean_iperf(ue)
            if stage == "bytes":
                og.apply({ip: dict(mode="police", rate_mbps=PY_RATE, depth_s=0.05) for ip in ips["be"]})
            elif stage == "pkts":
                og.apply({ip: dict(mode="police", rate_mbps=PY_RATE * 10, depth_s=0.05, pps=a.pps, pps_burst=int(a.pps * 0.05))
                          for ip in ips["be"]})
            before = snapshot(pods)
            import threading
            holder = {}
            th = threading.Thread(target=lambda: holder.update(r=t.run_one(ue, upf, 1, 2, 0, "120K", "12M", BE_RATE, a.dur, tuns)))
            th.start()
            time.sleep(4.0)                                   # gaming and voice up first, then the flood
            onoff = run_onoff_flows(ue, ips["be"], a.dur - 10, offsets=[0.0] * N_BE, on_rate=PY_RATE, on_s=1e9, off_s=0.0, plen=P)
            th.join()
            flows, rtt, tcd, out, err = holder["r"]
            after = snapshot(pods)
            d = delta(before, after, a.dur)
            up = upf_packets(d)
            g = [(thr, loss) for cls, idx, thr, loss in flows if cls == "gaming"]
            sent = sum(x["sent_bytes"] for x in onoff); recv = sum(x["recv_bytes"] for x in onoff)
            b = [(recv * 8 / 1e6 / (a.dur - 10), 100.0 * (1 - recv / sent) if sent else float("nan"))]
            rec = dict(rep=rep, P=P, stage=stage, ogstun=og.stats() if stage else {},
                       gaming_thr=float(np.mean([x[0] for x in g])) if g else float("nan"),
                       gaming_loss=float(np.mean([x[1] for x in g])) / 100 if g else float("nan"),
                       gaming_rtt=float(rtt.get("gaming", float("nan"))),
                       be_goodput=float(sum(x[0] for x in b)), be_loss=float(np.mean([x[1] for x in b])) / 100 if b else float("nan"),
                       be_pps_offered=N_BE * PY_RATE * 1e6 / (P * 8), be_sent_bytes=sent, be_recv_bytes=recv,
                       senders=[dict(sent=x["sent_bytes"], recv=x["recv_bytes"], err=x["sender_err"][-80:]) for x in onoff],
                       upf_packets=up, upf_cores=d["upf"]["cpu_cores"],
                       gnb_cores=d["gnb"]["cpu_cores"], tc_dropped_pkts=tcd.get("dropped_pkts"), hidden=tcd.get("hidden_socket_drops_pkts"))
            reps.append(rec)
            print(f"  {case} rep{rep}: gaming {rec['gaming_thr']:.2f} Mbps loss {rec['gaming_loss']*100:.1f}% RTT {rec['gaming_rtt']:.1f} | "
                  f"BE {rec['be_goodput']:.1f} Mbps loss {rec['be_loss']*100:.0f}% ({rec['be_pps_offered']/1000:.0f} kpps offered) | "
                  f"UPF in {up['arrived_n6']/1000:.0f}k fwd {up['forwarded_n3']/1000:.0f}k tun-drop {up['dropped_tun']/1000:.0f}k cores {rec['upf_cores']:.1f} | "
                  f"stage drops {sum(v['dropped_pkts'] for v in rec['ogstun'].values()) if rec['ogstun'] else 0}")
        og.clear()
        m = lambda k: float(np.mean([r[k] for r in reps]))
        results[case] = dict(P=P, stage=stage, reps=reps, mean=dict(gaming_thr=m("gaming_thr"), gaming_loss=m("gaming_loss"),
                             gaming_rtt=m("gaming_rtt"), be_goodput=m("be_goodput"), be_loss=m("be_loss"),
                             tun_drop=float(np.mean([r["upf_packets"]["dropped_tun"] for r in reps])),
                             upf_cores=m("upf_cores"), be_pps_offered=m("be_pps_offered")))
    t.PKT_LEN["nongbr"] = 512
    t.set_tc(upf, "45.80mbit", ips["voice"] + ips["gaming"], queue="rr3", voice_ips=ips["voice"], gaming_ips=ips["gaming"], be_ips=ips["be"])
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "pps_ceiling.json"), "w") as f:
        json.dump(dict(be_rate=BE_RATE, pps_bucket=a.pps, dur=a.dur, reps=a.reps, results=results,
                       timestamp_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())), f, indent=1)
    print("\ncase         gaming Mbps  loss%   RTT   | BE Mbps  loss%  kpps | TUN drops  UPF cores")
    for c, r in results.items():
        mm = r["mean"]
        print(f"{c:12s} {mm['gaming_thr']:6.2f}   {mm['gaming_loss']*100:5.1f}  {mm['gaming_rtt']:5.1f} | {mm['be_goodput']:6.1f}  {mm['be_loss']*100:5.0f}  {mm['be_pps_offered']/1000:4.0f} | "
              f"{mm['tun_drop']/1000:7.0f}k  {mm['upf_cores']:.1f}")
    print("saved", os.path.relpath(os.path.join(a.out, "pps_ceiling.json"), ROOT))


if __name__ == "__main__":
    main()
