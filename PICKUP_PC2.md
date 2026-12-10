# Picking the project up on PC2 (written 25 Nov 2026, 16:45)

The host (Alienware Aurora R16, 32 cores) lost its CPU fan on 25 Nov 2026: processor fan 0 rpm, package at 100 C within
seconds of any load, four hard resets that day (13:02, 14:33, 15:27, 15:42). Everything below was copied to PC2 by
`overnight7/transfer_pc2.sh` over the direct link. PC2 (16 cores, 62 GB) has the python environment `/home/g6/rl7venv/bin/python`
(stable-baselines3, torch, gymnasium, numpy, sklearn) and the mirror folder `~/rl7`, which is now the full project.

## What is where

| item | path on PC2 |
|---|---|
| project (code, results, logs, this file) | `~/rl7/` |
| simulator (packet scheduler, 528 + 352 configurations) | `~/rl7/scripts/rl/pktsched/` |
| experiment layer, trainers, evaluators | `~/rl7/overnight7/` (read `STATUS7.md`, `DECISIONS7.md` first) |
| running log of every step since 5 Nov | `~/rl7/progress.md` (newest at the bottom) |
| paper results (testbed runs, sweeps, policies) | `~/rl7/results/v7/` (never overwrite) |
| revision results since 5 Nov | `~/rl7/results/rev_nov5/` |
| kubectl config of the host's cluster | `~/rl7/host_kube_config` |
| assistant memory notes | `~/rl7/claude_memory/` |

## The testbed cannot move with a copy

The real testbed is a single-node Kubernetes cluster on the host: Open5GS core and UPF (`open5gs/`, `open5gs-aio/`),
UERANSIM gNB and UEs (`ueransim*/`), the eBPF scheduler loaded into the UPF (`scripts/rl/bpfsched/`), deployed by `deploy.sh`,
`k8s-ogs.sh`, `deploy-ran.sh`. PC2 is only the traffic sender in that setup (`scripts/rl/ps_testbed.py` sends from PC2 through
the tunnels to the UEs). The cluster's own state (`/etc/kubernetes`, etcd) is root-only on the host and was not copied.
To rebuild the testbed on another machine: install kubeadm, run `deploy.sh` then `deploy-ran.sh`, and follow
`overnight7/live7.py`'s docstring. Note the host's cluster was bound to the Wi-Fi address 10.40.63.192; after any reboot it
needs `sudo ip addr add 10.40.63.192/32 dev lo` and `sudo systemctl restart kubelet`.

## Work in flight on 25 Nov (resume on PC2 from `~/rl7`)

Paths below are relative to `~/rl7`; use `/home/g6/rl7venv/bin/python` in place of `python3`.

1. **Three-colour token bucket (trTCM, RFC 2698)**: implemented in `scripts/rl/pktsched/bucket.py` (`TrTCM`), `sim.py` (`_arrive`),
   `config.py` (`yellow_frac`), `overnight7/multi.py` (`settings`, tb values `flow3` / `class3`, env `TB3_PIR` default 1.5,
   `TB3_PBS` 1.0, `TB3_YF` 0.5). Point sweep `overnight7/rev_tb3_sweep7.py sweep <workers>` writes
   `results/rev_nov5/tb3/sweep_tb3.jsonl` (resumable; 2,783 of about 33,000 rows done; after a crash drop a truncated last line).
   Grid: PIR 1.5 and 2.0 x yellow threshold 0.5 (env `TB3_PIRS`, `TB3_YFS`), two seeds, four distributions, five intensities, plus the
   528 two-colour baseline on voice-video (the other three distributions' baseline is `results/v7/sweep.jsonl`).
   Still to write: the table (best fixed configuration per distribution with and without trTCM, same criterion as `rev_parity7.py`).
   Quick check so far (balanced, intensity 1.0): fixed WFQ-pdb 58.2 / two-colour 105.4 / trTCM 56.5; strict priority 37.4 / 78.0 / 29.4.
   If the sweep says trTCM helps, retrain RL-UPF with the enlarged action set (528 + 352) and compare on the ramps; the testbed
   needs the eBPF bucket extended to two rates first (`scripts/rl/bpfsched/pktsched.bpf.c`, `bucket_green`).
2. **Safe RL** (`overnight7/safe_dqn7.py`, docstring explains the CMDP, cost and both methods). Shield fitted:
   `results/rev_nov5/safe/shield.pt` (+ `shield.json`: accuracy 0.94 on 20 held-out mixes, miss 4.7 %, false block 7 %).
   Launch (3 seeds x 2 variants, 3 envs each, 300k decisions; about 15 h per run on 3 cores):
   `for v in mask lag; do for s in 0 1 2; do OUTD=results/rev_nov5/train/beta0.2_$v; mkdir -p $OUTD/ckpt results/rev_nov5/logs;
    RL_OUT7=$OUTD CKPT_DIR=$OUTD/ckpt BETA7=0.2 nohup nice -n 5 /home/g6/rl7venv/bin/python overnight7/safe_dqn7.py $v upf $s 3 300000
    > results/rev_nov5/logs/safe_${v}_upf_s$s.log 2>&1 & done; done`
   The 25 Nov launches died with the host before the first checkpoint; nothing to resume, start fresh.
   Then score checkpoints on the selection ramps: `OMP_NUM_THREADS=1 python overnight7/rev_conv_eval7.py <workers>
   results/rev_nov5/train/beta0.2_mask/ckpt results/rev_nov5/train/beta0.2_lag/ckpt` (TODO before running it: the mask variant must be
   loaded with `safe_dqn7.make_classes()[0]` (ShieldDQN) in `rev_conv_eval7.job`, otherwise the shield is not applied on the ramps).
   Report: penalty and share of windows with an interactive-class violation, against the plain DQN of `results/rev_nov5/train/beta0.2`.
3. **Demo video** (request of 23 Nov, not started): two testbed runs (static `1pc|-|SP|FIFO|tail|none` vs DQN RL-UPF checkpoint
   `results/v7/ppo/dqn_upf_seed0_best.zip`, 356,500 decisions), voice-video, intensity 0.7 / 1.3 / 0.7 for 3 / 6 / 3 min, same rep.
   Needs the testbed, so the host. Plan and logging design are in the conversation of 23 Nov (progress.md entry).
4. **Open from the revision**: parity sweep (`overnight7/rev_parity7.py sweep <workers>`, about 270 CPU-h), the pcflate arm table,
   the "0.2 to fit" route choice. See `results/rev_nov5/*.md` for everything delivered.

## Standing rules (Tony)
Never overwrite results; new work goes to new folders under `results/rev_nov5/`. Score = SLA penalty per 10-s window, lower is
better. Equal seed counts. `results/v7/dm7.pkl` is a labelled reference, do not edit. Report honestly; no smoothing or seed picking.
Nothing on PC2 is deleted without Tony's word. Jobs longer than ~30 min: give the estimate first (Tony relaxed this for the
revision tasks: "run as many stuff as u want").
