const {chromium}=require(process.argv[2] || "playwright-core"), assert=require('node:assert/strict'), fs=require('node:fs'), path=require('node:path'), {pathToFileURL}=require('node:url');
const dir=path.resolve(__dirname,'../../../Deliveries/NightShift-Dual01'), target=path.join(dir,'Checks');
(async()=>{
 const b=await chromium.launch({executablePath:'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',headless:true,args:['--disable-gpu','--disable-background-networking','--disable-sync']});
 let out={verified:[],widths:[],problems:[]};
 try {
  const tab=await b.newPage({viewport:{width:1536,height:900}});
  tab.on('pageerror',e=>out.problems.push(e.message));
  tab.on('request',r=>{if(r.url().startsWith('http'))out.problems.push(r.url())});
  const wait=async()=>tab.waitForFunction(()=>v.readyState>=2&&v.videoWidth===3840&&v.videoHeight===2160&&!v.seeking&&pending===null&&v.duration===21,null,{timeout:18000});
  const check=async(index,speed,close)=>{
   await wait();
   const data=await tab.evaluate(()=>({frame,slow,detail,url:v.currentSrc.split('/').pop(),t:v.currentTime,marks:document.querySelectorAll('.finger .mint').length,hit:+document.querySelector('#table tr:nth-child(2) td:last-child').innerText.split('/')[0]}));
   assert.equal(data.frame,index);assert.equal(data.slow,speed);assert.equal(data.detail,close);
   assert.equal(data.url,close?'Grip.mp4':'Compare.mp4');
   assert.equal(Math.floor(data.t*60),speed?252+4*index:index);
   assert.equal(data.hit,data.marks);out.verified.push(data);
  };
  await tab.goto(pathToFileURL(path.join(dir,'Review.html')).href+'#i=12&slow=1');
  await check(12,true,false);await tab.screenshot({path:path.join(target,'Review.png'),fullPage:true});
  await tab.locator('#grip').click();await check(12,true,true);
  await tab.keyboard.press('ArrowLeft');await check(11,true,true);
  await tab.locator('#normal').click();await check(11,false,true);
  await tab.locator('#compare').click();await check(11,false,false);
  for(let i of [4,36,87,147,197,249]){
   await tab.locator('[data-j="'+i+'"]').click();await check(i,true,false);
  }
  await tab.locator('#next').click();await check(250,true,false);
  await tab.locator('#back').click();await check(249,true,false);
  await tab.locator('[data-j="4"]').click();await check(4,true,false);
  await tab.locator('#play').click();await tab.waitForFunction(()=>frame>7&&!v.paused,null,{timeout:15000});await tab.locator('#play').click();await wait();
  await tab.locator('[data-j="147"]').click();await check(147,true,false);
  for (const width of [1750,1280,1122,1090,760,414,360,320]){
   await tab.setViewportSize({width,height:840});await tab.waitForTimeout(50);
   const dim=await tab.evaluate(()=>[innerWidth,document.body.scrollWidth]);
   if(dim[0]!==dim[1])out.problems.push('overflow '+dim);
   out.widths.push(dim);
  }
  out.links=await tab.evaluate(()=>[...document.querySelectorAll('a')].map(a=>a.getAttribute('href')));
  for(const l of out.links) if(!fs.existsSync(path.join(dir,l))&&l!=='Report.md')out.problems.push(l);
  fs.writeFileSync(path.join(target,'browser.json'),JSON.stringify(out,null,2));
  assert.equal(out.problems.length,0,JSON.stringify(out.problems));
  console.log('Review OK',out.verified.length,'seeks,',out.widths.length,'widths');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
