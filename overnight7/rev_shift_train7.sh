#!/bin/bash
# 27 Nov 2026 (Prof. Limam fairness check, step 3): retrain RL-PCF on another base pipeline. Same dqn7.py hyperparameters, 3 envs,
# 300k decisions, beta 0.2, same training mixes; every checkpoint kept for the paper's selection rule (rev_conv_eval7.py).
# Usage: rev_shift_train7.sh <python> <base cid e.g. '1pf|LQF|SP|FIFO|late|none'> <seed> [n_envs]
cd "$(dirname "$0")/.."
PY=$1; BASE=$2; SEED=$3; NE=${4:-3}
L=$(echo "$BASE" | cut -d'|' -f1); I=$(echo "$BASE" | cut -d'|' -f2); D=$(echo "$BASE" | cut -d'|' -f5)
OUTD=results/shift_exp/train/beta0.2_pcfbase-$L.$I.$D
mkdir -p $OUTD/ckpt results/shift_exp/logs
PCF_BASE="$BASE" RL_OUT7=$OUTD CKPT_DIR=$OUTD/ckpt BETA7=0.2 RL_RESUME7=${RL_RESUME7:-0} OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 nohup nice -n 5 $PY overnight7/dqn7.py pcf $SEED $NE 300000 >> results/shift_exp/logs/dqn_pcfbase-$L.$I.${D}_s$SEED.log 2>&1 &
echo "launched RL-PCF base $BASE seed $SEED pid $! $(date)" | tee -a results/shift_exp/logs/launch.log
