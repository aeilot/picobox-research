# Tables from out/runs/, or from out/<first argument>/. Run-queue wait is reported for 1 core only: with 2 cores the kernel counter shows waits longer than the interval itself
# (up to 1,128 ms in a 300 ms phase) when a thread changes CPU. Run time is unaffected: summed over threads it equals the container's cpu.stat.
# Everything is a mean over tasks of the per-step mean within a task, so rows add up to their totals.
import sys,json,gzip,glob,os,re,collections as C,statistics as S
os.chdir(os.path.dirname(os.path.abspath(__file__))); D=C.defaultdict(list)
for f in sorted(glob.glob(f'out/{sys.argv[1] if len(sys.argv)>1 else "runs"}/*.json.gz')):
    o=json.load(gzip.open(f)); m=re.match(r'\d-([a-z]+)(\d)-',os.path.basename(f)); D[m[1]+m[2]].append(o)
bad=[(k,o['key'],str(o.get('fail') or o.get('fatal') or o.get('vmsg'))[:80]) for k,v in D.items() for o in v if not(o.get('ok') and o.get('verified'))]
D={k:[o for o in v if o.get('ok') and o.get('verified')] for k,v in D.items()}; print('runs',{k:len(v) for k,v in D.items()},'tasks',len({o['key'] for v in D.values() for o in v}),'excluded',bad)
PH=['act','settle','snapshot','pause']
def phase(l):
    p=l.split(':'); return p[1] if re.match(r'\d+$',p[0]) else 'launch' if p[0] in('launch','-1','begin') else 'idle'
def tasks(name,f):   # f(run)->Counter of per-step means; averages repeats of a task, then tasks
    g=C.defaultdict(list); [g[o['key']].append(f(o)) for o in D.get(name,[])]; out=C.Counter()
    for v in g.values():
        for c in v:
            for k,x in c.items(): out[k]+=x/len(v)/len(g)
    return out
steps=lambda o:sum(l['l'].endswith(':snapshot') and l['l'][0].isdigit() for l in o['marks'])
def page(o):         # the renderer that was active during the task is the page; the others are pre-started spares
    c=C.Counter(); base={}; on=False
    for l,_,_,x in o['samples']:
        for p,v in x.items():
            if v[0]!='renderer': continue
            if o['prof']=='cpu': t=sum(q[1] for q in v[1].values()); c[p]=t-base.setdefault(p,t) if on else 0
            elif o['prof']=='dirty': c[p]+=v[2][0] if on and isinstance(v[2],list) else 0
            else: c[p]=max(c[p],v[1].get('Pss_Shmem',0)) if on else 0   # raster tiles
        on=on or l=='launch:rest'
        if l=='launch:rest': base={p:sum(q[1] for q in v[1].values()) for p,v in x.items() if v[0]=='renderer'} if o['prof']=='cpu' else {}
    return c.most_common(1)[0][0] if c else None
def cpu(o):          # (phase, process, thread, run|wait) -> ms per step (launch, idle: ms in total)
    out=C.Counter(); prev={}; n=steps(o); pg=page(o)
    for l,_,_,x in o['samples']:
        h=phase(l)
        for p,(k,T) in x.items():
            k='page' if p==pg else 'renderer (spare)' if k=='renderer' else k
            for t,(c,r,w) in T.items():
                a=prev.get((p,t),(0,0)); c=re.sub(r'\d+$','',c); c='main' if c in('chrome','MainThread') else c; q=1e6*(n if h in PH else 1)
                if l!='begin': out[h,k,c,'run']+=(r-a[0])/q; out[h,k,c,'wait']+=(w-a[1])/q
                prev[p,t]=(r,w)
    return out
def table(t,rows,cols,title,top=99,unit='ms'):
    T=lambda r:sum(t[r,c] for c in cols); R=sorted(rows,key=lambda r:-T(r)); tot=sum(map(T,R)); print(f'\n## {title} ({unit})\n{"":42s}'+''.join(f'{c:>10s}' for c in cols)+f'{"total":>10s}   share')
    for r in R[:top]:
        if T(r)>0.004*tot: print(f'{r:42s}'+''.join(f'{t[r,c]:10.1f}' for c in cols)+f'{T(r):10.1f}{T(r)/tot:8.0%}')
    print(f'{"all":42s}'+''.join(f'{sum(t[r,c] for r in R):10.1f}' for c in cols)+f'{tot:10.1f}')
def pivot(c,key): 
    o=C.Counter()
    for k,v in c.items():
        r=key(k)
        if r: o[r]+=v
    return o,{r for r,_ in o}
for n in('cpu2','cpu1'):
    if not D.get(n): continue
    c=tasks(n,cpu); k=n[-1]+' core'
    table(*pivot(c,lambda x:(x[1],x[0]) if x[3]=='run' and x[0] in PH else None),PH,f'CPU per step by process, {k}')
    if n=='cpu2': table(*pivot(c,lambda x:(x[1]+' / '+x[2],x[0]) if x[3]=='run' and x[0] in PH else None),PH,f'CPU per step by thread, {k}',22)
    if n=='cpu1': table(*pivot(c,lambda x:(x[1],x[0]) if x[3]=='wait' and x[0] in PH else None),PH,f'Time runnable threads waited for a core, per step, {k}',6)
    print(f'\nlaunch CPU by process, {k}:',{r:round(v) for (r,_),v in pivot(c,lambda x:(x[1],'') if x[3]=='run' and x[0]=='launch' else None)[0].most_common()})
if D.get('cpu2'):
    I=C.defaultdict(list); W=C.Counter()
    for o in D['cpu2']:
        m={x['l']:x for x in o['marks']}
        if 'idle:30' in m:
            for a,b in(('idle:1','idle:2'),('idle:2','idle:5'),('idle:5','idle:10'),('idle:10','idle:30')): I[b].append((m[b]['cg']-m[a]['cg'])/(m[b]['t0']-m[a]['t1'])*1e6)
    print('\nidle CPU, ms per second:',{k:round(S.mean(v),1) for k,v in I.items()})
    c=tasks('cpu2',lambda o:cpu(o) if any(x['l']=='idle:30' for x in o['marks']) else C.Counter()); print('idle CPU by thread, share:',[(k,f'{v/sum(x for y,x in pivot(c,lambda z:(z[1]+" / "+z[2],"") if z[0]=="idle" and z[3]=="run" else None)[0].items()):.0%}') for (k,_),v in pivot(c,lambda x:(x[1]+' / '+x[2],'') if x[0]=='idle' and x[3]=='run' else None)[0].most_common(8)])
    w=C.defaultdict(list)
    for o in D['cpu2']:
        for a,b in zip(o['marks'],o['marks'][1:]): 
            h=phase(b['l'])
            if h in PH: w[h].append(((b['t0']-a['t1'])/1e3,b['cg']-a['cg']))
    print('wall and CPU per phase, 2 cores (median ms):',{h:(round(S.median(x[0] for x in v),1),round(S.median(x[1] for x in v),1)) for h,v in w.items()})
    A=C.defaultdict(list)
    for o in D['cpu2']:
        m=o['marks']; 
        for i,x in enumerate(m):
            q=x['l'].split(':')
            if len(q)==3 and q[1]=='act': A[q[2]].append(sum(m[j+1]['cg']-m[j]['cg'] for j in range(i-1,min(i+3,len(m)-1))))
    print('CPU of a whole step by action (median ms, n):',{k:(round(S.median(v)),len(v)) for k,v in sorted(A.items(),key=lambda x:-len(x[1]))})
if D.get('trace2'):
    def mod(o):
        out=C.Counter(); n=steps(o); pid=C.Counter()
        for k,v in o['modules']['cpu_us'].items():
            l,p,t,x=k.split('|'); h=phase(l)
            if x!='tracing' and h in PH: out[h,p,t,x]+=v/1e3/n
        return out
    c=tasks('trace2',mod); table(*pivot(c,lambda x:(x[3],x[0])),PH,'Browser CPU per step by module, 2 cores, from traces (Node not included)')
    table(*pivot(c,lambda x:(x[3],x[0]) if x[1]=='Renderer' and x[2]=='CrRendererMain' else None),PH,'The same, page main thread only')
def memrow(x,pg,f): 
    o=C.Counter()
    for p,v in x.items(): o['page' if p==pg else 'renderer (spare)' if v[0]=='renderer' else v[0]]+=f(v)/1024
    return o
if D.get('mem2'):
    def lastm(o): return [s for s in o['samples'] if phase(s[0])=='pause'][-1]
    def mm(o):
        x=lastm(o)[3]; pg=page(o); out=C.Counter()
        for c,k in(('anon','Pss_Anon'),('shmem','Pss_Shmem'),('file','Pss_File')):
            for r,v in memrow(x,pg,lambda v:v[1].get(k,0)).items(): out[r,c]+=v
        return out
    c=tasks('mem2',mm); table(c,{r for r,_ in c},['anon','shmem','file'],'Memory after the last step by process, PSS; file = program code, shared between sessions',unit='MiB')
    tot=C.defaultdict(list)
    for o in D['mem2']:
        g=lambda x:sum(v[1].get('Pss_Anon',0)+v[1].get('Pss_Shmem',0) for v in x[3].values() if v[0]!='node')/1024
        s={x[0]:x for x in o['samples']}; tot['after launch'].append(g(s['launch:rest'])); tot['after last step'].append(g(lastm(o))); tot['growth per step'].append((tot['after last step'][-1]-tot['after launch'][-1])/steps(o))
    print('browser without Node, anon+shmem MiB (median, min, max):',{k:tuple(round(f(v),1) for f in(S.median,min,max)) for k,v in tot.items()})
    k=tasks('mem2',lambda o:C.Counter({x:o['marks'][[m['l'] for m in o['marks']].index(lastm(o)[0])]['mem'][x]/1048576 for x in('kernel','pagetables','anon_thp')})); print('kernel memory of the container MiB:',{a:round(b,1) for a,b in k.items()})
if D.get('dirty2'):
    def dd(o):
        out=C.Counter(); pg=page(o); n=steps(o)
        for l,_,_,x in o['samples']:
            h=phase(l)
            if h in PH:
                for p,v in x.items():
                    if len(v)>2 and isinstance(v[2],list): out['page' if p==pg else 'renderer (spare)' if v[0]=='renderer' else v[0],h]+=v[2][0]/256/n; out['(shared memory and files)',h]+=v[2][1]/256/n
        return out
    c=tasks('dirty2',dd); table(c,{r for r,_ in c},PH,'Memory written per step, 4 KiB pages, private anonymous unless noted',unit='MiB')
    U=C.defaultdict(list); J=C.defaultdict(list); M=C.defaultdict(list)
    for o in D['dirty2']:
        for l,_,_,x in o['samples']:
            if l.startswith('idle'): J[l].append(sum(v[2][0] for v in x.values() if len(v)>2 and isinstance(v[2],list) and v[0]!='node')/256); M[l].append(sum(v[1].get('Pss_Anon',0)+v[1].get('Pss_Shmem',0) for v in x.values() if v[0]!='node')/1024)
    print('browser without Node, idle: MiB written in each interval',{k:round(S.mean(v),1) for k,v in J.items()},'| anon+shmem MiB',{k:round(S.mean(v)) for k,v in M.items()})

print('\n## By app: per step, browser without Node (tasks; CPU ms; page process share of it; MiB written; anon+shmem MiB after the last step)')
app=lambda o:o['key'].split('__')[1]
def group(n,f):
    g=C.defaultdict(lambda:C.defaultdict(list)); [g[app(o)][o['key']].append(f(o)) for o in D.get(n,[])]
    return {a:(len(v),S.mean(S.mean(x) for x in v.values())) for a,v in g.items()}
sel=lambda o,q:sum(v for k,v in cpu(o).items() if k[3]=='run' and k[0] in PH and q(k[1]))
A=group('cpu2',lambda o:sel(o,lambda p:p!='node')); B=group('cpu2',lambda o:sel(o,lambda p:p=='page')); W=group('dirty2',lambda o:sum(v for (r,_),v in dd(o).items() if r!='node'))
M=group('mem2' if D.get('mem2') else 'dirty2',lambda o:sum(v[1].get('Pss_Anon',0)+v[1].get('Pss_Shmem',0) for v in [s for s in o['samples'] if phase(s[0])=='pause'][-1][3].values() if v[0]!='node')/1024)
for a in sorted(A,key=lambda a:-A[a][1]): print(f'{a:32s}{A[a][0]:4d}{A[a][1]:8.0f}{B[a][1]/A[a][1]:8.0%}{W[a][1]:8.0f}{M[a][1]:8.0f}')
