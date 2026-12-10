#!/bin/bash
# Extra distribution on the testbed (voice-video: different flow counts), four arms, then summary, figures, report, commit.
cd "$(dirname "$0")/.." || exit 1
export OMP_NUM_THREADS=2
LOG=overnight7/logs/driver7.log
echo "EXTRA START $(date)" >> $LOG
nice -n 19 python3 overnight7/live7.py story voice-video 1 > overnight7/logs/story_voice-video.log 2>&1
echo "story voice-video done $(date)" >> $LOG
nice -n 19 python3 overnight7/summary7.py > overnight7/logs/summary7.log 2>&1
nice -n 19 python3 overnight7/report_meeting7.py > overnight7/logs/report_meeting7.log 2>&1
git add overnight7/ results/v7/ > /dev/null 2>&1; git commit -q -m "overnight7: extra distribution voice-video on the testbed

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>" > /dev/null 2>&1
echo "EXTRA DONE $(date)" >> $LOG
