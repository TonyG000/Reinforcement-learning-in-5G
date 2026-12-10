# Reinforcement Learning in 5G — deliverables

Authors: Tony Gerges (TonyG000) and Aly Elaswad (Alyelaswad), AUC × University of Waterloo.

RL-driven QoS control in a 5G core: a PCF-reach agent (QoS profile selection through the
PCF/SMF path) versus a UPF-reach agent (direct scheduler, queue-layout and drop-rule control
at the UPF), evaluated in a window-chained simulator and on an open5gs/UERANSIM Kubernetes
testbed with an eBPF packet scheduler.

## Where things are

| Path | Content |
|---|---|
| `paper/` | NOMS 2027 manuscript (`main.tex`, `main.pdf`, `references.bib`, `evidence_map.md`) |
| `report/` | Earlier reports and explainers (RL report, scheduler explainer, next-phase plan) |
| `waterloo 5g thesis/` | Thesis documents |
| `overnight7/` | Current simulator and RL code: `fqi_env.py` (window-chained environment), `multi.py` (traffic mixes), `dqn7.py`, `ppo7.py`, `train7.py`, `rev_shift_*7.py` (traffic-shift experiments and sweeps), `rev_conv_eval7.py` (checkpoint scoring), `DECISIONS7.md`, `STATUS7.md` |
| `scripts/rl/` | Testbed side: `bpfsched/` (eBPF struct_ops qdisc + `psctl`), `pktsched/` (packet-scheduler simulator), `ps_testbed.py`, live-run harness |
| `open5gs/`, `NWDAF/`, `ueransim*/`, `dockerfiles/` | Kubernetes testbed manifests (open5gs core, NWDAF, UERANSIM) |
| `results/rev_nov5/` | Revision results for the NOMS review: `noura_todo_tests_2dec.md` (answers to every reviewer TODO), `buffer_sensitivity_2dec.md`, `conv/` (checkpoint convergence and selection), `tb3/` (rate-limit sweep) |
| `results/shift_exp/` | Traffic-shift experiments: `sweep/` (528-configuration UPF sweep, `best.json`, `table.md`), `analysis*/`, `writeup*/`, `runs/` (per-arm run.json), `train/*/ckpt` (best RL-PCF checkpoints retrained on fixed bases), `buffer_sensitivity.md` |
| `results/v7/` | Published v7 results: trained DQN/PPO checkpoints (`ppo/*_best.zip`), `dm7.pkl` reference (excluded here, see below), sweeps |
| `results/pktsched/`, `results/v4/`, `results/online/`, `results/csv/`, `figures*/` | Earlier result generations and figures |
| `collected_data*/`, `sla_compare*/`, `traces/` | Testbed captures and SLA comparison runs |
| `progress.md`, `DECISIONS.md`, `EVAL_METHODOLOGY.md`, `RL_DESIGN.md` | Running log, design decisions, evaluation methodology |

Scores throughout are SLA penalty per 10-second window (lower is better); confidence
intervals are paired block bootstraps over windows (blocks of 3, 2000 resamples).

## What is not in this repository (size limits)

Kept on the lab machine PC2 under `~/rl7/`:

- DQN replay buffers (`*_replay.pkl`, 3.9 GB) and the `dm7.pkl` dynamics model
- Intermediate training checkpoints (only `*best*` / `*final*` checkpoints are included)
- Raw per-packet traces and compressed captures (`results/raw/`, `*.npz`, `*.gz`, `*.log`)
- Files over 95 MB: `results/v7.zip`, `results/v7/{gen,train}_sweep.jsonl`,
  `results/shift_exp/sweep/sweep.jsonl` (full 22,760-row sweep; `best.json` and `table.md` summarise it),
  `results/rev_nov5/conv/eval_cache.json`, `results/rev_nov5/tb3/sweep_tb3.jsonl`,
  `FROZEN/models/*.pkl`
- The Python virtual environment (`requirements.txt` is included)

## Running

```
python -m venv venv && . venv/bin/activate && pip install -r requirements.txt
# traffic-shift experiment, e.g. scenario set C with the published checkpoints
SHIFT_SCEN_SET=C python overnight7/rev_shift_run7.py
python overnight7/rev_shift_analysis7.py && python overnight7/rev_shift_writeup7.py
```
