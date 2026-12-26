const {chromium}=require(process.argv[2]||'playwright-core'),assert=require('node:assert/strict'),path=require('node:path'), fs=require('node:fs'),{pathToFileURL}=require('node:url');
const dir=path.resolve(__dirname,'../../../../../../Deliveries/NightShift-Head02');
(async()=>{
 const b=await chromium.launch({executablePath:'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',headless:true,args:['--disable-gpu','--disable-background-networking','--disable-sync']});
 const output={errors:[],checks:[],widths:[]}
 try{
  const p=await b.newPage({viewport:{width:1440,height:1120}});
  p.on('pageerror',e=>output.errors.push(e.message));
  p.on('request',r=>{if(r.url().startsWith('http'))output.errors.push(r.url())});
  await p.goto(pathToFileURL(path.join(dir,'Review.html')).href);
  async function check(name,index){
   await p.waitForFunction(([name,index])=>{const v=document.querySelector('video');return v.readyState>=2&&v.duration===40&&!v.seeking&&v.currentSrc.endsWith('/'+name+'.mp4')&&v.videoWidth===(name==='Spatial'?1920:3840)&&Math.floor(v.currentTime*60)==index},[name,index],{timeout:10000});
   output.checks.push([name,index]);
  }
  await check('Spatial',0);
  assert(await p.evaluate(()=>[...document.images].every(i=>i.complete&&i.naturalWidth>0)));
  await p.screenshot({path:path.join(dir,'Checks/start.png')});
  for(const i of [12,152,396,451,457]){
   await p.locator('[data-frame="'+i+'"]').click();await check('Spatial',480+4*i);
  }
  await p.locator('[data-film="Hands"]').click();await check('Hands',480+4*457);
  await p.locator('[data-film="Spatial"]').click();await check('Spatial',480+4*457);
  for(const i of [12,152,57,451,457]){
   await p.locator('[data-hand="'+i+'"]').click();await check('Hands',480+4*i);
  }
  for(const view of ['Side','Front','Dim','Bare','Room']){
   await p.locator('[data-view="'+view+'"]').click();
   await p.waitForFunction(view=>['a','b'].every(k=>{const im=document.getElementById(k);return im.src.endsWith('/'+view+'-'+k.toUpperCase()+'.jpg')&&im.complete&&im.naturalWidth>0}),view)
  }
  for(const z of ['0.5','2','1']){
   await p.locator('#factor').fill(z);
   await p.waitForFunction(z=>document.querySelector('#factorValue').innerText===Number(z).toFixed(2)&&document.querySelector('#pixel').innerText==='0.000000 px',z)
  }
  for(const details of await p.locator('details summary').all())await details.click();
  for(const w of [390,768,1440]){
   await p.setViewportSize({width:w,height:850});
   const actual=await p.evaluate(()=>document.documentElement.scrollWidth)
   assert(actual<=w);output.widths.push(actual)
  }
  await p.locator('[data-frame="0"]').click();
  await p.waitForFunction(()=>{const v=document.querySelector('video');return v.currentSrc.endsWith('Spatial.mp4')&&v.currentTime>0&&v.currentTime<2&&!v.paused});
  assert.deepEqual(output.errors,[]);
  fs.writeFileSync(path.join(dir,'Checks/browser.json'),JSON.stringify(output,null,2));
  console.log(output)
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
