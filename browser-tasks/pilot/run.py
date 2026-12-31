import subprocess as S,json,sys,os,time,itertools
W=os.path.dirname(os.path.abspath(__file__)); APPS=os.path.join(W,'dl/inf/apps')
IMG=os.environ.get('BROWSER_IMAGE','mcr.microsoft.com/playwright/mcp:v0.0.83')
PY=os.environ.get('SERVER_IMAGE','python:3.13-slim')
def sh(*a,t=60): return S.run(a,capture_output=True,text=True,timeout=t)
_c=itertools.count()
def run(key,mode,cpus=None,srv=None,idle=False,lane='x'):
    env,task=key.split('__'); i=f'bapilot-{lane}-{next(_c)}'; net,s,b=i+'-n',i+'-s',i+'-b'
    try:
        assert sh('docker','network','create','--internal',net).returncode==0
        r=sh('docker','run','-d','--name',s,'--network',net,'--network-alias','app',*(['--cpuset-cpus',srv] if srv else []),'--memory','1g',
          '-v',f'{APPS}/{env}:/app:ro','-v',f'{W}/shim:/shim:ro','-e','PYTHONPATH=/shim','-e','PYTHONDONTWRITEBYTECODE=1','-w','/app',PY,'python3','server.py','--port','8000')
        if r.returncode: return dict(key=key,ok=False,fatal=r.stderr[:300])
        for _ in range(50):
            if sh('docker','exec',s,'python3','-c',"import urllib.request as u;u.urlopen('http://localhost:8000/',timeout=1)").returncode==0: break
            time.sleep(.1)
        w0=time.time()
        r=sh('docker','run','--name',b,'--network',net,*(['--cpuset-cpus',cpus] if cpus else []),'--memory','4g','--shm-size','256m','--init',
          '-v',f'{W}:/w:ro','-e','PWC=/app/node_modules/playwright-core','--entrypoint','node',IMG,'/w/drive.js',key,mode,'idle' if idle else '-',t=180)
        l=[x for x in r.stdout.splitlines() if x.startswith('@@')]
        R=json.loads(l[-1][2:]) if l else dict(key=key,ok=False,fatal=(r.stderr or r.stdout)[-400:])
        v=sh('docker','exec',s,'python3','/shim/verify.py',f'/app/real-tasks/{task}.py')
        R['verified'],R['vmsg']=json.loads(v.stdout) if v.returncode==0 else (False,v.stderr[-200:])
        R['cpuset']=cpus; R['container_s']=time.time()-w0
        return R
    except S.TimeoutExpired as e: return dict(key=key,ok=False,verified=False,fatal='timeout')
    finally:
        sh('docker','rm','-f',b,s); sh('docker','network','rm',net)
