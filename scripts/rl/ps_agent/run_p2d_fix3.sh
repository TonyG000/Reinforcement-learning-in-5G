#!/bin/bash
# phase 2d, fix 3 (nominal pick at a session change, on top of fix 2): waits for the fix-2 hours, replays, predicts, runs.
cd /home/g6/Aly/open5gs-k8s-pcf/scripts/rl/ps_agent
R=/home/g6/Aly/open5gs-k8s-pcf/results/pktsched
L=$R/phase2d/live_fix3.log
until grep -q "P2D FIX LIVE DONE" $R/phase2d/live_fix.log; do sleep 60; done
export LIVE_SESSION_RESET=1 LIVE_SESSION_PICK=1 LIVE_OBS_MODE=session
Z=$R/phase2d/ppo_s0_shield_nominal.zip
echo "$(date +%T) replay with the nominal pick" >> $L
python3 replay_estimator.py $R/live_cont/runs/live_agent__r1__20261014_152601 session $R/live_cont/replay_est/r1_p2d_nominal $Z >> $L 2>&1
python3 replay_estimator.py $R/live_cont/runs/live_agent__r2__20261014_162647 session $R/live_cont/replay_est/r2_p2d_nominal $Z >> $L 2>&1
for n in r1 r2; do for off in 0 0.65; do
  PS_SCORE_OFFSET_MS=$off nice -n 19 python3 live_sim.py $R/live_cont/replay_est/${n}_p2d_nominal 6 >> $L 2>&1
done; done
echo "$(date +%T) PREDICTIONS SAVED" >> $L
for rep in 2 1; do
  echo "$(date +%T) live rep $rep: phase-2d agent + shield s0, fixes 2+3" >> $L
  python3 live_cont.py run "agent:$Z" $rep >> $L 2>&1
done
python3 live_cont.py report 1 >> $L 2>&1
python3 live_cont.py report 2 >> $L 2>&1
echo "$(date +%T) P2D FIX3 LIVE DONE" >> $L
