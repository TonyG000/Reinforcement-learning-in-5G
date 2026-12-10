import gzip, json, sys, numpy as np
d=sys.argv[1]
meta=json.load(open(d+'/meta.json'))
t0l=meta['t_start']+meta['clock_offset_local_minus_pc2']
plan=meta['periods']
mon=[]
with gzip.open(d+'/monitor.txt.gz','rt') as fh:
    for ln in fh:
        if ln.startswith('T '):
            try:
                _,ts,js=ln.split(' ',2); mon.append((float(ts)-t0l,json.loads(js)))
            except Exception: pass
keys=['enq_p','deq_p','drop_buf','drop_dl','drop_tb']
out=[]
acc={p['period']:{c:{k:0 for k in keys} for c in (0,1,2)} for p in plan}
def per_of(t):
    for p in plan:
        if p['t0']<=t<p['t1']: return p['period']
for (ta,a),(tb,b) in zip(mon,mon[1:]):
    pi=per_of((ta+tb)/2)
    if pi is None: continue
    for c in (0,1,2):
        for k in keys:
            x,y=a['class'][c][k],b['class'][c][k]
            acc[pi][c][k]+= (y-x) if y>=x else y
res=[]
for p in plan:
    g=acc[p['period']][1]
    res.append(dict(period=p['period']+1,mix=p['mix'],gaming=g,voice=acc[p['period']][0],be=acc[p['period']][2],
        gaming_drop_buf_pct=100*g['drop_buf']/max(1,g['enq_p']+g['drop_buf']), gaming_drop_dl_pct=100*g['drop_dl']/max(1,g['enq_p']+g['drop_buf'])))
    print(p['period']+1,p['mix'],'gaming enq %d drop_buf %d (%.2f%%) drop_dl %d (%.2f%%)'%(g['enq_p'],g['drop_buf'],res[-1]['gaming_drop_buf_pct'],g['drop_dl'],res[-1]['gaming_drop_dl_pct']))
json.dump(res,open(sys.argv[2],'w'),indent=1)
