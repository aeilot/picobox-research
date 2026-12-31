# Robustness checks on out/measure.jsonl: which tasks are excluded, and whether the ratio holds in every subset
import json,os,random,collections as C,statistics as S
os.chdir(os.path.dirname(os.path.abspath(__file__))); L=lambda n:[json.loads(l) for l in open(f'out/{n}.jsonl')]
man={'__'.join((t['model'],t['environment'],t['task_id'])):t for t in json.load(open('hist/manifest.json'))}
R=L('measure'); T={r['key'] for r in L('tolerant') if r.get('ok') and r.get('verified')}; D=C.defaultdict(lambda:C.defaultdict(dict)); random.seed(0)
for r in R:
    if r.get('ok') and r.get('verified'): D[r['key']][r['cores']][r['rep']]=r
K=sorted({r['key'] for r in R}); n={k:len(set(D[k][1])&set(D[k][2])) for k in K}
print('tasks',len(K),'| valid pairs per task',dict(sorted(C.Counter(n.values()).items())),'| never valid by app',dict(C.Counter(k.split('__')[1] for k in K if n[k]==0)))
print('failed runs by cores',dict(C.Counter(r['cores'] for r in R if not(r.get('ok') and r.get('verified')))),'| reason',C.Counter(((r.get('fail') or {}).get('err') or r.get('fatal') or 'ran to the end, wrong state')[:32] for r in R if not(r.get('ok') and r.get('verified'))).most_common(6))
def ratio(k,f): c=set(D[k][1])&set(D[k][2]); return S.median(f(D[k][1][i])/f(D[k][2][i]) for i in c)
def ci(v,B=2000): b=sorted(S.median(random.choices(v,k=len(v))) for _ in range(B)); return f'{S.median(v):.2f} [{b[int(.025*B)]:.2f}, {b[int(.975*B)]:.2f}] n={len(v)}'
G=[k for k in K if n[k]>0]; tk=lambda r:r['task_ms']; la=lambda r:r['launch_ms']; full=[k for k in G if n[k]==4]
print('tasks used',len(G)); print('actions, only tasks with 4 valid pairs',ci([ratio(k,tk) for k in full])); print('actions, without second-chance scripts',ci([ratio(k,tk) for k in G if k not in T]))
for nm,f in(('model',lambda k:k.split('__')[0]),('difficulty',lambda k:man[k]['difficulty']),('app',lambda k:k.split('__')[1]),('script length',lambda k:'1-4' if (m:=D[k][1][min(D[k][1])]['n'])<5 else '5-9' if m<10 else '10-19' if m<20 else '20+')):
    g=C.defaultdict(list); [g[f(k)].append(k) for k in G]; print(nm); [print('  ',x,'actions',ci([ratio(k,tk) for k in v]),'| launch',ci([ratio(k,la) for k in v])) for x,v in sorted(g.items())]
v=sorted(ratio(k,tk) for k in G); q=lambda p:round(v[int(p*(len(v)-1))],2); print('actions ratio percentiles 5/25/50/75/95',[q(p) for p in(.05,.25,.5,.75,.95)])
print('extra time on 1 core, per task: launch %.0f ms, actions %.0f ms | per step %.1f ms'%tuple(S.median(S.median(f(D[k][1][i])-f(D[k][2][i]) for i in set(D[k][1])&set(D[k][2])) for k in G) for f in(la,tk,lambda r:r['task_ms']/max(1,r['n']))))
print('frame waits: the driver waits 2 animation frames (33 ms at 60 Hz) per step; median share of 2-core action time %.0f%%'%(100*S.median(33.3*x['n']/x['task_ms'] for k in G for x in D[k][2].values())))
print('original agents: median seconds per step %.1f'%S.median(man[k]['elapsed']/man[k]['steps'] for k in G))
m=[S.median(x['mem_peak'] for x in D[k][1].values()) for k in G]; print('peak memory MB, 1 core: median %.0f min %.0f max %.0f'%(S.median(m),min(m),max(m)))
print('mean/peak memory over launch+actions, 1 core %.2f; actions only %.2f'%(S.median(x['mem_mean']/x['mem_peak'] for k in G for x in D[k][1].values()),S.median(x['mem_task_mean']/x['mem_peak'] for k in G for x in D[k][1].values())))
