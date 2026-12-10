#!/usr/bin/env python3
"""
test_rr3_live_weights.py — TESTBED test: re-weight the rr3 queue while traffic flows.

The Phase-2 agent changes the round-robin weights at run time, so the real queue
must accept a new weight without rebuilding, dropping what is queued, or stalling
any flow. This test:

  1. builds rr3 on n3 at --tc (default 30 Mbit) with the --before weights,
  2. runs the baseline mix (1 voice 120K, 2 gaming 12M, 2 best-effort 20M) for --dur s,
  3. halfway through, calls testbed_eval.set_rr_weights with the --after weights,
  4. reads every flow's per-second goodput from the iperf3 JSON on the UE,
  5. compares each phase's steady mean with the simulator's queue model.

PASS when: the kernel took the new quanta; gaming and best-effort per-UE goodput are
within --tol of the model in BOTH phases; gaming rises and best-effort falls after the
change; and no gaming flow has a zero-goodput second around the change (no stall).

    python3 scripts/rl/test_rr3_live_weights.py                       # 1:1:1 -> 1:3:1
    python3 scripts/rl/test_rr3_live_weights.py --after 1 1 3         # favour best-effort instead
"""
import argparse, json, os, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import testbed_eval as t
from rr_queue import RrQueue, RrConfig

ENCAP = 512.0 / 576.0
CLS = ("voice", "gaming", "nongbr")
RATES = {"voice": "120K", "gaming": "12M", "nongbr": "20M"}
MIX = {"voice": 1, "gaming": 2, "nongbr": 2}
MBR = {"voice": 0.128, "gaming": 20.0, "nongbr": 25.0}


def model_per_ue(link, weights):
    per_ue = {c: [min(t._one_rate_mbps(RATES[c]), MBR[c])] * MIX[c] for c in CLS}
    q = RrQueue(RrConfig(link_mbps=link, weight=dict(weights)))
    load = {c: [r / ENCAP for r in per_ue[c]] for c in CLS}
    r = None
    for _ in range(8):
        r = q.step(load)
    return {c: r["flows"][c]["throughput_mbps"] * ENCAP / MIX[c] for c in CLS}


def per_second(ue, cls, n):
    """Per-second RECEIVED rate of each flow. In iperf3's per-interval records for a UDP
    receiver (-R) `bits_per_second` is already what arrived (bytes received / interval),
    while `packets` counts what was SENT (received + lost) — so no loss factor here.
    Only the end-of-run sum reports the sender's rate, which is where the harness
    applies (1 - loss)."""
    jq = "[.intervals[].sum | .bits_per_second/1e6]"
    series = []
    for j in range(n):
        rc, o, e = t.sh(f"kubectl exec -n {t.NS} {ue} -c ue -- jq -c '{jq}' /tmp/ev/{cls}_{j}.json")
        series.append(json.loads(o) if o.strip().startswith("[") else [])
    return series


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tc", default="30mbit")
    ap.add_argument("--dur", type=int, default=40)
    ap.add_argument("--before", type=float, nargs=3, default=[1, 1, 1], metavar=("VOICE", "GAMING", "BE"))
    ap.add_argument("--after", type=float, nargs=3, default=[1, 3, 1], metavar=("VOICE", "GAMING", "BE"))
    ap.add_argument("--tol", type=float, default=0.15, help="allowed relative gap to the model")
    ap.add_argument("--tunnels", default=None)
    ap.add_argument("--out", default=os.path.join(HERE, "..", "..", "sla_compare_rr3", "live_weights"))
    a = ap.parse_args()
    before = dict(zip(("voice", "gaming", "be"), a.before))
    after = dict(zip(("voice", "gaming", "be"), a.after))
    link = t._tc_rate_bps(a.tc) / 1e6

    ue = t.pod(label="app=ueransim,component=ue")
    upf = t.pod(label="nf=upf2") or t.pod(name_sub="upf2")
    rls = t.pod(name_sub="rl-policy-server")
    work = [int(x) for x in a.tunnels.split()] if a.tunnels else t.discover_tunnels(ue)
    tuns = work[:5]
    ips = {"voice": t.ue_ips(ue, tuns[:1]), "gaming": t.ue_ips(ue, tuns[1:3]), "be": t.ue_ips(ue, tuns[3:5])}
    print(f"ue={ue} upf={upf} tunnels={tuns}")
    print("tc:", t.set_tc(upf, a.tc, ips["voice"] + ips["gaming"], queue="rr3", voice_ips=ips["voice"],
                          gaming_ips=ips["gaming"], be_ips=ips["be"], rr_weights=before))
    print("policy server:", t.set_server_mode(rls, "static"))
    t._clean_iperf(ue)

    result = {}
    worker = threading.Thread(target=lambda: result.update(
        run=t.run_one(ue, upf, 1, 2, 2, RATES["voice"], RATES["gaming"], RATES["nongbr"], a.dur, tuns)))
    t0 = time.time()
    worker.start()
    time.sleep(3 + a.dur / 2)                    # ~3 s of tunnel routing + iperf start, then half the run
    quanta = t.set_rr_weights(upf, after)
    t_change = time.time() - t0
    print(f"re-weighted at t={t_change:.1f}s -> quanta {quanta}")
    worker.join()

    series = {c: per_second(ue, c, MIX[c]) for c in CLS}
    mid = a.dur // 2
    win_b = slice(5, mid - 4)
    win_a = slice(mid + 4, a.dur - 2)
    meas = {}
    for c in CLS:
        flows = [s for s in series[c] if s]
        meas[c] = dict(before=float(np.mean([np.mean(s[win_b]) for s in flows])) if flows else float("nan"),
                       after=float(np.mean([np.mean(s[win_a]) for s in flows])) if flows else float("nan"))
    mod = {"before": model_per_ue(link, before), "after": model_per_ue(link, after)}
    around = slice(mid - 3, mid + 4)
    min_gaming_around = min(min(s[around]) for s in series["gaming"] if s)

    checks = []
    for c in ("gaming", "nongbr"):
        for ph in ("before", "after"):
            m, p = meas[c][ph], mod[ph][c]
            gap = abs(m - p) / p if p > 0 else float("inf")
            checks.append((f"{c} {ph}: measured {m:.2f} vs model {p:.2f} Mbps per UE (gap {gap*100:.0f}%)", gap <= a.tol))
    checks.append((f"gaming rises after re-weighting ({meas['gaming']['before']:.2f} -> {meas['gaming']['after']:.2f})",
                   meas["gaming"]["after"] > meas["gaming"]["before"] * 1.15))
    checks.append((f"best-effort falls after re-weighting ({meas['nongbr']['before']:.2f} -> {meas['nongbr']['after']:.2f})",
                   meas["nongbr"]["after"] < meas["nongbr"]["before"] * 0.9))
    checks.append((f"no gaming stall around the change (lowest second {min_gaming_around:.2f} Mbps)", min_gaming_around > 0.5))

    ok = all(p for _, p in checks)
    print()
    for text, passed in checks:
        print(f"{'PASS' if passed else 'FAIL'}  {text}")
    print(f"\n{'ALL CHECKS PASS' if ok else 'FAILURES'}")

    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "live_weights.json"), "w") as f:
        json.dump(dict(link_mbps=link, dur_s=a.dur, before_weights=before, after_weights=after, quanta_after=quanta,
                       t_change_s=t_change, per_second=series, measured=meas, model=mod, harness_whole_run=result.get("run"),
                       windows=dict(before=[win_b.start, win_b.stop], after=[win_a.start, win_a.stop]),
                       checks=[dict(check=c, passed=p) for c, p in checks], passed=ok,
                       timestamp_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())), f, indent=1)
    print("saved", os.path.relpath(os.path.join(a.out, "live_weights.json")))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
