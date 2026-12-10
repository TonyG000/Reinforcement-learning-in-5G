#!/bin/bash
# 5 Nov 18:00, revision tasks 1(b) and 2 (Tony: "run as many stuff as u want"): fresh DQN runs with a checkpoint kept at
# every evaluation (every 12,288 decisions), same hyperparameters as dqn7.py, 3 envs, 300k decisions, at beta 0.2 (task 2,
# the convergence figure on the selection ramps), 0 and 0.5 (task 1b). Outputs under results/rev_nov5/train/beta<b>/
# (curve, latest, best-by-held-out) and .../ckpt/ (every checkpoint). Usage: rev_train7.sh <python> <beta> <agent> <seed> [n_envs] [dqn|ppo]
cd "$(dirname "$0")/.."
PY=$1; B=$2; AG=$3; SEED=$4; NE=${5:-3}; ALGO=${6:-dqn}; VAR=$7            # 6 Nov 16:00: VAR=pcflate -> RL-PCF with drop-late reach (PCF_DROP=late), outputs under beta<b>_pcflate
OUTD=results/rev_nov5/train/beta$B${VAR:+_$VAR}
if [ "$VAR" = pcflate ]; then export PCF_DROP=late; fi
if [ "$VAR" = ddqn ]; then export DDQN=1; fi                    # 6 Nov 19:00: double-DQN check
mkdir -p $OUTD/ckpt results/rev_nov5/logs
RL_OUT7=$OUTD CKPT_DIR=$OUTD/ckpt BETA7=$B OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 nohup nice -n 5 $PY overnight7/${ALGO}7.py $AG $SEED $NE 300000 > results/rev_nov5/logs/${ALGO}_b${B}${VAR:+_$VAR}_${AG}_s${SEED}.log 2>&1 &
echo "launched $ALGO beta $B${VAR:+ $VAR} $AG seed $SEED pid $! $(date)" | tee -a results/rev_nov5/logs/launch.log
