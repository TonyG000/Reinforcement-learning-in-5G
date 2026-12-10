"""Testbed per-packet gaming delays, exactly as live_cont.analyse computes them (copied, reporting only)."""
import sys, json, os, numpy as np
sys.path.insert(0,'/home/g6/Aly/open5gs-k8s-pcf/scripts/rl/ps_agent'); sys.path.insert(0,'/home/g6/Aly/open5gs-k8s-pcf/scripts/rl')
import live_cont as LC
P=LC.P
d=sys.argv[1]; pis=[int(x)-1 for x in sys.argv[2].split(',')]
meta=json.load(open(d+'/meta.json')); recs=P.load_meter(d); sz=np.load(d+'/schedule.npz'); plan=meta['periods']
fids=sorted(int(f) for f in sz.files); allp={}
for f in fids:
    st=sz[str(f)]; a=P.parse_meter(recs[f],len(st)) if f in recs else None
    if a is None or not len(a): allp[f]=(st,None); continue
    _,first=np.unique(a['seq'],return_index=True); u=a[first]; u=u[u['seq']<len(st)]; allp[f]=(st,u)
BIN=10.0; binmin={}
for f,(st,u) in allp.items():
    if u is None: continue
    owd=(u['rx']-u['ns'])/1e6; bi=(u['ns']/1e9//BIN).astype(int); o=np.argsort(bi,kind='stable')
    bs,idx=np.unique(bi[o],return_index=True); mn=np.minimum.reduceat(owd[o],idx)
    for m,v in zip(bs,mn): binmin[m]=min(binmin.get(m,v),float(v))
ms=np.array(sorted(binmin)); base=np.array([binmin[m] for m in ms]); sm=np.array([np.median(base[max(0,i-1):i+2]) for i in range(len(base))])
basef=lambda t: np.interp(t/BIN,ms+0.5,sm)
edges=[0,40,45,48,50,52,55,60,80,1e9]
res={}
for pi in pis:
    p=plan[pi]; cls={int(k):v for k,v in p['classes'].items()}
    gf=[f for f,c in cls.items() if c=='gaming' and not (f==1 and p['mix'][3])]
    n=0; lost=0; qds=[]
    for f in gf:
        st,u=allp[f]; m=(st[:,0]>=p['t0'])&(st[:,0]<p['t1']); n+=int(m.sum())
        rec=np.zeros(len(st),bool); q=np.full(len(st),np.nan)
        if u is not None:
            qd=(u['rx']-u['ns'])/1e6-basef(u['ns']/1e9); ok=qd<=P.LOSS_TIMEOUT_MS
            rec[u['seq'][ok]]=True; q[u['seq'][ok]]=qd[ok]
        lost+=int((m&~rec).sum()); qds.append(q[m&rec])
    q=np.concatenate(qds); h=np.histogram(q,edges)[0]
    res[pi+1]=dict(sent=n,lost_pct=100*lost/n,late_pct=100*(q>50).sum()/n,miss_pct=100*(lost+(q>50).sum())/n,
        hist_edges_ms=edges[:-1],hist_pct=(100*h/n).tolist(),p50=float(np.median(q)),q_max_delivered=float(np.max(q)))
    print(pi+1,p['mix'],'sent %d lost %.2f%% late %.2f%% miss %.2f%%'%(n,res[pi+1]['lost_pct'],res[pi+1]['late_pct'],res[pi+1]['miss_pct']),'hist% '+' '.join('%g:%.2f'%(e,x) for e,x in zip(edges,res[pi+1]['hist_pct'])))
json.dump(res,open(sys.argv[3],'w'),indent=1)
