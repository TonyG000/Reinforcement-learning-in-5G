# Blockers that cannot be fixed inside this simulator results package

## B1. Hardware / testbed confirmation of the headline scheduling conclusions (review round 1, issue 8)

What is missing: a run of the recommended design (token bucket off, one FIFO per class with the pooled buffer, strict
priority V > G > BE) and its main alternatives (per-flow queues, 10 % floor, WFQ with CIR weights) on the Open5GS /
UERANSIM testbed, on a subset of the ten traffic models, with the same metrics.

Why it is not fixed here: the spec (§8, §9) defers larger hardware tests to a later stage, and a testbed campaign
needs the shared cluster, the traffic generators on the second PC and the UPF tc configuration, which are operated by
the team rather than by this analysis. All results in `SUMMARY.md` are simulator results (fluid model, validated
against a packet-level model in §7); they are labelled as such.

## B2. Positioning against prior work (review round 1, issue 8)

What is missing: a related-work comparison with multi-class scheduling (strict priority, WFQ/DRR, class-based
queueing) and learned schedulers/controllers, and a statement of novelty.

Why it is not fixed here: novelty against the literature is a property of the research contribution, not of the
evidence; no rerun or new measurement can resolve it. The spec does not ask for it in this round.
