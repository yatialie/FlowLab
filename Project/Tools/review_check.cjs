const {chromium}=require('playwright-core'),fs=require('node:fs'),path=require('node:path'),{pathToFileURL}=require('node:url'),assert=require('node:assert/strict');
(async()=>{
 const home=path.resolve(__dirname,'../..'),out=path.join(home,'Project','Inventory');
 const b=await chromium.launch({executablePath:'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',headless:true,args:['--disable-gpu','--disable-sync','--disable-background-networking']});
 const p=await b.newPage({viewport:{width:1400,height:900}}),results={opened:[],errors:[],widths:[]};
 p.on('pageerror',e=>results.errors.push(e.message));p.on('request',r=>{if(r.url().startsWith('http'))results.errors.push(r.url())});
 try{
 const url=pathToFileURL(path.join(home,'Project.html')).href;
 await p.goto(url);assert(await p.evaluate(()=>Array.from(document.images).every(i=>i.naturalWidth>0)));
 const refs=await p.evaluate(()=>Array.from(document.links,x=>x.href).filter(s=>s.includes('Review.html')));
 await p.screenshot({path:path.join(out,'Home.png'),fullPage:true});
 for(const width of [1400,920,760,390,320]){
  await p.setViewportSize({width,height:915});
  const z=await p.evaluate(()=>[innerWidth,document.body.scrollWidth]);results.widths.push(z);assert(z[0]===z[1])
 }
 await p.setViewportSize({width:1400,height:900});
 for(const src of Array.from(new Set(refs))){
  await p.goto(src);
  await p.waitForFunction(()=>Array.from(document.querySelectorAll('video')).some(v=>v.readyState>=2&&!v.seeking&&v.videoWidth>0),null,{timeout:30000});
  const v=await p.evaluate(()=>{const player=[...document.querySelectorAll('video')].find(v=>v.readyState>=2);return {file:player.currentSrc.split('/').pop(),w:player.videoWidth,h:player.videoHeight,seconds:player.duration,t:player.currentTime}});
  if(src.includes('NightShift-FOV'))assert(Math.abs(v.t-20/60)<.02);
  if(src.includes('NightShift-Outlast'))assert(Math.abs(v.t-5175/30)<.03);
  results.opened.push({src,...v});console.log('OPENED',v.file,v.t)
 }
 assert(results.opened.length===6);assert.equal(results.errors.length,0);
 console.log('OK',results.opened.length);
 }finally{fs.writeFileSync(path.join(out,'review-check.json'),JSON.stringify(results,null,2));await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})