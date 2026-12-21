const fs = require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),{pathToFileURL,fileURLToPath}=require('node:url');
const {chromium}=require(process.env.PLAYWRIGHT_CORE||'playwright-core');
const root=path.resolve(__dirname,'..'), pageURL=pathToFileURL(path.join(root,'Report','Review.html')).href;
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--disable-background-networking','--disable-sync','--disable-gpu']});
 const p=await browser.newPage({viewport:{width:1560,height:950}}),errors=[],links=[],reviews=[];
 p.on('pageerror',e=>errors.push(e.message));p.on('request',r=>{if(/^http/.test(r.url()))errors.push(r.url())});
 const wait=async()=>p.waitForFunction(()=>v.readyState>=2&&v.videoWidth===3840&&!v.seeking&&queued===null&&Math.floor(v.currentTime*30)===frame&&Math.round(v.duration*30)===test.frames,null,{timeout:12000});
 try{
  await p.goto(pageURL);await wait();
  assert.equal(await p.locator('.case').count(),20);
  await p.screenshot({path:path.join(root,'Audit','Review.png')});
  for(const id of await p.locator('.case').evaluateAll(rows=>rows.map(x=>x.dataset.id))){
   await p.locator('[data-id="'+id+'"]').click();await wait();
   const row=await p.evaluate(()=>({id:test.id,n:test.frames,links:[...document.links].map(a=>a.href)}));
   assert.equal(row.id,id);
   for(const url of row.links){const dest=fileURLToPath(url);assert.ok(fs.existsSync(dest),dest);links.push(url)}
   await p.locator('#next').click();await wait();
   assert.equal(await p.evaluate(()=>frame),1);
   await p.evaluate(()=>seek(test.frames-1));await wait();
   assert.equal(await p.evaluate(()=>frame),row.n-1);
   reviews.push(id);
  }
  await p.locator('#filters button').last().click();assert.equal(await p.locator('.case').count(),4);
  await p.locator('#filters button').nth(1).click();await wait();assert.equal(await p.locator('.case').count(),16);
  await p.locator('[data-id="B07"]').click();await wait();
  assert.ok((await p.locator('#status').innerText()).includes('无输出'));
  await p.locator('#jump').click();await wait();assert.ok(await p.evaluate(()=>frame>=6));
  await p.keyboard.press('ArrowLeft');await wait();
  await p.locator('#speed').selectOption('.25');await p.locator('#play').click();
  await p.waitForFunction(()=>!v.paused&&v.playbackRate===.25&&frame>=13);
  await p.keyboard.press('Space');await wait();
  await p.locator('#rules').click();assert.ok(await p.locator('#help').isVisible());await p.keyboard.press('Escape');
  await p.goto(pageURL+'#H01-12');await p.waitForFunction(()=>test.id==='H01'&&frame===12);await wait();
  await p.setViewportSize({width:1280,height:800});await p.screenshot({path:path.join(root,'Audit','Hands.png')});
  for(const width of [1440,1024,820,390]){
   await p.setViewportSize({width,height:860});
   const over=await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
   assert.ok(over<2,'overflow '+width+' '+over);
  }
  assert.deepEqual(errors,[]);
  fs.writeFileSync(path.join(root,'Audit','ui.json'),JSON.stringify({reviews,errors,uniqueLinks:new Set(links).size,filter:true,keyboard:true,jump:true,slow:true,hash:true,layouts:[1560,1440,1280,1024,820,390]},null,2));
  console.log('OK',reviews.length,links.length);
 }catch(err){console.error(err,errors,await p.evaluate(()=>({title:document.title, frame:document.querySelector('#frame')?.innerText,video:document.querySelector('video')?.currentTime})));process.exitCode=1}
 finally{await browser.close()}
})();
