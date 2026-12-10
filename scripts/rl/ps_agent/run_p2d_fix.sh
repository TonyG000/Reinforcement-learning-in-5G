#!/bin/bash
# phase 2d, fix 2 (session-change rule): offline replay of the recorded phase-2d live traffic with the rule, frozen
# simulator predictions, then the live hours (rep 2 first, where the carry-over cost 8.22 pp, then rep 1).
cd /home/g6/Aly/open5gs-k8s-pcf/scripts/rl/ps_agent
R=/home/g6/Aly/open5gs-k8s-pcf/results/pktsched
L=$R/phase2d/live_fix.log
export LIVE_SESSION_RESET=1 LIVE_OBS_MODE=session
Z=$R/phase2d/ppo_s0_shield_reset.zip
echo "$(date +%T) replay with the session-change rule" >> $L
python3 replay_estimator.py /home/g6/Aly/open5gs-k8s-pcf/results/pktsched/live_cont/runs/live_agent__r1__20261014_152601 session $R/live_cont/replay_est/r1_p2d_reset $Z >> $L 2>&1
python3 replay_estimator.py /home/g6/Aly/open5gs-k8s-pcf/results/pktsched/live_cont/runs/live_agent__r2__20261014_162647 session $R/live_cont/replay_est/r2_p2d_reset $Z >> $L 2>&1
for n in r1 r2; do for off in 0 0.65; do
  PS_SCORE_OFFSET_MS=$off nice -n 19 python3 live_sim.py $R/live_cont/replay_est/${n}_p2d_reset 6 >> $L 2>&1
done; done
echo "$(date +%T) PREDICTIONS SAVED" >> $L
for rep in 2 1; do
  echo "$(date +%T) live rep $rep: phase-2d agent + shield s0, session-change rule" >> $L
  python3 live_cont.py run "agent:$Z" $rep >> $L 2>&1
done
python3 live_cont.py report 1 >> $L 2>&1
python3 live_cont.py report 2 >> $L 2>&1
echo "$(date +%T) P2D FIX LIVE DONE" >> $L
