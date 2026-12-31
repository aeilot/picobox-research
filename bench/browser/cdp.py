"""Minimal CDP client (flattened sessions) on websockets."""
import asyncio, itertools, json, urllib.request, websockets
class CDP:
    async def open(self, host, port=9222):
        for _ in range(200):
            try:
                u = json.load(urllib.request.urlopen(f"http://{host}:{port}/json/version", timeout=5))["webSocketDebuggerUrl"]; break
            except OSError: await asyncio.sleep(0.05)
        else: raise RuntimeError("no CDP endpoint")
        self.ws = await websockets.connect(u, max_size=None, ping_interval=None, proxy=None)
        self.ids, self.wait, self.on = itertools.count(1), {}, []
        self.task = asyncio.create_task(self._pump()); return self
    async def _pump(self):
        async for m in self.ws:
            d = json.loads(m)
            if "id" in d:
                f = self.wait.pop(d["id"], None)
                if f and not f.done(): f.set_result(d)
            else:
                for h in self.on: h(d)
    async def send(self, method, session=None, timeout=60, **params):
        i = next(self.ids); f = self.wait[i] = asyncio.get_running_loop().create_future()
        await self.ws.send(json.dumps(dict(id=i, method=method, params=params, **({"sessionId": session} if session else {}))))
        d = await asyncio.wait_for(f, timeout)
        if "error" in d: raise RuntimeError(f"{method}: {d['error']}")
        return d["result"]
    async def eval(self, s, js):
        r = await self.send("Runtime.evaluate", s, expression=js, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r: raise RuntimeError(r["exceptionDetails"])
        return r["result"].get("value")
    async def page(self, url, context=None):
        t = (await self.send("Target.createTarget", url=url, **({"browserContextId": context} if context else {})))["targetId"]
        return (await self.send("Target.attachToTarget", targetId=t, flatten=True))["sessionId"]
    async def close(self): await self.ws.close(); self.task.cancel()
