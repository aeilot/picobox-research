"""A. Memory of N agents' pages by process type (PSS), and what sharing a renderer costs. Local trusted page only (--no-sandbox so smaps is readable)."""
import asyncio, glob, http.server, json, os, subprocess, tempfile, threading, time, statistics as st, collections
from cdp import CDP
R = os.path.dirname(os.path.abspath(__file__)) + "/../.."; B = glob.glob(R + "/baselines/chromium/*/chrome-linux/headless_shell")[0]
JS = "\n".join(f"function f{i}(a){{let s=a;for(let k=0;k<3;k++)s+=k*{i};return 'v{i}:'+s}}\nT.push(f{i}({i}));" for i in range(12000))
HTML = """<!doctype html><title>x</title><input id=q><ul id=l></ul><script>window.T=[]</script><script src=/app.js></script><script>
window.heap=Array.from({length:100000},(_,i)=>({i,s:'item'+i}));for(let i=0;i<3000;i++){const e=document.createElement('li');e.textContent='row '+i;l.append(e)};window.ready=1</script>"""
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(s):
        b = (JS if s.path == "/app.js" else HTML).encode(); s.send_response(200)
        s.send_header("content-type", "text/javascript" if s.path == "/app.js" else "text/html"); s.send_header("content-length", str(len(b))); s.end_headers(); s.wfile.write(b)
    def log_message(*a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_port}/"
def tree(p):
    out = [p]
    for t in glob.glob(f"/proc/{p}/task/*/children"):
        for c in open(t).read().split(): out += tree(int(c))
    return out
def pss(root):
    d, n = collections.Counter(), collections.Counter()
    for p in tree(root):
        try:
            a = open(f"/proc/{p}/cmdline").read().replace("\0", " "); m = {l.split(":")[0]: int(l.split()[1]) for l in open(f"/proc/{p}/smaps_rollup") if l.endswith("kB\n")}
        except OSError: continue
        k = a.split("--type=")[1].split()[0] if "--type=" in a else "browser"
        d[k] += m["Pss"] / 1024; n[k] += 1
    return d, n
async def run(name, flags, contexts, N):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as prof:
        p = subprocess.Popen([B, "--no-sandbox", "--disable-gpu", "--remote-debugging-port=9333", f"--user-data-dir={prof}", *flags, "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            c = await CDP().open("127.0.0.1", 9333); S = []; t0 = time.perf_counter()
            for _ in range(N):
                ctx = (await c.send("Target.createBrowserContext"))["browserContextId"] if contexts else None
                s = await c.page(URL, ctx); S.append(s)
                while not await c.eval(s, "window.ready===1"): await asyncio.sleep(0.02)
            open_s = time.perf_counter() - t0; await asyncio.sleep(3); d, n = pss(p.pid)
            block = None
            if N > 1:   # head-of-line blocking: page 0 spins 500 ms; how long does an eval in page 1 take?
                x = []
                for _ in range(5):
                    a = asyncio.create_task(c.eval(S[0], "{const t=performance.now();while(performance.now()-t<500);1}")); await asyncio.sleep(0.05)
                    t = time.perf_counter(); await c.eval(S[1], "1"); x.append((time.perf_counter() - t) * 1e3); await a
                block = st.median(x)
            await c.close(); r = dict(mode=name, N=N, total_mib=sum(d.values()), pss=dict(d), procs=dict(n), open_s=open_s, blocked_ms=block)
            print(f"{name:34s} N={N:2d} total={r['total_mib']:6.0f} MiB renderers={n['renderer']:2d} ({d['renderer']:5.0f} MiB) browser={d['browser']:4.0f} other={r['total_mib']-d['renderer']-d['browser']:4.0f} open={open_s:4.1f}s neighbour_eval={block and round(block,1)} ms", flush=True)
            return r
        finally: p.kill(); p.wait(); time.sleep(0.5)
async def main():
    L1 = ["--renderer-process-limit=1"]; NI = L1 + ["--disable-site-isolation-trials", "--disable-features=IsolateOrigins,site-per-process"]; out = []
    for name, f, ctx in [("contexts, default", [], 1), ("contexts, limit=1", L1, 1), ("contexts, limit=1 no-isolation", NI, 1), ("tabs same context, default", [], 0), ("tabs same context, limit=1", L1, 0), ("tabs same ctx, limit=1 no-iso", NI, 0)]:
        for N in (1, 10): out.append(await run(name, f, ctx, N))
    json.dump(out, open(R + "/results/browser/char_memory.json", "w"), indent=1)
asyncio.run(main())
