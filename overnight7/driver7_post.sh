#!/bin/bash
# Post-hoc, exploratory: after the three pre-registered distributions, the in-place + hysteresis UPF variant (upfx) on
# gaming-heavy, then on the other two while the clock allows (stop starting new runs after 08:20 Cairo). Then summary,
# figures, report, commit.
cd "$(dirname "$0")/.." || exit 1
export OMP_NUM_THREADS=2
LOG=overnight7/logs/driver7.log
until grep -q "RESUME DONE" $LOG; do sleep 60; done
echo "POST START $(date)" >> $LOG
for D in gaming-heavy video-heavy balanced; do
  [ -f STOP7 ] && { echo "STOP7 before upfx $D" >> $LOG; break; }
  H=$(TZ=Africa/Cairo date +%H%M)
  if [ "$H" -gt 0820 ] && [ "$H" -lt 1200 ]; then echo "clock $H: no new post-hoc run" >> $LOG; break; fi
  nice -n 19 python3 overnight7/live7.py run upfx $D 1 > overnight7/logs/upfx_$D.log 2>&1
  echo "upfx $D done $(date)" >> $LOG
  nice -n 19 python3 overnight7/summary7.py > overnight7/logs/summary7.log 2>&1
  nice -n 19 python3 overnight7/report_meeting7.py > overnight7/logs/report_meeting7.log 2>&1
  git add overnight7/ results/v7/ > /dev/null 2>&1; git commit -q -m "overnight7: post-hoc upfx $D

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>" > /dev/null 2>&1
done
echo "POST DONE $(date)" >> $LOG
