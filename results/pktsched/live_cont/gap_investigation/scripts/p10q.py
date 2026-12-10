import sys, numpy as np
sys.path.insert(0,'.')
import simdrops as SD
LS=SD.LS; S=SD.S; P=SD.P
plan=SD.setup(); pi=9; p=plan[pi]
cls={int(k):v for k,v in p['classes'].items()}; order=sorted(f for f,c in cls.items() if c=='gaming')
for i in range(10):
    SD.job((pi,p['t0']+i*30.0,30.0,'1pf|OHOL|WFQ-pdb|FIFO|late|none')); r=SD.CAP['r']
    flows=S.flows_of(LS.period_key(p))
    qs={order[f['j']]:sorted(set(r.queue[r.flow==f['fid']].tolist())) for f in flows if f['cls']=='gaming'}
    print(i, qs)
