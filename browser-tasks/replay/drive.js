// Replays one script in headless Chromium and samples its own container. node drive.js <plan.json> <mode> [idle]
//   qualify  untimed, 300 ms between steps like the original harness; resolves every target -> R.compiled
//   tolerant qualify, but a target that does not exist is skipped and counted. Second chance for scripts that fail qualify: several
//            clicks in one agent step often hit stale nodes in the original run and were retried; here they all land, so the retry has no target.
//   measure  timed, no pauses; needs a compiled plan
//   profile  300 ms between steps; calls the sampler (PROF=cpu|mem|dirty) or records a Chromium trace (PROF=trace) at every phase boundary, see ../profile
//   observe  qualify timing, and records for every request whether the server's state really changed
//   hold     qualify timing, and holds every write request until the script has finished, then releases them in order
const fs=require('fs'),http=require('http'),crypto=require('crypto');const {chromium}=require(process.env.PWC);
const [,,planf,mode,idle]=process.argv, plan=JSON.parse(fs.readFileSync(planf)), slow=mode!=='measure', compile=mode==='qualify'||mode==='tolerant';
const cg=f=>{try{return fs.readFileSync('/sys/fs/cgroup/'+f,'utf8')}catch{return ''}};
const kv=s=>Object.fromEntries(s.trim().split('\n').map(l=>l.split(' ')).map(([a,b])=>[a,+b]));
const cpu=()=>kv(cg('cpu.stat')).usage_usec/1e3, now=()=>performance.now(), sleep=ms=>new Promise(r=>setTimeout(r,ms));
const smp=[];const sample=()=>{const m=kv(cg('memory.stat'));smp.push([now(),(m.anon+m.shmem)/1048576,cpu(),+cg('pids.current')])};
const BASE=process.env.BASE||'http://app:8000';
// Chromium variants for ../profile/variants. Playwright sets --disable-features and --enable-features itself and the last one wins, so its lists are kept.
const SPARE='SpareRendererForSitePerProcess',FEW={off:[SPARE],on:['NetworkServiceInProcess2'],args:['--in-process-gpu','--no-zygote','--renderer-process-limit=1','--disable-site-isolation-trials']};
// hide: the root element is fully transparent, so Chromium still does layout, hit testing and animation frames but skips raster and drawing.
const VARIANTS={base:{},nospare:{off:[SPARE]},fewproc:FEW,nodraw:{hide:true},shell:{shell:true},'shell-nodraw':{shell:true,hide:true},'shell-few':{...FEW,shell:true},'shell-few-nodraw':{...FEW,shell:true,hide:true},
  'shell-single':{off:[SPARE],args:['--single-process','--no-zygote'],shell:true},'shell-single-nodraw':{off:[SPARE],args:['--single-process','--no-zygote'],shell:true,hide:true}};
const VAR=VARIANTS[process.env.VARIANT||'base'];if(!VAR)throw Error('unknown VARIANT');
const launchOptions=()=>{const o={headless:true,channel:'chromium',args:['--no-sandbox',...(VAR.args||[])]};const bin=VAR.shell?process.env.SHELL_BIN||'/w/headless-shell/chrome-headless-shell-linux64/chrome-headless-shell':process.env.CHROME_BIN;if(bin)o.executablePath=bin;
  if(VAR.off||VAR.on){const src=fs.readFileSync(process.env.PWC+'/lib/coreBundle.js','utf8'),m=/disabledFeatures = \[([\s\S]*?)\]/.exec(src),off=[...m[1].replace(/\/\/.*/g,'').matchAll(/"(\w+)"/g)].map(x=>x[1]);if(off.length<5)throw Error('cannot read the default feature list');
    o.ignoreDefaultArgs=['--disable-features='+off.join(','),'--enable-features=CDPScreenshotNewSurface'];o.args.push('--disable-features='+[...off,...(VAR.off||[])].join(','),'--enable-features='+['CDPScreenshotNewSurface',...(VAR.on||[])].join(','))}
  return o};
// Recorded XPath plus the recorded id/data-* attributes, so Playwright waits for the recorded element instead of
// acting on whatever is there before a debounced list re-renders. SVG nodes need name(): they are not in the HTML namespace.
const xq=v=>!v.includes('"')?`"${v}"`:!v.includes("'")?`'${v}'`:null;
const xp=p=>{let svg=false;return p.split('/').map(s=>{const m=/^([\w-]+)(\[\d+\])?$/.exec(s);if(!m)return s;svg=svg||m[1]==='svg';return svg?`*[name()="${m[1]}"]${m[2]||''}`:s}).join('/')};
const strict=t=>{let p='';for(const k of Object.keys(t.attrs||{}))if((k==='id'||k.startsWith('data-'))&&k!=='data-index'){const q=xq(t.attrs[k]);if(q)p+=`[@${k}=${q}]`}return 'xpath='+xp(t.xpath)+p};
const css=t=>{const a=t.attrs||{};let s=t.tag,n=0;for(const k of Object.keys(a)){if((k==='id'||k==='name'||k==='type'||k==='placeholder'||k==='title'||k==='value'&&t.tag==='option'||k.startsWith('data-'))&&a[k]&&k!=='data-index'){s+=`[${k}=${JSON.stringify(a[k])}]`;if(k!=='type')n++}}return n?s:null};
// What is under a pixel: compared between qualification and the timed run. Digits are dropped (clocks, counters).
const under=([x,y])=>{const e=document.elementFromPoint(x,y);if(!e)return '';const d=[...e.attributes].filter(a=>a.name==='id'||a.name.startsWith('data-')).map(a=>a.name+'='+a.value).join(' ');return (e.tagName+' '+d+' '+(e.childElementCount?'':e.textContent.trim().slice(0,60))).replace(/\d+/g,'#')};
const state=()=>new Promise((ok,no)=>http.get(BASE+'/api/state',r=>{let b='';r.on('data',d=>b+=d).on('end',()=>ok(r.statusCode===200?JSON.parse(b):null))}).on('error',no));
// Phase boundaries for ../profile. The sampler runs in another container on another CPU and shares this one's PID and network namespaces.
const PROF=mode==='profile'?process.env.PROF:null,marks=[],agent=new http.Agent({keepAlive:true}),us=()=>Number(process.hrtime.bigint()/1000n);
const mark=PROF?async l=>{const m={l,t0:us()};if(PROF!=='trace')await new Promise((ok,no)=>http.get({host:'127.0.0.1',port:9999,agent,path:`/${PROF}?l=${encodeURIComponent(l)}`},r=>r.resume().on('end',ok)).on('error',no));
  m.t1=us();m.cg=cpu();if(PROF!=='cpu')m.mem=kv(cg('memory.stat'));marks.push(m)}:async()=>{};
const hash=s=>crypto.createHash('sha1').update(JSON.stringify(s)).digest('hex');
const diff=(a,b)=>a&&b?[...new Set([...Object.keys(a),...Object.keys(b)])].filter(k=>JSON.stringify(a[k])!==JSON.stringify(b[k])):['*'];
(async()=>{
 const R={mode,steps:[],how:{}};sample();const iv=PROF?0:setInterval(sample,50);
 if(PROF&&PROF!=='trace')for(let i=0;;i++)try{await mark('begin');break}catch(e){if(i>200)throw e;await sleep(50)}else await mark('begin');
 const t0=now(),c0=cpu();
 const b=await chromium.launch(launchOptions());
 await mark('launch:process');
 const ctx=await b.newContext({viewport:{width:1920,height:1080},serviceWorkers:'block'}),page=await ctx.newPage();
 if(VAR.hide)await ctx.addInitScript(()=>{const c=new CSSStyleSheet();c.replaceSync('html{opacity:0!important}');document.adoptedStyleSheets=[...document.adoptedStyleSheets,c]});
 page.setDefaultTimeout(4000);page.on('dialog',d=>d.accept().catch(()=>{}));
 // The apps show dates relative to today, so the page's clock starts at the moment the trajectory was recorded. Timers are untouched.
 if(process.env.RUN_AT)await ctx.addInitScript(off=>{const D=Date,now=()=>D.now()+off;globalThis.Date=new Proxy(D,{construct:(t,a,n)=>Reflect.construct(t,a.length?a:[now()],n),apply:()=>new D(now()).toString(),get:(t,k)=>k==='now'?now:Reflect.get(t,k)})},+process.env.RUN_AT-Date.now());
 // Request interception. "Write" is decided before sending, from the method alone.
 const log=[],held=[];let phase='load',step=-1,lock=Promise.resolve();
 const isWrite=q=>!['GET','HEAD','OPTIONS'].includes(q.method());
 if(mode==='observe'||mode==='hold')await ctx.route('**/*',async route=>{
   const q=route.request(),e={phase,step,method:q.method(),path:q.url().replace(BASE,'').slice(0,120),type:q.resourceType(),write:isWrite(q),bytes:(q.postDataBuffer()||'').length};log.push(e);
   if(mode==='hold'&&phase==='task'&&e.write){e.held=true;held.push([route,e]);return}
   if(mode==='hold'||q.resourceType()==='eventsource')return route.continue();
   lock=lock.then(async()=>{   // one request at a time, so a state change belongs to exactly one request
     const s=await state();const done=ctx.waitForEvent('requestfinished',{predicate:x=>x===q,timeout:5000}).catch(()=>{e.unfinished=true});
     await route.continue();await done;const n=await state();e.changed=diff(s||{},n||{});if(s===null&&n===null)e.changed=[]}).catch(x=>{e.err=String(x).slice(0,200)});
   return lock});
 if(PROF==='trace'){await b.startTracing(page,{path:'/out/trace.json',categories:['toplevel','devtools.timeline','disabled-by-default-devtools.timeline','v8','v8.execute','disabled-by-default-v8.gc','disabled-by-default-v8.compile','cc','viz','gpu','blink','loading','accessibility']});await mark('launch:context')}
 await page.goto(BASE+'/',{waitUntil:'load'});await mark('launch:load');
 const settle=()=>page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>setTimeout(r,0)))));
 const observe=async()=>{await settle();await mark(step+':settle');return (await page.locator('body').ariaSnapshot()).length};
 await observe();await mark('launch:snapshot');if(slow){await sleep(700);await lock}await mark('launch:rest');
 const seed=mode==='hold'?hash(await state()):null;phase='task';
 const t1=now(),c1=cpu(),comp=[];let ok=true;
 const resolve=async s=>{ // XPath checked against the recorded attributes; then the attributes alone
   const c=css(s.t),x=strict(s.t);
   try{await page.locator(x).first().waitFor({state:'attached',timeout:2500});return['xpath',x]}catch{}
   if(c){try{await page.locator(c).first().waitFor({state:'attached',timeout:1500});return['attrs',c]}catch{}}
   return null};
 for(const [i,s0] of plan.entries()){
  const s={...s0},a=now(),ca=cpu();step=i;
  try{
   if(['click','input','select_dropdown'].includes(s.a)){
     if(compile){const r=await resolve(s);if(!r)throw Error('unresolved '+JSON.stringify(s.t).slice(0,200));[s.how,s.sel]=r}
     const l=page.locator(s.sel).first();
     if(s.a==='click'){if(s.js)await l.evaluate(e=>e.click());else try{await l.click({timeout:compile?2000:4000})}catch(e){if(!compile)throw e;s.js=true;await l.evaluate(e=>e.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true})))}}
     else if(s.a==='input'){if(!s.append)await l.fill('');await l.pressSequentially(s.text)}
     else await l.selectOption({label:s.text});
     const m=s.how+(s.js?'+jsclick':'');R.how[m]=(R.how[m]||0)+1;
   }else if(s.a==='pclick'||s.a==='pdouble_click'){
     if(compile)s.under=await page.evaluate(under,[s.x,s.y]);
     else{const end=now()+4000;let u;while((u=await page.evaluate(under,[s.x,s.y]))!==s.under){if(now()>end)throw Error(`under pointer: ${u} expected ${s.under}`);await page.evaluate(()=>new Promise(r=>requestAnimationFrame(r)))}}
     if(s.a==='pclick')await page.mouse.click(s.x,s.y,{button:s.button||'left'});else await page.mouse.dblclick(s.x,s.y);
     R.how.pixel=(R.how.pixel||0)+1;
   }
   else if(s.a==='phover')await page.mouse.move(s.x,s.y);
   else if(s.a==='pdrag'){await page.mouse.move(s.x,s.y);await page.mouse.down();await page.mouse.move(s.dest_x,s.dest_y,{steps:10});await page.mouse.up()}
   else if(s.a==='ptype')await page.keyboard.type(s.text);
   else if(s.a==='keys')await page.keyboard.press(s.keys);
   else if(s.a==='scroll'){if(s.center)await page.mouse.move(960,540);await page.mouse.wheel(0,s.dy)}
   else if(s.a==='evaluate')await page.evaluate(s.code);
   else if(s.a==='nav')await page.goto(s.url===null?'about:blank':BASE+s.url,{waitUntil:'load'});
   else if(s.a==='back')await page.goBack();
   else if(s.a!=='read')throw Error('missing '+s.of);
   delete s.t;comp.push(s);await mark(i+':act:'+s.a);
   const snap=await observe();await mark(i+':snapshot');R.steps.push({a:s.a,ms:now()-a,cpu:cpu()-ca,snap});
   if(slow)await sleep(300);await mark(i+':pause');
  }catch(e){if(mode==='tolerant'&&/unresolved|missing/.test(String(e))){(R.skipped=R.skipped||[]).push(i);continue}
   ok=false;R.fail={i,a:s.a,err:String(e).slice(0,400)};break}
 }
 const t2=now(),c2=cpu();sample();clearInterval(iv);
 if(PROF==='trace')await b.stopTracing();
 if(PROF&&idle==='idle')for(const s of [1,2,5,10,30]){await sleep(1e3*(s-(R.idled||0)));R.idled=s;await mark('idle:'+s)}
 if(PROF)R.marks=marks;
 const act=smp.filter(x=>x[0]>=t0&&x[0]<=t2),tk=act.filter(x=>x[0]>=t1).map(x=>x[1]),mean=v=>v.reduce((p,x)=>p+x,0)/v.length;
 Object.assign(R,{ok,n:R.steps.length,of:plan.length,launch_ms:t1-t0,task_ms:t2-t1,launch_cpu:c1-c0,task_cpu:c2-c1,node_cpu:(process.cpuUsage().user+process.cpuUsage().system)/1e3,
  mem_peak:Math.max(...act.map(x=>x[1])),mem_mean:mean(act.map(x=>x[1])),mem_task_mean:mean(tk),mem_task_min:Math.min(...tk),pids:Math.max(...act.map(x=>x[3])),nproc:require('os').availableParallelism()});
 if(idle==='idle'&&!PROF){await sleep(2000);sample();const ce=cpu();R.idle_mem=smp.at(-1)[1];R.idle_cpu_ms_per_s=(ce-c2)/2}
 else await sleep(500);   // untimed: lets a debounced save reach the server before the browser closes
 if(mode==='observe'){await lock;R.log=log}
 if(mode==='hold'){
   R.leaked=hash(await state())!==seed;           // did anything change on the server while writes were held?
   phase='commit';const n=held.length;
   for(const [route,e] of held.slice(0,n)){const q=route.request(),d=ctx.waitForEvent('requestfinished',{predicate:x=>x===q,timeout:5000}).catch(()=>{e.unfinished=true});try{await route.continue()}catch(x){e.err=String(x).slice(0,200)}await d}
   R.held=n;R.late=held.length-n;R.log=log}
 if(compile)R.compiled=comp;
 console.log('@@'+JSON.stringify(R));if(PROF)await sleep(20000);   // ../profile/collect.py reads the sampler, then removes the container
 await b.close();process.exit(0)
})().catch(e=>{console.log('@@'+JSON.stringify({mode,ok:false,fatal:String(e).slice(0,500)}));process.exit(1)});
