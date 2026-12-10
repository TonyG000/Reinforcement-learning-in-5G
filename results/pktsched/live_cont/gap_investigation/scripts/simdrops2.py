"""Same-traffic simulator pieces with drop-cause accounting (reporting only; no logic change)."""
import sys, json, numpy as np
sys.path.insert(0,'/home/g6/Aly/open5gs-k8s-pcf/scripts/rl/ps_agent'); sys.path.insert(0,'/home/g6/Aly/open5gs-k8s-pcf/scripts/rl')
import live_sim as LS
import pktsched.sim as PS
from multiprocessing import Pool
L=LS.L; S=LS.S; P=S.P
_orig=PS.simulate
CAP={}
def wrap(trace,cfg,*a,**k):
    r=_orig(trace,cfg,*a,**k); CAP['r']=r; return r
PS.simulate=wrap
def job(a):
    pi,c0,length,cfg=a
    LS.PIECE=length; P.DUR_S=P.PRE_S+P.WARM_S+length
    p=LS.G['plan'][pi]; k=LS.period_key(p)
    sp=LS.piece_sched(LS.G['sched'],p,k,c0)
    g,lf=S.sim_one(k,0,cfg,sp)
    r=CAP['r']
    t_lo,t_hi=S.T0+P.PRE_S+P.WARM_S,S.T0+P.DUR_S
    flows=S.flows_of(k)
    heavy_fids={f['fid'] for f in flows if f['cls']=='gaming' and p['mix'][3] and f['j']==0}
    m=(r.cls==1)&(r.arrival>=t_lo)&(r.arrival<t_hi)
    qd=(r.dequeue-r.arrival)*1e3
    out=dict(period=pi,c0=c0,length=length,cfg=cfg)
    for name,mm in (('class',m),('normal',m&~np.isin(r.flow,list(heavy_fids)))):
        n=int(mm.sum()); buf=int((mm&(r.cause==2)).sum()); dl=int((mm&(r.cause==5)).sum()); bk=int((mm&(r.cause==1)).sum())
        dlv=mm&r.delivered; late=int((dlv&(qd>P.PDB_MS['gaming'])).sum())
        out[name]=dict(sent=n,drop_buf=buf,drop_dl=dl,drop_bucket=bk,late_delivered=late,miss_pct=100*(buf+dl+bk+late)/max(1,n),
            over_50_minus={str(dd):int((dlv&(qd>50-dd)).sum()) for dd in (0.25,0.5,1.0,1.5,2.0,3.0)},
            hist=np.histogram(qd[dlv],[0,40,45,48,49,49.5,50,1e9])[0].tolist())
    gk="gaming_normal" if "gaming_normal" in g else "gaming"
    out['sim_one_gaming_miss']=g[gk]['miss_pct']
    return out
def setup():
    sched,plan=L.schedule(1)
    LS.G['sched']={f: np.array(v,dtype=float).reshape(-1,2) for f,v in sched.items()}; LS.G['plan']=plan
    S.bucket_depths()
    return plan
if __name__=='__main__':
    cfg=sys.argv[1]; pis=[int(x)-1 for x in sys.argv[2].split(',')]; mode=sys.argv[3]; outp=sys.argv[4]
    plan=setup()
    jobs=[]
    for pi in pis:
        p=plan[pi]
        if mode=='pieces': jobs+=[(pi,p['t0']+i*30.0,30.0,cfg) for i in range(10)]
        else: jobs.append((pi,p['t0']+LS.WARM,300.0-LS.WARM,cfg))
    with Pool(10) as pool: rr=pool.map(job,jobs,chunksize=1)
    json.dump(rr,open(outp,'w'),indent=1)
    for pi in pis:
        xs=[r for r in rr if r['period']==pi]
        agg={}
        for nm in ('class','normal'):
            n=sum(x[nm]['sent'] for x in xs)
            agg[nm]={k:sum(x[nm][k] for x in xs) for k in ('sent','drop_buf','drop_dl','drop_bucket','late_delivered')}
        c=agg['class']; nn=agg['normal']
        print(pi+1, plan[pi]['mix'], mode, 'class sent %d buf %.2f%% dl %.2f%% late %.2f%% | normal miss %.2f%%'%(c['sent'],100*c['drop_buf']/c['sent'],100*c['drop_dl']/c['sent'],100*c['late_delivered']/c['sent'],100*(nn['drop_buf']+nn['drop_dl']+nn['drop_bucket']+nn['late_delivered'])/max(1,nn['sent'])), flush=True)
