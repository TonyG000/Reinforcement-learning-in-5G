# Council transcript — token-bucket depth (2026-10-07)

Skill: llm-council (5 advisors, anonymized peer review, chairman). Mapping: A=Executor, B=Contrarian, C=Outsider, D=Expansionist, E=First Principles.

You are the Chairman of an LLM Council. Your job is to synthesize the work of 5 advisors and their peer reviews into a final verdict.

The question brought to the council:
---
A thesis study of a 5G downlink packet scheduler (BPF qdisc on a 20 Mbit/s N3 link; voice, cloud gaming, best-effort). 8 gaming flows replay a real cloud-gaming trace (60 frames/s, frames of 1-10 packets of ~1.3 kB, rate drifts over seconds), GFBR 2.2 Mbit/s per flow. A token-bucket stage tests per-flow / per-class / whole-link placement with one misbehaving gaming flow (2x or 4x GFBR) and 7 normal flows at 0.8x GFBR on average: do the others keep their targets? Professor's instructions: (a) give each bucket a depth that holds the largest frame; (b) confirm normal flows lose nothing to their own bucket. Measured: at rate = GFBR a normal flow needs ~393 kB (~1.4 s of rate) of depth for zero loss at 1.75 Mbit/s mean, ~1.16 MB (~4.2 s) at 2.0 Mbit/s; the largest frame is ~14 kB. Options: A depth = largest frame (normal flows lose; report as finding); B depth = smallest zero-loss depth for normal flows (>= largest frame); C frame-sized depth but rate raised above GFBR; D run both A and B. Professor dislikes results that follow from arithmetic and multi-factor changes; ~160 runs budgeted for this stage. Which option?
---

ADDITIONAL FACTS THE CHAIRMAN MUST RESPECT:
- The professor is away and explicitly instructed: do not wait or ask; make decisions and document them. So 'ask the professor' is NOT available; the recommendation must be decidable now.
- The BPF bucket is a two-colour POLICER (red packets are dropped), as specified; turning it into a shaper would be a scheduler change the professor forbade beyond the agreed plan.
- Every run replays per-rep schedules fixed by seed (reps 1..5 use different seeds and trace windows); seeds for extra reps (e.g. 6..15) are available for held-out sizing.
- Normal gaming flows average 0.8x GFBR = 1.76 Mbit/s in this scenario (the 393 kB figure was for a 1.75 Mbit/s mean).
- The professor's ranking rule counts voice miss % + gaming miss % (miss = lost or later than the delay budget), so normal-flow delay is already judged.
- Simulator exists and replays the same schedules; the plan sends to the testbed only setups that differ in the simulator.

ADVISOR RESPONSES:


**The Executor:**
Choose B; A's outcome is an offline result, not a testbed result. A is fully predictable offline: you've already replayed the schedules and know normal flows get policed. Burning testbed hours to confirm it hands the professor exactly the 'follows from arithmetic' result he's criticised. C changes rate and depth together (two factors), and the rate at which a frame-sized bucket stops hitting normal flows may land near 2x GFBR so the 2x misbehaver isn't policed at all. D adds runs whose outcome you already know. Monday: (1) write a ~30-line Python token-bucket simulator over the existing schedules, sweep depth, record normal-flow loss; that curve is A's evidence, put it in the chapter, one or two testbed confirmation runs. (2) Pick ONE fixed depth per placement, not per load point (else depth and load are confounded): largest depth any normal flow needs at the test load (~393 kB) plus 10-20% margin; class and link buckets: run summed schedules through the same simulator, they will be smaller than the sum (statistical multiplexing). (3) Check the transient: 4x misbehaver drains ~400 kB in ~0.5 s, 2x in ~1.4 s; exclude the first 2 s and say so. (4) Document: (a) and (b) conflict at rate = GFBR; (b) prioritised because it is the validity condition; (a) still met because 393 kB >= 14 kB; the conflict is reported as a finding with the simulator evidence.

**The Contrarian:**
Choose B, with two corrections, or it fails too. A is the 'follows from arithmetic' trap: you already computed it offline; spending 160 runs to confirm a spreadsheet is what the professor attacks, and it knowingly violates (b); put A's finding in the documentation offline. C has a hidden fatal flaw: the rate at which a frame-sized bucket never drops normal flows is near the trace's short-term peak, possibly >= 4.4 Mbit/s, which erases the 2x misbehaver; it also changes rate and depth together. D doubles cost for a known result. B's traps: (1) 'per load point' depth is a second factor; fix ONE depth for the stage, sized for the worst normal-flow load, document it. (2) A deep bucket stops being a policer on gaming timescales: 1.16 MB is ~0.46 s of the whole link; a misbehaver can burst that much before policing and downstream queues absorb it as latency, so report delay/jitter for normal flows, not just loss. (3) Decide how class and link bucket depths scale (sum of per-flow, sqrt N, or one flow's) — that choice largely decides the result; state it. (4) Per-flow under B is trivial (misbehaver clipped, others untouched by construction); the real experiment is per-class and whole-link where the misbehaver steals shared tokens; spend runs there.

**The Outsider:**
Choose B; report A's result as a one-paragraph offline calculation. Read (a) literally: a depth that HOLDS the largest frame is a lower bound, not an exact value; 393 kB holds 14 kB, so B satisfies both and the contradiction only exists if (a) is read as an equality. (b) tells you the intent: the bucket should police the misbehaver, not the normal flows; the frame-sized depth was a heuristic assuming smooth video. When the check fails, fix the method, not the goal. A's headline ('normal flows lose to their own bucket') is already known from the schedules — arithmetic. C moves the rate off GFBR: two factors and a different guarantee. Watch for: one depth across load points (worst case, documented); class and link buckets sized by the same zero-loss rule on their aggregate normal traffic, not 8x per-flow. Expect 'does a 1.4 s bucket let the bad flow off the hook?': at 4x GFBR excess ~6.6 Mbit/s drains it in ~0.5 s, then it is policed for the remaining ~49 s.

**The Expansionist:**
Choose B; the 393 kB vs 14 kB gap is itself a finding. The researcher has measured the burst envelope of a real cloud-gaming trace; the depth-vs-mean-load curve is a characterisation of real traffic, not arithmetic, and shows a 3GPP-style GFBR with a frame-sized burst allowance is mismatched to VBR gaming. B also unlocks: (1) multiplexing gain — zero-loss depth for the aggregate of 7 normal flows will be far below 7x393 kB, quantifying why per-class policing is cheaper and giving a principled sizing rule for class/link buckets; (2) time-to-isolation — the misbehaver gets ~1.4 s of free burst; measure how fast normal flows recover under each placement; (3) a dimensioning rule 'depth ~ k seconds of rate at load rho' others can reuse. (a) is a lower bound and B satisfies it; (b) satisfied exactly; one factor: depth set by a documented rule, rate stays GFBR. Reject C (two factors), D (re-proves the offline calculation).

**The First Principles Thinker:**
Choose B, and report A as offline analysis. The stage asks whether placement isolates normal flows from a misbehaver; placement must be the only factor, which requires each bucket to be neutral for normal flows. If the per-flow bucket drops normal packets by itself, the per-flow result is contaminated and the comparison collapses. (b) is the objective; (a) was a heuristic that the data falsified (the trace exceeds GFBR for seconds). B satisfies (a) literally (393 kB > 14 kB). A is arithmetic; C changes rate too and turns a GFBR policer into an MBR policer; D spends half the budget on A. Conditions: (1) one fixed depth per placement sized for the highest normal-flow load (2.0 Mbit/s case, ~1.16 MB), not re-tuned per load point; (2) size per-class and link buckets by the same rule (smallest zero-loss depth for the summed normal schedules at that bucket's rate). Sanity: at ~1.2 MB a 2x misbehaver exhausts the bucket in ~4 s and is then held to GFBR, well within a 50 s run.


PEER REVIEWS:

Reviewer 1: Strongest = Contrarian (deep-bucket burst ~0.46 s of link => must report normal-flow delay/jitter; class/link depth rule decides result; per-flow isolation trivial by construction); runner-up Executor. Blind spot = First Principles: sizes for 2.0 Mbit/s (1.16 MB) but test load is 0.8x GFBR ~1.76 Mbit/s (~393 kB): triple-deep, weakens policing, judges by loss only. All missed: (i) overfitting/circularity — zero-loss depth fitted on the same replayed trace makes 'lose nothing' true by construction; size on separate segments/offsets and validate on the test runs. (ii) 4x misbehaver: gaming 7x1.76+8.8 = 21.1 Mbit/s > 20 Mbit/s link before voice/BE; normal flows lose to link congestion regardless of bucket under link placement; confounds placement comparison.
Reviewer 2: Strongest = Contrarian; runner-up Executor. Blind spot = Expansionist (adds three research outputs without budget check; ignores latency); Outsider and First Principles share latency gap; Outsider's lower-bound reading of (a) may not be accepted. All missed: 4x case overloads the link (21.1 Mbit/s gaming alone) so losses come from the qdisc not the bucket; zero-loss check circular — size on held-out segments; ask the professor.
Reviewer 3: Strongest = Contrarian. Blind spot = First Principles (picks 1.16 MB, only checks drain time, never latency); Executor's 'drop the first 2 s' hides exactly the transient where shared-bucket placements hurt normal flows. All missed: ask the professor; zero-loss depth fragile (single worst moment of one replay) — check across offsets/seeds + margin; shaping vs policing (a frame-sized SHAPER delays instead of drops) as a single-factor alternative.
Reviewer 4: Strongest = Contrarian. Blind spot = First Principles (sizes for 2.0 Mbit/s case, triples depth, no latency); Expansionist claims depth curve isn't arithmetic without justification. All missed: circularity of fitted depth (itself arithmetic); BPF refill under batching/timer granularity vs offline simulation; asking the professor.
Reviewer 5: Strongest = Contrarian; runner-up Executor. Blind spot = Expansionist (scope creep, no fixed depth, no latency); First Principles' 1.16 MB error. All missed: B is also arithmetic by construction (fit on held-out segments or state a margin); policer vs shaper; asking the professor.


Produce the council verdict using this exact structure:

## Where the Council Agrees
## Where the Council Clashes
## Blind Spots the Council Caught
## The Recommendation
## The One Thing to Do First

Be direct. Don't hedge. Keep it under 450 words, bullet points.