#!/bin/bash
# PCF-reach learner at the UPF's 10-s interval (arm pcf10) on the balanced distribution, after the 4 Nov recovery:
# waits for the UPF and UE pods, then for at least 23 usable tunnels (the UE needs a few minutes to re-establish its PDU
# sessions), then smoke, then the run, then summary, figures, report, commit.
cd "$(dirname "$0")/.." || exit 1
export OMP_NUM_THREADS=2
LOG=overnight7/logs/driver7.log
echo "PCF10 WAIT2 $(date)" >> $LOG
until [ "$(kubectl get pods -n open5gs 2>/dev/null | grep -c 'open5gs-upf2.*1/1.*Running')" -ge 1 ] && [ "$(kubectl get pods -n open5gs 2>/dev/null | grep -c 'ueransim-ue1.*1/1.*Running')" -ge 1 ]; do sleep 60; done
echo "PCF10 pods up $(date)" >> $LOG
sleep 180
for i in $(seq 1 20); do
  N=$(nice -n 19 python3 overnight7/tunnels7.py 2>/dev/null | grep -o "usable [0-9]*" | awk '{print $2}')
  echo "tunnels usable: ${N:-?} ($(date))" >> $LOG
  [ -n "$N" ] && [ "$N" -ge 23 ] && break
  sleep 60
done
nice -n 19 python3 overnight7/live7.py smoke > overnight7/logs/smoke7_pcf10.log 2>&1
nice -n 19 python3 overnight7/live7.py run pcf10 balanced 1 > overnight7/logs/pcf10_balanced.log 2>&1
echo "pcf10 balanced done $(date)" >> $LOG
nice -n 19 python3 overnight7/summary7.py > overnight7/logs/summary7.log 2>&1
nice -n 19 python3 overnight7/report_meeting7.py > overnight7/logs/report_meeting7.log 2>&1
git add overnight7/ results/v7/ > /dev/null 2>&1; git commit -q -m "overnight7: PCF-reach learner at 10 s on the testbed (balanced)

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>" > /dev/null 2>&1
echo "PCF10 DONE $(date)" >> $LOG
