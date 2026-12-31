import os; os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)),"data"))
import json,collections as C,statistics as S,csv,re
from urllib.parse import urlparse
def q(v): v=sorted(v); return f"n={len(v)} med={S.median(v)} mean={S.mean(v):.1f} p90={v[int(.9*len(v))]} max={v[-1]}"
L=[json.loads(json.loads(l)['task']) for l in open('lex.jsonl')]
print('replay_mode',C.Counter(t['replay_mode'] for t in L))
act=C.Counter(a['action'] for t in L for a in t['fixed_actions']); print('actions',act)
n=[len(t['fixed_actions']) for t in L]; print('len',q(n), 'hist',sorted(C.Counter(min(x,20) for x in n).items()))
for m in set(t['replay_mode'] for t in L): print(m,q([len(t['fixed_actions']) for t in L if t['replay_mode']==m]))
def tt(t):
    for e in t['eval']:
        x=e.get('expected',{})
        if 'task_type' in x: return x['task_type']
INTER={'click','fill','type','press','select_option','select','check','uncheck','hover','set_input_files','upload'}
def only(t,s): return set(a['action'] for a in t['fixed_actions'])<=s
print('type',C.Counter(tt(t) for t in L))
one=[t for t in L if only(t,{'navigate'})]; print('navigate-only',len(one),C.Counter(tt(t) for t in one))
noint=[t for t in L if not any(a['action'] in INTER for a in t['fixed_actions'])]; print('no UI interaction',len(noint),C.Counter(tt(t) for t in noint))
ui=[sum(a['action'] in INTER for a in t['fixed_actions']) for t in L]; print('UI actions',q(ui))
for ty in ('retrieve','navigate','mutate'):
    T=[t for t in L if tt(t)==ty]; print(ty,len(T),'len',q([len(t['fixed_actions']) for t in T]),'noUI',sum(t in noint for t in T))
print('sample nonstd actions'); seen=set()
for t in L:
    for a in t['fixed_actions']:
        if a['action'] not in seen: seen.add(a['action']); print(t['task_id'],json.dumps(a)[:260])
print('multi site',sum(len(t['sites'])>1 for t in L),C.Counter(tuple(t['sites']) for t in L))
print('status',C.Counter(e['expected'].get('status') for t in L for e in t['eval'] if 'status' in e.get('expected',{})))
print('evaluators',C.Counter(tuple(sorted({e['evaluator'] for e in t['eval']})) for t in L))
print('templates',len({t['intent_template_id'] for t in L}))

# how each task's fixed actions reach the goal
def how(t):
    A=t['fixed_actions']
    if any(a['action'] in INTER for a in A): return 'UI'
    js=' '.join(a.get('script','') for a in A if a['action']=='evaluate')
    return 'JS fetch' if re.search(r'fetch\(|XMLHttpRequest|\$\.ajax',js) else 'JS DOM click/submit' if re.search(r'\.submit\(|\.click\(',js) else 'navigate/read only'
for k,v in sorted(C.Counter((tt(t).lower(),how(t)) for t in L).items()): print(*k,v)
