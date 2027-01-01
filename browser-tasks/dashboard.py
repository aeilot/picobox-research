#!/usr/bin/env python3
"""Live view of run-day.sh. Read-only; run it in any terminal, Ctrl-C quits without touching the measurements.
   ./dashboard.py            refresh every 10 s        ./dashboard.py --once    print once
It keeps itself off the CPUs used for timing (3, 4, 5 and 1, and their siblings) and runs at the lowest priority."""
import os,sys,time,json,gzip,re,subprocess as S,collections as C
H=os.path.dirname(os.path.abspath(__file__)); O=H+'/profile/out'; LOG=O+'/day.log'; RO=H+'/replay/out'
try: os.sched_setaffinity(0,{0,6} & os.sched_getaffinity(0)); os.nice(19)
except OSError: pass
ONCE='--once' in sys.argv; TTY=sys.stdout.isatty(); c=lambda n,s:f'\033[{n}m{s}\033[0m' if TTY else s
rd=lambda p,d='':open(p).read().strip() if os.path.exists(p) else d
def ls(d):
    try: return [e.name for e in os.scandir(d) if e.name.endswith('.json.gz')]
    except OSError: return []
VAR=rd(O+'/variants-ok.txt').split(); CHK=[v for v in('base','nodraw','shell','shell-nodraw','shell-single-nodraw') if v in VAR]; NS=len([1 for e in os.scandir(RO+'/compiled')]); NT=981
def prof(d): x=C.Counter(n.split('-')[1].rstrip('0123456789') for n in ls(d)); return x
# one finished run -> the three numbers of the comparison table; results are cached, and only a few files are read per refresh
cache={}
def read(p):
    try: o=json.load(gzip.open(p)); s=o['samples']; assert o.get('ok') and o.get('verified') and s
    except Exception: return None
    n=sum(m['l'].endswith(':snapshot') and m['l'][0].isdigit() for m in o['marks']); i=next(i for i,x in enumerate(s) if x[0]=='launch:rest'); j=max(i for i,x in enumerate(s) if x[0].endswith('pause')); B=lambda x:[(p,y) for p,y in x[3].items() if y[0]!='node']
    if o['prof']=='cpu': r=lambda x:{(p,t):q[1]/1e6 for p,y in B(x) for t,q in y[1].items()}; a,b=r(s[i]),r(s[j]); return {'cpu':sum(v-a.get(k,0) for k,v in b.items())/n}
    if o['prof']=='mem': return {'mem':sum(y[1].get('Pss_Anon',0)+y[1].get('Pss_Shmem',0) for _,y in B(s[j]))/1024}
    if o['prof']=='dirty': return {'written':sum(sum(y[2]) for x in s[i+1:j+1] for _,y in B(x) if len(y)>2 and isinstance(y[2],list))/256/n}
def table(budget):
    T={}; left=0
    for v in VAR:
        for n in ls(f'{O}/variants/{v}'):
            k=(v,n)
            if k not in cache:
                if budget<=0: left+=1; continue
                budget-=1; cache[k]=read(f'{O}/variants/{v}/{n}')
            task=n.split('-',2)[2]
            for m,x in (cache[k] or {}).items(): T.setdefault(m,{}).setdefault(task,{}).setdefault(v,[]).append(x)
    out={}
    for m,d in T.items():   # only tasks that every variant has finished, so that all variants are compared on the same tasks
        full=[t for t in d.values() if len(t)==len(VAR)]
        if full: out[m]=(len(full),{v:sum(sum(t[v])/len(t[v]) for t in full)/len(full) for v in VAR})
    return out,left
jl={}
def checks(v):   # incremental: only the new lines of the file are read
    p=f'{RO}/check-{v}.jsonl'; s=jl.setdefault(v,[0,0,0])
    if os.path.exists(p):
        with open(p,'rb') as f:
            f.seek(s[0]); b=f.read(); e=b.rfind(b'\n')+1; s[0]+=e
            for l in b[:e].splitlines(): r=json.loads(l); s[1]+=1; s[2]+=bool(r.get('ok') and r.get('verified'))
    return s[1],s[2]
seen=C.defaultdict(list); T0=time.time()
def stages():
    V=C.Counter(); [V.update(prof(f'{O}/variants/{v}')) for v in VAR]; A=prof(O+'/runs-all'); B=prof(O+'/runs-all-shell'); n=len(VAR)*39
    R=[('1 Variants: CPU',V['cpu'],2*n,9.5),('1 Variants: memory',V['mem']+V['dirty'],2*n,4)]+[(f'2 All scripts: {v}',checks(v)[0],NS,1.1) for v in CHK]
    R+=[('3 981 tasks: CPU',A['cpu'],NT,9.5),('3 981 tasks: memory, trace',A['dirty']+A['trace'],2*NT,4)]+([('4 Headless shell: CPU',B['cpu'],NT,8.5),('4 Headless shell: memory',B['dirty'],NT,4)] if 'shell' in VAR else [])
    return R
def dur(s): s=int(s); return f'{s//3600}h {s%3600//60:02d}m' if s>=3600 else f'{s//60}m {s%60:02d}s'
def bar(x,w=28): f=int(x*w); return c('32','█'*f)+c('90','░'*(w-f)) if TTY else '#'*f+'.'*(w-f)
def newest():
    t=[os.stat(p).st_mtime for p in [O+'/day.log']+[f'{O}/variants/{v}' for v in VAR]+[O+'/runs-all',O+'/runs-all-shell']+[f'{RO}/check-{v}.jsonl' for v in CHK] if os.path.exists(p)]; return time.time()-max(t) if t else 0
def temp():
    for h in os.listdir('/sys/class/hwmon'):
        if rd(f'/sys/class/hwmon/{h}/name')=='k10temp': return f"{int(rd(f'/sys/class/hwmon/{h}/temp1_input','0'))//1000} °C"
    return '?'
def draw():
    L=[]; log=rd(LOG); act=S.run(['systemctl','--user','is-active','browser-day'],capture_output=True,text=True).stdout.strip(); done='ALL DONE' in log; R=stages(); now=time.time()
    eta=0; cur=None; rows=[]
    for nm,d,t,sec in R:
        q=seen[nm]; q.append((now,d)); del q[:-60]; r=(q[-1][1]-q[0][1])/(q[-1][0]-q[0][0]) if len(q)>1 and q[-1][0]-q[0][0]>60 else 0
        if r>0: sec=1/r
        if d<t: eta+=(t-d)*sec; cur=cur or nm
        rows.append((nm,d,t,sec))
    st=c('1;32','FINISHED') if done else c('1;32','RUNNING') if act=='active' else c('1;31',f'NOT RUNNING ({act}) - start run-day.sh again, it resumes')
    m=re.search(r'^== (\S+ \S+) ',log,re.M); el=now-time.mktime(time.strptime(m[1],'%Y-%m-%d %H:%M:%S')) if m else 0
    L.append(f"{c('1','Browser measurements')}   {st}   {time.strftime('%a %H:%M:%S')}"); L.append(f"elapsed {dur(el)}"+('' if done else f"   left about {dur(eta)}   done around {time.strftime('%a %H:%M',time.localtime(now+eta))}")); L.append('')
    for nm,d,t,sec in rows:
        mark=c('32','✓') if d>=t else c('33','▶') if nm==cur and act=='active' else ' '; L.append(f' {mark} {nm:36s}{bar(min(1,d/t))} {d/t:4.0%} {d:5d}/{t:<5d}'+('' if d>=t else c('90',f' {dur((t-d)*sec)}')))
    age=newest(); warn=[]
    gov=set(rd(f'/sys/devices/system/cpu/cpu{i}/cpufreq/scaling_governor') for i in range(os.cpu_count())); ac=[rd(f'/sys/class/power_supply/{p}/online') for p in os.listdir('/sys/class/power_supply') if p.startswith('A')]; fr=os.statvfs(H); gb=fr.f_bavail*fr.f_frsize/1e9; dk=os.path.exists('/var/run/docker.sock'); bad=log.count('  not valid')
    if not done:
        if act=='active' and age>300: warn.append(f'nothing new for {dur(age)}')
        if gov!={'performance'}: warn.append('CPU governor is '+'/'.join(sorted(gov))+', CPU times are not comparable')
        if ac and '1' not in ac: warn.append('on battery')
        if not dk: warn.append('Docker is off')
        if gb<5: warn.append(f'only {gb:.0f} GB disk left')
    L.append(''); L.append(f"last result {dur(age)} ago | invalid so far {bad} (tried again once) | load {os.getloadavg()[0]:.1f} | CPU {temp()} | disk {gb:.0f} GB free | governor {'/'.join(sorted(gov))}"); L+=[c('1;31','! '+w) for w in warn]
    T,left=table(10**6 if ONCE else 250); L.append('')
    if T and VAR:
        ns=', '.join(f'{k} {T[k][0]}' for k in('cpu','mem','written') if k in T); L.append(c('1','Variants so far')+f'  browser only, without Node; mean over the tasks every variant has finished ({ns} of 39)'+(f'; reading {left} more files' if left else '')); L.append(f"   {'':22s}{'CPU ms/step':>18s}{'memory MiB':>18s}{'written MiB/step':>20s}{'scripts that pass':>22s}")
        for v in VAR:
            g=''
            for k,w in(('cpu',18),('mem',18),('written',20)):
                if k in T: x,b=T[k][1][v],T[k][1]['base']; g+=f'{x:.0f}'.rjust(w-7)+('       ' if v=='base' else f' ({x/b-1:+.0%})'.ljust(7))
                else: g+='-'.rjust(w-7)+' '*7
            n,p=checks(v) if v in CHK else (0,0); L.append(f'   {v:22s}{g}'+(f'{p}/{n} ({p/n:.1%})'.rjust(22) if n else ''))
        L.append(c('90','   preliminary: numbers move until all 39 tasks are in'))
    else: L.append('Variant table appears once every variant has finished one task.')
    L.append(''); L+=[c('90','log  '+l[:110]) for l in log.splitlines()[-3:]]; return L
try:
    while True:
        L=draw()
        if ONCE or not TTY: print('\n'.join(L)); break
        print('\033[H\033[J'+'\n'.join(L)+c('90','\n\nCtrl-C closes this view; the measurements keep running.'),flush=True); time.sleep(10)
except KeyboardInterrupt: print()
