#!/bin/bash
# Morning of 5 Nov: deep RL to the testbed. Waits until the host's PPO RL-UPF seeds 0/1, PPO RL-PCF seed 0 and DQN RL-UPF
# seed 0 have a convergence verdict (or 07:30 at the latest), then: convergence figure, factorial ramp evaluation of every
# best checkpoint (PPO/DQN x UPF/PCF x seeds) against the fixed setup, the threshold rule and the fixed PCF-reachable
# configurations, selection of the best UPF and PCF checkpoints, testbed runs of both on the four distributions (fixed/rule
# runs of 21 Oct are the comparison), then the other algorithm's UPF policy if the testbed is still free, summary, figures,
# report, commit.
cd "$(dirname "$0")/.." || exit 1
export OMP_NUM_THREADS=2
LOG=overnight7/logs/driver7.log
echo "DEEPRL WAIT $(date)" >> $LOG
until [ "$(ls results/v7/ppo/ppo_upf_seed0_final.json results/v7/ppo/ppo_upf_seed1_final.json results/v7/ppo/ppo_pcf_seed0_final.json results/v7/ppo/dqn_upf_seed0_final.json 2>/dev/null | wc -l)" -ge 4 ] || [ "$(date +%H%M)" -ge 0730 -a "$(date +%d)" = "05" ]; do sleep 300; done
echo "DEEPRL START $(date) finals: $(ls results/v7/ppo/*_final.json 2>/dev/null | xargs -n1 basename | tr '\n' ' ')" >> $LOG
rsync -a --exclude "*.log" 192.168.100.2:~/rl7/results/v7/ppo/ results/v7/ppo/ 2>/dev/null
nice -n 10 python3 overnight7/rl_curves7.py > overnight7/logs/rl_curves7.log 2>&1
EVAL_ONLY="PPO,DQN,best single safe,threshold rule,fixed PCF-reach" EVAL_TESTBED_ONLY=1 nice -n 10 python3 overnight7/fqi_eval7.py 8 > overnight7/logs/fqi_eval7_deeprl.log 2>&1   # 5 Nov 03:40: 8 workers and the 4 testbed distributions only (host at 2 GB free with the trainings); the full 34-distribution factorial runs when the host is free
cp results/v7/fqi/eval7_factorial.md results/v7/fqi/eval7_factorial_deeprl.md 2>/dev/null
nice -n 10 python3 overnight7/pick_deeprl7.py > overnight7/logs/pick_deeprl7.log 2>&1
echo "DEEPRL selected: $(cat overnight7/logs/pick_deeprl7.log | head -2 | tr '\n' ';')" >> $LOG
UPF_ARM=$(python3 -c "import json; print(json.load(open('results/v7/ppo/selected.json'))['UPF']['arm'])")
PCF_ARM=$(python3 -c "import json; d=json.load(open('results/v7/ppo/selected.json')); print(d.get('PCF', {}).get('arm', ''))")
# testbed
until [ "$(kubectl get pods -n open5gs 2>/dev/null | grep -c 'open5gs-upf2.*1/1.*Running')" -ge 1 ] && [ "$(kubectl get pods -n open5gs 2>/dev/null | grep -c 'ueransim-ue1.*1/1.*Running')" -ge 1 ]; do sleep 60; done
for i in $(seq 1 20); do
  N=$(nice -n 19 python3 overnight7/tunnels7.py 2>/dev/null | grep -o "usable [0-9]*" | awk '{print $2}')
  echo "tunnels usable: ${N:-?} ($(date))" >> $LOG
  [ -n "$N" ] && [ "$N" -ge 23 ] && break
  sleep 60
done
nice -n 19 python3 overnight7/live7.py smoke > overnight7/logs/smoke7_deeprl.log 2>&1
for ARM in "$UPF_ARM" "$PCF_ARM"; do
  [ -z "$ARM" ] && continue
  for DIST in balanced gaming-heavy video-heavy voice-video; do
    nice -n 19 python3 overnight7/live7.py run "$ARM" $DIST 1 > overnight7/logs/deeprl_$(echo $ARM | cut -d: -f1)_$DIST.log 2>&1
    echo "$ARM $DIST done $(date)" >> $LOG
  done
done
nice -n 19 python3 overnight7/summary7.py > overnight7/logs/summary7.log 2>&1
nice -n 19 python3 overnight7/figures7.py > overnight7/logs/figures7.log 2>&1
echo "DEEPRL TESTBED DONE $(date)" >> $LOG
# the other algorithm's UPF policy, if any
OTHER=$(python3 -c "
import json; d=json.load(open('results/v7/ppo/selected.json'))['UPF']
sel=d['name'].split()[0]; r=[n for n,_ in d['ranking'] if not n.startswith(sel)]
print('' if not r else (r[0].split()[0].lower()+':results/v7/ppo/'+r[0].split()[0].lower()+'_upf_'+r[0].split()[2]+'_best.zip'))")
if [ -n "$OTHER" ]; then
  for DIST in balanced gaming-heavy video-heavy voice-video; do
    nice -n 19 python3 overnight7/live7.py run "$OTHER" $DIST 1 > overnight7/logs/deeprl_$(echo $OTHER | cut -d: -f1)_$DIST.log 2>&1
    echo "$OTHER $DIST done $(date)" >> $LOG
  done
  nice -n 19 python3 overnight7/summary7.py > overnight7/logs/summary7.log 2>&1
  nice -n 19 python3 overnight7/figures7.py > overnight7/logs/figures7.log 2>&1
fi
nice -n 19 python3 overnight7/report_meeting7.py > overnight7/logs/report_meeting7.log 2>&1
git add overnight7/ results/v7/ > /dev/null 2>&1; git commit -q -m "overnight7: deep RL (PPO/DQN) ramp evaluation and testbed runs, 5 Nov

Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>" > /dev/null 2>&1
echo "DEEPRL DONE $(date)" >> $LOG
