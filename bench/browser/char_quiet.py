"""B. When is a live page quiet enough to branch? Watch in-flight requests for 20 s after navigation (Chromium sandbox on)."""
import asyncio, glob, json, os, subprocess, tempfile, time, collections, sys
from cdp import CDP
R = os.path.dirname(os.path.abspath(__file__)) + "/../.."; B = glob.glob(R + "/baselines/chromium/*/chrome-linux/headless_shell")[0]
SITES = sys.argv[1:] or ["https://en.wikipedia.org/wiki/Virtual_machine", "https://news.ycombinator.com/", "https://github.com/microsoft/playwright",
  "https://www.bbc.com/news", "https://www.cnn.com/", "https://investor.vanguard.com/investment-products/list/etfs", "https://www.fidelity.com/", "https://www.wunderground.com/history"]
W = 20.0
async def site(url):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as prof:
        p = subprocess.Popen([B, "--disable-gpu", "--remote-debugging-port=9334", f"--user-data-dir={prof}", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            c = await CDP().open("127.0.0.1", 9334); ev, live, ws, meth = [], {}, set(), collections.Counter(); spans = []; info = {}; t0 = None; tasks = set()
            async def arm(s):
                try:
                    await c.send("Network.enable", s); await c.send("Target.setAutoAttach", s, autoAttach=True, waitForDebuggerOnStart=True, flatten=True)
                    await c.send("Runtime.runIfWaitingForDebugger", s)
                except Exception: pass
            def on(d):
                m, q, now = d["method"], d.get("params", {}), time.perf_counter()
                k = (d.get("sessionId"), q.get("requestId"))
                if m == "Target.attachedToTarget" and s0:
                    t = asyncio.create_task(arm(q["sessionId"])); tasks.add(t); t.add_done_callback(tasks.discard)
                elif m == "Network.requestWillBeSent":
                    if q["request"]["url"].startswith(("data:", "blob:")): return
                    if k not in live: ev.append((now, 1)); live[k] = (now, q.get('type'), q['request']['method'], q['request']['url'][:110])
                    meth[q["request"]["method"]] += 1
                elif m in ("Network.loadingFinished", "Network.loadingFailed") and k in live: spans.append((live.pop(k)[0], now)); ev.append((now, -1))
                elif m == "Target.detachedFromTarget":   # a destroyed frame/worker never reports its requests as finished
                    for x in [x for x in live if x[0] == q["sessionId"]]: spans.append((live.pop(x)[0], now)); ev.append((now, -1))
                elif m == "Network.webSocketCreated": ws.add(k)
                elif m == "Network.webSocketClosed": ws.discard(k)
                elif m == "Page.loadEventFired" and "load" not in info: info["load"] = now
                elif m == "Network.responseReceived" and q.get("type") == "Document" and "status" not in info: info["status"] = q["response"]["status"]
            s0 = None; c.on.append(on); s = await c.page("about:blank"); s0 = s
            await c.send("Page.enable", s); await arm(s); t0 = time.perf_counter()
            nav = await c.send("Page.navigate", s, url=url); await asyncio.sleep(max(0, W - (time.perf_counter() - t0)))
            title = await c.eval(s, "document.title"); end = t0 + W; n, last, quiet = 0, t0, []
            for t, d in ev + [(end, 0)]:
                t = min(t, end)
                if n == 0 and t > last: quiet.append((last - t0, t - last))
                n += d; last = t
            # same metric, ignoring requests that live longer than 5 s (long polls, streams, hung beacons)
            short = sorted((a, b) for a, b in spans if b - a <= 5); cur, q2 = t0, []
            for a, b in short:
                if a > cur: q2.append((cur - t0, a - cur))
                cur = max(cur, b)
            if end > cur: q2.append((cur - t0, end - cur))
            hung = [dict(age_s=round(end - v[0], 1), type=v[1], method=v[2], url=v[3]) for v in live.values()]
            first2 = next((a for a, l in q2 if l >= .5 and a > 0), None)
            first = next((a for a, l in quiet if l >= .5 and a > 0), None); await c.close()
            r = dict(url=url, title=title, status=info.get("status"), error=nav.get("errorText"), load_s=info["load"] - t0 if "load" in info else None, requests=sum(meth.values()), methods=dict(meth),
                first_quiet_500ms_s=first, quiet_frac=sum(l for a, l in quiet) / W, longest_quiet_s=max([l for _, l in quiet] or [0]), inflight_at_end=len(live), open_websockets=len(ws), first_quiet_ignoring_long_s=first2, quiet_frac_ignoring_long=sum(l for _, l in q2) / W, unfinished=hung)
            f = lambda x: "never" if x is None else f"{x:.1f}s"
            print(f"{url[:46]:46s} http={r['status']} load={f(r['load_s']):>6s} req={r['requests']:4d} nonGET={r['requests']-meth['GET']:3d} first_quiet={f(first):>6s} quiet={r['quiet_frac']:4.0%} longest={r['longest_quiet_s']:4.1f}s left={r['inflight_at_end']} ws={r['open_websockets']} | {title[:40]}", flush=True)
            print(f"      ignoring >5 s requests: first_quiet={f(first2)} quiet={r['quiet_frac_ignoring_long']:.0%}", *[f"\n      unfinished {h['age_s']}s {h['type']} {h['method']} {h['url']}" for h in hung], flush=True)
            return r
        finally: p.kill(); p.wait(); time.sleep(0.5)
async def main():
    out = []
    for u in SITES:
        try: out.append(await site(u))
        except Exception as e: print(u, "ERR", repr(e)[:200], flush=True); out.append(dict(url=u, exception=repr(e)))
    json.dump(out, open(R + "/results/browser/char_quiet.json", "w"), indent=1)
asyncio.run(main())
