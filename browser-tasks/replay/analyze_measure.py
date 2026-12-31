import json,collections as C,statistics as S,random,sys
R=[json.loads(l) for l in open(sys.argv[1] if len(sys.argv)>1 else "out/measure.jsonl")]; good=[r for r in R if r.get('ok') and r.get('verified')]
print('runs',len(R),'ok+verified',len(good),'fails',C.Counter((r['key'],r['cores']) for r in R if r not in good))
D=C.defaultdict(lambda:C.defaultdict(dict))
for r in good: D[r['key']][r['cores']][r['rep']]=r
random.seed(0)
def ci(v,B=4000):
    b=sorted(S.median(random.choices(v,k=len(v))) for _ in range(B)); return f"{S.median(v):.3f} [{b[int(.025*B)]:.3f},{b[int(.975*B)]:.3f}]"
total=lambda r:r['launch_ms']+r['task_ms']
for nm,f in dict(launch=lambda r:r['launch_ms'],task=lambda r:r['task_ms'],total=total,cpu_total=lambda r:r['launch_cpu']+r['task_cpu']).items():
    sp=[];aa=[]
    for k,d in D.items():
        c=set(d[1])&set(d[2])
        if c: sp.append(S.median(f(d[1][i])/f(d[2][i]) for i in c))
        x=[f(d[2][i]) for i in sorted(d[2])]
        if len(x)>=2: aa.append(S.mean(x[0::2])/S.mean(x[1::2]))
    if not sp or not aa: print(nm,'needs at least 2 repeats per task'); continue
    print(f"{nm:10s} T1/T2 per-task median {ci(sp)}  min {min(sp):.2f} max {max(sp):.2f} | A/A (2-core reps split) {ci(aa)} range {min(aa):.2f}-{max(aa):.2f}")
for c in(1,2):
    g=[r for r in good if r['cores']==c]; m=lambda f:S.median(S.median(f(r) for r in d[c].values()) for d in D.values() if d[c])
    print(c,'core: launch %.0f task %.0f ms | cpu launch %.0f task %.0f | node share %.2f | cpu util task %.2f'%(m(lambda r:r['launch_ms']),m(lambda r:r['task_ms']),m(lambda r:r['launch_cpu']),m(lambda r:r['task_cpu']),m(lambda r:r['node_cpu']/(r['launch_cpu']+r['task_cpu'])),m(lambda r:r['task_cpu']/r['task_ms'])),
     '| mem peak %.0f mean/peak %.2f task-mean/peak %.2f task-min/peak %.2f pids %.0f'%(m(lambda r:r['mem_peak']),m(lambda r:r['mem_mean']/r['mem_peak']),m(lambda r:r['mem_task_mean']/r['mem_peak']),m(lambda r:r['mem_task_min']/r['mem_peak']),m(lambda r:r['pids'])))
    i=[r for r in g if 'idle_mem' in r]
    if i: print('   idle mem/peak med %.2f, idle cpu ms/s med %.1f max %.1f, peak range %.0f-%.0f MB'%(S.median(r['idle_mem']/r['mem_peak'] for r in i),S.median(r['idle_cpu_ms_per_s'] for r in i),max(r['idle_cpu_ms_per_s'] for r in i),min(r['mem_peak'] for r in g),max(r['mem_peak'] for r in g)))
st=C.defaultdict(lambda:C.defaultdict(list))
for r in good:
    for s in r['steps']: st[s['a']][r['cores']].append((s['ms'],s['cpu']))
for a,d in st.items(): print(a,{c:(len(v),round(S.median(x[0] for x in v)),round(S.median(x[1] for x in v))) for c,v in sorted(d.items())})
