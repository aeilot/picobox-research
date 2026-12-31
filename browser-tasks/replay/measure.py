# Timed 1-core vs 2-core runs, strictly one at a time, one trajectory per task (Gemini if it qualified, else Qwen, else Kimi). Resumable.
#   ONE_CPU=3 TWO_CPUS=3,4 SERVER_CPU=1 REPS=2 python3 measure.py
# TWO_CPUS must be two different physical cores, not SMT siblings (check `lscpu -e`).
import json,random,time,os,sys,glob,signal,atexit
from run import sh,W,server,browser,verify,down
os.chdir(W); ONE=os.environ.get('ONE_CPU','3'); TWO=os.environ.get('TWO_CPUS','3,4'); SRV=os.environ.get('SERVER_CPU','1'); REPS=int(os.environ.get('REPS','2')); OUT='out/measure.jsonl'
pick={}
for m in('kimi','qwen','gemini'):
    for p in glob.glob(f'out/compiled/{m}__*.json'): k=os.path.basename(p)[:-5]; pick[k.split('__',1)[1]]=k
K=sorted(pick.values()); envs=sorted({k.split('__')[1] for k in K}); N='bareplay-m-'
done={(r['key'],r['rep'],r['cores']) for r in map(json.loads,open(OUT))} if os.path.exists(OUT) else set()
atexit.register(lambda:down(*[N+e for e in envs]))
for s in (signal.SIGTERM,signal.SIGINT): signal.signal(s,lambda *_:sys.exit(1))   # so that stopping the run also cleans up
down(*[N+e for e in envs]); [server(N+e,e,SRV) for e in envs]; time.sleep(2)
f=open(OUT,'a'); t0=time.time(); print(len(K),'tasks',len(done),'runs done',flush=True)
for rep in range(REPS):
    ks=K[:]; random.Random(rep).shuffle(ks)
    for j,k in enumerate(ks):
        cs=[ONE,TWO] if (rep+j)%2 else [TWO,ONE]   # counterbalanced order
        for c in cs:
            cores=len(c.split(','))
            if (k,rep,cores) in done: continue
            _,e,t=k.split('__'); n=N+e; load=os.getloadavg()[0]
            sh('docker','exec',n,'python3','-c',"import requests;requests.post('http://localhost:8000/api/reset')")
            try: R=browser(N+'browser',n,f'out/compiled/{k}.json','measure',c,idle=rep==0 and cores==2,t=90)
            except Exception as ex: sh('docker','rm','-f',N+'browser'); R=dict(ok=False,fatal=repr(ex)[:200])
            R['verified'],R['vmsg']=verify(n,t)
            f.write(json.dumps(dict(key=k,rep=rep,cores=cores,cpuset=c,first=c==cs[0],at=round(time.time()-t0,1),load1=load,**R))+'\n'); f.flush()
        if j%100==99: print('rep',rep,j+1,'tasks',round(time.time()-t0),'s',flush=True)
print('finished',round(time.time()-t0),'s')
