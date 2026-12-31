const fs=require('fs');const {chromium}=require(process.env.PWC);
const key=process.argv[2],mode=process.argv[3]; // mode: qualify|measure
const plan=JSON.parse(fs.readFileSync(mode==='qualify'?'/w/scripts.json':'/w/out/compiled.json'))[key];
const cg=f=>{try{return fs.readFileSync('/sys/fs/cgroup/'+f,'utf8')}catch{return ''}};
const kv=s=>Object.fromEntries(s.trim().split('\n').map(l=>l.split(' ')).map(([a,b])=>[a,+b]));
const cpu=()=>kv(cg('cpu.stat')).usage_usec/1e3, now=()=>performance.now();
const smp=[];const sample=()=>{const m=kv(cg('memory.stat'));smp.push([now(),(m.anon+m.shmem)/1048576,cpu(),+cg('pids.current')])};
// The recorded XPath plus the recorded id/data-* attributes. Playwright then waits until the element at that
// position is the recorded one, instead of clicking whatever is there before a debounced list re-renders.
const xq=v=>!v.includes('"')?`"${v}"`:!v.includes("'")?`'${v}'`:null;
const strict=t=>{let p='';for(const k of Object.keys(t.attrs||{}))if((k==='id'||k.startsWith('data-'))&&k!=='data-index'){const q=xq(t.attrs[k]);if(q)p+=`[@${k}=${q}]`}return 'xpath='+t.xpath+p};
const css=(t)=>{const a=t.attrs||{};let s=t.tag;let n=0;for(const k of Object.keys(a)){if((k==='id'||k==='name'||k==='type'||k==='placeholder'||k==='title'||k==='value'&&t.tag==='option'||k.startsWith('data-'))&&a[k]&&k!=='data-index'){s+=`[${k}=${JSON.stringify(a[k])}]`;if(k!=='type')n++}}return n?s:null};
(async()=>{
 const R={key,mode,steps:[],modes:{}};sample();const iv=setInterval(sample,50);
 const t0=now(),c0=cpu();
 const b=await chromium.launch({headless:true,channel:'chromium',args:['--no-sandbox']});
 const page=await (await b.newContext({viewport:{width:1920,height:1080}})).newPage();
 page.setDefaultTimeout(4000);
 page.on('dialog',d=>d.accept().catch(()=>{}));
 await page.goto('http://app:8000/',{waitUntil:'load'});
 const settle=()=>page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>setTimeout(r,0)))));
 const observe=async()=>{await settle();return (await page.locator('body').ariaSnapshot()).length};
 await observe();const t1=now(),c1=cpu();
 const comp=[];let ok=true;
 const resolve=async(s)=>{ // xpath first, checked against the recorded attributes; then attributes alone
   const c=css(s.t),x=strict(s.t);
   try{await page.locator(x).first().waitFor({state:'attached',timeout:2500});return['xpath',x]}catch{}
   if(c){try{await page.locator(c).first().waitFor({state:'attached',timeout:1500});return['attrs',c]}catch{}}
   return null};
 for(const [i,s] of plan.entries()){
  const a=now(),ca=cpu();
  try{
   if(['click','input','select_dropdown'].includes(s.a)){
     let sel=s.sel,how=s.how;
     if(mode==='qualify'){const r=await resolve(s);if(!r)throw Error('unresolved '+JSON.stringify(s.t).slice(0,200));[how,sel]=r}
     const l=page.locator(sel).first();let js=s.js||false;
     if(s.a==='click'){if(js)await l.evaluate(e=>e.click());else try{await l.click({timeout:mode==='qualify'?2000:4000})}catch(e){if(mode!=='qualify')throw e;js=true;await l.evaluate(e=>e.click())}}
     else if(s.a==='input'){await l.fill('');await l.pressSequentially(s.text)}
     else await l.selectOption({label:s.text});
     comp.push({...s,sel,how,js});const m=how+(js?'+jsclick':'');R.modes[m]=(R.modes[m]||0)+1;
   }else{
     if(s.a==='keys')await page.keyboard.press(s.keys);
     else if(s.a==='scroll')await page.mouse.wheel(0,s.dy*1080);
     else if(s.a==='evaluate')await page.evaluate(s.code);
     else if(s.a==='missing')throw Error('missing '+s.of);
     comp.push(s)}
   const snap=await observe();R.steps.push({a:s.a,ms:now()-a,cpu:cpu()-ca,snap});
  }catch(e){ok=false;R.fail={i,a:s.a,err:String(e).slice(0,400)};break}
 }
 if(mode==='qualify')await page.waitForTimeout(400);
 const t2=now(),c2=cpu();sample();clearInterval(iv);
 const act=smp.filter(x=>x[0]>=t0&&x[0]<=t2);
 Object.assign(R,{ok,n:R.steps.length,launch_ms:t1-t0,task_ms:t2-t1,launch_cpu:c1-c0,task_cpu:c2-c1,node_cpu:(process.cpuUsage().user+process.cpuUsage().system)/1e3,
  mem_peak:Math.max(...act.map(x=>x[1])),mem_mean:act.reduce((p,x)=>p+x[1],0)/act.length,mem_task_mean:(v=>v.reduce((p,x)=>p+x,0)/v.length)(act.filter(x=>x[0]>=t1).map(x=>x[1])),mem_task_min:Math.min(...act.filter(x=>x[0]>=t1).map(x=>x[1])),pids:Math.max(...act.map(x=>x[3])),nproc:require('os').availableParallelism()});
 if(process.argv[4]==='idle'){const s0=smp.length;await new Promise(r=>setTimeout(r,2000));sample();const ce=cpu();R.idle_mem=smp.at(-1)[1];R.idle_cpu_ms_per_s=(ce-c2)/2}
 if(mode==='qualify'){R.compiled=comp}
 console.log('@@'+JSON.stringify(R));await b.close();process.exit(0)
})().catch(e=>{console.log('@@'+JSON.stringify({key,mode,ok:false,fatal:String(e).slice(0,500)}));process.exit(1)});
