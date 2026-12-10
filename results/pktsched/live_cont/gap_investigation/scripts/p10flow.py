import sys, json, gzip, numpy as np
sys.path.insert(0,'.')
import simdrops as SD
LS=SD.LS; S=SD.S; P=SD.P
d='/home/g6/Aly/open5gs-k8s-pcf/results/pktsched/live_cont/runs/'+sys.argv[1]
pi=int(sys.argv[2])-1; cfg=sys.argv[3]
meta=json.load(open(d+'/meta.json')); t0l=meta['t_start']+meta['clock_offset_local_minus_pc2']; plan=meta['periods']; p=plan[pi]
mon=[]
with gzip.open(d+'/monitor.txt.gz','rt') as fh:
    for ln in fh:
        if ln.startswith('T '):
            try: _,ts,js=ln.split(' ',2); mon.append((float(ts)-t0l,json.loads(js)))
            except Exception: pass
cls={int(k):v for k,v in p['classes'].items()}; gf=sorted(f for f,c in cls.items() if c=='gaming')
acc={f:dict(enq=0,buf=0,dl=0) for f in gf}
# flow counters keyed by flow id; identify key mapping by inspection
for (ta,a),(tb,b) in zip(mon,mon[1:]):
    tm=(ta+tb)/2
    if not (p['t0']<=tm<p['t1']): continue
    for f in gf:
        k=str(f)
        if k not in a['flow'] or k not in b['flow']: continue
        for nm,key in (('enq','enq_p'),('buf','drop_buf'),('dl','drop_dl')):
            x,y=a['flow'][k][key],b['flow'][k][key]; acc[f][nm]+=(y-x) if y>=x else y
SD.setup()
jobs=[(pi,p['t0']+i*30.0,30.0,cfg) for i in range(10)]
CAPS=[]
def job2(a):
    out=SD.job(a); r=SD.CAP['r']
    t_lo,t_hi=S.T0+P.PRE_S+P.WARM_S,S.T0+P.DUR_S
    k=LS.period_key(plan[pi]); flows=S.flows_of(k)
    order=sorted(f for f,c in cls.items() if c=='gaming')
    res={}
    for f_ in flows:
        if f_['cls']!='gaming': continue
        fid=order[f_['j']]; m=(r.flow==f_['fid'])&(r.arrival>=t_lo)&(r.arrival<t_hi)
        res[fid]=dict(n=int(m.sum()),buf=int((m&(r.cause==2)).sum()),dl=int((m&(r.cause==5)).sum()))
    return res
from multiprocessing import Pool
with Pool(10) as pool: rr=pool.map(job2,jobs)
for f in gf:
    n=sum(r[f]['n'] for r in rr); b=sum(r[f]['buf'] for r in rr); dl=sum(r[f]['dl'] for r in rr)
    a=acc[f]
    print('fid',f,'tb enq %d buf %.2f%% dl %.2f%% | sim n %d buf %.2f%% dl %.2f%%'%(a['enq'],100*a['buf']/max(1,a['enq']),100*a['dl']/max(1,a['enq']),n,100*b/max(1,n),100*dl/max(1,n)))
