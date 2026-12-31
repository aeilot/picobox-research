# browser-use history.json -> flat replay script
import json,glob,os
out={}
for f in sorted(glob.glob('hist/*.json')):
    k=os.path.basename(f)[:-5]; A=[]
    for s in json.load(open(f))['history']:
        ie=s['state'].get('interacted_element') or []
        for i,a in enumerate((s.get('model_output') or {}).get('action') or []):
            n=next(iter(a)); v=a[n] or {}
            r=s['result'][i] if i<len(s['result']) else None
            if r is None or r.get('error'): continue   # not executed, or failed in the original run
            e=ie[i] if i<len(ie) else None
            t=e and {'xpath':'/'+e['x_path'].lstrip('/'),'tag':e['node_name'].lower(),'attrs':e['attributes'],'name':e.get('ax_name')}
            if n in('click','input','select_dropdown'):
                if not t: A.append({'a':'missing','of':n}); continue
                A.append({'a':n,'t':t,'text':v.get('text')})
            elif n=='send_keys': A.append({'a':'keys','keys':v['keys']})
            elif n=='scroll': A.append({'a':'scroll','dy':(1 if v.get('down',True) else -1)*v.get('pages',1)})
            elif n=='evaluate': A.append({'a':'evaluate','code':v['code']})
            elif n in('extract','find_elements','search_page'): A.append({'a':'read'})
            elif n in('navigate','done','wait','write_file','replace_file','read_file'): pass
            else: A.append({'a':'missing','of':n})
    out[k]=A
json.dump(out,open('scripts.json','w')); print({k:len(v) for k,v in out.items()}, sum(x['a']=='missing' for v in out.values() for x in v))
