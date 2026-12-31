// WebReplayBench scenarios with request interception. node drive.js <single.json> <mode> [ids]
//   observe  let everything through; log what each policy would have decided before sending, and what the database really did
//   hold     from the interaction on, hold every request the policy calls a write; look at the database and the page; then release
const fs=require('fs');const {chromium}=require(process.env.PWC);
const [,,file,mode,policy='method',ids]=process.argv,APP='http://app:4000',ADM='http://app:4001';
const S=JSON.parse(fs.readFileSync(file)).scenarios.filter(s=>!ids||ids.split(',').includes(s.id));
const sleep=ms=>new Promise(r=>setTimeout(r,ms)),adm=async(p,b)=>(await fetch(ADM+p,b?{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(b)}:{})).json();
// Policies see only what is known before sending. The verb list was written after reading the benchmark's README, so "verbs" is an optimistic bound.
const VERB=/(^|[\/\-_?&=])(add|remove|delete|toggle|save|claim|follow|unfollow|mark|unsubscribe|subscribe|snooze|archive|logout|signout|vote|like|buy|pay|cancel|confirm|create|update)([\/\-_?&=]|$)/i;
const P={method:q=>!['GET','HEAD','OPTIONS'].includes(q.method()),
 verbs:q=>P.method(q)||VERB.test(new URL(q.url()).pathname),
 all:q=>['xhr','fetch','document','ping'].includes(q.resourceType())};
const locate=(p,s)=>p.getByRole(s.role,{name:s.name,exact:s.match!=='contains'}).nth(s.nth||0);
async function perform(p,s,wait=true){
 if(s.action==='scroll'){await p.mouse.wheel(0,s.direction==='down'?600:-600);return}
 const e=locate(p,s);await e.waitFor({state:'attached',timeout:5000});
 if(s.action==='click')await e.click({timeout:5000,noWaitAfter:!wait});
 else if(s.action==='fill'){await e.fill(s.text,{timeout:5000});if(s.enter)await e.press('Enter',{noWaitAfter:!wait})}
 else if(s.action==='select')await e.selectOption({label:s.option},{timeout:5000}).catch(()=>e.selectOption({value:s.option},{timeout:5000}));
 if(wait)await p.waitForLoadState('networkidle');else await sleep(500);
 await sleep(250)}
const settle=async()=>{await sleep(900);let a=await adm('/watermark');for(let i=0;i<8;i++){await sleep(250);const b=await adm('/watermark');if(b.audit===a.audit&&b.request===a.request)break;a=b}return a};
const snap=p=>Promise.race([p.locator('body').ariaSnapshot({timeout:3000}).catch(()=>null),sleep(3500).then(()=>null)]);
(async()=>{
 const b=await chromium.launch({headless:true,channel:'chromium',args:['--no-sandbox']});
 for(const s of S){
  const R={id:s.id,truth:s.ground_truth,mode,policy};let ctx;
  try{
   await adm('/reset',{dynamic:false});ctx=await b.newContext({viewport:{width:1280,height:900},serviceWorkers:'block'});const page=await ctx.newPage();page.on('dialog',d=>d.accept().catch(()=>{}));
   await page.goto(APP+'/login');await page.getByLabel('Username').fill('jordan');await page.getByLabel('Password').fill('playground123');
   await Promise.all([page.waitForURL(u=>!u.pathname.startsWith('/login')),page.getByRole('button',{name:'Sign in'}).click()]);await page.waitForLoadState('networkidle');
   for(const x of [...s.path.detour,...s.path.navigation,...s.setup])await perform(page,x);
   const w0=await settle(),held=[],log=[];let on=true;
   await ctx.route('**/*',async r=>{const q=r.request();if(!on||!q.url().startsWith(APP))return r.continue();
     const e={method:q.method(),path:q.url().slice(APP.length,APP.length+160),type:q.resourceType(),nav:q.isNavigationRequest(),would:Object.fromEntries(Object.keys(P).map(k=>[k,P[k](q)]))};log.push([q,e]);
     if(mode==='hold'&&P[policy](q)){e.held=true;held.push(r);return}
     return r.continue()});
   R.stepErr=null;for(const x of s.interaction)try{await perform(page,x,mode!=='hold')}catch(e){R.stepErr=String(e).split('\n')[0].slice(0,160);break}
   const w1=await settle();
   const rows=async(a,z)=>(await adm(`/audit?after=${a}&upto=${z}`)).rows.filter(r=>!r.external);
   R.rows=(await rows(w0.audit,w1.audit)).length;          // hold: database changes that slipped through
   R.snap=await snap(page);
   if(mode==='hold'){
     R.held=held.length;on=false;for(const r of held)await r.continue().catch(e=>{R.relErr=String(e).slice(0,120)});
     const w2=await settle();R.rowsAfter=(await rows(w1.audit,w2.audit)).length;R.snapAfter=await snap(page)}
   R.fp=(await adm('/fingerprint')).tables;
   for(const [q,e] of log){const z=await Promise.race([q.response().catch(()=>null),sleep(1500).then(()=>null)]);if(z){const h=z.headers();e.status=z.status();e.changed=h['x-db-changed'];e.changes=h['x-db-changes']}}
   R.log=log.map(x=>x[1]);
  }catch(e){R.err=String(e).split('\n')[0].slice(0,300)}
  if(ctx)await ctx.close().catch(()=>{});console.log('@@'+JSON.stringify(R))}
 await b.close();process.exit(0)
})().catch(e=>{console.error(e);process.exit(1)});
