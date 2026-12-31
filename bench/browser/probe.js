// Runs inside the picoVM: evaluate argv[2] in the already-open page over CDP and print the JSON result.
(async () => {
  let t;
  for (let i = 0; i < 100 && !t; i++) {
    try { t = (await (await fetch('http://127.0.0.1:9222/json')).json()).find(x => x.type === 'page'); } catch {}
    if (!t) await new Promise(r => setTimeout(r, 100));
  }
  if (!t) throw new Error('no page target');
  const ws = new WebSocket(t.webSocketDebuggerUrl);
  await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = no; });
  ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id === 1) { console.log(JSON.stringify(d.result.result?.value ?? d)); process.exit(0); } };
  ws.send(JSON.stringify({ id: 1, method: 'Runtime.evaluate', params: { expression: process.argv[2], awaitPromise: true, returnByValue: true } }));
})().catch(e => { console.error(e); process.exit(1); });
