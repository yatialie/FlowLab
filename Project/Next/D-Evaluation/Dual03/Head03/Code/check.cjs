const {chromium}=require(process.argv[2]||'playwright-core'),assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs'),{pathToFileURL}=require('node:url');
const dir=path.resolve(__dirname,'../../../../../../Deliveries/NightShift-Head03');
(async()=>{
 const b=await chromium.launch({executablePath:'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',headless:true,args:['--disable-gpu','--disable-background-networking','--disable-sync']});
 const output={errors:[],checks:[],widths:[]};
 try{
  const p=await b.newPage({viewport:{width:1420,height:1030}});
  p.on('pageerror',e=>output.errors.push(e.message));
  p.on('request',r=>{if(r.url().startsWith('http'))output.errors.push(r.url())});
  await p.goto(pathToFileURL(path.join(dir,'Review.html')).href);
  const check=async(name,t)=>{
   await p.waitForFunction(([name,t])=>{const v=document.querySelector('video');return v.readyState>=2&&!v.seeking&&v.currentSrc.endsWith('/'+name+'.mp4')&&v.videoWidth===1920&&v.videoHeight===1560&&Math.abs(v.currentTime-t)<.01},[name,t],{timeout:13000});
   output.checks.push([name,t]);
  };
  await check('Cup',0);
  await p.screenshot({path:path.join(dir,'Checks/start.png')});
  for(const label of ['Cup','Phone','Pose','UE']){
   await p.locator('[data-clip="'+label+'"]').click();await check(label,0);
   const times=await p.locator('[data-time]').evaluateAll(els=>els.slice(1).map(e=>+e.dataset.time));
   for(const t of times){await p.locator('[data-time="'+t+'"]').click();await check(label,t)}
  }
  await p.locator('#cursor').fill('173');assert((await p.locator('#value').innerText()).includes('无输出'));
  await p.locator('#cursor').fill('80');await p.locator('#toFrame').click();await check('Cup',80.25/30);
  for (const w of [390,768,1450]){await p.setViewportSize({width:w,height:910});const x=await p.evaluate(()=>document.documentElement.scrollWidth);assert(x<=w);output.widths.push(x)}
  assert.deepEqual(output.errors,[]);fs.writeFileSync(path.join(dir,'Checks/browser.json'),JSON.stringify(output,null,2));console.log(output)
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
