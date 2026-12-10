# Pre-registration of the confirmatory S6 evaluation (round 5)

Written on 2026-09-27 **before** any run on scenario seeds 20–59; those seeds have never been used (training uses
seeds ≥ 1000, tuning 1000–1019, all earlier evaluation 0–19). Machine-readable copy: `results/csv/s6_prereg.json`
(sha256 `7d4e865db74ae976d4364a7cc95a6d5d870526e5b3035f6f4be2b3fe80a2b86f`), read verbatim by `scripts/rl/pl_s6.py confirm`; results go to `results/csv/controllers_confirm.csv`
and `results/csv/s6_confirm_tests.csv`.

Fixed in advance (all chosen on training traffic or on seeds 0–19 only):
* controllers: fixed winner `ADM-0|Q1/scaled|O-SP`; best fixed design of the infeasible stratum on seeds 0–19
  `ADM-0|Q2/split|O-SP` (6.5 rule over the 32 menu designs, `s6_vs_best_fixed.csv`); no-starvation fixed
  `ADM-0|Q1/scaled|O-SPF`; simple rule (threshold 0.4, floor 0.05); toggle rule on `Q2/full` (threshold 0.4); RL checkpoint
  `ppo_chooser_s2.zip` (selected on training traffic).
* scenarios: 10 traffic models × seeds 20–59, paired seen and unseen sets; strata by the `feasibility` column.
* claim rule: better in the stated direction, |relative| ≥ 5 %, 95 % bootstrap CI of the paired difference excludes 0,
  worst-flow SLA not lower by more than 2 pp; a hypothesis is **confirmed only if it passes on both sets**.

| id | stratum | controller | vs | metric | expected direction |
|---|---|---|---|---|---|
| H1 (primary) | infeasible | RL, model-selected | best fixed infeasible | best-effort delivered | higher |
| H2 | infeasible | RL, model-selected | best fixed infeasible | starvation | lower |
| H3 | feasible | no-starvation fixed | fixed winner | starvation | lower |
| H4 | feasible | simple rule | fixed winner | starvation | lower |
| H5 | infeasible | toggle rule on Q2/full | best fixed infeasible | best-effort delivered | higher (expected to fail the SLA guard) |
| H6 | all | RL, model-selected | fixed winner | best-effort delivered | higher (expected not to pass) |

All six results will be reported whatever their outcome.


## Second pre-registration (round 8): is RL necessary against non-learned rules?

Written on 2026-09-27 before any run on scenario seeds 60–99 (never used before). Machine-readable copy:
`results/csv/s6_prereg_h7.json` (sha256 `6b46d7aca836741a380fbc7b952c88432664600518ee429ba7fbc29639a37f5e`), read by `scripts/rl/pl_s6.py h7`; results in
`results/csv/s6_h7_runs.csv` and `s6_h7_tests.csv`.

* Controllers: the RL checkpoint `ppo_chooser_s2.zip`; the SLA-keyed rule on `ADM-0|Q2/full|O-SP` with threshold 0.5 and floor
  0.10, selected on training traffic only (`s6_extra_tuning.csv`: guards worst-flow ≥ 0 pp and in-profile gaming ≥ −2 pp vs
  the best fixed design, then most best-effort); the spec §6.1 simple rule (threshold 0.2, floor 0.10) on the fixed winner.
* Decision (spec 6.5, per stratum): RL is **necessary** against a rule iff, on both seen and unseen, the rule is eliminated in
  step 1 by a worst-flow deficit > 2 pp with CI excluding 0, or RL beats it on best-effort by the claim rule with worst-flow
  and in-profile gaming not more than 2 pp below the rule's; otherwise RL is **not necessary** against that rule.

| id | stratum | RL vs |
|---|---|---|
| H7 (primary) | infeasible | SLA-keyed rule (0.5, 0.10) |
| H8 | infeasible | spec simple rule |
| H9 | feasible | spec simple rule |

All three results will be reported whatever their outcome.
