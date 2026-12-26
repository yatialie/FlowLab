const {chromium}=require(process.argv[2]||'playwright-core'),assert=require('node:assert/strict'),path=require('node:path'), fs=require('node:fs'),{pathToFileURL}=require('node:url');
const dir=path.resolve(__dirname,'../../../../../Deliveries/NightShift-Dual02');
(async()=>{
 const browser=await chromium.launch({executablePath:'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',headless:true,args:['--disable-gpu','--disable-background-networking','--disable-sync']});
 const output={errors:[],frames:[],views:[],widths:[]}
 try{
  const tab=await browser.newPage({viewport:{width:1420,height:940}});
  tab.on('pageerror',e=>output.errors.push(e.message));
  tab.on('requestfailed',r=>{if(!r.url().endsWith('.mp4'))output.errors.push(r.url())});
  await tab.goto(pathToFileURL(path.join(dir,'Review.html')).href);
  const wait=async()=>tab.waitForFunction(()=>{const v=document.querySelector('video');return v.readyState>=2&&v.videoWidth===3840&&v.duration===21&&!v.seeking},null,{timeout:15000});
  await wait();
  await tab.screenshot({path:path.join(dir,'Checks/first.png')});
  assert.equal(await tab.locator('figure img').count(),4);
  assert(await tab.evaluate(()=>[...document.images].every(i=>i.complete&&i.naturalWidth>0)))
  for(const idx of [3,36,114,238]){
   await tab.locator('[data-i="'+idx+'"]').click();await wait();
   const f=await tab.locator('video').evaluate(v=>Math.floor(v.currentTime*60));
   assert.equal(f,252+4*idx);output.frames.push(f);
  }
  for(const v of ['B0','B2','B1']){
   await tab.locator('[data-v="'+v+'"]').click();await wait();
   const a=await tab.locator('video').evaluate(e=>[e.currentSrc,e.currentTime]);
   assert(a[0].endsWith(v+'/Clips/Compare.mp4'));assert.equal(Math.floor(a[1]*60),1204);output.views.push(v);
  }
  await tab.locator('details summary').click();
  for(const w of [390,768,1440]){
   await tab.setViewportSize({width:w,height:850});
   const actual=await tab.evaluate(()=>document.documentElement.scrollWidth)
   assert(actual<=w);output.widths.push(actual)
  }
  assert.equal(output.errors.length,0);
  fs.writeFileSync(path.join(dir,'Checks/browser.json'),JSON.stringify(output,null,2));
  console.log(output)
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
