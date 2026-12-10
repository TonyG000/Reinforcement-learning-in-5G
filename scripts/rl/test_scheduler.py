#!/usr/bin/env python3
"""test_scheduler.py — hand-derived checks for the scheduling catalogue (plain asserts, same runner as test_admission)."""
import numpy as np
from rr_queue import RrConfig
from scheduler import allocate, HierSched, SchedConfig, catalogue
from admission import Cell, AdmissionConfig, run_cell, FluidRR

def approx(a, b, tol=1e-6): return abs(a - b) <= tol

def test_allocate_fifo_is_proportional():
    a = allocate("fifo", 10.0, {"x": 15.0, "y": 5.0}, None)
    assert approx(a["x"], 7.5) and approx(a["y"], 2.5), a
    a = allocate("fifo", 30.0, {"x": 15.0, "y": 5.0}, None)          # under capacity: everyone served
    assert approx(a["x"], 15.0) and approx(a["y"], 5.0)

def test_allocate_pq_is_strict():
    a = allocate("pq", 10.0, {"lo": 8.0, "hi": 7.0}, None, order=["hi", "lo"])
    assert approx(a["hi"], 7.0) and approx(a["lo"], 3.0), a
    a = allocate("pq", 10.0, {"lo": 8.0, "hi": 12.0}, None, order=["hi", "lo"])
    assert approx(a["hi"], 10.0) and approx(a["lo"], 0.0), "lower priority starves"
    a = allocate("pq", 10.0, {"lo": 8.0, "hi": 12.0}, None, order=["hi", "lo"], floor={"lo": 0.1})
    assert approx(a["lo"], 1.0) and approx(a["hi"], 9.0), "the floor reserves 10% of the link"

def test_allocate_wrr_is_waterfill():
    a = allocate("wrr", 10.0, {"x": 15.0, "y": 15.0, "z": 1.0}, {"x": 1.0, "y": 2.0, "z": 1.0})
    assert approx(a["z"], 1.0) and approx(a["x"], 3.0) and approx(a["y"], 6.0), a

def test_wrr_wrr_equals_fluidrr():
    """outer=wrr(1,1,1)/inner=wrr must reproduce FluidRR exactly (rr3 is a catalogue entry)."""
    rr = RrConfig(link_mbps=30.0)
    flows = [(("voice", 0), "voice"), (("gaming", 0), "gaming"), (("gaming", 1), "gaming"), (("nongbr", 0), "be"), (("nongbr", 1), "be")]
    a = FluidRR(rr, flows); b = HierSched(rr, flows, SchedConfig("wrr", "wrr"))
    rng = np.random.default_rng(1)
    for _ in range(300):
        arr = {k: float(rng.uniform(0, 0.4)) for k, _ in flows}
        ra, rb = a.substep(arr, 0.01), b.substep(arr, 0.01)
        for k in ra:
            assert all(approx(x, y, 1e-9) for x, y in zip(ra[k][:3], rb[k][:3])), (k, ra[k], rb[k])

def test_pq_protects_gaming_fifo_does_not():
    c = Cell(mix=(1, 2, 2), rho=1.4, be_source="constant")
    none = AdmissionConfig(None)
    pq = run_cell(c, none, seconds=20, sched=SchedConfig("pq", "wrr"))["summary"]
    ff = run_cell(c, none, seconds=20, sched=SchedConfig("fifo", "fifo"))["summary"]
    rr = run_cell(c, none, seconds=20)["summary"]
    assert pq["gaming_loss"] < 1e-6 and pq["gaming_thr_per_ue"] > 11.99, pq
    assert ff["gaming_loss"] > 0.25, ff                     # FIFO: gaming loses its share of the overload (~1 - 1/1.4)
    assert ff["be_frac"] > pq["be_frac"], "FIFO gives best-effort more than PQ (no isolation)"
    assert rr["gaming_loss"] > pq["gaming_loss"] and rr["gaming_loss"] < ff["gaming_loss"]

def test_fifo_same_delay_for_everyone():
    rr = RrConfig(link_mbps=10.0)
    flows = [(("gaming", 0), "gaming"), (("gaming", 1), "gaming")]
    q = HierSched(rr, flows, SchedConfig("fifo", "fifo"))
    for _ in range(50):
        out = q.substep({("gaming", 0): 0.15, ("gaming", 1): 0.05}, 0.01)
    assert approx(out[("gaming", 0)][2], out[("gaming", 1)][2], 1e-9), out

def test_conservation():
    rr = RrConfig(link_mbps=20.0)
    flows = [(("voice", 0), "voice"), (("gaming", 0), "gaming"), (("nongbr", 0), "be"), (("nongbr", 1), "be")]
    for name, sc in catalogue():
        q = HierSched(rr, flows, sc)
        rng = np.random.default_rng(3)
        for _ in range(200):
            arr = {k: float(rng.uniform(0, 0.5)) for k, _ in flows}
            b0 = dict(q.backlog); out = q.substep(arr, 0.01)
            for k, _ in flows:
                srv, drop, _, _ = out[k]
                assert approx(b0[k] + arr[k] - srv - drop, q.backlog[k], 1e-9), (name, k)
            assert sum(o[0] for o in out.values()) <= 20.0 * 0.01 + 1e-9, name

def test_catalogue_labels_unique():
    names = [n for n, _ in catalogue()]
    assert len(names) == len(set(names)) == 27

def test_pq_starves_and_floor_restores():
    c = Cell(mix=(1, 4, 1), rho=1.4, be_source="constant")
    none = AdmissionConfig(None)
    pq = run_cell(c, none, seconds=20, sched=SchedConfig("pq", "wrr"))["summary"]
    fl = run_cell(c, none, seconds=20, sched=SchedConfig("pq", "wrr", starvation_floor={"be": 0.1}))["summary"]
    assert pq["be_goodput_mbps"] < 0.5, pq["be_goodput_mbps"]                       # gaming alone overloads the link
    cap_app = c.capacity_mbps() * 512 / 576
    assert abs(fl["be_goodput_mbps"] - 0.1 * cap_app) < 0.1 * cap_app * 0.05, (fl["be_goodput_mbps"], 0.1 * cap_app)

def test_outer_pq_inner_wrr_equal_gaming_shares():
    rr = RrConfig(link_mbps=20.0)
    flows = [(("gaming", 0), "gaming"), (("gaming", 1), "gaming"), (("nongbr", 0), "be")]
    q = HierSched(rr, flows, SchedConfig("pq", "wrr"))
    for _ in range(100):
        out = q.substep({("gaming", 0): 0.15, ("gaming", 1): 0.10, ("nongbr", 0): 0.2}, 0.01)
    g0, g1, b = out[("gaming", 0)][0], out[("gaming", 1)][0], out[("nongbr", 0)][0]
    assert approx(g0, 0.10, 1e-9) and approx(g1, 0.10, 1e-9) and approx(b, 0.0, 1e-9), (g0, g1, b)


def test_worst_ue_sees_inner_pq():
    """Class-average score cannot see an inner PQ starving one gaming UE; the worst-UE score must."""
    # gaming class ~8% short: shared evenly (inner wrr) every UE stays within the 10% loss tolerance; inner pq puts
    # the whole deficit on the second UE (~16% loss). Class averages are identical.
    c = Cell(mix=(1, 2, 1), rho=1.77, be_source="constant")
    none = AdmissionConfig(None)
    fair = run_cell(c, none, seconds=20, sched=SchedConfig("pq", "wrr"))["summary"]
    pq = run_cell(c, none, seconds=20, sched=SchedConfig("pq", "pq"))["summary"]
    assert abs(fair["gbr_score"] - pq["gbr_score"]) < 1e-6 and abs(fair["gaming_loss"] - pq["gaming_loss"]) < 1e-6
    assert fair["gbr_worst_ue"] > 0.99 and pq["gbr_worst_ue"] < 0.5, (fair["gbr_worst_ue"], pq["gbr_worst_ue"])


def test_queue_count_extremes():
    """K queues per class: K = #UEs reproduces one-queue-per-UE exactly, K = 1 reproduces inner FIFO; conservation."""
    flows = [(("voice", 0), "voice")] + [(("gaming", i), "gaming") for i in range(3)] + [(("nongbr", i), "be") for i in range(3)]
    rr = RrConfig(link_mbps=30.0); rng = np.random.default_rng(0)
    A = HierSched(rr, flows, SchedConfig("pq", "wrr")); B = HierSched(rr, flows, SchedConfig("pq", "wrr", queues=3))
    C = HierSched(rr, flows, SchedConfig("pq", "fifo")); D = HierSched(rr, flows, SchedConfig("pq", "wrr", queues=1))
    for _ in range(300):
        arr = {k: float(rng.uniform(0, 0.4)) for k, _ in flows}
        ra, rb, rc = A.substep(arr, 0.01), B.substep(arr, 0.01), C.substep(arr, 0.01)
        b0 = dict(D.backlog); rd = D.substep(arr, 0.01)
        assert all(approx(ra[k][0], rb[k][0], 1e-9) and approx(ra[k][1], rb[k][1], 1e-9) for k in ra)
        assert all(approx(rc[k][0], rd[k][0], 1e-9) for k in rc)
        assert all(approx(b0[k] + arr[k] - rd[k][0] - rd[k][1], D.backlog[k], 1e-9) for k in rd)

def test_queue_sharing_assignment():
    """5 gaming UEs over 2 queues: UEs 0,2,4 share queue 0 and UEs 1,3 share queue 1; each queue has half the buffer."""
    flows = [(("gaming", i), "gaming") for i in range(5)]
    q = HierSched(RrConfig(link_mbps=30.0), flows, SchedConfig("pq", "wrr", queues=2))
    assert q.groups["gaming"] == [[("gaming", 0), ("gaming", 2), ("gaming", 4)], [("gaming", 1), ("gaming", 3)]]
    assert approx(q.buf[("gaming", 0)], q.cls_buf["gaming"] / 2)


if __name__ == "__main__":
    ok = fail = 0
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            try:
                f(); print("PASS", n); ok += 1
            except Exception as e:
                print("FAIL", n, repr(e)); fail += 1
    print(f"\n{ok + fail} tests, {ok} passed, {fail} failed")
    raise SystemExit(1 if fail else 0)
