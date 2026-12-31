# Re-create the stratified sample (seed 7, 12 apps per difficulty) of successful Gemini trajectories -> hist/, selected.json
import json,random,os,collections as C,urllib.request,concurrent.futures as F
REV='73cf7f57a6ff61c95722a23bffdd9c1de4069bfe'
BASE=f'https://huggingface.co/datasets/webarena-x/webarena-infinity-trajectories/resolve/{REV}/data/'
get=lambda u: urllib.request.urlopen(BASE+u,timeout=60).read()
L=[t for t in json.loads(get('manifest.json')) if t['model']=='gemini']; random.seed(7)
g=C.defaultdict(list)
for t in L: g[(t['difficulty'],t['environment'])].append(t)
out=[]
for d in('easy','medium','hard'):
    envs=[e for (x,e) in g if x==d]; random.shuffle(envs)
    out+=[random.choice(g[(d,e)]) for e in envs[:12]]
os.makedirs('hist',exist_ok=True)
def f(t):
    try: b=get(f"gemini/{t['environment']}/{t['task_id']}/history.json"); json.loads(b)
    except Exception as e: return t,str(e)[:60]
    open(f"hist/{t['environment']}__{t['task_id']}.json",'wb').write(b); return t,None
sel=[]
for t,e in F.ThreadPoolExecutor(8).map(f,out):
    print(t['difficulty'],t['environment'],t['task_id'],e or 'ok')
    if not e: sel.append(t)
json.dump(sel,open('selected.json','w'),indent=1); print(len(sel),'of',len(out))
