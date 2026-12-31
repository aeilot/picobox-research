# Summary of out/qualify.jsonl, out/tolerant.jsonl, out/observe.jsonl and out/hold.jsonl (whichever exist)
import json,os,re,collections as C,statistics as S
os.chdir(os.path.dirname(os.path.abspath(__file__))); L=lambda n:[json.loads(l) for l in open(f'out/{n}.jsonl')] if os.path.exists(f'out/{n}.jsonl') else []
man={(t['model'],t['environment'],t['task_id']):t for t in json.load(open('hist/manifest.json'))}
Q=L('qualify')
if Q:
    ok=lambda r:bool(r.get('ok') and r.get('verified')); pc=lambda a,b:f'{a}/{b} ({a/b:.0%})'
    for nm,f in(('model',lambda k:k[0]),('difficulty',lambda k:man[k]['difficulty']),('app',lambda k:k[1])):
        n,p=C.Counter(),C.Counter()
        for r in Q: k=f(tuple(r['key'].split('__'))); n[k]+=1; p[k]+=ok(r)
        print(nm,{k:pc(p[k],n[k]) for k in sorted(n)})
    T=C.defaultdict(bool)
    for r in Q: T[r['key'].split('__',1)[1]]|=ok(r)
    print('trajectories',pc(sum(map(ok,Q)),len(Q)),'| tasks with at least one passing trajectory',pc(sum(T.values()),len(T)),'of 1124 in the manifest')
    def why(r):
        if r.get('fatal'): return 'infra/fatal: '+r['fatal'][:50]
        if r.get('fail'): return 'stopped: '+re.split(r'[ {]',r['fail']['err'].replace('Error: ','',1))[0]+' '+r['fail']['a']
        return 'ran to the end, wrong final state'
    print('failures',C.Counter((r['key'].split('__')[0],why(r)) for r in Q if not ok(r)).most_common(20))
Z=L('tolerant')
if Z:
    P=[r for r in Z if ok(r)]; print(f'\ntolerant (second chance): {pc(len(P),len(Z))} pass; skipped actions per passing script: median',S.median(len(r.get('skipped',[])) for r in P),'max',max(len(r.get('skipped',[])) for r in P),'| share of the script skipped: median %.0f%% max %.0f%%'%(100*S.median(len(r.get('skipped',[]))/r['of'] for r in P),100*max(len(r.get('skipped',[]))/r['of'] for r in P)))
    a={r['key'] for r in Q if ok(r)}|{r['key'] for r in P}; print('both passes: trajectories',pc(len(a),len(Q)),'| tasks',pc(len({k.split('__',1)[1] for k in a}),len({r['key'].split('__',1)[1] for r in Q})),'|',dict(C.Counter(k.split('__')[0] for k in a)))
    print('still failing',C.Counter((r['key'].split('__')[0],why(r)) for r in Z if not ok(r)).most_common(20))
O=L('observe')
if O:
    G=[r for r in O if r.get('ok') and r.get('verified')]; print(f'\nobserve: {len(O)} runs, {len(G)} ok+verified'); M=C.Counter()
    for r in G:
        for e in r['log']:
            if e['type']!='eventsource': M[e['phase'],e['method'],e['path'].split('?')[0] if e['path'].startswith('/api') else 'static','changed' if e.get('changed') else 'unfinished' if e.get('unfinished') or e.get('err') else 'no change']+=1
    for k,v in sorted(M.items()): print('  ',v,*k)
    w=[sum(e['write'] and e['phase']=='task' for e in r['log']) for r in G]; print('  writes per task: median',S.median(w),'max',max(w),'zero in',sum(x==0 for x in w))
H=L('hold')
if H:
    G=[r for r in H if r.get('ok')]; print(f'\nhold: {len(H)} runs, {len(G)} scripts ran to the end with every write held')
    print('   server state changed while holding:',sum(bool(r.get('leaked')) for r in G),'| verifier passes after release:',pc(sum(bool(r['verified']) for r in G),len(G)),'| writes held per task: median',S.median(r['held'] for r in G),'max',max(r['held'] for r in G),'| writes issued during release',sum(r['late'] for r in G))
    print('   stopped early:',C.Counter((r.get('fail') or {}).get('a') or str(r.get('fatal'))[:60] for r in H if not r.get('ok')).most_common(8))
