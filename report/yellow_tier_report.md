# The Yellow Tier — admission-stage study, full report

*23 Sep 2026. PDF: `yellow_tier_report.pdf` (same content, print-formatted). Designed page (with dark mode,
same content): https://claude.ai/artifact/CN2HtTrCNZAgFPGm9sFVJr — this file is a pointer, not the report.*

Companion to `report/admission_conclusions.md` (the rule derivation in full detail). Source data for every
number: `sla_compare_rr3/`, `figures/rr3/admission_summary.json`, `figures/rr3/yellow_tier_summary.json`.
Code: `scripts/rl/admission*.py`, `scripts/rl/test_admission_police.py`, `scripts/rl/testbed_controller.py`;
UPF kernel patch in `open5gs-pcf-adm/`, deployed via
`open5gs/slices/slice2/upf2/upf-deployment-v17overlay.yaml` + `scripts/rl/build_deploy_v17.sh`.
