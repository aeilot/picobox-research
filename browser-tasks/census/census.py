import os; os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)),"data"))
import json,collections as C,statistics as S,csv,re
from urllib.parse import urlparse
def q(v): v=sorted(v); return f"n={len(v)} med={S.median(v)} mean={S.mean(v):.1f} p90={v[int(.9*len(v))]} max={v[-1]}"
wb=list(csv.DictReader(open('webbench.csv'))); print('WebBench',len(wb),C.Counter(r['Category'] for r in wb),'sites',len({urlparse(r['Starting URL']).netloc for r in wb}))
wv=[json.loads(l) for l in open('webvoyager.jsonl')]; print('WebVoyager',len(wv),C.Counter(r['web_name'] for r in wv))
print(' year-bound',sum(bool(re.search(r'20(2[0-9])|today|tomorrow|next (week|month)|current|latest',r['ques'],re.I)) for r in wv))
wc=json.load(open('webchore.json')); print('WebChore',len(wc),C.Counter(tuple(t['sites']) for t in wc),{k:C.Counter(str(t.get(k)) for t in wc) for k in wc[0] if k.startswith('type') or k in('required_obs','require_reset','affect_environment')})
print(' eval',C.Counter(tuple(t['eval']['eval_types']) for t in wc)); print(' keys',list(wc[0]))
st=json.load(open('stweb.json')); print('STWeb',len(st),C.Counter(tuple(t['sites']) for t in st),'policies',q([len(t.get('policies',[])) for t in st]))
for f in ('classifieds','shopping','reddit'):
    j=json.load(open(f'vwa_{f}.json')); print('VWA',f,len(j),C.Counter(tuple(t['eval']['eval_types']) for t in j).most_common(4),'diff',C.Counter(t.get('overall_difficulty') for t in j),'img input',sum(bool(t.get('image')) for t in j),'reset',sum(bool(t.get('require_reset')) for t in j))
for f in ('test','train'):
    j=json.load(open(f'm2wlive_{f}.json')); print('M2WLive',f,len(j),'steps',q([t['reference_task_length'] for t in j]))
inf=json.load(open('inf.json')); u={(t['environment'],t['task_id']):t for t in inf}; print('Infinity traj',len(inf),'uniq tasks',len(u),C.Counter(t['difficulty'] for t in u.values()))
for d in ('easy','medium','hard'): print(' ',d,'steps',q([t['steps'] for t in inf if t['difficulty']==d]),'sec',q([t['elapsed'] for t in inf if t['difficulty']==d]))
print('  s/step med',S.median([t['elapsed']/t['steps'] for t in inf if t['steps']]))
ab=[json.loads(l) for f in('dev','test') for l in open(f'ab_{f}.jsonl')]; print('AB',len(ab),C.Counter(t['set'] for t in ab),C.Counter(t.get('difficulty') for t in ab), list(ab[0]))
osw=json.load(open('osworld_all.json')); print('OSWorld',{k:len(v) for k,v in osw.items()},sum(map(len,osw.values())))
s=json.load(open('st_m2w.json'))['statistics']
for c in s:
    cs=c['column_statistics']; print('M2W',c['column_name'],{k:cs[k] for k in('min','max','mean','median','n_unique') if k in cs}, dict(list(cs.get('frequencies',{}).items())[:20]))
print('webgames',sum(1 for _ in open('webgames.jsonl')))
