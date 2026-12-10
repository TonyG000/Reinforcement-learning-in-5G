#!/usr/bin/env python3
"""
test_rr_queue.py — plain-assert tests for rr_queue.py (the three-queue round-robin
bottleneck) and the simulator's "rr3" mode. Same runner convention as
test_queue_model.py: `test_*` functions discovered from globals(); any
AssertionError fails the run. Every expected value is derived by hand in the
docstring so each test can be checked on paper.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from rr_queue import RrQueue, RrConfig, preset, weighted_waterfill, CLASSES
from htb_queue import HtbQueue, preset as htb_preset
from simulator import Simulator, SimConfig

PKT_MBIT = 576 * 8 / 1e6          # one 576-byte packet in Mbit


def _close(a, b, tol):
    return abs(a - b) <= tol


def _steady(q, load, steps=10):
    r = None
    for _ in range(steps):
        r = q.step(load)
    return r


# ── 1. the fairness primitive ────────────────────────────────────────────────

def test_waterfill_equal_split_when_all_saturated():
    """Three keys all wanting more than a third of 30 -> 10 each."""
    a = weighted_waterfill(30.0, {"x": 50, "y": 50, "z": 50}, {"x": 1, "y": 1, "z": 1})
    for k in "xyz":
        assert _close(a[k], 10.0, 1e-9), a


def test_waterfill_light_key_fully_served_rest_redistributed():
    """Max-min: x wants only 2 of its 10-share, so it gets 2 and the other 28 is
    split between y and z -> 14 each."""
    a = weighted_waterfill(30.0, {"x": 2, "y": 50, "z": 50}, {"x": 1, "y": 1, "z": 1})
    assert _close(a["x"], 2.0, 1e-9) and _close(a["y"], 14.0, 1e-9) and _close(a["z"], 14.0, 1e-9), a


def test_waterfill_weights_are_proportional():
    """Weights 1:2:1 over 40, all saturated -> 10 / 20 / 10."""
    a = weighted_waterfill(40.0, {"x": 99, "y": 99, "z": 99}, {"x": 1, "y": 2, "z": 1})
    assert _close(a["x"], 10, 1e-9) and _close(a["y"], 20, 1e-9) and _close(a["z"], 10, 1e-9), a


def test_waterfill_work_conserving():
    """Never allocates more than capacity, and uses all of it when demand exceeds it."""
    a = weighted_waterfill(30.0, {"x": 5, "y": 7}, {"x": 1, "y": 1})
    assert _close(sum(a.values()), 12.0, 1e-9), a          # demand < capacity: all demand served
    b = weighted_waterfill(30.0, {"x": 25, "y": 25}, {"x": 1, "y": 3})
    assert _close(sum(b.values()), 30.0, 1e-9), b          # demand > capacity: link fully used


# ── 2. round robin ACROSS classes ────────────────────────────────────────────

def test_no_contention_everything_passes():
    """Total demand below the link: every flow fully served, no loss, only the
    constant propagation floor as delay."""
    q = RrQueue(preset("rr3", 50.0))
    r = _steady(q, {"voice": 0.12, "gaming": 12.0, "nongbr": 20.0})
    for f, want in (("voice", 0.12), ("gaming", 12.0), ("nongbr", 20.0)):
        assert _close(r["flows"][f]["throughput_mbps"], want, 1e-6), r["flows"][f]
        assert r["flows"][f]["loss_frac"] < 1e-9
        assert _close(r["flows"][f]["delay_ms"], q.cfg.prop_delay_ms, 1e-6)


def test_equal_weights_equal_share_when_all_saturated():
    """All three classes want far more than the link -> link/3 each."""
    q = RrQueue(preset("rr3", 30.0))
    r = _steady(q, {"voice": 40.0, "gaming": 40.0, "nongbr": 40.0})
    for f in ("voice", "gaming", "nongbr"):
        assert _close(r["flows"][f]["throughput_mbps"], 10.0, 0.05), (f, r["flows"][f])


def test_weights_give_proportional_shares():
    """Weights voice 1, gaming 2, best-effort 1 over a 40 Mbps link, all saturated
    -> 10 / 20 / 10 Mbps. This is the Phase-2 lever: an agent sets these weights."""
    cfg = RrConfig(link_mbps=40.0, weight={"voice": 1.0, "gaming": 2.0, "be": 1.0})
    r = _steady(RrQueue(cfg), {"voice": 50.0, "gaming": 50.0, "nongbr": 50.0})
    got = [r["flows"][f]["throughput_mbps"] for f in ("voice", "gaming", "nongbr")]
    assert _close(got[0], 10, 0.05) and _close(got[1], 20, 0.05) and _close(got[2], 10, 0.05), got


def test_light_class_fully_served_leftover_shared():
    """The testbed's congested point (wire rates, rho 1.4): voice 0.135, gaming
    27.0, best-effort 45.0 into 45.8 Mbps. Voice needs far less than a third, so
    it is fully served; gaming and best-effort split the remaining
    (45.8 - 0.135) / 2 = 22.8325 Mbps each."""
    r = _steady(RrQueue(preset("rr3", 45.8)), {"voice": 0.135, "gaming": 27.0, "nongbr": 45.0})
    assert _close(r["flows"]["voice"]["throughput_mbps"], 0.135, 1e-4)
    assert r["flows"]["voice"]["loss_frac"] < 1e-6
    for f in ("gaming", "nongbr"):
        assert _close(r["flows"][f]["throughput_mbps"], 22.8325, 0.02), (f, r["flows"][f])


def test_round_robin_protects_gaming_where_strict_priority_does_not():
    """The headline behaviour change, same load and link for both designs.
    Strict priority (today, best-effort borrows first): gaming is left with its
    4 Mbit guarantee and loses ~85%. Round robin: gaming gets half the leftover,
    22.83 of 27.0 -> loss 1 - 22.83/27 = 15.4%."""
    load = {"voice": 0.135, "gaming": 27.0, "nongbr": 45.0}
    strict = _steady(HtbQueue(htb_preset("current", 45.8)), load)
    rr = _steady(RrQueue(preset("rr3", 45.8)), load)
    assert strict["flows"]["gaming"]["loss_frac"] > 0.80, strict["flows"]["gaming"]
    assert _close(rr["flows"]["gaming"]["loss_frac"], 1 - 22.8325 / 27.0, 0.01), rr["flows"]["gaming"]
    assert rr["flows"]["gaming"]["throughput_mbps"] > 5 * strict["flows"]["gaming"]["throughput_mbps"]


def test_saturated_class_delay_is_buffer_over_service():
    """A class whose backlog is pinned at its buffer drains it at its round-robin
    share: delay = buffer_bits / service_rate. Gaming, one flow, 128 packets at
    22.8325 Mbps -> 128 * 576 * 8 / 1e6 / 22.8325 * 1000 = 25.83 ms (+ 1.5 floor)."""
    q = RrQueue(preset("rr3", 45.8))
    r = _steady(q, {"voice": 0.135, "gaming": 27.0, "nongbr": 45.0})
    expected = 128 * PKT_MBIT / 22.8325 * 1000.0 + q.cfg.prop_delay_ms
    assert _close(r["flows"]["gaming"]["delay_ms"], expected, 0.5), (r["flows"]["gaming"]["delay_ms"], expected)


def test_voice_and_gaming_no_longer_share_a_buffer():
    """Under strict2 voice and gaming share one queue, so voice inherits gaming's
    delay (both 149 ms at rho 1.4). Under rr3 voice has its own queue, needs less
    than its share, never backlogs and sees only the propagation floor."""
    load = {"voice": 0.135, "gaming": 27.0, "nongbr": 45.0}
    strict = _steady(HtbQueue(htb_preset("current", 45.8)), load)
    rr = _steady(RrQueue(preset("rr3", 45.8)), load)
    assert _close(strict["flows"]["voice"]["delay_ms"], strict["flows"]["gaming"]["delay_ms"], 1e-6)
    assert strict["flows"]["voice"]["delay_ms"] > 100
    assert _close(rr["flows"]["voice"]["delay_ms"], 1.5, 1e-6), rr["flows"]["voice"]


# ── 3. round robin WITHIN a class ────────────────────────────────────────────

def test_within_class_round_robin_is_max_min_fair():
    """Best-effort alone on a 30 Mbps link with two flows sending 5 and 40.
    Round robin: the 5 Mbps flow needs less than half, gets all 5, loses nothing;
    the 40 Mbps flow gets the other 25. First-in-first-out instead shares in
    proportion to what each sends: 5*30/45 = 3.33 and 40*30/45 = 26.67, so the
    light flow loses a third of its traffic through no fault of its own."""
    load = {"voice": 0.0, "gaming": 0.0, "nongbr": [5.0, 40.0]}
    rr = _steady(RrQueue(RrConfig(link_mbps=30.0)), load)
    sub = rr["flows"]["nongbr"]["subflows"]
    assert _close(sub[0]["throughput_mbps"], 5.0, 0.02) and sub[0]["loss_frac"] < 1e-6, sub[0]
    assert _close(sub[1]["throughput_mbps"], 25.0, 0.05), sub[1]

    fifo = _steady(RrQueue(RrConfig(link_mbps=30.0, within="fifo")), load)
    sub = fifo["flows"]["nongbr"]["subflows"]
    assert _close(sub[0]["throughput_mbps"], 5 * 30 / 45, 0.05), sub[0]
    assert _close(sub[1]["throughput_mbps"], 40 * 30 / 45, 0.05), sub[1]
    assert sub[0]["loss_frac"] > 0.3


def test_within_class_only_the_heavy_flow_overflows():
    """Same load: under round robin the light flow's sub-queue never fills, so all
    loss and all queueing delay fall on the heavy flow."""
    r = _steady(RrQueue(RrConfig(link_mbps=30.0)), {"voice": 0.0, "gaming": 0.0, "nongbr": [5.0, 40.0]})
    light, heavy = r["flows"]["nongbr"]["subflows"]
    assert light["loss_frac"] < 1e-6 and _close(light["delay_ms"], 1.5, 1e-6), light
    assert _close(heavy["loss_frac"], 1 - 25 / 40, 0.01), heavy
    # heavy flow's sub-queue holds half the class buffer (1500 / 2 flows = 750 pkts) at 25 Mbps
    expected = 750 * PKT_MBIT / 25.0 * 1000.0 + 1.5
    assert _close(heavy["delay_ms"], expected, 1.0), (heavy["delay_ms"], expected)


def test_identical_flows_equal_one_aggregate_flow():
    """n identical flows with the class buffer split n ways behave exactly like
    one flow carrying their sum with the whole buffer — so the simulator's
    aggregate traffic needs no per-UE detail when UEs send the same rate."""
    link = 45.8
    agg = _steady(RrQueue(preset("rr3", link)), {"voice": 0.135, "gaming": 27.0, "nongbr": 45.0})
    split = _steady(RrQueue(preset("rr3", link)),
                    {"voice": [0.135], "gaming": [13.5, 13.5], "nongbr": [22.5, 22.5]})
    for f in ("voice", "gaming", "nongbr"):
        for k in ("throughput_mbps", "loss_frac", "delay_ms"):
            assert _close(agg["flows"][f][k], split["flows"][f][k], 1e-6), (f, k, agg["flows"][f][k], split["flows"][f][k])


# ── 4. physical sanity ───────────────────────────────────────────────────────

def test_conservation_per_flow():
    """Over any window, what arrived = what was delivered + what was dropped +
    what is still queued, for every individual flow."""
    q = RrQueue(RrConfig(link_mbps=20.0))
    load = {"voice": 3.0, "gaming": [9.0, 2.0], "nongbr": [15.0, 1.0]}
    before = {}
    r = q.step(load, seconds=1.0)
    for f in ("voice", "gaming", "nongbr"):
        for s in r["flows"][f]["subflows"]:
            key = (f, s["index"])
            queued = q.backlog.get(key, 0.0)
            lhs = s["arrival_mbps"] * 1.0
            rhs = s["throughput_mbps"] + s["dropped_mbps"] + queued - before.get(key, 0.0)
            assert _close(lhs, rhs, 1e-6), (key, lhs, rhs)


def test_link_never_exceeded_and_fully_used_under_overload():
    q = RrQueue(RrConfig(link_mbps=20.0))
    r = _steady(q, {"voice": 10.0, "gaming": [9.0, 8.0], "nongbr": [15.0, 1.0]})
    total = sum(r["flows"][f]["throughput_mbps"] for f in ("voice", "gaming", "nongbr"))
    assert total <= 20.0 + 1e-6 and _close(total, 20.0, 0.05), total


def test_commit_false_leaves_state_untouched():
    q = RrQueue(preset("rr3", 20.0))
    q.step({"voice": 1.0, "gaming": 30.0, "nongbr": 30.0})
    snapshot = dict(q.backlog)
    q.step({"voice": 1.0, "gaming": 90.0, "nongbr": 90.0}, commit=False)
    assert q.backlog == snapshot


def test_deterministic():
    load = {"voice": 0.2, "gaming": [12.0, 7.0], "nongbr": [20.0, 3.0]}
    a = _steady(RrQueue(preset("rr3", 25.0)), load)
    b = _steady(RrQueue(preset("rr3", 25.0)), load)
    assert a == b


def test_rejects_zero_weight():
    try:
        RrConfig(link_mbps=10.0, weight={"voice": 0.0, "gaming": 1.0, "be": 1.0})
    except ValueError:
        return
    raise AssertionError("a zero weight must be rejected (that class would never be served)")


# ── 5. changing weights live, and bursts ─────────────────────────────────────

def test_weights_change_live_shares_follow_immediately():
    """Three saturated classes on 40 Mbps at equal weights (13.3 each). Switching
    gaming to weight 2 between steps moves the very next step to 10 / 20 / 10,
    with no warm-up."""
    q = RrQueue(RrConfig(link_mbps=40.0))
    load = {"voice": 50.0, "gaming": 50.0, "nongbr": 50.0}
    r = _steady(q, load, steps=3)
    assert _close(r["flows"]["gaming"]["throughput_mbps"], 40 / 3, 0.05), r["flows"]["gaming"]
    q.set_weights({"gaming": 2.0})
    r = q.step(load)
    got = [r["flows"][f]["throughput_mbps"] for f in ("voice", "gaming", "nongbr")]
    assert _close(got[0], 10, 0.05) and _close(got[1], 20, 0.05) and _close(got[2], 10, 0.05), got


def test_weight_change_keeps_queued_traffic():
    """Re-weighting must not discard what is waiting: across the change, every
    flow still satisfies arrived = delivered + dropped + change in queued, and the
    change itself adds no drops beyond what the new shares cause."""
    q = RrQueue(RrConfig(link_mbps=30.0))
    load = {"voice": 12.0, "gaming": 12.0, "nongbr": 12.0}      # 36 into 30: every queue backlogs a little
    q.step(load, seconds=0.2)
    before = dict(q.backlog)
    q.set_weights({"voice": 1.0, "gaming": 3.0, "be": 1.0})
    r = q.step(load, seconds=0.2)
    for f in ("voice", "gaming", "nongbr"):
        s_ = r["flows"][f]["subflows"][0]
        key = (f, 0)
        lhs = s_["arrival_mbps"] * 0.2
        rhs = (s_["throughput_mbps"] + s_["dropped_mbps"]) * 0.2 + q.backlog[key] - before[key]
        assert _close(lhs, rhs, 1e-6), (f, lhs, rhs)


def test_rejects_zero_weight_on_live_change():
    q = RrQueue(RrConfig(link_mbps=10.0))
    try:
        q.set_weights({"be": 0.0})
    except ValueError:
        assert q.cfg.weight["be"] == 1.0          # the bad change was not applied
        return
    raise AssertionError("a live change to weight 0 must be rejected")


def test_burst_fills_then_drains_at_predicted_rates():
    """Gaming alone on a 10 Mbps link. A 15 Mbps burst queues the 5 Mbps excess:
    after 0.1 s the backlog is 0.5 Mbit, below the 128-packet buffer
    (128 * 576 * 8 / 1e6 = 0.590 Mbit), with nothing dropped. After another 0.1 s
    the buffer is full and 1.0 - 0.590 = 0.410 Mbit has been dropped. When the burst
    stops, the queue drains at the full 10 Mbps and is empty 0.1 s later."""
    q = RrQueue(RrConfig(link_mbps=10.0))
    burst = {"voice": 0.0, "gaming": 15.0, "nongbr": 0.0}
    buf = 128 * PKT_MBIT
    r1 = q.step(burst, seconds=0.1)
    assert _close(q.backlog[("gaming", 0)], 0.5, 1e-3), q.backlog
    assert r1["flows"]["gaming"]["dropped_mbps"] < 1e-9
    r2 = q.step(burst, seconds=0.1)
    assert _close(q.backlog[("gaming", 0)], buf, 1e-6), q.backlog
    assert _close(r2["flows"]["gaming"]["dropped_mbps"] * 0.1, 1.0 - buf, 1e-3), r2["flows"]["gaming"]
    q.step({"voice": 0.0, "gaming": 0.0, "nongbr": 0.0}, seconds=0.1)
    assert q.backlog[("gaming", 0)] < 1e-9, q.backlog


def test_burst_delay_peaks_at_buffer_over_service():
    """During that burst the delay a packet sees climbs to buffer / service rate:
    0.590 Mbit / 10 Mbps = 59 ms (+1.5 ms floor) once the buffer is full."""
    q = RrQueue(RrConfig(link_mbps=10.0))
    burst = {"voice": 0.0, "gaming": 15.0, "nongbr": 0.0}
    q.step(burst, seconds=0.2)                                 # fill the buffer
    r = q.step(burst, seconds=0.1)                             # a full-buffer window
    expected = 128 * PKT_MBIT / 10.0 * 1000.0 + 1.5
    assert _close(r["flows"]["gaming"]["delay_ms"], expected, 0.5), (r["flows"]["gaming"]["delay_ms"], expected)


def test_simulator_live_weight_change():
    import numpy as np
    sched = np.tile([0.12, 24.0, 40.0], (4, 1))
    sim = Simulator(SimConfig(capacity_mbps=30.0, bottleneck="rr3"), schedule=sched)
    m1, _ = sim.step([1.0, 1.0, 1.0])
    sim.set_queue_weights({"be": 3.0})
    m2, _ = sim.step([1.0, 1.0, 1.0])
    assert m2["nongbr"]["throughput_mbps"] > m1["nongbr"]["throughput_mbps"] + 3.0, (m1["nongbr"], m2["nongbr"])
    try:
        Simulator(SimConfig(bottleneck="htb")).set_queue_weights({"be": 2.0})
    except ValueError:
        return
    raise AssertionError("weights must be refused when the bottleneck has no round robin")


# ── 6. simulator integration ─────────────────────────────────────────────────

def test_simulator_rr3_mode_runs_and_protects_gaming():
    """bottleneck='rr3' plugs into the unchanged simulator API and, under a
    best-effort flood, delivers all of gaming's (MBR-capped) demand where
    bottleneck='htb' loses most of it."""
    import numpy as np
    sched = np.tile([0.12, 24.0, 40.0], (5, 1))
    res = {}
    for mode in ("htb", "rr3"):
        sim = Simulator(SimConfig(capacity_mbps=45.8, bottleneck=mode), schedule=sched)
        for _ in range(5):
            m, done = sim.step([1.0, 1.0, 1.0])
        res[mode] = m
        for f in ("voice", "gaming", "nongbr"):
            for k in ("throughput_mbps", "delay_ms", "loss_frac", "jitter_ms"):
                assert k in m[f], (mode, f, k)
    # The simulator caps gaming at its MBR before the bottleneck: post-QER demand =
    # min(offered 24, gaming MBR 15) = 15. Round robin delivers ALL of it; strict
    # priority leaves gaming its 4 Mbit guarantee plus scraps and loses most of it.
    demand = min(24.0, res["rr3"]["gaming_mbr_mbps"])
    assert _close(res["rr3"]["gaming"]["throughput_mbps"], demand, 0.05), res["rr3"]["gaming"]
    assert res["htb"]["gaming"]["loss_frac"] > 0.5, res["htb"]["gaming"]
    assert res["rr3"]["gaming"]["throughput_mbps"] > 2 * res["htb"]["gaming"]["throughput_mbps"]


def test_simulator_default_is_still_legacy():
    assert SimConfig().bottleneck == "legacy"


if __name__ == "__main__":
    ok = True
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            n += 1
            try:
                fn()
                print(f"PASS {name}")
            except Exception as e:           # report crashes as failures too
                ok = False
                print(f"FAIL {name}: {type(e).__name__}: {e}")
    print(f"\n{n} tests, {'all passed' if ok else 'FAILURES'}")
    sys.exit(0 if ok else 1)
