# Interception on WebReplayBench: out/observe-method.jsonl, out/hold-method.jsonl, out/hold-verbs.jsonl
import json,os,collections as C
os.chdir(os.path.dirname(os.path.abspath(__file__))); L=lambda n:{r['id']:r for r in map(json.loads,open(f'out/{n}.jsonl'))}
O=L('observe-method'); print('scenarios',len(O),'errors',[r['id'] for r in O.values() if r.get('err') or r.get('stepErr')])
bad=[i for i,r in O.items() if not r.get('err') and ('server' in r['truth'])!=(r['rows']>0)]; print('database change disagrees with the label:',bad)
print('\nPer request (unheld runs, fetch/xhr/document only; truth = X-DB-Changed)')
Q=[(i,e) for i,r in O.items() for e in r.get('log',[]) if e['type'] in('fetch','xhr','document','ping') and e.get('changed') is not None]
print(' requests',len(Q),'changed the database',sum(e['changed']=='true' for _,e in Q),'by method',dict(C.Counter((e['method'],e['changed']) for _,e in Q)))
for p in('method','verbs','all'):
    c=C.Counter((e['would'][p],e['changed']=='true') for _,e in Q); tp,fp,fn,tn=c[True,True],c[True,False],c[False,True],c[False,False]
    print(f' {p:7s} writes caught {tp}/{tp+fn} ({tp/(tp+fn):.0%}) | missed {fn} | reads held needlessly {fp}/{fp+tn} ({fp/(fp+tn):.0%})')
    if p!='all': print('   missed:',sorted({(i,e['method'],e['path'].split('?')[0]) for i,e in Q if e['changed']=='true' and not e['would'][p]})); print('   needless:',sorted({(i,e['method'],e['path'].split('?')[0]) for i,e in Q if e['changed']!='true' and e['would'][p]}))
for n in('hold-method','hold-verbs'):
    H=L(n); W=[i for i in H if 'server' in H[i]['truth'] and not H[i].get('err') and not O[i].get('err')]; N=[i for i in H if 'server' not in H[i]['truth'] and not H[i].get('err')]
    print(f'\n{n}: {len(W)} writing scenarios, {len(N)} non-writing, errors',[i for i in H if H[i].get('err')])
    leak=[i for i in W if H[i]['rows']]; full=[i for i in W if not H[i]['rows']]
    print('  database untouched while holding',len(full),'| leaked',len(leak),leak)
    same=[i for i in full if H[i]['fp']==O[i]['fp']]; print('  after release the database equals the unheld run (hash of every table except sessions):',len(same),'of',len(full),'| differs',{i:[t for t in H[i]['fp'] if H[i]['fp'][t]!=O[i]['fp'][t]] for i in full if i not in same})
    print('  released rows == unheld rows:',sum(H[i]['rowsAfter']==O[i]['rows'] for i in full),'of',len(full))
    h=[i for i in H if H[i].get('held')]; st=C.Counter()
    for i in h: st['page not readable (navigation pending)' if H[i]['snap'] is None else 'page already shows the final result' if H[i]['snap']==O[i]['snap'] else 'page readable, result missing until release']+=1
    print('  scenarios with something held',len(h),dict(st)); print('  non-writing scenarios held needlessly',sum(bool(H[i].get('held')) for i in N),'of',len(N))
