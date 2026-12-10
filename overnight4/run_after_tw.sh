#!/bin/bash
# after the T-W sweep: V1 (gridv) before T-B; route 1 S2 sessions; full evaluation (ta, tw); route 4 curves; route 1 analysis
cd "$(dirname "$0")/.." || exit 1
until grep -q "tw DONE" overnight4/logs/t2_chain.log 2>/dev/null; do sleep 30; done
pkill -f "run_t2b.s[h]"; sleep 2; pkill -f "sweep4.py t[b]"; sleep 2
export OMP_NUM_THREADS=1
( nice -n 19 python3 overnight4/sweep4.py gridv 20 --full --seeds 16-25 > overnight4/logs/t2_gridv.log 2>&1; echo "gridv DONE $(date)" >> overnight4/logs/t2_chain.log;
  nice -n 19 python3 overnight4/sweep4.py tb 20 > overnight4/logs/t2_tb.log 2>&1; echo "tb DONE $(date)" >> overnight4/logs/t2_chain.log ) &
rm -f results/v4/online/prior_cache.npz
nice -n 19 python3 overnight4/online4.py prior > overnight4/logs/t4_prior2.log 2>&1
nice -n 19 python3 overnight4/online4.py run S2 10 > overnight4/logs/t4_run_S2.log 2>&1
OMP_NUM_THREADS=2 nice -n 19 python3 overnight4/online4.py analyse > overnight4/logs/t4_analyse.log 2>&1
OMP_NUM_THREADS=2 nice -n 19 python3 overnight4/report4.py --parts ta,tw > overnight4/logs/t7_report_tatw.log 2>&1
OMP_NUM_THREADS=2 nice -n 19 python3 overnight4/route4.py eval > overnight4/logs/t8_route4_eval.log 2>&1
OMP_NUM_THREADS=2 nice -n 19 python3 overnight4/summary4.py > overnight4/logs/t10_summary.log 2>&1
echo "AFTER TW DONE $(date)" >> overnight4/logs/t2_chain.log
