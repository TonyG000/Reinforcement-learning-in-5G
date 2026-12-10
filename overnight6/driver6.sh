#!/bin/bash
# Overnight 6 testbed driver: waits for RUN_APPROVED, then smoke, Phase 1a (validation), Phase 1b (switching cost),
# Phase 3 (story_A; story_B only if >= 100 min of the 5-h budget remain), then the analyses and the summary.
cd "$(dirname "$0")/.." || exit 1
export OMP_NUM_THREADS=2
LOG=overnight6/logs/driver6.log
until [ -f RUN_APPROVED ]; do sleep 30; done
echo "GATE OPEN $(date)" >> $LOG
echo "- $(TZ=Africa/Cairo date +%H:%M): RUN_APPROVED seen; driver starts (smoke, Phase 1a, 1b, Phase 3)." >> overnight6/STATUS6.md
# machine checks (kubectl reachable, tunnels) are inside the harness preflight; a kubectl failure writes STOP.md
if ! kubectl get pods -n open5gs > /dev/null 2>&1; then echo "kubectl cannot reach the cluster at $(date)" > STOP.md; echo "STOP kubectl" >> $LOG; exit 1; fi
nice -n 19 python3 overnight6/run_live6.py smoke > overnight6/logs/p3_smoke.log 2>&1
if ! grep -q '"event": "done", "tag": "smoke6"' results/v6/testbed/phase_log.jsonl; then
  echo "smoke failed once; retrying" >> $LOG
  nice -n 19 python3 overnight6/run_live6.py smoke > overnight6/logs/p3_smoke2.log 2>&1
fi
nice -n 19 python3 overnight6/run_live6.py phase1-validate > overnight6/logs/p1_validate.log 2>&1
nice -n 19 python3 overnight6/validate_testbed6.py > overnight6/logs/p1_validate_analysis.log 2>&1
echo "- $(TZ=Africa/Cairo date +%H:%M): Phase 1a done." >> overnight6/STATUS6.md
nice -n 19 python3 overnight6/run_live6.py phase1-switch > overnight6/logs/p1_switch.log 2>&1
nice -n 19 python3 overnight6/switch6.py > overnight6/logs/p1_switch_analysis.log 2>&1
echo "- $(TZ=Africa/Cairo date +%H:%M): Phase 1b done." >> overnight6/STATUS6.md
git add overnight6/ results/v6/ > /dev/null 2>&1; git commit -q -m "overnight6 Phase 1: validation and switching-cost runs

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>" > /dev/null 2>&1
if grep -q '"event": "done", "tag": "smoke6"' results/v6/testbed/phase_log.jsonl; then
  nice -n 19 python3 overnight6/run_live6.py phase3 story_A > overnight6/logs/p3_story_A.log 2>&1
  echo "- $(TZ=Africa/Cairo date +%H:%M): Phase 3 story_A done." >> overnight6/STATUS6.md
  LEFT=$(python3 -c "import os,time; print(int((5*3600-(time.time()-os.path.getmtime('RUN_APPROVED')))/60))")
  if [ "$LEFT" -ge 100 ]; then
    nice -n 19 python3 overnight6/run_live6.py phase3 story_B > overnight6/logs/p3_story_B.log 2>&1
    echo "- $(TZ=Africa/Cairo date +%H:%M): Phase 3 story_B done." >> overnight6/STATUS6.md
  else
    echo "story_B skipped: $LEFT min left" >> $LOG
  fi
else
  echo "smoke failed twice: Phase 3 not run" >> $LOG
fi
nice -n 19 python3 overnight6/summary6.py > overnight6/logs/summary6.log 2>&1
git add overnight6/ results/v6/ > /dev/null 2>&1; git commit -q -m "overnight6 Phase 3 and summary

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>" > /dev/null 2>&1
echo "DRIVER DONE $(date)" >> $LOG
echo "- $(TZ=Africa/Cairo date +%H:%M): driver finished; summary written (results/v6/summary6.md)." >> overnight6/STATUS6.md
