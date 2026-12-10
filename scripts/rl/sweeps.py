#!/usr/bin/env python3
"""
sweeps.py — the single source of truth for the Aug-2026 sweep design (plan §1.4).

Every experiment point is described by two derived ratios instead of a scenario
name (plan §1.1):
    rho       = aggregate transmission rate / N3 capacity      (how congested)
    gbr_share = sum of guaranteed rates     / N3 capacity      (feasible at all?)

Baseline B (plan Table 2): 1 voice + 2 gaming + 2 best-effort UEs.
    voice   5QI-1 GBR 64 kbps, sends ~0.1 Mbps (0.12 incl. headers), PDB 100 ms
    gaming  5QI-3 GBR 10 Mbps, sends 12 Mbps,                        PDB 50 ms
    BE      5QI-9 no GBR,      sends 20 Mbps
Aggregate transmission ~64.1 Mbps, sum of guarantees ~20.06 Mbps.

The N3 capacity is NOT part of the baseline (plan §1.2); it is derived per point
from the target rho or gbr_share. Sweeps that hold capacity "at baseline" use the
ANCHOR capacity C_B = capacity at rho = ANCHOR_RHO (1.2 -> ~53 Mbps, gbr_share
0.38): congested enough for the policies to differ, guarantee comfortably feasible,
and B/C/E1/E2 then share one row with Sweep A (plan rev-2 §1.2).

This module is used by BOTH the simulator (to_sim_cfg) and the testbed harness
(to_testbed_cfg) so a point is the same object in both. `python3 sweeps.py` prints
the tables that appear in the plan (rev 2, Table 3 / Appendix).
"""
from __future__ import annotations
from dataclasses import dataclass, field, asdict

# ── Baseline B ────────────────────────────────────────────────────────────────
GBR_MBPS = {"voice": 0.064, "gaming": 10.0, "nongbr": 0.0}      # guaranteed rates
MBR_FIXED = {"voice": 0.128, "gaming": 20.0}                    # provisioned MBR of the GBR flows (unchanged)
HEURISTIC_MIN_STEP = 0.70                                       # PCF ladder's hardest step (fraction of MBR)
TX_MBPS  = {"voice": 0.12,  "gaming": 12.0, "nongbr": 20.0}     # per-UE transmission rates
PDB_MS   = {"voice": 100.0, "gaming": 50.0}                     # 3GPP 5QI-1 / 5QI-3
FIVEQI   = {"voice": 1, "gaming": 3, "nongbr": 9}
BASE_MIX = (1, 2, 2)                                            # (voice, gaming, nongbr) UEs
ANCHOR_RHO = 1.2                                                # defines C_B

# Plan Table 3 ranges
RANGES = {
    "A":  [0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4],   # rho, via capacity
    "A2": [0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4],   # rho, via BE transmission rate (robustness variant, §1.5)
    "B":  [1, 2, 3, 4],                          # number of BE UEs sharing 40 Mbps
    "C":  [1, 2, 3],                             # number of gaming UEs
    "D":  [0.5, 0.75, 1.0, 1.25],                # gbr_share, via capacity
    "E1": [1.0, 0.75, 0.5, 0.25],                # BE duty cycle, average rate fixed
    "E2": [1.0, 0.75, 0.5, 0.25],                # one gaming source's duty cycle, ON rate fixed
    "S":  [5, 10, 20, 30],                       # SYSTEM SCALE: total UEs at rho = ANCHOR_RHO, capacity C_B,
                                                 # mix proportions fixed (1:2:2), per-UE rate scaled by 5/N.
                                                 # Stresses the gNB/UE/UPF per packet and per session, not the queue.
}
PLAN_SECTION = {"A": "1.5", "A2": "1.5", "B": "1.6", "C": "1.7", "D": "1.8", "E1": "1.9", "E2": "1.9",
                "S": "stress"}
B_TOTAL_BE_MBPS = 40.0


@dataclass
class SweepPoint:
    sweep: str
    value: float
    mix: tuple                     # (nv, ng, nn)
    tx: dict                       # per-UE transmission rate (Mbps) per class; for ON/OFF = AVERAGE
    capacity_mbps: float
    rho: float
    gbr_share: float
    label: str
    plan_section: str
    duty: dict = field(default_factory=lambda: {"voice": 1.0, "gaming": 1.0, "nongbr": 1.0})
    bursty_gaming_flows: int = 0   # E2: how many gaming sources are ON/OFF (1)
    on_rate: dict = field(default_factory=dict)   # per-class ON-period rate when duty < 1
    note: str = ""

    # Provisioned rate limits (MBR) — plan rev-2 §1.2: the best-effort MBR is provisioned at
    # the flow's PEAK transmission rate at this point (ON-rate when bursty), so static is
    # unshaped at N3 and the heuristic's 0.70 step can bind. GBR flows keep fixed MBRs.
    @property
    def be_mbr_mbps(self) -> float:
        return self.on_rate.get("nongbr", self.tx["nongbr"])

    @property
    def mbr_mbps(self) -> dict:
        return {"voice": MBR_FIXED["voice"], "gaming": MBR_FIXED["gaming"], "nongbr": self.be_mbr_mbps}

    @property
    def aggregate_tx(self) -> float:
        return aggregate_tx(self.mix, self.tx)

    @property
    def gbr_sum(self) -> float:
        return gbr_sum(self.mix)

    @property
    def feasible(self) -> bool:
        return self.gbr_share <= 1.0

    def as_dict(self) -> dict:
        d = asdict(self)
        d.update(aggregate_tx_mbps=round(self.aggregate_tx, 3), gbr_sum_mbps=round(self.gbr_sum, 3),
                 feasible=self.feasible, mbr_mbps=self.mbr_mbps,
                 heuristic_can_bind=bool(HEURISTIC_MIN_STEP * self.be_mbr_mbps < self.tx["nongbr"] / max(self.duty["nongbr"], 1e-9)))
        return d


# ── ratio helpers ─────────────────────────────────────────────────────────────
def aggregate_tx(mix, tx=None) -> float:
    tx = tx or TX_MBPS
    nv, ng, nn = mix
    return nv * tx["voice"] + ng * tx["gaming"] + nn * tx["nongbr"]


def gbr_sum(mix) -> float:
    nv, ng, nn = mix
    return nv * GBR_MBPS["voice"] + ng * GBR_MBPS["gaming"] + nn * GBR_MBPS["nongbr"]


def rho(capacity_mbps, mix=BASE_MIX, tx=None) -> float:
    return aggregate_tx(mix, tx) / capacity_mbps


def gbr_share(capacity_mbps, mix=BASE_MIX) -> float:
    return gbr_sum(mix) / capacity_mbps


def capacity_for_rho(target_rho, mix=BASE_MIX, tx=None) -> float:
    return aggregate_tx(mix, tx) / target_rho


def capacity_for_gbr_share(target_share, mix=BASE_MIX) -> float:
    return gbr_sum(mix) / target_share


def anchor_capacity(anchor_rho: float = ANCHOR_RHO) -> float:
    """C_B: the capacity every 'capacity at baseline' sweep uses (B, C, E1, E2)."""
    return capacity_for_rho(anchor_rho)


def _mk(sweep, value, mix, tx, cap, **kw) -> SweepPoint:
    r = aggregate_tx(mix, tx) / cap
    g = gbr_sum(mix) / cap
    lab = kw.pop("label", f"{sweep}_{value:g}")
    return SweepPoint(sweep=sweep, value=value, mix=tuple(mix), tx=dict(tx), capacity_mbps=cap,
                      rho=r, gbr_share=g, label=lab, plan_section=PLAN_SECTION[sweep], **kw)


# ── the sweeps (plan Table 3) ─────────────────────────────────────────────────
def sweep_points(sweep: str, values=None, anchor_rho: float = ANCHOR_RHO) -> list:
    sweep = sweep.upper()
    values = list(values) if values is not None else RANGES[sweep]
    C_B = anchor_capacity(anchor_rho)
    pts = []
    if sweep == "A":            # move capacity, everything else at baseline
        for r in values:
            pts.append(_mk("A", r, BASE_MIX, TX_MBPS, capacity_for_rho(r)))
    elif sweep == "A2":         # robustness variant: capacity fixed at C_B, scale BE tx to hit rho
        nv, ng, nn = BASE_MIX
        for r in values:
            be = (r * C_B - nv * TX_MBPS["voice"] - ng * TX_MBPS["gaming"]) / nn
            tx = dict(TX_MBPS, nongbr=max(0.0, be))
            pts.append(_mk("A2", r, BASE_MIX, tx, C_B, note="capacity fixed; BE tx scaled"))
    elif sweep == "B":          # fragment a fixed 40 Mbps BE flood across n UEs, capacity C_B
        nv, ng, _ = BASE_MIX
        for n in values:
            tx = dict(TX_MBPS, nongbr=B_TOTAL_BE_MBPS / n)
            pts.append(_mk("B", n, (nv, ng, int(n)), tx, C_B, label=f"B_{int(n)}BE"))
    elif sweep == "C":          # add gaming UEs at C_B (rho and gbr_share co-vary, reported)
        nv, _, nn = BASE_MIX
        for g in values:
            pts.append(_mk("C", g, (nv, int(g), nn), TX_MBPS, C_B, label=f"C_{int(g)}G",
                           note="rho and gbr_share move together (plan §1.7)"))
    elif sweep == "D":          # cross the feasibility boundary via capacity
        for s in values:
            pts.append(_mk("D", s, BASE_MIX, TX_MBPS, capacity_for_gbr_share(s), label=f"D_share{s:g}"))
    elif sweep == "E1":         # BE ON/OFF at fixed AVERAGE 20 Mbps, capacity C_B
        for d in values:
            p = _mk("E1", d, BASE_MIX, TX_MBPS, C_B, label=f"E1_duty{d:g}",
                    duty={"voice": 1.0, "gaming": 1.0, "nongbr": d},
                    on_rate={"nongbr": TX_MBPS["nongbr"] / d})
            pts.append(p)
    elif sweep == "E2":         # ONE gaming source ON/OFF at fixed ON rate 12 Mbps -> average falls
        nv, ng, nn = BASE_MIX
        for d in values:
            avg_g = TX_MBPS["gaming"] * d                     # the bursty source's average
            # aggregate uses 1 bursty + (ng-1) continuous gaming sources
            agg = nv * TX_MBPS["voice"] + avg_g + (ng - 1) * TX_MBPS["gaming"] + nn * TX_MBPS["nongbr"]
            p = SweepPoint(sweep="E2", value=d, mix=BASE_MIX, tx=dict(TX_MBPS), capacity_mbps=C_B,
                           rho=agg / C_B, gbr_share=gbr_sum(BASE_MIX) / C_B, label=f"E2_duty{d:g}",
                           plan_section="1.9", duty={"voice": 1.0, "gaming": d, "nongbr": 1.0},
                           bursty_gaming_flows=1, on_rate={"gaming": TX_MBPS["gaming"]},
                           note="one gaming source ON/OFF; average demand falls with duty (plan §1.9)")
            pts.append(p)
    elif sweep == "S":          # system scale: N UEs in the baseline proportions, capacity C_B, rho held at the anchor
        base_n = sum(BASE_MIX)
        for n in values:
            n = int(n)
            if n % base_n:
                raise ValueError(f"sweep S: {n} UEs is not a multiple of the baseline mix size {base_n}")
            k = n // base_n
            mix = tuple(m * k for m in BASE_MIX)
            tx = {c: v * base_n / n for c, v in TX_MBPS.items()}
            pts.append(_mk("S", n, mix, tx, C_B, label=f"S_{n}UE",
                           note="system scale: per-UE rate shrinks with N so rho stays at the anchor; "
                                "GBR flows are judged against min(tx, GBR)"))
    else:
        raise ValueError(f"unknown sweep {sweep!r}; choose from {list(RANGES)}")
    return pts


# ── adapters ──────────────────────────────────────────────────────────────────
def _bw(mbps: float) -> str:
    """iperf3 -b string. Voice-scale rates in K, others in M."""
    if mbps < 1.0:
        return f"{int(round(mbps * 1000))}K"
    return f"{mbps:g}M"


def to_testbed_cfg(p: SweepPoint) -> dict:
    """The dict testbed_eval.py consumes: split, per-UE iperf rates, tc rate, + ratios."""
    return dict(split=tuple(p.mix),
                bw=(_bw(p.tx["voice"]), _bw(p.tx["gaming"]), _bw(p.tx["nongbr"])),
                tc=f"{p.capacity_mbps:.2f}mbit", be_mbr_mbps=p.be_mbr_mbps, mbr_mbps=p.mbr_mbps,
                rho=p.rho, gbr_share=p.gbr_share, label=p.label, plan_section=p.plan_section,
                duty=dict(p.duty), on_rate=dict(p.on_rate), bursty_gaming_flows=p.bursty_gaming_flows,
                sweep=p.sweep, value=p.value)


def to_sim_cfg(p: SweepPoint, base=None):
    """(SimConfig, counts, per-UE offered dict) for simulator.Simulator / env.SliceEnv.
    Aggregate GBR/MBR scale with UE counts exactly as make_scenario_cfg does."""
    import dataclasses
    from simulator import SimConfig
    base = base or SimConfig()
    nv, ng, nn = p.mix
    cfg = dataclasses.replace(
        base, capacity_mbps=p.capacity_mbps,
        gbr_voice=GBR_MBPS["voice"] * nv, gbr_gaming=GBR_MBPS["gaming"] * ng,
        nongbr_target_mbps=base.nongbr_target_mbps * nn,
        # provisioned BE MBR = peak tx (plan rev-2 §1.2); the action scales THIS, as on the testbed
        nongbr_mbr_min=base.nongbr_mbr_min * nn, nongbr_mbr_max=p.be_mbr_mbps * nn,
        gaming_mbr_min=base.gaming_mbr_min * ng, gaming_mbr_max=base.gaming_mbr_max * ng,
        voice_mbr_min=base.voice_mbr_min * nv, voice_mbr_max=base.voice_mbr_max * nv,
    )
    return cfg, (nv, ng, nn), dict(p.tx)


def manifest(p: SweepPoint, **extra) -> dict:
    """Per-run manifest fields (plan rev-2: every run carries its ratios + rationale)."""
    d = p.as_dict()
    d.update(baseline_mix=BASE_MIX, gbr_mbps=GBR_MBPS, tx_baseline_mbps=TX_MBPS, pdb_ms=PDB_MS,
             fiveqi=FIVEQI, anchor_rho=ANCHOR_RHO, anchor_capacity_mbps=round(anchor_capacity(), 3))
    d.update(extra)
    return d


# ── tables ────────────────────────────────────────────────────────────────────
def table(sweep: str, values=None) -> str:
    pts = sweep_points(sweep, values)
    hdr = ["point", "mix v/g/be", "tx per UE v/g/be (Mbps)", "aggregate tx", "capacity", "rho", "GBR share", "feasible", "BE MBR"]
    rows = [hdr, ["---"] * len(hdr)]
    for p in pts:
        rows.append([p.label, "/".join(map(str, p.mix)),
                     f'{p.tx["voice"]:g}/{p.tx["gaming"]:g}/{p.tx["nongbr"]:.3g}',
                     f"{p.aggregate_tx:.1f}", f"{p.capacity_mbps:.1f}", f"{p.rho:.2f}", f"{p.gbr_share:.2f}",
                     "yes" if p.feasible else "NO", f"{p.be_mbr_mbps:g}"])
    return "\n".join("| " + " | ".join(r) + " |" for r in rows)


def check_plan_numbers():
    """Assert the numbers written in the plan (rev 2, Appendix A / to-do item A3)."""
    A = {p.value: p for p in sweep_points("A")}
    assert [round(A[r].capacity_mbps) for r in RANGES["A"]] == [80, 71, 64, 58, 53, 49, 46], [A[r].capacity_mbps for r in RANGES["A"]]
    assert [round(A[r].gbr_share, 2) for r in RANGES["A"]] == [0.25, 0.28, 0.31, 0.34, 0.38, 0.41, 0.44]
    D = {p.value: p for p in sweep_points("D")}
    assert [round(D[s].capacity_mbps) for s in RANGES["D"]] == [40, 27, 20, 16]
    assert [round(D[s].rho, 1) for s in RANGES["D"]] == [1.6, 2.4, 3.2, 4.0]
    C = {p.value: p for p in sweep_points("C")}
    assert [round(C[g].rho, 2) for g in RANGES["C"]] == [0.98, 1.20, 1.42]
    assert [round(C[g].gbr_share, 2) for g in RANGES["C"]] == [0.19, 0.38, 0.56]
    B = sweep_points("B")
    assert all(abs(p.rho - ANCHOR_RHO) < 1e-9 for p in B) and all(abs(p.gbr_share - B[0].gbr_share) < 1e-9 for p in B)
    assert [round(p.tx["nongbr"], 1) for p in B] == [40.0, 20.0, 13.3, 10.0]
    assert all(p.as_dict()["heuristic_can_bind"] for sw in ("A", "B", "C", "D", "E1", "E2") for p in sweep_points(sw))
    E2 = {p.value: p for p in sweep_points("E2")}
    assert [round(E2[d].rho, 2) for d in RANGES["E2"]] == [1.20, 1.14, 1.09, 1.03], [E2[d].rho for d in RANGES["E2"]]
    return True


if __name__ == "__main__":
    import sys
    which = sys.argv[1:] or list(RANGES)
    print(f"Baseline B mix={BASE_MIX} aggregate tx={aggregate_tx(BASE_MIX):.2f} Mbps, "
          f"sum GBR={gbr_sum(BASE_MIX):.3f} Mbps, anchor rho={ANCHOR_RHO} -> C_B={anchor_capacity():.2f} Mbps\n")
    for s in which:
        print(f"### Sweep {s}  (plan §{PLAN_SECTION[s.upper()]})\n{table(s)}\n")
    print("plan-number check:", check_plan_numbers())
