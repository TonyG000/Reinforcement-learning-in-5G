#!/bin/bash
# Resume driver (the original driver7.sh was edited while running and was stopped; the running story continues):
# waits for the current story process, then runs the remaining stories, the summary, the figures, the report and commits.
cd "$(dirname "$0")/.." || exit 1
export OMP_NUM_THREADS=2
LOG=overnight7/logs/driver7.log
echo "RESUME START $(date)" >> $LOG
while pgrep -f "live7.py stor[y]" > /dev/null; do sleep 30; done
finish() {
  nice -n 19 python3 overnight7/summary7.py > overnight7/logs/summary7.log 2>&1
  nice -n 19 python3 overnight7/report_meeting7.py > overnight7/logs/report_meeting7.log 2>&1
  git add overnight7/ results/v7/ > /dev/null 2>&1; git commit -q -m "overnight7: testbed ramp $1

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>" > /dev/null 2>&1
}
echo "story gaming-heavy done $(date)" >> $LOG
finish gaming-heavy
for D in video-heavy balanced; do
  [ -f STOP7 ] && { echo "STOP7 before $D" >> $LOG; break; }
  nice -n 19 python3 overnight7/live7.py story $D 1 > overnight7/logs/story_$D.log 2>&1
  echo "story $D done $(date)" >> $LOG
  finish $D
done
echo "RESUME DONE $(date)" >> $LOG
