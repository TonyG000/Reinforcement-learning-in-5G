#!/usr/bin/env python3
"""
test_admission.py — hand-derived checks for the admission stage (admission.py).
Same runner as test_rr_queue.py: plain asserts, test_* discovered from globals().
"""
import math, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from admission import (TokenBucket, Admission, AdmissionConfig, SourceSpec, Source, FluidRR, Cell,
                       make_admission, calculus_admission, run_cell, ENCAP, class_admission,
                       DEFAULT_GAMING_CIR_MBPS, GAMING_YELLOW_S)
from rr_queue import RrQueue, RrConfig


def _close(a, b, tol):
    return abs(a - b) <= tol


# ── 1. token bucket arithmetic ───────────────────────────────────────────────

def test_bucket_starts_full_and_caps_at_depth():
    tb = TokenBucket(rate_mbps=10.0, depth_mbit=5.0)
    assert tb.tokens == 5.0
    tb.refill(1.0)                                  # +10 Mbit would exceed the cap
    assert tb.tokens == 5.0
    assert tb.take(3.0) == 3.0 and _close(tb.tokens, 2.0, 1e-12)
    assert tb.take(5.0) == 2.0 and _close(tb.tokens, 0.0, 1e-12)   # only what is there


def test_policer_admits_exactly_depth_plus_rate_times_time():
    """40 Mbps into a bucket of rate 10 Mbps, depth 0.5 s (5 Mbit): over 3 s exactly
    5 + 10*3 = 35 Mbit passes and 120 - 35 = 85 Mbit is dropped at the gate."""
    a = Admission(AdmissionConfig(rate_mbps=10.0, depth_s=0.5))
    dt, n = 0.01, 300
    admitted = sum(a.step(40.0, dt, False) for _ in range(n))
    assert _close(admitted, 35.0, 1e-6), admitted
    assert _close(a.stats["dropped"], 85.0, 1e-6), a.stats["dropped"]


def test_policer_never_binds_below_rate():
    a = Admission(AdmissionConfig(rate_mbps=10.0, depth_s=0.05))
    admitted = sum(a.step(9.0, 0.01, False) for _ in range(500))
    assert _close(admitted, 45.0, 1e-9) and a.stats["dropped"] == 0.0


def test_depth_irrelevant_for_constant_traffic_within_rate():
    """A constant source at or below the rate sees no difference between any two depths."""
    outs = []
    for d in (0.01, 1.2):
        a = Admission(AdmissionConfig(rate_mbps=10.0, depth_s=d))
        outs.append(sum(a.step(10.0, 0.01, False) for _ in range(1000)))
    assert _close(outs[0], outs[1], 1e-9), outs


def test_shaper_conserves_and_saturates():
    """Shaping at 10 Mbps with a 1 s FIFO under 40 Mbps for 3 s: admitted 5 + 30 = 35 Mbit,
    the FIFO holds 10 Mbit (its cap), the remaining 75 Mbit is dropped only once the FIFO is full."""
    a = Admission(AdmissionConfig(rate_mbps=10.0, depth_s=0.5, excess="shape", shaper_s=1.0))
    dt, n = 0.01, 300
    admitted = sum(a.step(40.0, dt, False) for _ in range(n))
    assert _close(admitted, 35.0, 1e-6), admitted
    assert _close(a.held, 10.0, 1e-6), a.held
    assert _close(a.stats["dropped"], 120.0 - 35.0 - 10.0, 1e-6), a.stats["dropped"]
    assert _close(a.stats["offered"], admitted + a.held + a.stats["dropped"], 1e-6)


def test_shaper_drains_when_source_stops():
    a = Admission(AdmissionConfig(rate_mbps=10.0, depth_s=0.01, excess="shape", shaper_s=1.0))
    for _ in range(100):
        a.step(40.0, 0.01, False)                   # fill the FIFO (bucket depth negligible)
    held = a.held
    assert held > 5.0
    drained = sum(a.step(0.0, 0.01, False) for _ in range(200))   # 2 s at 10 Mbps drains 20 > held
    assert _close(drained, held, 1e-6) and _close(a.held, 0.0, 1e-9)


def test_yellow_tier_follows_the_gate():
    """3-color: excess is admitted while the gate is open and dropped (police) when it is closed."""
    a = Admission(AdmissionConfig(rate_mbps=10.0, depth_s=0.01, gate="protected"))
    open_out = sum(a.step(40.0, 0.01, True) for _ in range(100))
    assert _close(open_out, 40.0, 1e-6), open_out                 # everything through, 10 green + 30 yellow
    assert _close(a.stats["admitted_yellow"], 30.0 - 0.1, 0.11)   # the bucket's 0.1 Mbit head start is green
    closed_out = sum(a.step(40.0, 0.01, False) for _ in range(100))
    assert _close(closed_out, 10.0, 1e-6), closed_out
    assert _close(a.stats["dropped"], 30.0, 1e-6)


# ── 2. sources ───────────────────────────────────────────────────────────────

def test_onoff_source_keeps_the_average_rate():
    rng = np.random.default_rng(1)
    s = Source(SourceSpec("onoff", 20.0, duty=0.5, period_s=2.0), rng)
    dt = 0.01
    total = sum(s.rate(dt) for _ in range(1000)) * dt              # 10 s = 5 whole periods
    assert _close(total, 200.0, 2.0), total                        # within one sub-step per period
    assert s.spec.peak_mbps() == 40.0


def test_gaming_onoff_keeps_the_on_rate():
    s = SourceSpec("onoff", 12.0, duty=0.5, period_s=1.0, fixed_on_rate=True)
    assert s.peak_mbps() == 12.0 and s.average_mbps() == 6.0


def test_pareto_source_mean_on_and_average_rate():
    rng = np.random.default_rng(7)
    spec = SourceSpec("pareto", 20.0, alpha=1.5, mean_on_s=1.0)
    s = Source(spec, rng)
    ons = [s._draw(True) for _ in range(20000)]
    assert 0.85 < np.mean(ons) < 1.15, np.mean(ons)                # heavy tail: slow but real convergence
    assert min(ons) >= 1.0 / 3.0 - 1e-9                            # Pareto scale x_m = mean*(alpha-1)/alpha
    s = Source(spec, np.random.default_rng(3))
    dt = 0.01
    avg = sum(s.rate(dt) for _ in range(200000)) * dt / 2000.0     # 2000 s
    assert 17.0 < avg < 23.0, avg                                  # long-run average within 15% of 20 Mbps
    assert spec.peak_mbps() == 40.0


# ── 3. FluidRR reproduces the validated queue model ──────────────────────────

def test_fluidrr_matches_rrqueue_for_constant_arrivals():
    cfg = RrConfig(link_mbps=45.8)
    load = {"voice": [0.135], "gaming": [13.5, 13.5], "nongbr": [5.0, 40.0]}
    q1 = RrQueue(RrConfig(link_mbps=45.8))
    flows = [(("voice", 0), "voice"), (("gaming", 0), "gaming"), (("gaming", 1), "gaming"),
             (("nongbr", 0), "be"), (("nongbr", 1), "be")]
    q2 = FluidRR(cfg, flows)
    rates = {("voice", 0): 0.135, ("gaming", 0): 13.5, ("gaming", 1): 13.5, ("nongbr", 0): 5.0, ("nongbr", 1): 40.0}
    for _ in range(4):
        r1 = q1.step(load)
        served = {k: 0.0 for k in rates}
        dropped = {k: 0.0 for k in rates}
        for _ in range(100):
            out = q2.substep({k: v * 0.01 for k, v in rates.items()}, 0.01)
            for k, (s, d, _, _) in out.items():
                served[k] += s
                dropped[k] += d
    for f, idx in (("gaming", 0), ("nongbr", 0), ("nongbr", 1)):
        sub = r1["flows"][f]["subflows"][idx]
        assert _close(sub["throughput_mbps"], served[(f, idx)], 1e-9), (f, idx, sub["throughput_mbps"], served[(f, idx)])
        assert _close(sub["dropped_mbps"], dropped[(f, idx)], 1e-9), (f, idx)
        assert _close(sub["backlog_mbit"], q2.backlog[(f, idx)], 1e-9), (f, idx)


# ── 4. the pipeline ──────────────────────────────────────────────────────────

def test_pipeline_reproduces_the_validated_rho14_point():
    """Sweep A rho 1.4, constant sources, no admission: the queue model validated against the
    testbed gives gaming 10.15 Mbps per UE (measured 9.77) and 15.4% loss (measured 18.6%)."""
    c = Cell(mix=(1, 2, 2), rho=1.4)
    s = run_cell(c, make_admission(c, None), seed=0, seconds=12, warmup_s=4)["summary"]
    assert _close(s["gaming_thr_per_ue"], 10.15, 0.05), s["gaming_thr_per_ue"]
    assert _close(s["gaming_loss"], 0.154, 0.006), s["gaming_loss"]
    assert _close(s["be_goodput_mbps"], 20.3, 0.2), s["be_goodput_mbps"]     # 22.83 wire -> 20.3 app
    assert _close(s["gaming_delay_rtt_ms"], 27.4, 0.6), s["gaming_delay_rtt_ms"]   # validated: model 27.3 vs testbed 26.9 ms


def test_pipeline_conservation_per_run():
    """For every class: offered = delivered + dropped at admission + dropped in the queue + what is
    still queued or held, to within the buffers."""
    c = Cell(mix=(1, 2, 2), rho=1.2, be_source="onoff")
    adm = make_admission(c, 1.0, 0.05, excess="shape")
    r = run_cell(c, adm, seed=1, seconds=20, warmup_s=0)
    for f in ("voice", "gaming", "nongbr"):
        tx = sum(x[f]["tx_mbps"] for x in r["per_sec"])
        thr = sum(x[f]["thr_mbps"] for x in r["per_sec"])
        drop = sum(x[f]["drop_admission_mbps"] + x[f]["drop_queue_mbps"] for x in r["per_sec"])
        residual = tx - thr - drop
        assert residual >= -1e-6, (f, residual)
        assert residual <= 7.0 + (adm.shaper_s * adm.rate_mbps * 2 if f == "nongbr" else 0.0), (f, residual)


def test_calculus_depth_equals_the_flow_buffer():
    c = Cell(mix=(1, 2, 2), rho=1.2)
    adm = calculus_admission(c)
    per_ue_buf_app = c.be_buffer_mbit_per_flow() * ENCAP
    assert _close(adm.depth_s * adm.rate_mbps, per_ue_buf_app, 1e-9)
    assert _close(adm.rate_mbps, c.residual_mbps() / 2, 1e-9)


def test_residual_matches_testbed_convention():
    """rho 1.2 on the 1:2:2 mix is tc 53.43 Mbit (sweeps.capacity_for_rho); app-layer capacity is
    ENCAP times that; best-effort's residual is what gaming and voice leave: 23.38 Mbps."""
    c = Cell(mix=(1, 2, 2), rho=1.2)
    assert _close(c.capacity_mbps(), 53.43, 0.01)
    assert _close(c.residual_mbps(), 53.43 * ENCAP - 24.12, 0.02)


def test_gate_protected_equals_no_admission_when_gaming_is_safe():
    """If gaming never backlogs, the protected gate is always open, so every excess is admitted
    as yellow and the result equals no admission at all."""
    c = Cell(mix=(1, 1, 4), rho=1.0, be_source="onoff")
    a = run_cell(c, make_admission(c, 0.5, 0.05, gate="protected"), seed=2, seconds=15)["summary"]
    b = run_cell(c, make_admission(c, None), seed=2, seconds=15)["summary"]
    assert a["gaming_loss"] < 1e-6 and b["gaming_loss"] < 1e-6
    assert _close(a["be_goodput_mbps"], b["be_goodput_mbps"], 1e-6), (a["be_goodput_mbps"], b["be_goodput_mbps"])


def test_seeds_change_bursty_runs_but_not_constant_ones():
    c1 = Cell(mix=(1, 2, 2), rho=1.2, be_source="pareto")
    c0 = Cell(mix=(1, 2, 2), rho=1.2, be_source="constant")
    adm = make_admission(c1, None)
    p1 = run_cell(c1, adm, seed=1, seconds=15)["summary"]["be_goodput_mbps"]
    p2 = run_cell(c1, adm, seed=2, seconds=15)["summary"]["be_goodput_mbps"]
    k1 = run_cell(c0, make_admission(c0, None), seed=1, seconds=15)["summary"]["be_goodput_mbps"]
    k2 = run_cell(c0, make_admission(c0, None), seed=2, seconds=15)["summary"]["be_goodput_mbps"]
    assert p1 != p2 and k1 == k2


# ── two-rate three-colour buckets (CIR/PIR), per-class admission ────────────

def test_pir_none_matches_pre_pir_baseline():
    """pir_mbps=None (unbounded PIR, i.e. line rate) must reproduce the pre-PIR behaviour exactly: every
    CIR-excess byte reaches the yellow queue, none is dropped as 'red'. Regression guard so every earlier
    grid (run before PIR existed) stays comparable."""
    c = Cell(mix=(1, 2, 2), rho=1.4, be_source="onoff")
    per_ue = c.residual_mbps() / 2 * 0.5
    adm = AdmissionConfig(rate_mbps=per_ue, depth_s=0.05, gate="lowprio", excess="shape", shaper_s=1.0, pir_mbps=None)
    r = run_cell(c, adm, seed=3, seconds=20)["summary"]
    assert r["be_drop_admission_frac"] < 1e-9, "PIR=None must never produce a 'red' (admission-stage) drop"


def test_pir_at_line_rate_matches_pir_none():
    """A PIR bucket sized at (or above) the link's own capacity never binds, so it must give byte-identical
    results to pir_mbps=None -- the two are the same physical statement (\"no peak ceiling\")."""
    c = Cell(mix=(1, 2, 2), rho=1.4, be_source="onoff")
    per_ue = c.residual_mbps() / 2 * 0.5
    base = dict(rate_mbps=per_ue, depth_s=0.05, gate="lowprio", excess="shape", shaper_s=1.0)
    for seed in range(3):
        a = run_cell(c, AdmissionConfig(**base, pir_mbps=None), seed=seed, seconds=20)["summary"]
        b = run_cell(c, AdmissionConfig(**base, pir_mbps=c.capacity_mbps() * 10), seed=seed, seconds=20)["summary"]
        assert _close(a["gbr_score"], b["gbr_score"], 1e-9) and _close(a["be_frac"], b["be_frac"], 1e-9), (a, b)


def test_pir_below_cir_excess_is_dropped_red():
    """A PIR bucket set to bind (below what CIR-excess would need) must measurably reduce best-effort
    delivery relative to PIR=None -- the 'red' tier is a real, distinct drop path, not a no-op."""
    c = Cell(mix=(1, 2, 2), rho=1.4, be_source="onoff")
    per_ue = c.residual_mbps() / 2 * 0.5
    base = dict(rate_mbps=per_ue, depth_s=0.05, gate="lowprio", excess="shape", shaper_s=1.0)
    unbounded = run_cell(c, AdmissionConfig(**base, pir_mbps=None), seed=0, seconds=20)["summary"]["be_frac"]
    bound = run_cell(c, AdmissionConfig(**base, pir_mbps=per_ue * 1.1), seed=0, seconds=20)["summary"]["be_frac"]
    assert bound < unbounded - 0.02, (bound, unbounded)


def test_pir_must_be_at_least_cir():
    try:
        AdmissionConfig(rate_mbps=5.0, pir_mbps=4.0)
        assert False, "PIR < CIR must raise"
    except ValueError:
        pass


def test_class_buckets_off_reproduces_old_default_exactly():
    """cell.class_buckets defaults to False; every pre-existing cell/grid used this default, so it must
    still give byte-identical results (voice and gaming get no admission bucket at all)."""
    c_old = Cell(mix=(1, 2, 2), rho=1.4, be_source="onoff", gaming_source="onoff")
    c_new = Cell(mix=(1, 2, 2), rho=1.4, be_source="onoff", gaming_source="onoff", class_buckets=False)
    per_ue = c_old.residual_mbps() / 2 * 0.5
    adm = AdmissionConfig(rate_mbps=per_ue, depth_s=0.05, gate="lowprio", excess="shape", shaper_s=1.0)
    for seed in range(3):
        a = run_cell(c_old, adm, seed=seed, seconds=20)["summary"]
        b = run_cell(c_new, adm, seed=seed, seconds=20)["summary"]
        assert a == b or (_close(a["gbr_score"], b["gbr_score"], 1e-12) and _close(a["be_frac"], b["be_frac"], 1e-12))
    assert class_admission(c_old) == {}, "class_admission() must be a no-op when class_buckets is off"


def test_gaming_cir_cannot_go_below_its_guarantee():
    """Item 3's hard constraint, enforced by construction, not by penalty: a gaming_admission with CIR below
    the GBR guarantee must be rejected outright, never merely scored badly."""
    c = Cell(mix=(1, 2, 2), rho=1.4, class_buckets=True,
            gaming_admission=AdmissionConfig(DEFAULT_GAMING_CIR_MBPS - 0.1, gate="lowprio"))
    try:
        class_admission(c)
        assert False, "gaming CIR below the guarantee must raise"
    except ValueError:
        pass
    # at or above the guarantee is fine
    c2 = Cell(mix=(1, 2, 2), rho=1.4, class_buckets=True,
             gaming_admission=AdmissionConfig(DEFAULT_GAMING_CIR_MBPS, gate="lowprio"))
    class_admission(c2)   # must not raise


def test_gaming_excess_never_scored_into_gbr():
    """Raising gaming's CIR above its guarantee, or constraining its excess to the yellow tier, must never
    change gbr_score -- the whole point of class_admission()'s split is that only the green (CIR) tier is
    SLA-relevant. Checked directly: three very different gaming CIR settings, same GBR score."""
    c = Cell(mix=(1, 2, 2), rho=1.2, be_source="onoff", gaming_source="constant", class_buckets=True)
    per_ue = c.residual_mbps() / 2 * 0.5
    adm = AdmissionConfig(rate_mbps=per_ue, depth_s=0.05, gate="lowprio", excess="shape", shaper_s=1.0)
    scores = []
    for cir in (DEFAULT_GAMING_CIR_MBPS, DEFAULT_GAMING_CIR_MBPS + 5, c.tx["gaming"] + 20):
        cc = Cell(**{**vars(c), "gaming_admission": AdmissionConfig(cir, depth_s=0.2, gate="lowprio",
                                                                     excess="shape", shaper_s=GAMING_YELLOW_S)})
        scores.append(run_cell(cc, adm, seed=1, seconds=20)["summary"]["gbr_score"])
    assert all(_close(s, scores[0], 1e-9) for s in scores), scores


def test_gaming_yellow_buffer_stays_shallow_regardless_of_excess_mode():
    """Gaming's yellow-queue buffer (GAMING_YELLOW_S) is fixed and small by construction, unlike
    best-effort's (which can be up to shaper_s=1.0 s): the 50 ms PDB must never be put at risk by a deep
    held bucket, the R3 finding from real hardware."""
    c = Cell(mix=(1, 2, 2), rho=1.4, class_buckets=True,
            gaming_admission=AdmissionConfig(DEFAULT_GAMING_CIR_MBPS, gate="lowprio", excess="shape", shaper_s=5.0))
    cfgs = class_admission(c)
    assert cfgs["gaming"].yellow_buffer_s() <= GAMING_YELLOW_S + 1e-9, \
        "gaming's own AdmissionConfig.shaper_s must not leak into class_admission()'s output"


def test_3colour_pir_range_reaches_line_rate():
    """The 3colour action must be able to express the unbounded yellow tier: a CIR-multiple PIR cap red-drops
    what the lowest-priority queue could carry, and gives PIR=0 (no yellow tier at all) whenever CIR=0."""
    from admission_env import action_to_admission
    for c in (Cell(mix=(1, 4, 1), rho=1.4), Cell(mix=(2, 3, 4), rho=1.2)):
        top = action_to_admission(c, np.array([-1.0, -1.0, 0.0, 1.0]), "3colour")
        assert abs(top.pir_mbps - c.capacity_mbps()) < 1e-6
        for a3 in np.linspace(-1, 1, 9):
            adm = action_to_admission(c, np.array([-1.0, -1.0, 0.0, a3]), "3colour")
            assert adm.pir_mbps >= adm.rate_mbps - 1e-12
    c0 = Cell(mix=(1, 4, 1), rho=1.4)
    c0.residual_mbps = lambda: 0.0
    assert action_to_admission(c0, np.array([-1.0, -1.0, 0.0, 1.0]), "3colour").pir_mbps > 0.0


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    failed = 0
    for n, f in tests:
        try:
            f()
            print("PASS", n)
        except Exception as e:
            failed += 1
            print("FAIL", n, "->", repr(e))
    print(f"\n{len(tests)} tests, {len(tests) - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)
