#!/usr/bin/env python3
"""
test_queue_model.py — plain-assert tests for htb_queue.py and the simulator's
"htb" bottleneck mode (NEXT_PHASE_TODO item B12). Same runner convention as
test_sla_margin.py: no pytest, `test_*` functions are discovered from globals()
in __main__ and any AssertionError fails the run.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import numpy as np

from htb_queue import HtbQueue, HtbConfig, preset, CLASS_OF
from simulator import Simulator, SimConfig, congestion_schedule


def _close(a, b, tol):
    return abs(a - b) <= tol


# ── htb_queue.py analytic tests ────────────────────────────────────────────

def test_starved_class_delay():
    """A fully-backlogged class drains its buffer at its guaranteed rate:
    delay = limit_pkts * pkt_bytes * 8 / (1e6 * rate) [+ prop_delay_ms]. The
    June profile's GBR class (16 pkt @ 576B, 1 Mbit guaranteed) -> 73.7 ms."""
    q = HtbQueue(preset("june", link_mbps=14.0))
    for _ in range(10):        # run to steady state (backlog saturates)
        r = q.step({"voice": 0.12, "gaming": 12.0, "nongbr": 20.0})
    expected = 16 * 576 * 8 / 1e6 / 1.0 * 1000.0     # 73.728 ms
    got = r["classes"]["gbr"]["delay_ms"] - q.cfg.prop_delay_ms
    assert _close(got, expected, 1.0), (got, expected)
    assert _close(r["classes"]["gbr"]["served_mbps"], 1.0, 0.05), r["classes"]["gbr"]


def test_no_contention():
    """Arrivals well under the link and under each class's guaranteed rate:
    fully served, delay == propagation floor, no loss, no backlog."""
    cfg = HtbConfig(link_mbps=20.0, rate_mbps={"gbr": 4.0, "be": 1.0})
    q = HtbQueue(cfg)
    r = q.step({"voice": 0.1, "gaming": 1.0, "nongbr": 0.5})
    for cls in ("gbr", "be"):
        c = r["classes"][cls]
        assert _close(c["served_mbps"], c["arrival_mbps"], 1e-6), (cls, c)
        assert _close(c["delay_ms"], cfg.prop_delay_ms, 1e-6), (cls, c)
        assert c["loss_frac"] == 0.0
        assert c["backlog_mbit"] == 0.0


def test_conservation():
    """served + dropped + delta(backlog) == arrivals, per class, every step."""
    rng = np.random.default_rng(0)
    cfg = HtbConfig(link_mbps=10.0, rate_mbps={"gbr": 3.0, "be": 1.0},
                    limit_pkts={"gbr": 64, "be": 200})
    q = HtbQueue(cfg)
    for _ in range(20):
        before = dict(q.backlog)
        arr = {"voice": float(rng.uniform(0, 3)), "gaming": float(rng.uniform(0, 8)),
               "nongbr": float(rng.uniform(0, 15))}
        r = q.step(arr)
        for cls in ("gbr", "be"):
            a = sum(v for f, v in arr.items() if CLASS_OF[f] == cls)
            c = r["classes"][cls]
            lhs = c["served_mbps"] + c["dropped_mbps"] + (q.backlog[cls] - before[cls])
            assert _close(lhs, a, 1e-6), (cls, lhs, a)


def test_borrow_order():
    """When both classes are saturated, the LOWER-prio-number class gets the
    guaranteed rate and the OTHER class (higher prio number, e.g. tc prio 0 is
    checked first in our ascending-prio loop... clarify by testing both orders)
    is served first from spare capacity. Testbed convention: BE prio=0 borrows
    BEFORE GBR prio=1, so under saturation BE gets link-rate_gbr and GBR gets
    only its guaranteed rate."""
    cfg = HtbConfig(link_mbps=10.0, rate_mbps={"gbr": 2.0, "be": 1.0},
                    prio={"gbr": 1, "be": 0}, limit_pkts={"gbr": 1000, "be": 1000})
    q = HtbQueue(cfg)
    r = q.step({"voice": 0.0, "gaming": 100.0, "nongbr": 100.0})   # both saturated
    assert _close(r["classes"]["be"]["served_mbps"], 8.0, 0.05), r["classes"]["be"]
    assert _close(r["classes"]["gbr"]["served_mbps"], 2.0, 0.05), r["classes"]["gbr"]

    # swap priority: GBR borrows first now
    cfg2 = HtbConfig(link_mbps=10.0, rate_mbps={"gbr": 2.0, "be": 1.0},
                     prio={"gbr": 0, "be": 1}, limit_pkts={"gbr": 1000, "be": 1000})
    q2 = HtbQueue(cfg2)
    r2 = q2.step({"voice": 0.0, "gaming": 100.0, "nongbr": 100.0})
    assert _close(r2["classes"]["gbr"]["served_mbps"], 9.0, 0.05), r2["classes"]["gbr"]
    assert _close(r2["classes"]["be"]["served_mbps"], 1.0, 0.05), r2["classes"]["be"]


def test_gbr_recovers_when_be_throttled():
    """Throttling BE's arrival frees capacity for GBR to borrow up to ceil."""
    cur = preset("current", link_mbps=14.0)
    q = HtbQueue(cur)
    for _ in range(10):
        r = q.step({"voice": 0.12, "gaming": 12.0, "nongbr": 2.4})   # BE throttled hard
    assert r["classes"]["gbr"]["served_mbps"] > 11.5, r["classes"]["gbr"]
    assert r["classes"]["gbr"]["loss_frac"] < 0.05, r["classes"]["gbr"]


def test_buffer_cap_loss():
    """Sustained overload pins backlog at the buffer; loss = 1 - served/arrival
    once steady state is reached (guaranteed rate is all that gets through)."""
    cfg = HtbConfig(link_mbps=5.0, rate_mbps={"gbr": 1.0, "be": 1.0},
                    prio={"gbr": 1, "be": 0}, limit_pkts={"gbr": 10, "be": 10})
    q = HtbQueue(cfg)
    for _ in range(30):
        r = q.step({"voice": 0.0, "gaming": 50.0, "nongbr": 0.0})   # GBR flooded, BE idle
    c = r["classes"]["gbr"]
    assert _close(c["backlog_mbit"], cfg.buffer_mbit("gbr"), 1e-6), c
    assert _close(c["loss_frac"], 1.0 - c["served_mbps"] / c["arrival_mbps"], 1e-6), c
    assert c["served_mbps"] < 5.0 + 1e-6   # can borrow up to link ceil, never more


def test_commit_false_restores_state():
    # Large BE buffer, moderate overload -> backlog keeps GROWING each step
    # (not yet saturated), so a real state change is distinguishable from a
    # no-op. rate_be=1.0, arrival=3.0 -> backlog grows by ~2 Mbit/s.
    # BE arrival (10) exceeds the whole link (5) even after borrowing everything
    # GBR isn't using -> backlog keeps GROWING each step (not yet buffer-capped),
    # so a real state change is distinguishable from a no-op.
    cfg = HtbConfig(link_mbps=5.0, rate_mbps={"gbr": 1.0, "be": 1.0},
                    limit_pkts={"gbr": 100, "be": 100000})
    q = HtbQueue(cfg)
    arrivals = {"voice": 0.0, "gaming": 0.0, "nongbr": 10.0}
    q.step(arrivals)
    before = dict(q.backlog)
    assert before["be"] > 0.0                      # sanity: state actually advanced

    r_lookahead = q.step(arrivals, commit=False)
    assert q.backlog == before, (q.backlog, before)  # commit=False must NOT mutate state

    r_committed = q.step(arrivals, commit=True)
    assert r_committed == r_lookahead                # same inputs -> same result either way
    assert q.backlog != before                       # commit=True DOES advance state
    assert q.backlog["be"] > before["be"]


def test_determinism():
    q1 = HtbQueue(preset("current", link_mbps=20.0))
    q2 = HtbQueue(preset("current", link_mbps=20.0))
    for _ in range(15):
        r1 = q1.step({"voice": 0.1, "gaming": 11.0, "nongbr": 25.0})
        r2 = q2.step({"voice": 0.1, "gaming": 11.0, "nongbr": 25.0})
    assert r1 == r2


# ── Simulator dispatch tests ────────────────────────────────────────────────

def test_htb_metrics_keys():
    sim = Simulator(SimConfig(bottleneck="htb", capacity_mbps=14.0))
    sim.reset()
    m, _ = sim.step([1.0, 1.0, 1.0])
    legacy = Simulator(SimConfig()).step([1.0, 1.0, 1.0])[0]
    for k in legacy:
        assert k in m, f"htb metrics missing legacy key {k!r}"
    assert "queue" in m and set(m["queue"]["classes"]) == {"gbr", "be"}
    for f in ("voice", "gaming", "nongbr"):
        for sub in ("throughput_mbps", "delay_ms", "jitter_ms", "loss_frac"):
            assert sub in m[f], (f, sub)


def test_legacy_unchanged():
    """The default bottleneck='legacy' path must reproduce, bit for bit (within
    floating-point tolerance), a fixed episode recorded from the SIMULATOR
    BEFORE the B12 queue-model edit (test_data/legacy_episode.json)."""
    path = os.path.join(os.path.dirname(__file__), "test_data", "legacy_episode.json")
    with open(path) as f:
        snap = json.load(f)
    sim = Simulator(SimConfig())
    sched = congestion_schedule(snap["horizon"], seed=snap["seed"])
    sim.reset(sched)
    actions = snap["actions_cycle"]
    for i, row in enumerate(snap["rows"]):
        a = actions[i % len(actions)]
        assert _close(a, row["action"], 1e-12)
        m, done = sim.step([a, 0.7, 0.9])
        for cls in ("voice", "gaming", "nongbr"):
            for sub in ("throughput_mbps", "delay_ms", "jitter_ms", "loss_frac"):
                got, want = m[cls][sub], row[cls][sub]
                assert _close(got, want, 1e-9), (i, cls, sub, got, want)
        assert _close(m["congestion_level"], row["congestion_level"], 1e-9)
        assert _close(m["util"], row["util"], 1e-9)
        if done:
            break


if __name__ == "__main__":
    ok = True
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except AssertionError as e:
                ok = False
                print(f"FAIL {name}: {e}")
    sys.exit(0 if ok else 1)
