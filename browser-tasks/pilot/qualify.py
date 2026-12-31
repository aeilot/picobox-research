# Replay every script once (4 at a time, untimed) and keep those that pass the official verifier -> out/compiled.json
import json,concurrent.futures as F,sys
from run import run
P=json.load(open('scripts.json')); keys=sys.argv[1:] or list(P)
R=list(F.ThreadPoolExecutor(4).map(lambda k:run(k,'qualify',lane='q'+str(abs(hash(k))%10**6)),keys))
import os; os.makedirs('out',exist_ok=True)
json.dump(R,open('out/qualify.json','w'))
json.dump({r['key']:r['compiled'] for r in R if r.get('ok') and r.get('verified')},open('out/compiled.json','w'))
for r in R: print('PASS' if r.get('ok') and r.get('verified') else 'FAIL',r['key'],r.get('n'),'/',len(P[r['key']]),r.get('modes'),'' if r.get('verified') and r.get('ok') else (r.get('fail') or r.get('fatal'),r.get('vmsg')))
print(sum(bool(r.get('ok') and r.get('verified')) for r in R),'of',len(R))
