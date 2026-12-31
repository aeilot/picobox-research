# 1-core vs 2-core comparison. Runs strictly one at a time. Re-running resumes: finished (task, rep, cores) are skipped.
#   ONE_CPU=3 TWO_CPUS=3,4 SERVER_CPU=1 REPS=4 python3 full.py
# TWO_CPUS must be two different physical cores, not SMT siblings (check `lscpu -e`).
import json,random,time,os,sys,signal,atexit,concurrent.futures as F
from run import sh,W,APPS,IMG,PY
ONE=os.environ.get('ONE_CPU','3'); TWO=os.environ.get('TWO_CPUS','3,4'); SRV=os.environ.get('SERVER_CPU','1'); REPS=int(os.environ.get('REPS','4')); OUT='out/full.jsonl'
K=list(json.load(open('out/compiled.json'))); envs=sorted({k.split('__')[0] for k in K}); N='bapilot-f-'
done={(r['key'],r['rep'],r['cores']) for r in map(json.loads,open(OUT))} if os.path.exists(OUT) else set()
def down():
    sh('docker','rm','-f',N+'browser')
    for e in envs: sh('docker','rm','-f',N+e); sh('docker','network','rm',N+e)
def up(e):
    n=N+e; r=sh('docker','network','create','--internal',n); assert r.returncode==0,r.stderr
    r=sh('docker','run','-d','--name',n,'--network',n,'--network-alias','app','--cpuset-cpus',SRV,'--memory','512m','-v',f'{APPS}/{e}:/app:ro','-v',f'{W}/shim:/shim:ro','-e','PYTHONPATH=/shim','-e','PYTHONDONTWRITEBYTECODE=1','-w','/app',PY,'python3','server.py','--port','8000'); assert r.returncode==0,r.stderr
atexit.register(down)
for s in (signal.SIGTERM,signal.SIGINT): signal.signal(s,lambda *_:sys.exit(1))   # so that stopping the run also cleans up
down(); list(F.ThreadPoolExecutor(4).map(up,envs)); time.sleep(2)
random.seed(3); f=open(OUT,'a'); t0=time.time()
for rep in range(REPS):
    ks=K[:]; random.shuffle(ks)
    for j,k in enumerate(ks):
        cs=[ONE,TWO] if (rep+j)%2 else [TWO,ONE]   # counterbalanced order
        for c in cs:
            cores=len(c.split(','))
            if (k,rep,cores) in done: continue
            e,t=k.split('__'); n=N+e
            sh('docker','exec',n,'python3','-c',"import requests;requests.post('http://localhost:8000/api/reset')")
            try:
                r=sh('docker','run','--rm','--name',N+'browser','--network',n,'--cpuset-cpus',c,'--memory','4g','--shm-size','256m','--init','-v',f'{W}:/w:ro','-e','PWC=/app/node_modules/playwright-core','--entrypoint','node',IMG,'/w/drive.js',k,'measure','idle' if rep==0 else '-',t=60)
                l=[x for x in r.stdout.splitlines() if x.startswith('@@')]; R=json.loads(l[-1][2:]) if l else dict(key=k,ok=False,fatal=r.stderr[-300:])
            except Exception as ex: sh('docker','rm','-f',N+'browser'); R=dict(key=k,ok=False,fatal=repr(ex)[:200])
            v=sh('docker','exec',n,'python3','/shim/verify.py',f'/app/real-tasks/{t}.py'); R['verified'],R['vmsg']=json.loads(v.stdout) if v.returncode==0 else (False,v.stderr[-200:])
            R.update(rep=rep,cores=cores,cpuset=c,first=c==cs[0],at=time.time()-t0,load1=os.getloadavg()[0]); f.write(json.dumps(R)+'\n'); f.flush()
    print('rep',rep,round(time.time()-t0),'s',flush=True)
