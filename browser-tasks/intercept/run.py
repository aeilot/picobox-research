# Runs drive.js against WebReplayBench. The site and the browser share an internal network without internet access.
#   git clone https://github.com/mahirlabibdihan/WebReplayBench && git -C WebReplayBench checkout 3f0dbc4 && docker build -t webreplaybench:3f0dbc4 WebReplayBench/site
#   python3 run.py WebReplayBench/webreplaybench/data/scenarios/single.json [ids]
import subprocess as S,json,os,sys,time,concurrent.futures as F
W=os.path.dirname(os.path.abspath(__file__)); IMG=os.environ.get('BROWSER_IMAGE','mcr.microsoft.com/playwright/mcp:v0.0.83'); SITE='webreplaybench:3f0dbc4'
f=os.path.abspath(sys.argv[1]); ids=sys.argv[2] if len(sys.argv)>2 else ''; os.makedirs(W+'/out',exist_ok=True)
sh=lambda *a,t=60:S.run(a,capture_output=True,text=True,timeout=t)
def go(m):
    mode,pol=m; n=f'wrb-{mode}-{pol}'
    try:
        sh('docker','rm','-f',n,n+'-b'); sh('docker','network','rm',n)
        r=sh('docker','network','create','--internal',n); assert r.returncode==0,r.stderr
        r=sh('docker','run','-d','--name',n,'--network',n,'--network-alias','app','--memory','1g',SITE); assert r.returncode==0,r.stderr
        for _ in range(120):
            if sh('docker','exec',n,'node','-e',"fetch('http://127.0.0.1:4001/health').then(r=>process.exit(r.ok?0:1),()=>process.exit(1))").returncode==0: break
            time.sleep(.5)
        r=sh('docker','run','--rm','--name',n+'-b','--network',n,'--memory','4g','--shm-size','256m','--init','-v',f'{W}:/w:ro','-v',f'{f}:/s.json:ro','-e','PWC=/app/node_modules/playwright-core','--entrypoint','node',IMG,'/w/drive.js','/s.json',mode,pol,ids,t=3600)
        L=[json.loads(x[2:]) for x in r.stdout.splitlines() if x.startswith('@@')]
        open(f'{W}/out/{mode}-{pol}{"-try" if ids else ""}.jsonl','w').write(''.join(json.dumps(x)+'\n' for x in L)); return f'{mode} {pol}: {len(L)} scenarios, {sum("err" in x for x in L)} errors {r.stderr[-300:]}'
    finally: sh('docker','rm','-f',n+'-b',n); sh('docker','network','rm',n)
for x in F.ThreadPoolExecutor(3).map(go,[('observe','method'),('hold','method'),('hold','verbs')]): print(x)
