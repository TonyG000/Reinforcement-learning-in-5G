#!/bin/bash
# Bandit-trained policies (partial feedback; results/v7/bandit_rl_*_seed*.pkl from overnight7/learn7.py) on the four
# testbed distributions over the ramp: RL-UPF seed 0 first (all four), then RL-PCF seed 1 (all four). Waits for the
# PCF-at-10-s rerun. Summary, figures, report and a commit after each run. Touch STOP7 to stop between runs.
cd "$(dirname "$0")/.." || exit 1
export OMP_NUM_THREADS=2
LOG=overnight7/logs/driver7.log
until grep -q "PCF10 DONE" $LOG && [ "$(grep -c 'PCF10 DONE' $LOG)" -ge 2 ]; do sleep 60; done
echo "BANDIT START $(date)" >> $LOG
for ARM in "upfb:results/v7/bandit_rl_upf_seed0.pkl" "pcfb:results/v7/bandit_rl_pcf_seed1.pkl"; do
  for D in balanced gaming-heavy video-heavy voice-video; do
    [ -f STOP7 ] && { echo "STOP7 before $ARM $D" >> $LOG; break 2; }
    nice -n 19 python3 overnight7/live7.py run "$ARM" $D 1 > "overnight7/logs/bandit_${ARM%%:*}_$D.log" 2>&1
    echo "$ARM $D done $(date)" >> $LOG
    nice -n 19 python3 overnight7/summary7.py > overnight7/logs/summary7.log 2>&1
    nice -n 19 python3 overnight7/report_meeting7.py > overnight7/logs/report_meeting7.log 2>&1
    git add overnight7/ results/v7/ > /dev/null 2>&1; git commit -q -m "overnight7: bandit-trained ${ARM%%:*} on the testbed ($D)

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>" > /dev/null 2>&1
  done
done
echo "BANDIT DONE $(date)" >> $LOG
