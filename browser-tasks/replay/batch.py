# Untimed runs, several at once, resumable.   python3 batch.py qualify|tolerant|observe|hold [lanes] [key-substring]
#   qualify: scripts/ -> out/qualify.jsonl and out/compiled/   tolerant: the same, for scripts that failed qualify
#   observe, hold: out/compiled/ -> out/<mode>.jsonl
import json,sys,os,glob,time,threading,concurrent.futures as F,collections as C
from run import once,W
os.chdir(W); mode=sys.argv[1]; lanes=int(sys.argv[2]) if len(sys.argv)>2 else 5; sub=sys.argv[3] if len(sys.argv)>3 else ''
first=mode in('qualify','tolerant'); src='scripts' if first else 'out/compiled'; os.makedirs('out/compiled',exist_ok=True); OUT=f'out/{mode}.jsonl'
done={json.loads(l)['key'] for l in open(OUT)} if os.path.exists(OUT) else set()
if mode=='tolerant': done|={r['key'] for r in map(json.loads,open('out/qualify.jsonl')) if r.get('ok') and r.get('verified')}
K=[k for k in(os.path.basename(p)[:-5] for p in sorted(glob.glob(src+'/*.json'))) if sub in k and k not in done]
f=open(OUT,'a'); L=threading.Lock(); N=C.Counter(); t0=time.time(); print(len(K),'to run,',len(done),'done',flush=True)
def go(k):
    R=once(k,f'{src}/{k}.json',mode,lane=mode[0])
    if R.get('infra'): R=once(k,f'{src}/{k}.json',mode,lane=mode[0])   # one retry, for Docker errors only
    p=bool(R.get('ok') and R.get('verified')); comp=R.pop('compiled',None)
    with L:
        if p and first: json.dump(comp,open(f'out/compiled/{k}.json','w'))
        f.write(json.dumps(R)+'\n'); f.flush(); N[k.split('__')[0],p]+=1; n=sum(N.values())
        if n%100==0: print(n,round(time.time()-t0),'s',dict(N),flush=True)
list(F.ThreadPoolExecutor(lanes).map(go,K)); print('finished',round(time.time()-t0),'s',dict(N))
