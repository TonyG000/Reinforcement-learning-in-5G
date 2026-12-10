#!/usr/bin/env python3
"""test_sla_margin.py — plain-assert tests for the Aug-2026 plan Section 3 fix.
Run: python3 scripts/rl/test_sla_margin.py   (no pytest needed)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sla import m_thr, demand_target, windowed_margin, flow_submetrics, DEFAULT_PROFILES, check_table5


def test_table5():
    out = check_table5()
    want = dict(active_old=0.9, active_new=0.9, idle_old=0.05, idle_new=1.0)
    assert all(abs(out[k] - v) < 1e-9 for k, v in want.items()), out


def test_old_margin_is_special_case():
    # tx unknown -> identical to the old delivered/target margin, so old results reproduce
    for thr in (0.0, 3.3, 9.0, 10.0, 12.0):
        assert m_thr(thr, 10.0) == m_thr(thr, 10.0, float("nan"))
    # tx >= target -> identical too (nothing changes for any experiment run so far)
    assert m_thr(9.0, 10.0, 12.0) == m_thr(9.0, 10.0)


def test_demand_target():
    assert demand_target(10.0, 12.0) == 10.0
    assert demand_target(10.0, 0.5) == 0.5
    assert demand_target(10.0) == 10.0
    assert m_thr(0.5, 10.0, 0.0) == 1.0        # source sent nothing: nothing to violate


def test_profiles_match_plan_table2():
    v, g = DEFAULT_PROFILES["voice"], DEFAULT_PROFILES["gaming"]
    assert v.pdb_ms == 100.0 and abs(v.gbr_mbps - 0.064) < 1e-12
    assert g.pdb_ms == 50.0 and g.gbr_mbps == 10.0


def test_flow_submetrics_threads_tx():
    idle = flow_submetrics("gaming", delay_ms=10.0, loss_frac=0.0, thr_mbps=0.5, tx_mbps=0.5)
    assert idle["thr"] == 1.0
    old = flow_submetrics("gaming", delay_ms=10.0, loss_frac=0.0, thr_mbps=0.5)
    assert abs(old["thr"] - 0.05) < 1e-9


def test_windowed_margin_2000ms():
    # 1-s intervals; gaming target 10. Source ON at 12 for 4 s, OFF (0) for 4 s; network
    # delivers 9 while ON, 0 while OFF. The old margin would charge every OFF window.
    tx = [12, 12, 12, 12, 0, 0, 0, 0]
    dl = [9,  9,  9,  9,  0, 0, 0, 0]
    m = windowed_margin(dl, tx, 10.0, window_s=2.0, dt_s=1.0)
    assert len(m) == 7
    assert all(abs(x - 0.9) < 1e-9 for x in m[:3])          # fully-ON windows: 9/min(12,10)
    assert abs(m[3] - 0.75) < 1e-9                          # straddling window: mean dl 4.5 / min(mean tx 6, 10)
    assert all(x == 1.0 for x in m[4:])                     # fully-OFF windows: nothing asked, nothing owed
    old = [m_thr(sum(dl[i:i+2]) / 2, 10.0) for i in range(7)]
    assert all(x == 0.0 for x in old[4:])                   # the phantom violation the plan describes


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); print("ok  ", name)
            except AssertionError as e:
                fails += 1; print("FAIL", name, e)
    sys.exit(1 if fails else 0)
