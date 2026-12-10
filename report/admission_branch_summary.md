# Admission-stage branch summary (Sep 2026)

Covers the work from the question *"did we reach conclusions for what token buckets are best for what
distribution? if so is scale the next step?"* up to 27 Sep 2026.

## 1. Starting point: conclusions from the token-bucket grids

The oracle grids (synthetic sources + real 5G traces) had already answered the "which bucket for which
distribution" question:

- Rate: a constant fraction of the residual capacity (capacity minus GBR demand) works across distributions.
- Excess handling: shape with a shallow buffer for bursty best-effort, police for smooth sources.
- Rate 0.5× residual when gaming itself is bursty.
- Gaming-heavy + bursty cells cannot be fixed by admission alone.

Instead of scaling up right away, the work went toward making the study rigorous enough for a top venue
(the `/goal` "SIGCOMM, not CoNEXT" framing). Disk space was freed for this, following the shared-PC rules
(HF OCR models, SignLang and Mostafa's data were kept).

## 2. The yellow tier (lowest-priority queue)

- **Mechanism:** best-effort traffic above its bucket rate is not dropped. It goes into a fourth,
  lowest-priority queue that is served only when every other queue is empty (`gate="lowprio"`).
- **Result:** one fixed setting (rate 0.5× residual, yellow tier on) matches the per-cell oracle in almost
  every cell.
- **Hardware:** validated on the testbed with stock `tc` (`N3Colour`). The in-UPF version was built in a k8s
  pod with a hostPath overlay, with no docker needed. Two build problems were fixed along the way: gcc was
  missing, and libmicrohttpd / libcurl versions did not match.
- **Bug fixed:** the UPF QFI detection read kubectl logs, which rotate within minutes. It is now cached right
  after a bounce and fails loudly on a miss.
- **Bug found, not fixed:** in-UPF `mode=shape` corrupts gaming's delivery (78–98% loss). That campaign was
  stopped and the result disclosed rather than published.

## 3. The report (PDF + artifact) and review fixes

- Delivered as a PDF (`report/yellow_tier_report.pdf`) and an artifact, per the "PDF now" request.
- **Unfair comparison fixed:** the RL agent had been compared against the fixed yellow tier without having
  the yellow-tier lever itself. The gate was added to its action space and the agent retrained. It now
  beats the fixed policy by reacting within an episode.
- **Factual fixes:** loose point ranges, a table aggregated differently from its figure, a caption with the
  wrong colours, an unexplained baseline, the 2/3-colour oracle vs the full oracle, and a novelty reframe
  (RFC 8622 already defines a lower-effort class; the new part is that 3GPP QoS cannot express it).
- **PDF gotcha:** wide tables clip silently in print because there is no scroll. Rendered pages are now
  always checked visually.

## 4. Two measurements that had been missing

**Best-effort delay under the yellow tier**, byte-weighted per source:

- Netflix-like and bursty sources are fine: 6–15% of bytes wait more than 1 s.
- Constant-rate downloads are the bad case: 66% of bytes wait more than 1 s.
- Unweighted max-delay statistics were misleading (a single near-empty tick showed 688 s), so all tail
  statistics are now byte-weighted.

**Score compression:** GBR means around 0.98–0.99 hid real differences between policies. Headline tables were
recomputed three ways:

- on pressured cells only (cells where no admission gives GBR < 0.95),
- with a strict 1% loss objective,
- with worst-case values next to the means.

In that view the yellow tier beats the best fixed 2/3-colour bucket by about 13 GBR points, not 1–3.

## 5. CIR/PIR and per-class buckets (the "Changes I want" spec)

**Built** in `admission.py` and `admission_env.py`, all off by default so old results reproduce exactly:

- **Three-colour buckets:** green up to CIR, yellow up to PIR, red above PIR is always dropped.
- **Per-class buckets:**
  - Voice has a fixed bucket at its MBR.
  - Gaming has CIR ≥ its guarantee, PIR at line rate, and a yellow buffer forced shallow.
  - Best-effort is unchanged.
- **Constraints enforced by construction, not by penalty:** PIR ≥ CIR and gaming CIR ≥ guarantee.
- **Scoring:** gaming's excess above CIR is reported separately and not scored into GBR.
- **Tests:** 26/26 pass.

**Pre-training diagnostics** (requested before any training):

1. **The gaming-CIR lever works.** It looked inert because the default 0.2 s bucket absorbed every burst, so
   there was no excess for it to act on. With a shallow bucket it acts immediately.
2. **Gaming's excess is about 99% dropped, not delayed** (real PSNow/Stadia traces), because it shares the
   yellow queue with much larger best-effort volume.
   - Frames finishing within 50 ms: 0.4–6% for PSNow, 58–70% for Stadia.
   - Gaming reorder window: 2–6%.
   - This bears directly on the pending reward formula.
3. **Voice's bucket never binds:** zero loss across all 54 cells. The simulator's voice source has no jitter,
   though, so this is not proof against real jitter.
4. **2-colour vs 3-colour ablation:** made a fixed property of the environment (`colour_mode`), with the same
   4 best-effort action dimensions in both arms.

**Reward-formula proposal: awaiting your sign-off.** Score gaming only on its green (CIR) tier and do not
score its excess either way. Finding 2 raises whether dropped excess should carry a penalty. No
`class_buckets=True` agent has been trained yet.

## 6. "What is better, 2-colour or 3-colour?" (best-effort's own bucket)

Two PPO agents, identical except `colour_mode`: seed 1, 600k steps, 12 envs, same reward and families.
Gaming was untouched (`class_buckets=False`).

**First result.** 3-colour won on every aggregate:

| | GBR (pressured cells) | BE throughput (pressured cells) |
|---|---|---|
| 2-colour | 0.970 | 20% |
| 3-colour | 0.979 | 34% |

**"Very similar though — something is not right?"** Checking what each agent actually chose per decision
turned up two things:

- **Identical GBR is expected.** Both agents pick the same CIR (the rate floor), and the yellow tier cannot
  affect GBR by design.
- **The 3-colour arm was handicapped.** PIR was mapped as CIR×(1+headroom), which caps it at 3×CIR:
  - The agent sat pinned at that cap and red-dropped 50–94% of best-effort traffic that the lowest-priority
    queue could have carried for free.
  - When CIR = 0, PIR was also 0, so the yellow tier disappeared entirely.
  - A side bias in the other direction: PIR tokens were not carried across decisions.

**Fix.** `PIR = CIR + u·(link − CIR)` with u ∈ [0,1], so the top of the range is line rate and PIR ≥ CIR still
holds by construction. PIR tokens are now carried across decisions. Added a regression test (26/26 pass).

**Rerun (28 Sep).** Only the 3-colour arm was retrained. The 2-colour arm never reads PIR, so it stays a
valid control. The old checkpoint is kept as `ppo_admission_3colour_pir3x.zip`. Results are in
`sla_compare_rr3/admission_agent/eval_colour_ablation_v2.json`. Pressured cells, synthetic / traces:

| | GBR mean | GBR worst | strict (≥0.99) rate | BE throughput |
|---|---|---|---|---|
| 2-colour | 0.970 / 0.963 | 0.785 / 0.772 | 0.30 / 0.19 | 19.7% / 37.1% |
| 3-colour, capped (old) | 0.979 / 0.968 | 0.781 / 0.778 | 0.56 / 0.42 | 33.7% / 49.0% |
| 3-colour, fixed (new) | 0.977 / 0.967 | 0.781 / 0.778 | 0.56 / 0.42 | 38.1% / 52.0% |
| fixed yellow tier | 0.973 / 0.975 | 0.639 / 0.688 | 0.56 / 0.58 | 38.4% / 48.5% |

- **The conclusion holds and the gap widens.** 3-colour beats 2-colour by about 18 points of BE throughput
  on synthetic pressured cells and 15 on traces, with GBR the same or better.
- **Per cell:** 3-colour gives more BE throughput in 96% / 100% of pressured cells. Its GBR is higher in
  35–41% of them and lower in 7–15% (0.5-point margin).
- **The fix helped BE only.** Lifting the PIR cap added 3–4 points of BE throughput and left GBR unchanged,
  as expected, since the yellow tier cannot take capacity from GBR.
- **Against the fixed yellow tier:** the 3-colour agent matches its BE throughput and has a much better worst
  case (0.78 vs 0.64–0.69). On traces the fixed yellow tier still has the higher mean GBR and strict rate.

**Caveat.** Both arms hit the lowest allowed rate (0.25× residual) in pressured cells. The limit is the same
for both, so the comparison is fair, but neither agent can go lower.

## 7. Open items

- Your sign-off on the gaming reward formula, now informed by the ~99%-dropped excess finding.
- After that, the full evaluation:
  - strict 1% grid and real gaming-trace grid,
  - mean, worst case and bottom-10%,
  - pressured-only view,
  - 1.5% loss-floor rerun,
  - yellow-tier delay reported next to everything.
- The in-UPF `mode=shape` bug (corrupts gaming delivery) is still unfixed.
- More gaming traces: the earlier set was lost in a PC2 reboot.

## Key files

- `scripts/rl/admission.py`: simulator (buckets, three colours, per-class buckets).
- `scripts/rl/admission_env.py`: RL environment, action mappings, `colour_mode`.
- `scripts/rl/train_admission_agent.py`: training (`--colour-mode`, `--class-buckets`).
- `scripts/rl/eval_admission_agent.py`: evaluation (`--colour-mode`, `--colour-mode2`).
- `scripts/rl/test_admission.py`: 26 tests.
- `scripts/rl/measure_be_delay.py`, `pressured_reanalysis.py`, `measure_gaming_excess.py`: the new
  measurement scripts.
- Results in `sla_compare_rr3/`: `admission_agent/eval_colour_ablation.json` (first ablation run),
  `be_delay/`, `gaming_excess/`, `pressured_reanalysis.json`.
