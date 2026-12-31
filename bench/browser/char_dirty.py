"""C. Memory a picobox branch of Chromium un-shares after one agent-like step (CDP driven from the host, so no in-guest client)."""
import asyncio, json, os, subprocess, time, statistics as st, picobox
from cdp import CDP
H = os.path.dirname(os.path.abspath(__file__)); IMG = "mcr.microsoft.com/playwright:v1.56.1-noble"; K = 8
def avail(): return int(next(l for l in open("/proc/meminfo") if l.startswith("MemAvailable")).split()[1]) / 1024
def addr(name): return next(j["addr"] for j in map(json.loads, subprocess.run(["pbox", "ps", "--json"], capture_output=True, text=True).stdout.splitlines()) if j["name"] == name)
async def attach(e):
    c = await CDP().open(addr(e.name)); t = next(x for x in (await c.send("Target.getTargets"))["targetInfos"] if x["type"] == "page")
    return c, (await c.send("Target.attachToTarget", targetId=t["targetId"], flatten=True))["sessionId"]
async def reload(c, s):
    await c.send("Page.reload", s)
    for _ in range(200):
        await asyncio.sleep(0.05)
        try:
            if await c.eval(s, "document.readyState==='complete'&&document.querySelectorAll('li').length===2000&&window.n===0"): return
        except Exception: pass
    raise RuntimeError("reload timeout")
async def typ(c, s):
    await c.eval(s, "document.querySelector('#q').focus()"); await c.send("Input.insertText", s, text="hello"); await c.eval(s, "new Promise(r=>requestAnimationFrame(()=>r(1)))")
OPS = {"idle (no client)": None, "attach + eval": lambda c, s: c.eval(s, "1"), "type into input": typ, "a11y snapshot": lambda c, s: c.send("Accessibility.getFullAXTree", s),
       "screenshot": lambda c, s: c.send("Page.captureScreenshot", s), "reload page": reload}
async def main():
    env = picobox.run(IMG, entrypoint="", memory="4g"); out = {}
    try:
        env.write("/tmp/server.js", open(H + "/server.js", "rb").read()); env.exec(["sh", "-c", "node /tmp/server.js >/tmp/log 2>&1 &"])
        c, s = await attach(env); await c.eval(s, "window.n"); await c.close(); await asyncio.sleep(2)
        for name, op in OPS.items():
            await asyncio.sleep(1); m0 = avail(); kids = env.branches(K); lat = []; conns = []
            for k in kids:
                if op:
                    c, s = await attach(k); t = time.perf_counter(); await op(c, s); lat.append((time.perf_counter() - t) * 1e3); conns.append(c)
            await asyncio.sleep(2); d = (m0 - avail()) / K
            for c in conns: await c.close()
            for k in kids: k.stop()
            out[name] = dict(unshared_mib=d, op_ms=lat); print(f"{name:18s} unshared={d:6.1f} MiB/branch  op median={st.median(lat) if lat else 0:6.0f} ms", flush=True)
    finally: env.stop()
    json.dump(out, open(H + "/../../results/browser/char_dirty.json", "w"), indent=1)
asyncio.run(main())
