#!/bin/bash
# Phase 5 of the FQI brief: the sequential policy (best seed) on the four testbed distributions over the ramp, after the
# queued PCF-at-10-s run has finished; then summary, figures, report, commit. Touch STOP7 to stop between runs.
cd "$(dirname "$0")/.." || exit 1
export OMP_NUM_THREADS=2
LOG=overnight7/logs/driver7.log
until grep -q "PCF10 DONE" $LOG && [ "$(grep -c 'PCF10 DONE' $LOG)" -ge 2 ]; do sleep 60; done
echo "FQI5 START $(date)" >> $LOG
for D in balanced gaming-heavy video-heavy voice-video; do
  [ -f STOP7 ] && { echo "STOP7 before fqi $D" >> $LOG; break; }
  nice -n 19 python3 overnight7/live7.py run fqi:results/v7/fqi/q_upf_g0.9_seed2.pkl $D 1 > overnight7/logs/fqi_tb_$D.log 2>&1
  echo "fqi $D done $(date)" >> $LOG
  nice -n 19 python3 overnight7/summary7.py > overnight7/logs/summary7.log 2>&1
  git add overnight7/ results/v7/ > /dev/null 2>&1; git commit -q -m "overnight7: FQI RL-UPF arm on the testbed ($D)

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>" > /dev/null 2>&1
done
nice -n 19 python3 overnight7/report_meeting7.py > overnight7/logs/report_meeting7.log 2>&1
git add overnight7/ results/v7/ > /dev/null 2>&1; git commit -q -m "overnight7: report after the FQI testbed runs

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>" > /dev/null 2>&1
echo "FQI5 DONE $(date)" >> $LOG
