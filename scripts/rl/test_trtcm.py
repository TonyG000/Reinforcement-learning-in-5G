#!/usr/bin/env python3
"""Tests for the RFC 2698 trTCM (admission.AdmissionConfig(trtcm="rfc2698")) and bit-identity of the chained variant
against results already on disk. Plain asserts, runner as test_admission.py:  python3 test_trtcm.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pandas as pd

from admission import Admission, AdmissionConfig

DT = 0.01


def drive(cfg, rate, seconds=60.0):
    a = Admission(cfg)
    q = 0.0
    for _ in range(int(seconds / DT)):
        q += a.step(rate, DT, False)
        q += a.yellow
    s = a.stats
    return {k: s[k] / seconds for k in ("offered", "admitted_green", "admitted_yellow", "dropped_red")}


def test_rfc2698_above_pir():
    r = drive(AdmissionConfig(rate_mbps=2.0, depth_s=0.05, gate="lowprio", pir_mbps=5.0, pir_depth_s=0.05, trtcm="rfc2698"), 12.0)
    assert abs(r["admitted_green"] - 2.0) < 0.02, r            # green -> CIR
    assert abs(r["admitted_yellow"] - 3.0) < 0.02, r           # excess -> PIR - CIR (PIR is the TOTAL rate)
    assert abs(r["dropped_red"] - 7.0) < 0.02, r               # red -> offered - PIR


def test_rfc2698_between_cir_and_pir():
    r = drive(AdmissionConfig(rate_mbps=2.0, depth_s=0.05, gate="lowprio", pir_mbps=5.0, pir_depth_s=0.05, trtcm="rfc2698"), 4.0)
    assert r["dropped_red"] < 1e-9, r
    assert abs(r["admitted_green"] - 2.0) < 0.02 and abs(r["admitted_yellow"] - 2.0) < 0.02, r


def test_rfc2698_below_cir():
    r = drive(AdmissionConfig(rate_mbps=2.0, depth_s=0.05, gate="lowprio", pir_mbps=5.0, pir_depth_s=0.05, trtcm="rfc2698"), 1.5)
    assert r["dropped_red"] < 1e-9 and r["admitted_yellow"] < 1e-9 and abs(r["admitted_green"] - 1.5) < 1e-6, r


def test_rfc2698_vs_chained_admitted_volume():
    """chained admits up to CIR + PIR, rfc2698 up to PIR (the documented difference)."""
    c = drive(AdmissionConfig(rate_mbps=2.0, depth_s=0.05, gate="lowprio", pir_mbps=5.0, pir_depth_s=0.05), 12.0)
    f = drive(AdmissionConfig(rate_mbps=2.0, depth_s=0.05, gate="lowprio", pir_mbps=5.0, pir_depth_s=0.05, trtcm="rfc2698"), 12.0)
    assert abs(c["admitted_green"] + c["admitted_yellow"] - 7.0) < 0.05, c
    assert abs(f["admitted_green"] + f["admitted_yellow"] - 5.0) < 0.05, f


def test_rfc2698_shared_joins_green_queue():
    a = Admission(AdmissionConfig(rate_mbps=2.0, depth_s=0.05, gate="shared", pir_mbps=5.0, pir_depth_s=0.05, trtcm="rfc2698"))
    out = sum(a.step(12.0, DT, False) for _ in range(6000))
    assert a.yellow == 0.0 and abs(out / 60.0 - 5.0) < 0.05, out


def test_rfc2698_config_guards():
    for kw in (dict(gate="none", pir_mbps=5.0), dict(gate="lowprio", pir_mbps=None), dict(gate="lowprio", pir_mbps=5.0, excess="shape")):
        try:
            AdmissionConfig(rate_mbps=2.0, trtcm="rfc2698", **kw)
        except ValueError:
            continue
        raise AssertionError(f"accepted invalid rfc2698 config {kw}")


def test_chained_bit_identical_colour_csv():
    """the default (chained) three-colour code still reproduces results/csv/colour_ablation.csv exactly."""
    import pl_colour as P
    d = pd.read_csv(os.path.join(HERE, "..", "..", "results", "csv", "colour_ablation.csv"), float_precision="round_trip")
    for arm, m, model, seed, sp in (("T4", 0.5, "light load, bursty", 2, "unseen"), ("T3", 1.0, "balanced, bursty", 5, "seen"),
                                    ("T4-Q1", 0.75, "best-effort-heavy, downloads", 7, "unseen")):
        met = P.run_one((P.arm_cfg(arm, m), model, seed, sp))[4]
        ref = d[(d.pipeline == f"{arm}@{m:g}") & (d.traffic_model == model) & (d.seed == seed) & (d.seen_or_unseen == sp)].iloc[0]
        for k in ("sla_worst_flow", "be_delivered", "starvation_rate", "be_delay_p95", "excess_share"):
            assert met[k] == ref[k] or (met[k] != met[k] and ref[k] != ref[k]), (arm, k, met[k], ref[k])


def test_chained_bit_identical_gaps_csv():
    import pl_gaps as G
    from pl_sim import pcfg
    d = pd.read_csv(os.path.join(HERE, "..", "..", "results", "csv", "gaps_designs.csv"), float_precision="round_trip")
    for p, model, seed in ((pcfg("LEGACY-OVF", "Q2", "O-SPF", "full", cir_mult=0.5, cbs_s=0.01), "gaming-heavy, bursty", 4),
                           (pcfg("ADM-2P", "Q1", "O-SP", cir_mult=0.5, cbs_s=0.01), "light load, bursty", 3)):
        met = G.job_design(("x", p, model, seed))[4]
        ref = d[(d.pipeline == G.label(p)) & (d.traffic_model == model) & (d.seed == seed)].iloc[0]
        for k in ("sla_worst_flow", "be_delivered", "starvation_rate", "gaming_delay_p95"):
            assert met[k] == ref[k], (G.label(p), k, met[k], ref[k])      # bit for bit


if __name__ == "__main__":
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith("test_") and callable(f)]
    fails = 0
    for n, f in tests:
        try:
            f(); print("PASS", n)
        except AssertionError as e:
            fails += 1; print("FAIL", n, e)
    print(f"\n{len(tests)} tests, {len(tests) - fails} passed, {fails} failed")
    sys.exit(1 if fails else 0)
