"""Configuration of one simulator run (spec results/pktsched/SPEC.md).

Every pipeline stage is selected by name here; the simulator builds the stage objects from this
config. A config can be given as a SimConfig or as a plain dict (see SimConfig.from_dict).
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Dict, Optional, Tuple, Union

CLASSES = ("voice", "gaming", "best-effort")          # class index 0, 1, 2 = SP priority order (§7)
CLASS_ALIASES = {
    "voice": 0, "v": 0, 0: 0,
    "gaming": 1, "g": 1, 1: 1,
    "best-effort": 2, "best_effort": 2, "be": 2, "besteffort": 2, 2: 2,
}
LATENCY_CLASSES = (0, 1)                              # voice, gaming (§5 EDF-drop, §8 misses)

DEFAULT_BUFFER = {0: 128, 1: 128, 2: 1500}            # §1, packets per class
DEFAULT_PDB_S = {0: 0.100, 1: 0.050, 2: 0.300}        # §8, TS 23.501 Table 5.7.4-1
DEFAULT_MFBR_BPS = {0: 0.128e6, 1: 20e6}              # §6 (GBR classes only)
DEFAULT_PRIO_LEVEL = {0: 20, 1: 30, 2: 90}            # §7 W-PRIO (5QI 1, 3, 9)

ORDERINGS = ("fifo", "edf", "spf")
AQMS = (None, "edf_drop", "red", "codel")
DISPATCHES = ("rr", "jsq_p", "jsq_b", "lew")
GRANULARITIES = ("packet", "flow")
INNERS = ("rr", "lqf", "ohol", "wrr")
OUTERS = ("sp", "wfq", "edf", "edfv")                       # edfv (2026-10-13): voice first, EDF between gaming and best-effort
WFQ_WEIGHTS = ("gbr", "prio", "pdb")
PLACEMENTS = (None, "flow", "class", "link")
DEADLINE_MODES = ("pdb", "vc")
LEW_RATES = ("ewma", "nominal")


def class_index(c) -> int:
    if isinstance(c, str):
        c = c.strip().lower()
    try:
        return CLASS_ALIASES[c]
    except KeyError:
        try:
            return CLASS_ALIASES[int(c)]
        except KeyError:
            return int(c)                                 # classes beyond the three named ones (2026-10-20: N classes)
        except (ValueError, TypeError):
            raise ValueError(f"unknown class {c!r}") from None


@dataclass
class ClassConfig:
    n_queues: int = 1
    buffer_pkts: Optional[int] = None        # class buffer B_c; None -> §1 default
    ordering: str = "fifo"                   # §5
    aqm: Optional[str] = None                # §5 add-on: None | edf_drop | red | codel
    dispatch: str = "rr"                     # §3, ignored (and never instantiated) when n_queues == 1
    granularity: str = "packet"              # §3
    inner: str = "rr"                        # §4, ignored (and never instantiated) when n_queues == 1
    wrr_weights: Optional[Tuple[float, ...]] = None   # DRR weights per queue (inner == "wrr")

    def validate(self, c: int, latency=LATENCY_CLASSES):
        if self.n_queues < 1:
            raise ValueError("n_queues must be >= 1")
        for name, val, allowed in (("ordering", self.ordering, ORDERINGS), ("aqm", self.aqm, AQMS),
                                   ("dispatch", self.dispatch, DISPATCHES),
                                   ("granularity", self.granularity, GRANULARITIES),
                                   ("inner", self.inner, INNERS)):
            if val not in allowed:
                raise ValueError(f"class {CLASSES[c] if c < len(CLASSES) else c}: {name}={val!r} not in {allowed}")
        if self.aqm == "edf_drop" and c not in latency:
            raise ValueError("EDF-drop applies to latency classes only (§5)")
        if self.n_queues > 1 and self.inner == "wrr":
            if self.wrr_weights is None or len(self.wrr_weights) != self.n_queues:
                raise ValueError("inner=wrr needs wrr_weights with one weight per queue")


@dataclass
class SimConfig:
    C_bps: float = 20e6                                  # link rate, wire bits/s (§1)
    l_max_bytes: int = 1500                              # maximum packet size (credit, DRR quantum, CoDel MTU)
    link_credit_s: Optional[float] = None                # B_link; None -> 2 * l_max * 8 / C (§1)
    classes: Dict[int, ClassConfig] = field(default_factory=lambda: {c: ClassConfig() for c in range(3)})
    outer: str = "sp"                                    # §7
    wfq_weights: Union[str, Dict[int, float]] = "gbr"    # §7 mapping or explicit {class: weight}
    wfq_weight_scale: int = 1000                         # float weights -> relative integers (per-mille), see SIM_NOTES
    deadline_mode: str = "pdb"                           # §8
    pdb_s: Dict[int, float] = field(default_factory=lambda: dict(DEFAULT_PDB_S))
    gfbr_bps: Dict[int, float] = field(default_factory=lambda: dict(DEFAULT_MFBR_BPS))  # per GBR class
    gfbr_flow_bps: Dict[int, float] = field(default_factory=dict)                      # per-flow override
    prio_level: Dict[int, float] = field(default_factory=lambda: dict(DEFAULT_PRIO_LEVEL))
    # token bucket (§6): one active placement; buckets = {target_id: (cir_bps, cbs_bytes)}
    bucket_placement: Optional[str] = None
    buckets: Dict = field(default_factory=dict)              # {target: (cir, cbs)} two-colour, or (cir, cbs, pir, pbs) trTCM (25 Nov 2026)
    yellow_frac: float = 0.5                                 # trTCM: yellow packets admitted only while the class backlog is below this fraction of its limit
    # LEW service-rate estimate (§3)
    lew_rate: str = "ewma"
    lew_tau_s: float = 0.100
    lew_floor_frac: float = 0.01
    # RED (§5)
    red_wq: float = 2.0 ** -9                            # §11: EWMA weight 2^-9
    red_max_p: float = 0.1
    red_min_frac: float = 0.25
    red_max_frac: float = 0.75
    # CoDel (§5, RFC 8289)
    codel_target_s: float = 0.005
    codel_interval_s: float = 0.100
    class_limit: Dict[int, int] = field(default_factory=dict)  # shared class limit in packets (2026-10-07); absent/0 = per-queue limits
    # 2026-10-20 (N classes): which classes are latency-bound (deadline misses, EDF-drop) and which carry a guarantee
    # (GFBR, EDF-VC deadlines, GBR token buckets, GBR weights); None = the three-class defaults (0, 1)
    latency_classes: Optional[Tuple[int, ...]] = None
    gbr_classes: Optional[Tuple[int, ...]] = None
    seed: int = 0                                        # RED coin flips only
    t_end: Optional[float] = None                        # None -> run until every queue drains
    check_invariants: bool = True

    # ------------------------------------------------------------------
    def __post_init__(self):
        self.classes = {class_index(k): (v if isinstance(v, ClassConfig) else ClassConfig(**v))
                        for k, v in self.classes.items()}
        for c in range(max(3, (max(self.classes) + 1) if self.classes else 3)):
            self.classes.setdefault(c, ClassConfig())
        if self.latency_classes is None:
            self.latency_classes = tuple(LATENCY_CLASSES)
        if self.gbr_classes is None:
            self.gbr_classes = tuple(LATENCY_CLASSES)
        self.latency_classes = tuple(class_index(c) for c in self.latency_classes)
        self.gbr_classes = tuple(class_index(c) for c in self.gbr_classes)
        self.pdb_s = {class_index(k): float(v) for k, v in self.pdb_s.items()}
        for c in self.classes:
            self.pdb_s.setdefault(c, 0.300)
        self.gfbr_bps = {class_index(k): float(v) for k, v in self.gfbr_bps.items()}
        self.prio_level = {class_index(k): float(v) for k, v in self.prio_level.items()}
        if isinstance(self.wfq_weights, dict):
            self.wfq_weights = {class_index(k): float(v) for k, v in self.wfq_weights.items()}

    @property
    def n_classes(self) -> int:
        return max(self.classes) + 1

    @property
    def credit_s(self) -> float:
        if self.link_credit_s is not None:
            return float(self.link_credit_s)
        return 2.0 * self.l_max_bytes * 8.0 / self.C_bps

    def buffer_of(self, c: int) -> int:
        cc = self.classes[c]
        return int(cc.buffer_pkts if cc.buffer_pkts is not None else DEFAULT_BUFFER.get(c, 128))

    def queue_cap(self, c: int) -> int:
        """§1: class buffer split evenly over its queues, rounded down, min 1."""
        return max(1, self.buffer_of(c) // self.classes[c].n_queues)

    def validate(self):
        if self.C_bps <= 0:
            raise ValueError("C_bps must be > 0")
        for c, cc in self.classes.items():
            cc.validate(c, self.latency_classes)
        for name, val, allowed in (("outer", self.outer, OUTERS), ("deadline_mode", self.deadline_mode, DEADLINE_MODES),
                                   ("bucket_placement", self.bucket_placement, PLACEMENTS),
                                   ("lew_rate", self.lew_rate, LEW_RATES)):
            if val not in allowed:
                raise ValueError(f"{name}={val!r} not in {allowed}")
        for c, cc in self.classes.items():
            if self.outer in ("edf", "edfv") and cc.n_queues > 1 and cc.inner == "wrr":
                raise ValueError("§11: EDF across classes is not combined with inner WRR")
        if isinstance(self.wfq_weights, str) and self.wfq_weights not in WFQ_WEIGHTS:
            raise ValueError(f"wfq_weights={self.wfq_weights!r} not in {WFQ_WEIGHTS}")

    @classmethod
    def from_dict(cls, d: dict) -> "SimConfig":
        d = dict(d)
        if "classes" in d:
            d["classes"] = {k: (v if isinstance(v, ClassConfig) else ClassConfig(**v)) for k, v in d["classes"].items()}
        return cls(**d)

    def to_dict(self) -> dict:
        return asdict(self)
