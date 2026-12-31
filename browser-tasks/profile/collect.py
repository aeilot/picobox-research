# Profiles a stratified sample of tasks, one run at a time.   ../pilot/setup.sh and ../replay (fetch, convert, fonts, qualified scripts) first.
#   gcc -static -O1 -o out/nothp nothp.c && python3 collect.py [n-tasks] [reps]      one file per run in out/runs/, resumable
import sys,os,json,random,glob,time,subprocess as S,collections as C,gzip,signal,atexit
W=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,W+'/../replay'); import run as R
from run import sh,server,verify,down
RP=os.path.abspath(W+'/../replay'); SMP=5; N='bareprof'
def tasks(n=None):   # one valid task per app and difficulty, from the timed runs; 'all': every task whose timed runs were all valid
    v=C.Counter(); L=0
    for l in open(RP+'/out/measure.jsonl'):
        r=json.loads(l); v[r['key']]+=bool(r.get('ok') and r.get('verified'))
    if n=='all': K=[k for k in sorted(v) if v[k]==8]; random.Random(11).shuffle(K); return K
    man={'__'.join((t['model'],t['environment'],t['task_id'])):t for t in json.load(open(RP+'/hist/manifest.json'))}
    g=C.defaultdict(list); [g[k.split('__')[1],man[k]['difficulty']].append(k) for k in sorted(v) if v[k]==8]
    random.seed(11); K=[random.choice(g[k]) for k in sorted(g)]; random.shuffle(K); return K[:n]
def one(key,prof,cpus,idle,lane='',srv='1',smp_cpu=SMP):
    _,env,task=key.split('__'); n=N+lane; tmp=W+'/out/tmp'+lane; down(n); sh('docker','rm','-f',n+'-s'); server(n,env,srv); os.makedirs(tmp,exist_ok=True); plan=f'out/compiled/{key}.json'
    cmd=['node','/w/drive.js','/w/'+plan,'profile','idle' if idle else '-']
    if prof=='dirty': cmd=['/p/out/nothp']+cmd
    r=sh('docker','run','-d','--name',n+'-b','--network',n,'--cpuset-cpus',cpus,'--memory','4g','--shm-size','256m','--init','-v',RP+':/w:ro','-v',W+':/p:ro','-v',tmp+':/out','-v',RP+'/sysfonts:/sysfonts:ro',
      '-e','FONTCONFIG_FILE=/sysfonts/fonts.conf','-e',f'RUN_AT={R.RUN_AT[key]}','-e','PROF='+prof,'-e','PWC=/app/node_modules/playwright-core','--entrypoint',cmd[0],R.IMG,*cmd[1:]); assert r.returncode==0,r.stderr
    smp=None
    if prof!='trace':
        r=sh('docker','run','-d','--name',n+'-s','--pid',f'container:{n}-b','--network',f'container:{n}-b','--cpuset-cpus',str(smp_cpu),'--user','1000:1000','-v',W+':/p:ro',R.PY,'python3','-u','/p/sampler.py'); assert r.returncode==0,r.stderr
    try:
        # the sampler lives in the browser's namespaces, so fetch its records before the browser container ends: drive.js prints R, then waits for /out/done
        for _ in range(1200):
            l=[x for x in sh('docker','logs',n+'-b').stdout.splitlines() if x.startswith('@@')]
            if l or sh('docker','inspect','-f','{{.State.Running}}',n+'-b').stdout.strip()!='true': break
            time.sleep(.25)
        l=[x for x in sh('docker','logs',n+'-b').stdout.splitlines() if x.startswith('@@')]
        o=json.loads(l[-1][2:]) if l else dict(ok=False,fatal=(sh('docker','logs',n+'-b').stderr)[-400:])
        if prof!='trace': smp=json.loads(sh('docker','exec',n+'-s','python3','-c',"import urllib.request as u;print(u.urlopen('http://127.0.0.1:9999/dump').read().decode())").stdout or 'null')
        o['verified'],o['vmsg']=verify(n,task)
    finally: sh('docker','rm','-f',n+'-s'); down(n)
    if prof=='trace' and os.path.exists(tmp+'/trace.json'):
        import modules; o['modules']=modules.reduce(tmp+'/trace.json',o.get('marks',[])); os.environ.get('KEEP') or os.remove(tmp+'/trace.json')
    return dict(key=key,prof=prof,cpus=cpus,**o,samples=smp)
def save(D,rep,k,p,c,idle,**kw):
    f=f'{D}/{rep}-{p}{len(c.split(","))}-{k}.json.gz'
    if os.path.exists(f): return None
    try: o=one(k,p,c,idle,**kw)
    except Exception as e: o=dict(key=k,prof=p,cpus=c,ok=False,fatal=repr(e)[:300])
    with gzip.open(f+'.part','wt') as g: g.write(json.dumps(o))
    os.replace(f+'.part',f); return o
def everything(limit):   # python3 collect.py all [limit]: CPU runs one at a time, then memory and trace runs in three lanes (they do not measure time)
    import threading,queue
    D=W+'/out/runs-all'; os.makedirs(D,exist_ok=True); K=tasks('all')[:limit]; t0=time.time(); print(len(K),'tasks',flush=True); bad=[0]
    def note(i,n,p,k,o):
        if o and not o.get('verified'): bad[0]+=1; print('  not valid',p,k,str(o.get('fatal') or o.get('fail') or o.get('vmsg') or '')[:150],flush=True)
        if i%50==49: print(p,i+1,'/',n,round(time.time()-t0),'s, not valid so far',bad[0],flush=True)
    q=queue.Queue(); [q.put((i,k,p)) for i,(k,p) in enumerate((k,p) for k in K for p in('dirty','trace'))]
    def lane(j):
        a=2*j
        while True:
            try: i,k,p=q.get_nowait()
            except queue.Empty: return
            note(i,2*len(K),p,k,save(D,0,k,p,f'{a},{a+1}',False,lane=f'-{j}',srv=str(a+6),smp_cpu=a+7))
    for i,k in enumerate(K): note(i,len(K),'cpu',k,save(D,0,k,'cpu','3,4',False))
    T=[threading.Thread(target=lane,args=(j,)) for j in range(3)]; [t.start() for t in T]; [t.join() for t in T]
    print('finished all',round(time.time()-t0),'s, not valid',bad[0],flush=True)
if __name__=='__main__':
    if sys.argv[1:2]==['all']: everything(int(sys.argv[2]) if len(sys.argv)>2 else None); sys.exit()
    n=int(sys.argv[1]) if len(sys.argv)>1 else None; reps=int(sys.argv[2]) if len(sys.argv)>2 else 3; D=W+'/out/runs'; os.makedirs(D,exist_ok=True)
    J=[(rep,k,p,c) for rep in range(reps) for k in tasks(n) for p,c in(('cpu','3,4'),('cpu','3'),('mem','3,4'),('dirty','3,4'),('trace','3,4')) if p in('cpu','trace') or rep==0]
    t0=time.time()
    for i,(rep,k,p,c) in enumerate(J):
        f=f'{D}/{rep}-{p}{len(c.split(","))}-{k}.json.gz'
        if os.path.exists(f): continue
        try: o=one(k,p,c,rep==0 and (p,c) in(('cpu','3,4'),('dirty','3,4')))
        except Exception as e: o=dict(key=k,prof=p,cpus=c,ok=False,fatal=repr(e)[:300])
        gzip.open(f,'wt').write(json.dumps(o))
        if i%20==0 or not o.get('verified'): print(i+1,'/',len(J),round(time.time()-t0),'s',p,c,k,o.get('ok'),o.get('verified'),str(o.get('fatal') or o.get('fail') or '')[:200],flush=True)
    print('finished',round(time.time()-t0),'s')
