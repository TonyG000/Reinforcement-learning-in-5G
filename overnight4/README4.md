# Overnight 4: how to regenerate every table and figure (backlog 5)

All commands from the repo root on branch `overnight-2026-10-20`; sweeps use 30 processes and resumable shards; nothing touches the testbed.

| output | command |
|---|---|
| `data/v4_mixes.json` (trainU, ta, tb) | `python3 overnight4/gen4.py build-train && python3 overnight4/gen4.py build-ta && python3 overnight4/gen4.py build-tb` |
| `results/v4/states.json` | `python3 overnight4/gen4.py states <part> 24` for trainU, ta, tb, curr, tw |
| `results/v4/trainU/` (48 new mixes; the rest are links) | `python3 overnight4/sweep4.py trainU 30 --full` |
| `results/v4/surrogate.*`, `rstar.*`, curriculum rounds, T-W | `overnight4/run_t1.sh` (or `surrogate.py fit | round k | tw`) |
| `results/v4/mask_<part>.json` | `python3 overnight4/masks4.py trainU curr ta tb tw gridv` |
| `FROZEN/models/<pool>/` | `python3 overnight4/train4.py uniform && python3 overnight4/train4.py curr` |
| test tables `results/v4/{ta,tw,tb}/`, V1 `gridv/` | `overnight4/run_t2.sh` (halving: `sweep4.py ta 30`; V1: `sweep4.py gridv 30 --full --seeds 16-25`) |
| `results/v4/eval/*` (T7) | `python3 overnight4/report4.py` |
| `results/v4/validation.md` (T6) | `python3 overnight4/validate6.py` |
| route 1: `results/v4/online/*` | `python3 overnight4/online4.py family && online4.py tune && online4.py run S1 && online4.py run S2 && online4.py analyse` |
| route 4: `results/v4/route4/*` | `python3 overnight4/route4.py logs && route4.py train && route4.py eval` |
| route 3a: `results/v4/route3a/*` | `python3 overnight4/route3a.py tune && route3a.py train-ppo && route3a.py run && route3a.py analyse` |
| verdict block | `python3 overnight4/summary4.py` |
| tests | `python3 overnight4/tests4.py` |
