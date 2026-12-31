# Runs next to the browser container (same PID and network namespace, another CPU). GET /cpu|/mem|/dirty?l=<label> takes one snapshot; GET /dump returns all.
#   cpu    every thread's run time and run-queue wait (schedstat, ns)
#   mem    every process's memory by kind (smaps_rollup)
#   dirty  mem, plus pages written since the previous snapshot (soft-dirty bits, then cleared). Needs THP off to be page-exact, see nothp.c
import http.server,json,os,re,struct,fcntl,ctypes,time,urllib.parse as U
REC=[]; ME=os.getpid(); N=65536; vec=(ctypes.c_uint64*(3*N))()
rd=lambda p:open(p).read()
def kind(p):
    c=rd(f'/proc/{p}/cmdline').replace('\0',' ')
    if 'drive.js' in c and '--type' not in c: return 'node'
    if 'headless' not in c and 'chrom' not in c: return None
    m=re.search(r'--type=([\w-]+)',c); s=re.search(r'--utility-sub-type=(\w+)',c)
    return (s.group(1) if s else m.group(1)) if m else 'browser'
def procs():
    for p in filter(str.isdigit,os.listdir('/proc')):
        if int(p) in(1,ME): continue
        try: k=kind(p)
        except OSError: continue
        if k: yield p,k
def cpu():
    o={}
    for p,k in procs():
        t={}
        try:
            for i in os.listdir(f'/proc/{p}/task'):
                try: r,w,_=rd(f'/proc/{p}/task/{i}/schedstat').split(); t[i]=(rd(f'/proc/{p}/task/{i}/comm').strip(),int(r),int(w))
                except OSError: pass
        except OSError: continue
        o[p]=(k,t)
    return o
def rollup(p): return {l.split(':')[0]:int(l.split()[1]) for l in rd(f'/proc/{p}/smaps_rollup').splitlines()[1:]}
def mem(): 
    o={}
    for p,k in procs():
        try: o[p]=(k,rollup(p))
        except OSError: pass
    return o
def written(p):   # PAGEMAP_SCAN: present and soft-dirty pages, split into private anonymous and file/shared
    fd=os.open(f'/proc/{p}/pagemap',os.O_RDONLY); start=0; end=0x7ffffffff000; a=f=0
    try:
        while start<end:
            arg=bytearray(struct.pack('12Q',96,0,start,end,0,ctypes.addressof(vec),N,0,0,0x88,0,0xCC)); n=fcntl.ioctl(fd,0xC0606610,arg)
            for i in range(n):
                s,e,c=vec[3*i],vec[3*i+1],vec[3*i+2]
                if c&4: f+=(e-s)>>12
                else: a+=(e-s)>>12
            start=struct.unpack('12Q',arg)[4]
    finally: os.close(fd)
    return a,f
def dirty():
    o={}
    for p,k in procs():
        try: w=written(p); r=rollup(p); open(f'/proc/{p}/clear_refs','w').write('4'); o[p]=(k,r,w)
        except OSError as e: o[p]=(k,{},repr(e))
    return o
class H(http.server.BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def do_GET(s):
        u=U.urlparse(s.path); b=b'ok'
        if u.path=='/dump': b=json.dumps(REC).encode()
        else: t=time.monotonic_ns(); x=dict(cpu=cpu,mem=mem,dirty=dirty)[u.path[1:]](); REC.append((U.parse_qs(u.query)['l'][0],t,time.monotonic_ns(),x))
        s.send_response(200); s.send_header('Content-Length',str(len(b))); s.end_headers(); s.wfile.write(b)
    def log_message(*a): pass
http.server.ThreadingHTTPServer(('127.0.0.1',9999),H).serve_forever()
