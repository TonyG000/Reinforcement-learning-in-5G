#!/bin/bash
# phase 2d on the testbed: frozen predictions (simulator replay of the offline decisions), then after the stock-UPF
# baseline sequence: the new agent + shield s0 with the session-window estimator, rep 1 and rep 2 traffic.
cd /home/g6/Aly/open5gs-k8s-pcf/scripts/rl/ps_agent
R=/home/g6/Aly/open5gs-k8s-pcf/results/pktsched
L=$R/phase2d/live_seq.log
for n in r1 r2; do for off in 0 0.65; do
  PS_SCORE_OFFSET_MS=$off nice -n 19 python3 live_sim.py $R/live_cont/replay_est/${n}_p2d 6 >> $L 2>&1
done; done
echo "$(date +%T) PREDICTIONS SAVED" >> $L
until grep -q "1Q DONE" $R/baseline_1q/seq.log; do sleep 60; done
export LIVE_OBS_MODE=session
for rep in 1 2; do
  echo "$(date +%T) live rep $rep: phase-2d agent + shield s0" >> $L
  python3 live_cont.py run "agent:$R/phase2d/ppo_s0_shield.zip" $rep >> $L 2>&1
done
python3 live_cont.py report 1 >> $L 2>&1
python3 live_cont.py report 2 >> $L 2>&1
echo "$(date +%T) P2D LIVE DONE" >> $L
