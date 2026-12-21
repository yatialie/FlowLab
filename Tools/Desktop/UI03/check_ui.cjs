// Headless UI test against the desktop's loopback service. Pass --submit to run one new raw-video conversion.
const {chromium}=require(process.env.PLAYWRIGHT_CORE||"playwright-core");
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const lab=path.resolve(__dirname,'../../..'), proof=path.join(lab,'Project/Next/UI03');
const port=+fs.readFileSync(path.join(lab,'FlowHMR/.cache/desktop-port.txt'),'utf8');
const origin='http://127.0.0.1:'+port;
fs.mkdirSync(proof,{recursive:true});
(async()=>{
 const b=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',
   args:['--disable-background-networking','--disable-sync','--disable-gpu','--enable-unsafe-swiftshader']});
 try{
   const p=await b.newPage({viewport:{width:1560,height:920}}),errors=[];
   p.on('pageerror',e=>errors.push(e.message));p.setDefaultTimeout(20000);
   await p.goto(origin+'/',{waitUntil:'domcontentloaded'});
   await p.waitForFunction(()=>document.getElementById('fbTasks')&&!btnPlay.disabled);
   const get=async suffix=>{const r=await p.request.get(origin+'/hands/ue/jobs'+suffix);assert.equal(r.status(),200);return r.json()};
   const initial=await get('');
   const user=initial.find(d=>d.mode==='body'&&d.route==='MMR'&&d.status==='done'&&d.frames===343);
   assert.ok(user);
   if(process.argv.includes('--submit')){
     await p.locator('#fileInput').setInputFiles(path.join(lab,'Video/QuickCheck.mp4'));
     await p.waitForFunction(()=>!fileRow.classList.contains('hidden')&&fileName.textContent==='QuickCheck.mp4');
     const response=p.waitForResponse(r=>r.url()===origin+'/hands/ue/jobs'&&r.request().method()==='POST');
     await p.click('#fbStart');
     const answer=await response;assert.equal(answer.status(),202);
     const {id}=await answer.json();
     console.log('Submitted',id);
     let last=''; const deadline=Date.now()+850000;
     while(Date.now()<deadline){
       const d=await get('/'+id);assert.equal(d.route,'MMR');
       if(d.message!==last){last=d.message;console.log(d.progress,d.message)}
       if(d.status==='done'){assert.ok(d.frames>0&&d.video);console.log('Completed',d.asset);break;}
       if(d.status!=='running')throw Error(d.message);
       await new Promise(resolve=>setTimeout(resolve,3000));
     }
     assert.equal((await get('/'+id)).status,'done');
     await p.waitForFunction(id=>fbPath.textContent.includes(id),id.slice(0,12));
     await p.screenshot({path:path.join(proof,'QuickCheck.png')});
     await p.click('#fbClose');
   }
   await p.click('#fbTasks');
   await p.locator('#fbHistory button').filter({hasText:user.name}).click();
   assert.equal(await p.locator('#fbRoute').inputValue(),'MMR');
   assert.ok(await p.locator('#fbOps').innerText().then(t=>t.includes('打开 Blender')));
   const url=await p.locator('#fbOps a').getAttribute('href');
   const fbx=await p.request.get(origin+url);
   assert.ok((await fbx.body()).equals(fs.readFileSync(path.join(lab,'Results/UI03',user.id,'Manny',user.fbx))));
   await p.locator('#fbOps button').filter({hasText:'同步对比'}).click();
   await p.waitForFunction(()=>fbMovie.readyState>=2&&fbMovie.videoWidth>=1920&&fbMovie.currentTime>.1);
   await p.evaluate(()=>{fbMovie.pause();fbMovie.currentTime=4.10;});
   await p.waitForFunction(()=>fbMovie.readyState>=2&&!fbMovie.seeking);
   await p.screenshot({path:path.join(proof,'UI03.png')});
   await p.selectOption('#fbRoute','UE');
   await p.selectOption('#fbRoute','MMR');
   await p.click('#fbClose');await p.click('#flHands');await p.click('#fbTasks');
   assert.equal(await p.locator('#fbRoute').isVisible(),false);
   await p.waitForFunction(()=>fbPath.textContent.includes('/Hands/'));
   assert.deepEqual(errors,[]);
   console.log('PASS user video, UE history, FBX, legacy route selector and hand mode isolation');
 } finally {await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
