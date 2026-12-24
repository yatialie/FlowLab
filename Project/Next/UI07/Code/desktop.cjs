// Run against the local desktop only. --submit creates one new job; --ue converts a finished job.
const fs=require("fs"),path=require("path"),assert=require('node:assert/strict');
const {chromium}=require(process.env.PLAYWRIGHT_CORE||'playwright-core');
const desktopCheck = require('../../../Tools/desktop_check.cjs');
const saved = path.resolve(__dirname, '../Runs');
const {origin, report} = desktopCheck('UI07', saved);
const idfile=path.join(report,"desktop.txt"),uefile=path.join(report,"ue.txt");
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',
 args:['--disable-background-networking','--disable-sync','--disable-gpu','--enable-unsafe-swiftshader']});
 const p=await browser.newPage({viewport:{width:1540,height:930}});const errors=[];
 const shot=n=>p.screenshot({path:path.join(report,n+'.png')});
 const click=q=>p.locator(q).click();
 const get=async suffix=>{const r=await p.request.get(origin+'/hands/'+suffix);assert.equal(r.status(),200);return r.json();};
 p.on("pageerror",e=>{errors.push(e.message);console.error(e.message)});p.setDefaultTimeout(20000);
 try{
 await p.goto(origin,{waitUntil:'domcontentloaded'});
 await click('#flLidar');await p.waitForSelector('#hRuns .run');
 if(process.argv.includes('--submit')){
   const old=await get('jobs');assert(!old.some(d=>d.status==='running'));
   await p.locator('#fileInput').setInputFiles(process.env.PAIR_ZIP);
   await p.locator('#hAuxInput').setInputFiles(process.env.PAIR_RGB);
   await p.waitForFunction(()=>hStart.textContent==='开始双机识别');
   assert.equal(await p.inputValue('#hHand'),'both');
   await click('#flHands');await click('#flLidar');
   await p.waitForFunction(()=>hStart.textContent==='开始双机识别');
   assert.equal(await p.inputValue('#hHand'),'both');
   await p.check('#hRecord');await p.check('#hBlend');
   await shot('selected');
   const answer=p.waitForResponse(r=>r.url()===origin+'/hands/jobs'&&r.request().method()==='POST');
   await click('#hStart');assert.equal((await answer).status(),202);
   const result=(await get('jobs')).find(d=>!old.some(o=>o.id===d.id));
   assert(result.paired&&result.hand==='both');fs.writeFileSync(idfile,result.id);
   console.log('NEW',result.id);await p.waitForTimeout(500);await shot('started');
 }else{
   const id=fs.readFileSync(fs.existsSync(idfile)?idfile:path.join(saved,"desktop.txt"),'utf8').trim();
   assert.match(id,/^[a-f0-9]{32}$/);
   const job=await get("jobs/"+id);
   assert.equal(job.status,'done');assert(job.pairInfo.enabled&&job.pairInfo.refinement.touchFrames>0);
   // UI06 and UI07 can use the same ZIP name. Reopen the exact reference job.
   await p.locator('#hRuns .run').filter({has:p.locator('img[src$="/'+id+'/thumb"]')}).click();
   await p.waitForSelector('#hSecondaryView:enabled');await p.waitForFunction(()=>hSourceVideo.readyState>=2&&!!hCanvas.querySelector("canvas"));
   if(process.argv.includes('--ue')){
     const answer=p.waitForResponse(r=>r.url()===origin+'/hands/ue/jobs'&&r.request().method()==='POST');
     await click('#fbStart');const response=await answer;assert.equal(response.status(),202);const d=await response.json();
     fs.writeFileSync(uefile,d.id);console.log('NEW UE',d.id);
     await click('#fbClose');
   }
   function seek(i){return p.evaluate(n=>{hSeek.value=n;hSeek.dispatchEvent(new Event("input"));},i);}
   await seek(555);await p.waitForTimeout(450);await shot("gap");
   const badge=await p.locator('#hPairState').innerText();console.log(badge);assert(badge.includes('腕推算'));
   await click('#hTipJump');await p.waitForFunction(()=>hTipState.innerText.includes('接触')); await seek(642);await p.waitForTimeout(450);await shot('touch');assert((await p.innerText('#hTipState')).includes('拇指'));await click('#hSecondaryView');await seek(630);
   await p.waitForFunction(()=>hMovie.readyState>=2&&!hMovie.seeking&&!hSourceVideo.seeking&&hMovie.currentTime>20);
   const drift=await p.evaluate(()=>Math.abs(hMovie.currentTime-hSourceVideo.currentTime));
   assert(drift<.034);console.log('dual seek',drift);
   for(const [width,height] of [[1540,930],[1280,768],[960,640]]){
     await p.setViewportSize({width,height});await p.waitForTimeout(190);
     await shot('view-'+width);
     const oversize=await p.evaluate(()=>['.topbar','#hView','#hSource','#hTimeline','#hProps','#hHistory','#hFooter','#hView .viewport-header'].filter(s=>{
       const e=document.querySelector(s),b=e.getBoundingClientRect();return e.scrollWidth>e.clientWidth+2||b.left<0||b.right>innerWidth+1||b.bottom>innerHeight+1||b.width===0;}));
     console.log('layout',width,oversize);if(oversize.length)errors.push('overflow '+width+' '+oversize);
   }
   await p.setViewportSize({width:1540,height:930});
   await click('[data-screen=compare]');await p.waitForFunction(()=>hMovie.readyState>=2&&!hMovie.seeking&&hMovie.videoWidth>2000);await shot('UE');
   await click('#hExport');
   for(const what of ['tips','secondary','pairs','pairing','single','depth','fbx','blend','motion','compare']){
      const href=await p.locator('#hLinks a[href*="/'+what+'?"]').getAttribute("href");
      const f=await p.request.head(origin+href);assert(f.ok()&&Number(f.headers()['content-length'])>0);
   }
   await p.keyboard.press('Escape');await click('#hAuxClear');assert.equal(await p.innerText('#hStart'),'重新识别');
   await click('#flBody');await click('#flHands');await p.waitForSelector('#hFov:enabled');
   assert(!await p.isVisible('#hPairBox'));
 }
 assert.deepEqual(errors,[]);console.log('PASS');
 }catch(e){await shot('desktop-error');console.error(e);process.exitCode=1;}
 finally{await browser.close()}
})();
