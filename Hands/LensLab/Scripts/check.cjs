const {chromium}=require('playwright-core'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),{pathToFileURL}=require('node:url');
(async()=>{
 const base=process.argv[2],qa=path.join(base,'Checks'),report={movies:[],sizes:[],errors:[]};
 const browser=await chromium.launch({executablePath:'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',headless:true,args:['--disable-gpu','--disable-sync','--disable-background-networking']});
 const p=await browser.newPage({viewport:{width:1472,height:935}});
 p.on('pageerror',err=>report.errors.push(err.message));
 p.on('request',r=>{if(r.url().startsWith('http'))report.errors.push(r.url())});
 const wait=async()=>p.waitForFunction(()=>v.readyState>=2&&!v.seeking&&v.videoWidth===3840&&v.videoHeight===1200&&sample.s.frames===Math.round(v.duration*60)&&queued===-1,null,{timeout:22000});
 const goto=async(a,f,pos,off=false)=>{
  await p.evaluate(([a,f,pos,off])=>choose(a,f,off,pos),[a,f,pos,off]);await wait();
  assert(await p.evaluate(x=>frame===x&&Math.floor(v.currentTime*60)===x,pos));
 };

 try{
  await p.goto(pathToFileURL(path.join(base,'Review.html')).href+'#take=Rifle&f=110&i=20');await wait();
  assert.equal(await p.evaluate(()=>frame),20);
  await p.screenshot({path:path.join(qa,'Review.png'),fullPage:true});
  await p.locator('[data-f="130"]').click();await wait();assert.equal(await p.evaluate(()=>frame),20);
  await p.keyboard.press('ArrowRight');await wait();assert.equal(await p.evaluate(()=>frame),21);
  await p.keyboard.press('k');await wait();assert(await p.evaluate(()=>!z.hidden&&points&&z.width===3840));
  await p.screenshot({path:path.join(qa,'Skeleton.png'),fullPage:true});
  for(const k of ['Rifle','Pistol'])for(const f of [90,110,130,0]){
   await goto(k,f||110,39,f===0);
   const meta=await p.evaluate(()=>({url:v.currentSrc.split('/').pop(),frames:sample.frames.length,frame,links:[...document.querySelectorAll('a')].map(a=>a.getAttribute('href'))}));
   assert.equal(meta.url,(f?'':'Bare')+k+(f||110)+'-Same.mp4');
   for(const href of meta.links)if(!href.endsWith('Report.md'))assert(fs.existsSync(path.join(base,href)),href);
   for(const id of ['cover','worst','edge']){
    if(await p.locator('#'+id).isDisabled())continue;
    await p.locator('#'+id).click();await wait();assert(await p.evaluate(q=>sample[q].includes(frame),id))
   }
   report.movies.push(meta)
  }
  await p.locator('#bare').click();await wait();assert(await p.evaluate(()=>fov===110&&!bare));
  await p.evaluate(()=>seek(12));await wait();await p.locator('#play').click();
  await p.waitForFunction(()=>frame>17&&!v.paused);await p.locator('#play').click();await wait();
  assert(await p.evaluate(()=>v.paused&&v.playbackRate===.25));
  await p.evaluate(()=>seek(69));await wait();
  for(const w of [1728,1280,1080,760,600,390,320]){
   await p.setViewportSize({width:w,height:880});await p.waitForTimeout(115);
   const rect=await p.evaluate(()=>[innerWidth,document.body.scrollWidth,z.width,z.height]);
   report.sizes.push(rect);if(rect[0]!==rect[1])report.errors.push('overflow: '+rect);
   if(w===390){assert.equal(rect[2],1920);await p.screenshot({path:path.join(qa,'Mobile.png'),fullPage:true})}
  }
  fs.writeFileSync(path.join(qa,'review-check.json'),JSON.stringify(report,null,2));
  assert(!report.errors.length,JSON.stringify(report.errors));
  console.log('INTERACTION VERIFIED',report.movies.length,report.sizes.length);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});