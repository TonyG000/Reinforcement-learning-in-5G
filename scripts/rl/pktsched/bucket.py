"""Two-colour single-rate token bucket (spec §6); 25 Nov 2026: two-rate three-colour marker (RFC 2698, colour-blind) added as TrTCM."""
from __future__ import annotations

# Comparison slack in bytes for float round-off (tokens >= L - EPS). The BPF side works in integer
# ns / bytes; 1e-9 byte is far below one unit there, so it never changes a decision that integer
# arithmetic would make differently except in exact-boundary cases (documented in SIM_NOTES).
EPS_BYTES = 1e-9


class TokenBucket:
    __slots__ = ("cir_bps", "cbs", "tokens", "last")

    def __init__(self, cir_bps: float, cbs_bytes: float, now: float = 0.0):
        self.cir_bps = float(cir_bps)
        self.cbs = float(cbs_bytes)
        self.tokens = float(cbs_bytes)          # a new bucket starts full
        self.last = now

    def refill(self, now: float):
        if now > self.last:
            self.tokens = min(self.cbs, self.tokens + self.cir_bps * (now - self.last) / 8.0)
            self.last = now

    def conform(self, now: float, length: int) -> bool:
        """Green iff tokens >= L after refill; green consumes L tokens."""
        self.refill(now)
        if self.tokens >= length - EPS_BYTES:
            self.tokens -= length
            return True
        return False

    def update(self, now: float, cir_bps: float, cbs_bytes: float):
        """PCF write: refill at the old rate up to now, then apply the new rate/depth in place."""
        self.refill(now)
        self.cir_bps = float(cir_bps)
        self.cbs = float(cbs_bytes)
        self.tokens = min(self.tokens, self.cbs)


GREEN, YELLOW, RED = 0, 1, 2


class TrTCM:
    """Two-rate three-colour marker (RFC 2698, colour-blind): bucket C (CIR, CBS) and bucket P (PIR, PBS).
    red if P lacks L tokens; else yellow if C lacks L (P pays); else green (both pay)."""
    __slots__ = ("c", "p")

    def __init__(self, cir_bps, cbs_bytes, pir_bps, pbs_bytes, now=0.0):
        self.c = TokenBucket(cir_bps, cbs_bytes, now)
        self.p = TokenBucket(pir_bps, pbs_bytes, now)

    def colour(self, now, length):
        self.c.refill(now); self.p.refill(now)
        if self.p.tokens < length - EPS_BYTES:
            return RED
        self.p.tokens -= length
        if self.c.tokens < length - EPS_BYTES:
            return YELLOW
        self.c.tokens -= length
        return GREEN

    def conform(self, now, length):
        return self.colour(now, length) != RED

    def update(self, now, cir_bps, cbs_bytes, pir_bps=None, pbs_bytes=None):
        self.c.update(now, cir_bps, cbs_bytes)
        if pir_bps is not None:
            self.p.update(now, pir_bps, pbs_bytes)


def _make(spec, now):
    """(cir, cbs) -> two-colour bucket; (cir, cbs, pir, pbs) -> trTCM"""
    return TokenBucket(spec[0], spec[1], now) if len(spec) == 2 else TrTCM(spec[0], spec[1], spec[2], spec[3], now)


class BucketStage:
    """One active placement (§6): 'flow' -> keyed by flow id, 'class' -> class index, 'link' -> 'link'.
    A packet whose target has no bucket passes (green)."""

    def __init__(self, placement, buckets: dict):
        self.placement = placement
        self.buckets = {}
        for target, spec in (buckets or {}).items():
            self.buckets[self._norm(target)] = _make(spec, 0.0)

    def _norm(self, target):
        if self.placement == "class":
            from .config import class_index
            return class_index(target)
        if self.placement == "link":
            return "link"
        return int(target)

    def target_of(self, flow: int, cls: int):
        p = self.placement
        if p == "flow":
            return flow
        if p == "class":
            return cls
        return "link"

    def conform(self, now: float, flow: int, cls: int, length: int) -> bool:
        b = self.buckets.get(self.target_of(flow, cls))
        return True if b is None else b.conform(now, length)

    def colour(self, now: float, flow: int, cls: int, length: int) -> int:
        """GREEN / YELLOW / RED; a two-colour bucket returns GREEN or RED, no bucket GREEN"""
        b = self.buckets.get(self.target_of(flow, cls))
        if b is None:
            return GREEN
        if isinstance(b, TrTCM):
            return b.colour(now, length)
        return GREEN if b.conform(now, length) else RED

    def set_bucket(self, now: float, placement, target_id, cir_bps: float, cbs_bytes: float):
        if placement != self.placement:
            raise ValueError(f"set_bucket placement {placement!r} != active placement {self.placement!r}")
        key = self._norm(target_id)
        b = self.buckets.get(key)
        if b is None:
            self.buckets[key] = TokenBucket(cir_bps, cbs_bytes, now)
        else:
            b.update(now, cir_bps, cbs_bytes)


def default_bucket_rates(flows: dict, C_bps: float, placement: str, be_rate_bps=None,
                         mfbr_bps=None, mean_gbr_demand_bps=None, cbs_s: float = 0.050) -> dict:
    """§6 rates for the placement comparison.

    flows: {flow_id: class_index}. GBR flows get their MFBR (voice 0.128, gaming 20 Mbit/s); best-effort
    flows get be_rate_bps (default (C - mean GBR demand) / n_BE, mean GBR demand defaulting to the sum of
    GBR MFBRs if not given). Class bucket = sum over its flows, link bucket = sum over all flows,
    CBS = 50 ms of the bucket's rate. Returns {target_id: (cir_bps, cbs_bytes)}.
    """
    from .config import DEFAULT_MFBR_BPS
    mfbr = dict(DEFAULT_MFBR_BPS if mfbr_bps is None else mfbr_bps)
    n_be = sum(1 for c in flows.values() if c == 2)
    if be_rate_bps is None and n_be:
        gbr = mean_gbr_demand_bps
        if gbr is None:
            gbr = sum(mfbr[c] for c in flows.values() if c != 2)
        be_rate_bps = max(0.0, C_bps - gbr) / n_be
    r = {f: (mfbr[c] if c != 2 else be_rate_bps) for f, c in flows.items()}
    if placement == "flow":
        agg = r
    elif placement == "class":
        agg = {}
        for f, c in flows.items():
            agg[c] = agg.get(c, 0.0) + r[f]
    elif placement == "link":
        agg = {"link": sum(r.values())}
    else:
        raise ValueError(placement)
    return {k: (v, v * cbs_s / 8.0) for k, v in agg.items()}
