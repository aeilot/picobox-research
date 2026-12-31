# Download every successful WebArena-Infinity trajectory at a pinned revision -> hist/<model>/<app>__<task>.json
import json,os,time,urllib.request,urllib.error,collections,concurrent.futures as F
os.chdir(os.path.dirname(os.path.abspath(__file__)))
REV='73cf7f57a6ff61c95722a23bffdd9c1de4069bfe'
B=f'https://huggingface.co/datasets/webarena-x/webarena-infinity-trajectories/resolve/{REV}/data/'
get=lambda u: urllib.request.urlopen(B+u,timeout=60).read()
os.makedirs('hist',exist_ok=True)
if not os.path.exists('hist/manifest.json'): open('hist/manifest.json','wb').write(get('manifest.json'))
L=json.load(open('hist/manifest.json'))
def f(t):
    p=f"hist/{t['model']}/{t['environment']}__{t['task_id']}.json"
    if os.path.exists(p): return 'ok'
    os.makedirs(os.path.dirname(p),exist_ok=True); err=''
    for k in range(5):
        try:
            b=get(f"{t['model']}/{t['environment']}/{t['task_id']}/history.json"); json.loads(b)
            open(p,'wb').write(b); return 'ok'
        except urllib.error.HTTPError as e:
            if e.code==404: return '404'
            err=f'http {e.code}'
        except Exception as e: err=type(e).__name__
        time.sleep(3*2**k)
    return err
C=collections.Counter((t['model'],r) for t,r in zip(L,F.ThreadPoolExecutor(12).map(f,L)))
for k,v in sorted(C.items()): print(*k,v)
