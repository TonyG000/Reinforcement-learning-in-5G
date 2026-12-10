"""Outer rule (spec §7): pick a class among the backlogged ones."""
from __future__ import annotations


class OuterSP:
    """Strict priority voice > gaming > best-effort (class index order)."""

    def select(self, backlogged, cand_deadline):
        return backlogged[0]

    def on_backlog(self, c, system_was_empty):
        pass

    def served(self, c, length, still_backlogged):
        pass


class OuterSTFQ:
    """Start-time fair queueing across classes (Goyal, Vin & Cheng 1996) with integer tags as on the BPF
    side: tag increment = L * 10^6 // w_c with w_c relative integer weights.

    On serving a packet of length L from c: V <- S_c (start tag of the packet now in service),
    F_c <- S_c + L*10^6 // w_c, and if c stays backlogged S_c <- max(V, F_c). A class becoming backlogged
    gets S_c <- max(V, F_c). Serve min S_c, ties -> class order. When the whole scheduler was empty
    (no class backlogged) V is first set to max_c F_c (Goyal et al.: V = max finish tag at idle).
    """

    def __init__(self, int_weights):
        self.w = [int(x) for x in int_weights]
        if min(self.w) < 1:
            raise ValueError("STFQ integer weights must be >= 1")
        self.S = [0] * len(self.w)
        self.F = [0] * len(self.w)
        self.V = 0

    def select(self, backlogged, cand_deadline):
        S = self.S
        best = backlogged[0]
        for c in backlogged[1:]:
            if S[c] < S[best]:
                best = c
        return best

    def on_backlog(self, c, system_was_empty):
        if system_was_empty:
            self.V = max(self.V, max(self.F))
        self.S[c] = max(self.V, self.F[c])

    def served(self, c, length, still_backlogged):
        self.V = self.S[c]
        self.F[c] = self.S[c] + (int(length) * 1000000) // self.w[c]
        if still_backlogged:
            self.S[c] = max(self.V, self.F[c])


class OuterEDF:
    """Class whose candidate head (packet the inner rule + ordering would send next) has the earliest
    deadline; ties -> class order."""

    def select(self, backlogged, cand_deadline):
        best, bd = backlogged[0], cand_deadline(backlogged[0])
        for c in backlogged[1:]:
            d = cand_deadline(c)
            if d < bd:
                best, bd = c, d
        return best

    def on_backlog(self, c, system_was_empty):
        pass

    def served(self, c, length, still_backlogged):
        pass


class OuterEDFVoiceFirst(OuterEDF):
    """(2026-10-13) Voice (class 0) whenever it has a packet; otherwise earliest deadline first between gaming and
    best-effort. Takes voice off the EDF deadline knife edge (testbed 13 Oct: EDF across classes held voice packets just
    under their 100 ms deadline and lost 35-47 % of them) while keeping EDF's ordering of gaming against best-effort."""

    def select(self, backlogged, cand_deadline):
        if backlogged[0] == 0:
            return 0
        return OuterEDF.select(self, backlogged, cand_deadline)


def float_weights(cfg, class_gfbr_sum_bps):
    """§7 weight mappings as floats (relative)."""
    ww = cfg.wfq_weights
    nc = cfg.n_classes
    if isinstance(ww, dict):
        return [float(ww.get(c, 0.0)) for c in range(nc)]
    if ww == "gbr":
        gbr = set(cfg.gbr_classes)
        w = [max(class_gfbr_sum_bps.get(c, 0.0) / cfg.C_bps, 0.01) if c in gbr else 0.0 for c in range(nc)]   # a GBR class with no flows: 1 % floor (never backlogged anyway)
        rest = max(1.0 - sum(w), 0.05)
        n_other = nc - len(gbr)
        return [x if c in gbr else rest / n_other for c, x in enumerate(w)]
    if ww == "prio":
        return [1.0 / cfg.prio_level.get(c, 90.0) for c in range(nc)]
    if ww == "pdb":
        return [1.0 / cfg.pdb_s[c] for c in range(nc)]
    raise ValueError(ww)


def integer_weights(cfg, fw):
    """Relative integer weights for the BPF-compatible tags. Explicit all-integer dict weights are used as
    given; anything else is normalised to per-mille (scale wfq_weight_scale), rounded, min 1."""
    if isinstance(cfg.wfq_weights, dict) and all(float(x).is_integer() and x >= 1 for x in fw):
        return [int(x) for x in fw]
    tot = sum(fw)
    return [max(1, int(round(cfg.wfq_weight_scale * x / tot))) for x in fw]


def make_outer(cfg, class_gfbr_sum_bps):
    if cfg.outer == "sp":
        return OuterSP()
    if cfg.outer == "edf":
        return OuterEDF()
    if cfg.outer == "edfv":
        return OuterEDFVoiceFirst()
    if cfg.outer == "wfq":
        return OuterSTFQ(integer_weights(cfg, float_weights(cfg, class_gfbr_sum_bps)))
    raise ValueError(cfg.outer)
