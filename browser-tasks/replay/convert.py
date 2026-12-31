# Trajectories -> flat replay scripts, one file per trajectory: scripts/<model>__<app>__<task>.json
# Gemini (browser-use) names elements by XPath and attributes; Qwen and Kimi (vision agents) use pixels at 1920x1080.
import json,glob,os,shutil,collections as C,urllib.parse as U
os.chdir(os.path.dirname(os.path.abspath(__file__)))
KEYS=dict(ctrl='Control',alt='Alt',shift='Shift',command='Meta',cmd='Meta',enter='Enter',esc='Escape',escape='Escape',tab='Tab',up='ArrowUp',down='ArrowDown',
          left='ArrowLeft',right='ArrowRight',end='End',home='Home',pagedown='PageDown',pageup='PageUp',delete='Delete',backspace='Backspace',space=' ',f5='F5')
combo=lambda s:'+'.join(KEYS.get(p.lower(),p) for p in s.split('+'))
def nav(url):   # the original runs used localhost:<port>; anything else is unreachable here
    u=U.urlparse(url); return {'a':'nav','url':(u.path or '/')+('?'+u.query if u.query else '')+('#'+u.fragment if u.fragment else '')} if u.hostname in('localhost','127.0.0.1') else {'a':'nav','url':None}
def gemini(H):
    A=[]
    for si,s in enumerate(H):
        ie=s['state'].get('interacted_element') or []
        for i,a in enumerate((s.get('model_output') or {}).get('action') or []):
            n=next(iter(a)); v=a[n] or {}
            r=s['result'][i] if i<len(s['result']) else None
            if r is None or r.get('error'): continue   # not executed, or failed in the original run
            e=ie[i] if i<len(ie) else None
            t=e and {'xpath':'/'+e['x_path'].lstrip('/'),'tag':e['node_name'].lower(),'attrs':e['attributes']}
            if n in('click','input','select_dropdown'):
                if not t: A.append({'a':'missing','of':n}); continue
                x={'a':n,'t':t}
                if n!='click': x['text']=v.get('text')
                if n=='input' and v.get('clear') is False: x['append']=True
                A.append(x)
            elif n=='send_keys': A.append({'a':'keys','keys':v['keys']})
            elif n=='scroll': A.append({'a':'scroll','dy':(1 if v.get('down',True) else -1)*v.get('pages',1)*1080})
            elif n=='evaluate': A.append({'a':'evaluate','code':v['code']})
            elif n in('extract','find_elements','search_page','find_text','dropdown_options','save_as_pdf'): A.append({'a':'read'})
            elif n=='navigate':
                if si or i: A.append(nav(v['url']))   # the first one is the initial load
            elif n=='search': A.append({'a':'nav','url':None})
            elif n=='go_back': A.append({'a':'back'})
            elif n in('done','wait','write_file','replace_file','read_file'): pass
            else: A.append({'a':'missing','of':n})
    return A
def vision(H):
    A=[]
    for s in H:
        for a in s.get('actions') or []:
            n=a['type']
            if n in('click','double_click'): A.append({'a':'p'+n,'x':a['x'],'y':a['y'],**({'button':a['button']} if 'button' in a else {})})
            elif n=='hover': A.append({'a':'phover','x':a['x'],'y':a['y']})
            elif n=='drag': A.append({'a':'pdrag',**{k:a[k] for k in('x','y','dest_x','dest_y')}})
            elif n=='input': A.append({'a':'ptype','text':a['text']})
            elif n=='key': A.append({'a':'keys','keys':combo(a['keys'])})
            elif n=='scroll': A.append({'a':'scroll','dy':(-1 if a['direction']=='up' else 1)*a['amount']*100,'center':True})
            elif n in('terminate','wait'): pass
            else: A.append({'a':'missing','of':n})
    return A
shutil.rmtree('scripts',ignore_errors=True); os.makedirs('scripts'); N=C.Counter(); K=C.Counter()
for m,f in(('gemini',gemini),('qwen',vision),('kimi',vision)):
    for p in sorted(glob.glob(f'hist/{m}/*.json')):
        A=f(json.load(open(p))['history']); json.dump(A,open(f'scripts/{m}__{os.path.basename(p)}','w')); N[m]+=1; K.update((m,a['a']) for a in A)
print(dict(N)); print(dict(K))
