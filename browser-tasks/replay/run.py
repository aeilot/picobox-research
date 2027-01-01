# Runs one script in a fresh browser container against a fresh app container, then asks the official verifier.
import subprocess as S,json,os,time,calendar,itertools,threading
W=os.path.dirname(os.path.abspath(__file__)); P=os.path.join(os.path.dirname(W),'pilot'); APPS=W+'/apps'
IMG=os.environ.get('BROWSER_IMAGE','mcr.microsoft.com/playwright/mcp:v0.0.83'); PY=os.environ.get('SERVER_IMAGE','python:3.13-slim')
def sh(*a,t=60): return S.run(a,capture_output=True,text=True,timeout=t)
parts=lambda k:k.split('__')   # model, app, task
def _at(t): return int(calendar.timegm(time.strptime('_'.join(t['run_name'].split('_')[1:3]),'%Y%m%d_%H%M%S'))*1000)
RUN_AT={f"{t['model']}__{t['environment']}__{t['task_id']}":_at(t) for t in json.load(open(W+'/hist/manifest.json'))}
def server(name,env,cpus=None,mem='512m'):
    r=sh('docker','network','create','--internal',name); assert r.returncode==0,r.stderr
    r=sh('docker','run','-d','--name',name,'--network',name,'--network-alias','app',*(['--cpuset-cpus',cpus] if cpus else []),'--memory',mem,'-v',f'{APPS}/{env}:/app:ro','-v',f'{P}/shim:/shim:ro',
         '-e','PYTHONPATH=/shim','-e','PYTHONDONTWRITEBYTECODE=1','-w','/app',PY,'python3','server.py','--port','8000'); assert r.returncode==0,r.stderr
    for _ in range(80):
        if sh('docker','exec',name,'python3','-c',"import urllib.request as u;u.urlopen('http://localhost:8000/',timeout=1)").returncode==0: return
        time.sleep(.1)
    raise RuntimeError('server did not start')
def browser(name,net,plan,mode,cpus=None,idle=False,t=180):
    r=sh('docker','run','--rm','--name',name,'--network',net,*(['--cpuset-cpus',cpus] if cpus else []),'--memory','4g','--shm-size','256m','--init','-v',f'{W}:/w:ro','-v',f'{W}/sysfonts:/sysfonts:ro','-e','FONTCONFIG_FILE=/sysfonts/fonts.conf',
         '-e',f'RUN_AT={RUN_AT[os.path.basename(plan)[:-5]]}','-e','VARIANT='+os.environ.get('VARIANT','base'),'-e','PWC=/app/node_modules/playwright-core','--entrypoint','node',IMG,'/w/drive.js','/w/'+plan,mode,'idle' if idle else '-',t=t)
    l=[x for x in r.stdout.splitlines() if x.startswith('@@')]
    return json.loads(l[-1][2:]) if l else dict(ok=False,fatal=(r.stderr or r.stdout)[-300:])
def verify(name,task):
    v=sh('docker','exec',name,'python3','/shim/verify.py',f'/app/real-tasks/{task}.py')
    return json.loads(v.stdout) if v.returncode==0 else (False,v.stderr[-200:])
def down(*names):
    sh('docker','rm','-f',*[x for n in names for x in(n+'-b',n)]); [sh('docker','network','rm',n) for n in names]
_c=itertools.count(); _l=threading.Lock()
def once(key,plan,mode,lane='q'):
    m,env,task=parts(key)
    with _l: n=f'bareplay-{lane}-{next(_c)}'
    t0=time.time()
    try: server(n,env); R=browser(n+'-b',n,plan,mode); R['verified'],R['vmsg']=verify(n,task)
    except S.TimeoutExpired: R=dict(ok=False,verified=False,fatal='timeout')
    except Exception as e: R=dict(ok=False,verified=False,fatal=repr(e)[:300],infra=True)
    finally: down(n)
    return dict(key=key,wall=round(time.time()-t0,2),**R)
