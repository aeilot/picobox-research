# Compares the Chromium variants: out/variants/<variant>/ and ../replay/out/check-<variant>.jsonl. Node, the test driver, is never included.
import json,gzip,glob,os,re,collections as C,statistics as S
os.chdir(os.path.dirname(os.path.abspath(__file__))); ORD=['base','nospare','nodraw','fewproc','shell','shell-nodraw','shell-few','shell-few-nodraw','shell-single','shell-single-nodraw']
rows={}; raw={}
for v in ORD:
    X=C.defaultdict(lambda:C.defaultdict(list)); bad=0
    for f in sorted(glob.glob(f'out/variants/{v}/*.json.gz')):
        o=json.load(gzip.open(f))
        if not(o.get('ok') and o.get('verified') and o.get('samples')): bad+=1; continue
        k=o['key']; n=sum(l['l'].endswith(':snapshot') and l['l'][0].isdigit() for l in o['marks']); s=o['samples']; i=next(i for i,x in enumerate(s) if x[0]=='launch:rest'); j=max(i for i,x in enumerate(s) if x[0].endswith('pause'))
        run=lambda x:{(p,t):q[1]/1e6 for p,(k2,T) in x[3].items() if k2!='node' for t,q in T.items()}
        if o['prof']=='cpu': a,b=run(s[i]),run(s[j]); X['cpu'][k].append(sum(x-a.get(t,0) for t,x in b.items())/n); X['launch'][k].append(sum(a.values()))
        g=lambda x,*q:sum(y[1].get(z,0) for y in x[3].values() if y[0]!='node' for z in q)/1024
        if o['prof']=='mem': X['mem'][k].append(g(s[j],'Pss_Anon','Pss_Shmem')); X['code'][k].append(g(s[j],'Pss_File')); X['procs'][k].append(sum(y[0]!='node' for y in s[j][3].values()))
        if o['prof']=='dirty':
            w=[y[2] for x in s[i+1:j+1] for y in x[3].values() if y[0]!='node' and len(y)>2 and isinstance(y[2],list)]; X['priv'][k].append(sum(a for a,_ in w)/256/n); X['shared'][k].append(sum(b for _,b in w)/256/n)
    if X: raw[v]={m:{k:S.mean(x) for k,x in d.items()} for m,d in X.items()}; raw[v]['bad']=bad
keys=set.intersection(*[set(r[m]) for r in raw.values() for m in('cpu','mem','priv') if m in r]) if raw else set(); M=lambda v,m:S.mean(raw[v][m][k] for k in keys) if m in raw[v] and keys<=set(raw[v][m]) else float('nan')
print(f'{len(keys)} tasks that are valid under every variant; means; Node excluded\n\n{"variant":22s}{"CPU ms/step":>12s}{"launch ms":>11s}{"memory MiB":>12s}{"code MiB":>10s}{"written MiB/step":>18s}{"(shared)":>10s}{"processes":>11s}{"not valid":>11s}')
for v in raw:
    b=lambda m:f'{M(v,m):.0f}' ; r=lambda x,y:f' ({x/y-1:+.0%})' if v!='base' and 'base' in raw else ''
    w=M(v,'priv')+M(v,'shared'); w0=M('base','priv')+M('base','shared') if 'base' in raw else w
    print(f'{v:22s}{b("cpu"):>12s}{b("launch"):>11s}{b("mem"):>12s}{b("code"):>10s}{w:18.0f}{M(v,"shared"):10.0f}{M(v,"procs"):11.0f}{raw[v]["bad"]:11d}')
    if v!='base' and 'base' in raw: print(f'{"   against base":22s}{M(v,"cpu")/M("base","cpu")-1:12.0%}{M(v,"launch")/M("base","launch")-1:11.0%}{M(v,"mem")/M("base","mem")-1:12.0%}{M(v,"code")/M("base","code")-1:10.0%}{w/w0-1:18.0%}')
P={}
for v in ORD:
    f=f'../replay/out/check-{v}.jsonl'
    if os.path.exists(f): P[v]={r['key']:bool(r.get('ok') and r.get('verified')) for r in map(json.loads,open(f))}
if P:
    print('\nAll qualified scripts, replayed with pauses and checked by the official verifier')
    for v,p in P.items(): print(f'  {v:22s}{sum(p.values())}/{len(p)}','' if v=='base' or 'base' not in P else f'| pass with base but fail here: {sum(P["base"].get(k,False) and not x for k,x in p.items())}, the reverse: {sum(k in P["base"] and not P["base"][k] and x for k,x in p.items())}')
