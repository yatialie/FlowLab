const {chromium}=require(process.env.PLAYWRIGHT_CORE||'playwright-core'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),{pathToFileURL,fileURLToPath}=require('node:url');
const dest=path.resolve(__dirname,'../Audit',process.argv[2]||'Browser'),url=pathToFileURL(path.resolve(__dirname,'../Report/Review.html')).href;
fs.mkdirSync(dest,{recursive:true});
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--disable-background-networking','--disable-sync','--disable-gpu']});
 const page=await browser.newPage({viewport:{width:1536,height:950}}),errors=[],trials=[],links=new Set();
 page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push(r.url())});
 const ready=async key=>page.waitForFunction(key=>typeof current!=='undefined'&&current.key===key&&!waiting&&v.readyState>=2&&!v.seeking&&v.videoWidth>0&&!$('error').textContent,key,{timeout:15000});
 const snap=async name=>page.screenshot({path:path.join(dest,name+'.png')});
 try{
  await page.goto(url);await ready('B11');
  assert.equal(await page.locator('.card').count(),81);
  await page.locator('#mark').click();await ready('B11');await snap('overview');
  const expected=['81','16','4','59','2','7','6'];
  for(const [i,tab] of (await page.locator('#filters button').all()).entries()){
   await tab.click();assert.equal(await page.locator('.card').count(),+expected[i])
  }
  await page.locator('[data-scope="all"]').click();
  await page.fill('#search','M040');assert.equal(await page.locator('.card').count(),2);
  await page.fill('#search','单手壶铃');assert.equal(await page.locator('.card').count(),1);
  await page.fill('#search','');await page.locator('[data-goto="B07"]').click();await ready('B07');assert.equal(await page.evaluate(()=>frame),4);await snap('sprint');
  for(const key of await page.locator('.card').evaluateAll(nn=>nn.map(n=>n.dataset.key))){
   await page.locator('.card[data-key="'+key+'"]').click();await ready(key);
   for (const link of await page.locator('a').evaluateAll(nn=>nn.map(n=>n.href))){assert.ok(fs.existsSync(fileURLToPath(link)),link);links.add(link)}
   const items=await page.locator('#modes button').all();
   for (let i=0;i<items.length;i++){
    if(i){await items[i].click();await ready(key)}
    await page.evaluate(()=>jump(Math.floor(points.length*.42)));await ready(key);
    const q=await page.evaluate(()=>({key:current.key,mode,src:v.currentSrc,n:points.length,c:frame,pts:points[frame],actual:v.currentTime,video:v.videoWidth,duration:v.duration}));
    assert.equal(q.mode,i);assert.ok(Math.abs(q.pts-q.actual)<.003,JSON.stringify(q));
    assert.ok(q.duration>=q.pts&&q.video>0);
    trials.push(q);
    if(!i&&['blank','mflegs','mftumble','mfdeep'].includes(key))await snap(key)
   }
   console.log(key,items.length,trials.length)
  }
  assert.equal(new Set(trials.map(t=>t.key)).size,81);
  await page.locator('[data-goto="blank"]').click();await ready('blank');await page.locator('#prev').click();await ready('blank');assert.equal(await page.evaluate(()=>frame),27);
  await page.locator('#next').click();await ready('blank');assert.equal(await page.evaluate(()=>frame),28);
  await page.locator('#play').click();await page.waitForFunction(()=>frame>=31);await page.evaluate(()=>v.pause());
  for(const width of [1250,820,460]){
   await page.setViewportSize({width,height:900});await snap('w'+width);assert.ok(await page.evaluate(()=>document.body.scrollWidth<=innerWidth))
  }
  assert.deepEqual(errors,[]);console.log('success',trials.length,links.size)
 }finally{
  fs.writeFileSync(path.join(dest,'audit.json'),JSON.stringify({errors,items:new Set(trials.map(t=>t.key)).size,media:trials.length,links:links.size,trials},null,2));await browser.close()
 }
})().catch(e=>{console.error(e);process.exitCode=1});
