#!/usr/bin/env python3
"""controllability_sweep.py — measure the REAL testbed input->output map
f(load, non-GBR MBR reduction) -> (gaming goodput/loss, non-GBR goodput).

Holds a fixed gaming flow (the protected GBR flow) plus a variable number of
non-GBR interferers (the congestion driver = LOAD axis), and steps the non-GBR
MBR reduction over its range (the CONTROL axis) via the policy-server `const`
mode. The resulting map is what we fit the simulator to, so agents are trained
on a simulator provably matched to the hardware.

Usage: python3 controllability_sweep.py --out controllability_map.json
"""
from __future__ import annotations
import argparse, json, subprocess, time, sys

NS = "open5gs"; SRV = "192.168.100.2"
GAMING_TUN = 0; GAMING_PORT = 27000; GAMING_BW = "12M"
VOICE_TUN = 9; VOICE_PORT = 16385; VOICE_BW = "120K"
NONGBR_TUNS = [1, 2, 3, 4, 5]; NONGBR_PORT0 = 6001; NONGBR_BW = "20M"


def sh(cmd, timeout=120):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def pod(sub):
    return sh(f"kubectl get pods -n {NS} --no-headers | awk '/{sub}/&&/Running/{{print $1;exit}}'")[1].strip()


def set_const(rls, rate):
    py = (f'import urllib.request,json;'
          f'print(urllib.request.urlopen(urllib.request.Request('
          f'"http://localhost:8090/mode",data=json.dumps({{"mode":"const","rate":{rate}}}).encode(),'
          f'headers={{"Content-Type":"application/json"}}),timeout=10).read().decode())')
    return sh(f"kubectl exec -n {NS} {rls} -- python3 -c '{py}'")[1].strip()


def set_tc(upf, rate):
    sh(f"kubectl exec -n {NS} {upf} -- sh -c 'tc qdisc replace dev n3 root handle 1: htb default 1 2>/dev/null; "
       f"tc class replace dev n3 parent 1: classid 1:1 htb rate {rate} ceil {rate} burst 15k 2>/dev/null'")


def run_point(ue, n_nongbr, dur):
    """Drive gaming + voice + n_nongbr interferers for `dur`s; return goodputs."""
    nongbr_launch = "\n".join(
        f'N{t}=$(ip -o -4 addr show uesimtun{t}|awk "{{print \\$4}}"|cut -d/ -f1); '
        f'iperf3 --connect-timeout 4000 -c {SRV} -B $N{t} -u -b {NONGBR_BW} -l 512 -t {dur} '
        f'-p {NONGBR_PORT0 + i} --cport {NONGBR_PORT0 + i} -R -J 2>/dev/null >/tmp/sw_n{t}.json &'
        for i, t in enumerate(NONGBR_TUNS[:n_nongbr]))
    script = f"""set -u
rm -f /tmp/sw_*.json 2>/dev/null
G=$(ip -o -4 addr show uesimtun{GAMING_TUN}|awk '{{print $4}}'|cut -d/ -f1)
V=$(ip -o -4 addr show uesimtun{VOICE_TUN}|awk '{{print $4}}'|cut -d/ -f1)
iperf3 --connect-timeout 4000 -c {SRV} -B $G -u -b {GAMING_BW} -l 512 -t {dur} -p {GAMING_PORT} --cport {GAMING_PORT} -R -J 2>/dev/null >/tmp/sw_g.json &
[ -n "$V" ] && iperf3 --connect-timeout 4000 -c {SRV} -B $V -u -b {VOICE_BW} -l 512 -t {dur} -p {VOICE_PORT} --cport {VOICE_PORT} -R -J 2>/dev/null >/tmp/sw_v.json &
{nongbr_launch}
wait
gp(){{ jq -r 'if .end then ((.end.sum.bits_per_second/1e6)*(1-(.end.sum.lost_percent/100))) else 0 end' "$1" 2>/dev/null; }}
gl(){{ jq -r 'if .end then (.end.sum.lost_percent) else 100 end' "$1" 2>/dev/null; }}
echo "GAMING $(gp /tmp/sw_g.json) $(gl /tmp/sw_g.json)"
echo "VOICE $(gp /tmp/sw_v.json) $(gl /tmp/sw_v.json)"
for t in {' '.join(str(t) for t in NONGBR_TUNS[:n_nongbr])}; do echo "NONGBR $t $(gp /tmp/sw_n$t.json) $(gl /tmp/sw_n$t.json)"; done
"""
    p = subprocess.run(["kubectl", "exec", "-i", "-n", NS, ue, "-c", "ue", "--", "bash", "-s"],
                       input=script, capture_output=True, text=True, timeout=dur + 90)
    g_thr = g_loss = v_thr = 0.0; n_thrs = []
    for ln in p.stdout.splitlines():
        t = ln.split()
        if t[:1] == ["GAMING"] and len(t) >= 3:
            g_thr, g_loss = float(t[1]), float(t[2])
        elif t[:1] == ["VOICE"] and len(t) >= 3:
            v_thr = float(t[1])
        elif t[:1] == ["NONGBR"] and len(t) >= 4:
            n_thrs.append(float(t[2]))
    return dict(gaming_thr=g_thr, gaming_loss=g_loss, voice_thr=v_thr,
                nongbr_thr_total=sum(n_thrs), nongbr_thr_each=n_thrs, n_nongbr=n_nongbr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loads", type=int, nargs="+", default=[1, 3, 5], help="nongbr interferer counts")
    ap.add_argument("--reductions", type=float, nargs="+", default=[0.4, 0.55, 0.7, 0.85, 1.0])
    ap.add_argument("--tc", default="18mbit")
    ap.add_argument("--dur", type=int, default=22)
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--out", default="controllability_map.json")
    args = ap.parse_args()

    ue = pod("ueransim-ue1"); upf = pod("upf2"); rls = pod("rl-policy-server"); pcf = pod("open5gs-pcf")
    if not (ue and upf and rls):
        sys.exit(f"missing pods ue={ue} upf={upf} rls={rls}")
    print(f"ue={ue} upf={upf} rls={rls}\ntc={args.tc} loads(nongbr)={args.loads} reductions={args.reductions} reps={args.reps}")
    set_tc(upf, args.tc)
    results = []
    for nn in args.loads:
        for r in args.reductions:
            print(f"\n--- LOAD nongbr={nn}  reduction={r} (nongbr MBR={r*40:.1f}M) -> const mode {set_const(rls, r)}")
            time.sleep(3)
            reps = []
            for rep in range(args.reps):
                m = run_point(ue, nn, args.dur)
                if m["gaming_thr"] < 0.2 and m["nongbr_thr_total"] < 0.2:
                    print(f"    rep{rep}: [WARN] near-zero, retry"); time.sleep(3); m = run_point(ue, nn, args.dur)
                reps.append(m)
                print(f"    rep{rep}: gaming {m['gaming_thr']:.2f}M/{m['gaming_loss']:.0f}%  "
                      f"nongbr_total {m['nongbr_thr_total']:.2f}M  voice {m['voice_thr']:.3f}M")
            avg = dict(load_nongbr=nn, reduction=r, nongbr_mbr_mbps=round(r * 40, 2),
                       tc=args.tc,
                       gaming_thr=sum(x["gaming_thr"] for x in reps) / len(reps),
                       gaming_loss=sum(x["gaming_loss"] for x in reps) / len(reps),
                       nongbr_thr_total=sum(x["nongbr_thr_total"] for x in reps) / len(reps),
                       voice_thr=sum(x["voice_thr"] for x in reps) / len(reps),
                       reps=len(reps))
            results.append(avg)
    json.dump(dict(meta=dict(tc=args.tc, gaming_bw=GAMING_BW, nongbr_bw=NONGBR_BW,
                             loads=args.loads, reductions=args.reductions), points=results),
              open(args.out, "w"), indent=2)
    print(f"\nsaved -> {args.out}")
    print("\n=== CONTROLLABILITY MAP (gaming goodput vs reduction, per load) ===")
    for nn in args.loads:
        row = [p for p in results if p["load_nongbr"] == nn]
        print(f"  nongbr={nn}: " + "  ".join(f"r{p['reduction']}->g{p['gaming_thr']:.1f}M/n{p['nongbr_thr_total']:.1f}M" for p in row))


if __name__ == "__main__":
    main()
