#!/usr/bin/env python3
"""
traffic_model.py — traffic as a DISTRIBUTION, not a number (the professor's ask).

A TrafficModel is a named family: how many UEs, how they split across voice / gaming / best-effort (a Dirichlet, so
the ratio itself is random), the load, and the per-class source family with its parameter ranges. sample(rng) draws
one concrete admission.Cell from it. Conclusions are then stated per model ("for this distribution, this pipeline"),
averaged over the draws, with the per-draw oracle giving the regret of any fixed choice.

    from traffic_model import MODELS
    cells = [MODELS["gaming-heavy, bursty"].sample(rng) for _ in range(12)]
"""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np

from admission import Cell


@dataclass
class TrafficModel:
    name: str
    n_ue: tuple = (5, 9)                                   # inclusive range of UEs in the cell (voice + gaming + BE)
    mix_alpha: tuple = (1.0, 2.0, 2.0)                     # Dirichlet over (voice, gaming, best-effort) shares
    rho: tuple = (1.1, 1.4)                                # load range: average offered / link
    be_families: tuple = ("constant", "onoff", "pareto", "trace_netflix", "trace_amazon", "trace_download")
    gaming_families: tuple = ("constant", "onoff", "trace")
    be_duty: tuple = (0.3, 0.7)
    be_period_s: tuple = (1.0, 4.0)
    gaming_duty: tuple = (0.3, 0.7)
    gaming_period_s: tuple = (0.5, 2.0)
    pareto_alpha: tuple = (1.3, 1.8)
    heavy: dict | None = None                              # {class: (lo, hi)}: UE 0 of the class sends U(lo, hi) x its rate
    concentration: float = 10.0                            # Dirichlet concentration multiplier: mix_alpha x this. 1 = the loose
                                                           # first version (a "balanced" draw could come out gaming-heavy);
                                                           # 10 keeps every draw close to the model's typical split
    note: str = ""

    def sample(self, rng: np.random.Generator) -> Cell:
        n = int(rng.integers(self.n_ue[0], self.n_ue[1] + 1))
        share = rng.dirichlet(np.asarray(self.mix_alpha, dtype=float) * self.concentration)
        counts = np.floor(share * n).astype(int)
        counts[np.argmax(share)] += n - counts.sum()
        counts = np.maximum(counts, 1)                     # every class present (the SLA is per class)
        nv, ng, nn = (int(x) for x in counts)
        return Cell(mix=(nv, ng, nn), rho=float(rng.uniform(*self.rho)),
                    be_source=str(rng.choice(self.be_families)), gaming_source=str(rng.choice(self.gaming_families)),
                    be_onoff_duty=float(rng.uniform(*self.be_duty)), be_onoff_period_s=float(rng.uniform(*self.be_period_s)),
                    gaming_onoff_duty=float(rng.uniform(*self.gaming_duty)), gaming_onoff_period_s=float(rng.uniform(*self.gaming_period_s)),
                    pareto_alpha=float(rng.uniform(*self.pareto_alpha)),
                    heavy={c: float(rng.uniform(*r)) for c, r in self.heavy.items()} if self.heavy else None,
                    police_gbr_mbr=True)


MODELS = {m.name: m for m in [
    TrafficModel("balanced, smooth", mix_alpha=(1, 2, 2), be_families=("constant",), gaming_families=("constant",),
                 note="equal-ish shares, constant-rate sources: the textbook case"),
    TrafficModel("balanced, bursty", mix_alpha=(1, 2, 2), be_families=("onoff", "pareto"), gaming_families=("onoff", "trace"),
                 note="equal-ish shares, on/off and heavy-tailed best-effort, frame-level gaming"),
    TrafficModel("gaming-heavy, smooth", mix_alpha=(1, 6, 1), be_families=("constant",), gaming_families=("constant",),
                 note="most UEs are gaming; the protected class dominates the link"),
    TrafficModel("gaming-heavy, bursty", mix_alpha=(1, 6, 1), be_families=("onoff", "trace_netflix"), gaming_families=("trace", "onoff"),
                 note="most UEs are gaming and they burst: the regime admission could not fix"),
    TrafficModel("best-effort-heavy, streaming", mix_alpha=(1, 1, 6), be_families=("trace_netflix", "trace_amazon"), gaming_families=("constant", "trace"),
                 note="a few GBR users under a flood of video streams"),
    TrafficModel("best-effort-heavy, downloads", mix_alpha=(1, 1, 6), be_families=("trace_download", "constant"), gaming_families=("constant",),
                 note="a few GBR users under bulk downloads"),
    TrafficModel("voice-heavy", mix_alpha=(6, 1, 1), n_ue=(8, 14), rho=(1.0, 1.3), be_families=("onoff", "constant"), gaming_families=("constant", "onoff"),
                 note="many voice UEs (tiny rates, tight delay): does the scheduler need to know?"),
    TrafficModel("gaming heavy hitter", mix_alpha=(1, 3, 2), n_ue=(6, 10), rho=(1.0, 1.3), be_families=("onoff", "constant"),
                 gaming_families=("constant", "trace"), heavy={"gaming": (2.0, 4.0)},
                 note="one gaming UE sends 2-4x its share (a misconfigured or greedy client): isolation within the class"),
    TrafficModel("best-effort heavy hitter", mix_alpha=(1, 2, 3), n_ue=(6, 10), rho=(1.1, 1.4), be_families=("constant", "trace_download"),
                 gaming_families=("constant", "onoff"), heavy={"nongbr": (3.0, 6.0)},
                 note="one best-effort UE floods at 3-6x the others: does best-effort fairness need round robin?"),
    TrafficModel("light load, bursty", mix_alpha=(1, 2, 2), rho=(0.8, 1.05), be_families=("onoff", "pareto", "trace_netflix"), gaming_families=("onoff", "trace"),
                 note="near or under capacity on average; only bursts congest"),
]}


if __name__ == "__main__":
    rng = np.random.default_rng(0)
    for name, m in MODELS.items():
        cs = [m.sample(rng) for _ in range(6)]
        print(f"{name:32s} " + "  ".join(f"{c.mix} ρ{c.rho:.2f} {c.be_source[:6]}/{c.gaming_source[:5]}" for c in cs[:4]))
