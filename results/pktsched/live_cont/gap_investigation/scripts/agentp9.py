import sys, json, numpy as np
sys.path.insert(0,'.')
import simdrops2 as SD
from multiprocessing import Pool
d='/home/g6/Aly/open5gs-k8s-pcf/results/pktsched/live_cont/runs/live_agent__r1__20261014_022349'
meta=json.load(open(d+'/meta.json')); dec=[json.loads(x) for x in open(d+'/decisions.jsonl')]
def running_at(t):
    cur=meta['initial_cfg']
    for e in dec:
        if e['kind']=='decide' and e['tau']<=t: cur=e['running']
    return cur
plan=SD.setup()
pis=[int(x)-1 for x in sys.argv[1].split(',')]
jobs=[(pi,plan[pi]['t0']+i*30.0,30.0,running_at(plan[pi]['t0']+i*30.0+15)) for pi in pis for i in range(10)]
with Pool(10) as pool: rr=pool.map(SD.job,jobs,chunksize=1)
json.dump(rr,open('sim_agent_pieces.json','w'),indent=1)
for pi in pis:
    xs=[r for r in rr if r['period']==pi]; nn=[x['normal'] for x in xs]; n=sum(x['sent'] for x in nn)
    drop=sum(x['drop_buf']+x['drop_dl']+x['drop_bucket'] for x in nn)*100/n
    ov={k:sum(x['over_50_minus'][k] for x in nn)*100/n for k in nn[0]['over_50_minus']}
    print('P%d sim drops %.2f%% late %.2f%% | sim %% q>50-d: %s | configs %s'%(pi+1,drop,sum(x['late_delivered'] for x in nn)*100/n,' '.join('%s:%.2f'%(k,v) for k,v in ov.items()),sorted({x['cfg'] for x in xs})))
