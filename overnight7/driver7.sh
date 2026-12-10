#!/bin/bash
# Multi-SLA driver (21 Oct 2026): waits for the simulator sweeps, writes the ramp report, fits and freezes the policy,
# smoke-tests the eight-class pipeline on the testbed, runs the three ramp stories (four arms each), summarises, commits.
# Touch STOP7 in the repo root to stop between runs.
cd "$(dirname "$0")/.." || exit 1
export OMP_NUM_THREADS=2
LOG=overnight7/logs/driver7.log
echo "DRIVER START $(date)" >> $LOG
until [ -z "$(pgrep -f 'overnight7/.*swee[p]')" ]; do sleep 30; done
echo "sweeps done $(date)" >> $LOG
nice -n 19 python3 overnight7/report7.py > overnight7/logs/report7.log 2>&1
nice -n 19 python3 overnight7/train7.py fit > overnight7/logs/fit7.log 2>&1
if [ ! -f results/v7/policy7.json ]; then echo "fit failed" >> $LOG; exit 1; fi
git add overnight7/ results/v7/ > /dev/null 2>&1; git commit -q -m "overnight7: multi-SLA simulator sweep, policy frozen before testbed runs

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>" > /dev/null 2>&1
[ -f STOP7 ] && { echo "STOP7 before smoke" >> $LOG; exit 0; }
nice -n 19 python3 overnight7/live7.py smoke > overnight7/logs/smoke7.log 2>&1
if ! grep -q '"event": "done", "arm": "fixed:1pc|-|SP|FIFO|late|none", "dist": "gaming-heavy"' results/v7/testbed/phase_log.jsonl; then
  echo "smoke failed once; retrying" >> $LOG
  nice -n 19 python3 overnight7/live7.py smoke > overnight7/logs/smoke7b.log 2>&1
fi
if grep -q '"event": "done", "arm": "fixed:1pc|-|SP|FIFO|late|none", "dist": "gaming-heavy"' results/v7/testbed/phase_log.jsonl; then
  for D in gaming-heavy video-heavy balanced; do
    [ -f STOP7 ] && { echo "STOP7 before $D" >> $LOG; break; }
    nice -n 19 python3 overnight7/live7.py story $D 1 > overnight7/logs/story_$D.log 2>&1
    echo "story $D done $(date)" >> $LOG
    nice -n 19 python3 overnight7/summary7.py > overnight7/logs/summary7.log 2>&1; nice -n 19 python3 overnight7/report_meeting7.py > overnight7/logs/report_meeting7.log 2>&1
    git add overnight7/ results/v7/ > /dev/null 2>&1; git commit -q -m "overnight7: testbed ramp $D

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>" > /dev/null 2>&1
  done
else
  echo "smoke failed twice: no stories" >> $LOG
fi
nice -n 19 python3 overnight7/summary7.py > overnight7/logs/summary7.log 2>&1; nice -n 19 python3 overnight7/report_meeting7.py > overnight7/logs/report_meeting7.log 2>&1
git add overnight7/ results/v7/ > /dev/null 2>&1; git commit -q -m "overnight7: summary

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>" > /dev/null 2>&1
echo "DRIVER DONE $(date)" >> $LOG
