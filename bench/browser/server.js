// Runs inside the picoVM: a local site plus a long-lived headless Chromium with CDP on 9222.
const http = require('http'), { spawn, execSync } = require('child_process');
const html = `<!doctype html><title>shop</title><input id=q><ul id=l></ul><script>
window.n=0; window.heap=Array.from({length:200000},(_,i)=>({i,s:'item'+i}));
for(let i=0;i<2000;i++){const e=document.createElement('li');e.textContent='row '+i;l.append(e)}
</script>`;
let cart = 0;                                  // "backend" state living in the same environment
http.createServer((q, r) => {
  if (q.url === '/add') return r.end(String(++cart));
  if (q.url === '/cart') return r.end(String(cart));
  r.setHeader('content-type', 'text/html'); r.end(html);
}).listen(8000, '127.0.0.1', () => {
  const bin = execSync("find /ms-playwright -type f -name headless_shell | head -1").toString().trim();
  spawn(bin, ['--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage', '--remote-debugging-port=9222',
    '--user-data-dir=/tmp/prof', 'http://127.0.0.1:8000/'], { stdio: ['ignore', 1, 2] });
});
