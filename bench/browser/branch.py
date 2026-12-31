"""Fork a live Chromium (plus its local website) with picobox; check isolation, latency and memory."""
import picobox, time, statistics as st, json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); IMG = "mcr.microsoft.com/playwright:v1.56.1-noble"
def avail(): return int(next(l for l in open("/proc/meminfo") if l.startswith("MemAvailable")).split()[1]) / 1024
def ev(e, js):
    r = e.exec(["node", "/tmp/probe.js", js], timeout=60)
    if r.exit_code: raise RuntimeError(r.stderr.decode()[-1500:])
    return json.loads(r.stdout)
STATE = "(async()=>({n:window.n,q:document.querySelector('#q').value,rows:document.querySelectorAll('li').length,heap:window.heap.length,cart:await(await fetch('/cart')).text()}))()"
res = {}; a0 = avail(); t0 = time.perf_counter()
env = picobox.run(IMG, entrypoint="", memory="4g", publish=False)
try:
    for f in ("server.js", "probe.js"): env.write("/tmp/" + f, open(f"{H}/{f}", "rb").read())
    env.exec(["sh", "-c", "node /tmp/server.js >/tmp/log 2>&1 &"], timeout=60)
    s = ev(env, STATE); res["boot_to_first_eval_s"] = time.perf_counter() - t0
    print("initial:", s, f"boot->first eval {res['boot_to_first_eval_s']:.2f}s", flush=True)
    ev(env, "(async()=>{window.n=7;document.querySelector('#q').value='hello';await fetch('/add');return 1})()")
    time.sleep(1); res["parent_mem_mib"] = a0 - avail()
    base = ev(env, STATE); a, b = env.branches(2)
    ev(a, "(async()=>{window.n=100;document.querySelector('#q').value='A';await fetch('/add');return 1})()")
    res["isolation"] = dict(before=base, branch_a=ev(a, STATE), branch_b=ev(b, STATE), parent=ev(env, STATE)); a.stop(); b.stop()
    for k, v in res["isolation"].items(): print(f"  {k:9s}", v)
    lat, first = [], []
    for _ in range(20):
        t = time.perf_counter(); c = env.branch(); t1 = time.perf_counter(); ev(c, "window.n"); t2 = time.perf_counter(); c.stop()
        lat.append((t1 - t) * 1e3); first.append((t2 - t1) * 1e3)
    par = []
    for _ in range(20): t = time.perf_counter(); ev(env, "window.n"); par.append((time.perf_counter() - t) * 1e3)
    res.update(branch_ms=lat, first_eval_in_branch_ms=first, eval_in_parent_ms=par)
    print(f"branch median={st.median(lat):.2f} ms; eval (incl. node startup) in fresh branch={st.median(first):.0f} ms, in parent={st.median(par):.0f} ms")
    m0 = avail(); kids = env.branches(10); time.sleep(2); m1 = avail()
    for k in kids: ev(k, "window.n")
    time.sleep(1); m2 = avail(); res.update(branch_mem_idle_mib=(m0 - m1) / 10, branch_mem_after_eval_mib=(m0 - m2) / 10)
    for k in kids: k.stop()
    print(f"memory: browser env={res['parent_mem_mib']:.0f} MiB; per branch 2 s after fork={res['branch_mem_idle_mib']:.1f} MiB, after one eval={res['branch_mem_after_eval_mib']:.1f} MiB")
finally:
    if "isolation" not in res: print(env.exec(["sh", "-c", "tail -20 /tmp/log"]).stdout.decode())
    env.stop()
json.dump(res, open(f"{H}/../../results/browser/branch.json", "w"), indent=1)
