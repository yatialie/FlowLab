// Run on this machine's FlowLab desktop. Pass --bake to create one real UE job.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_CORE || 'playwright-core');
const lab = path.resolve(__dirname, '../../../..');
const port = fs.readFileSync(path.join(lab,'FlowHMR/.cache/flowlab-port.txt'),'utf8').trim();
const url = 'http://127.0.0.1:'+port;
const report = path.resolve(__dirname,'../Runs');
const name = process.argv[2];
const bake = process.argv.includes('--bake');
fs.mkdirSync(report,{recursive:true});
(async()=>{
  const browser=await chromium.launch({
    executablePath:process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    headless:true,args:['--disable-background-networking','--disable-sync','--disable-gpu','--enable-unsafe-swiftshader']
  });
  const p=await browser.newPage({viewport:{width:1460,height:900}});
  const errors=[];
  p.on('pageerror',e=>{errors.push(e.message);console.log('error',e.message);});
  p.setDefaultTimeout(12000);
  const click=s=>p.locator(s).click();
  const shot=n=>p.screenshot({path:path.join(report,n+'.png')});
  try{
    await p.goto(url,{waitUntil:'domcontentloaded'});
    await click('#flLidar');
    await p.waitForSelector('#hRuns .run');
    assert.equal(await p.locator('#fileInput').getAttribute('accept'),'.zip');
    await shot('empty');
    await click('#hInstructions');await shot('guide');await p.keyboard.press('Escape');
    const row=p.locator('#hRuns .run').filter({hasText:name}).first();
    assert(name);
    await row.click();
    await p.waitForSelector('#hDepthView:enabled');
    await p.waitForFunction(()=>hSourceVideo.readyState>=2);
    console.log('history',await p.locator('#hSensor').innerText());
    assert.match(await p.locator('#hDepthStats').innerText(),/当帧深度/);
    if(bake) {
      const post=p.waitForResponse(r=>r.url().endsWith('/hands/ue/jobs') && r.request().method()==='POST');
      await click('#fbStart');
      const r=await post;const d=await r.json();
      console.log('UE',r.status(),d.id,d.error||'');
      assert.equal(r.status(),202);
      fs.writeFileSync(path.join(report,'ue.txt'),d.id);
      await click('#fbClose');
    }
    await p.evaluate(()=>{hSeek.value=80;hSeek.dispatchEvent(new Event('input'));});
    await p.waitForTimeout(500);
    await shot('mesh');
    await click('#hDepthView');
    await p.waitForFunction(()=>hMovie.readyState>=2&&!hMovie.seeking&&hMovie.videoWidth>0);
    await p.keyboard.press('ArrowRight');
    await p.waitForTimeout(450);
    const sync=await p.evaluate(()=>[hSourceVideo.currentTime,hMovie.currentTime,hFrame.innerText,hTagL.innerText]);
    console.log('depth',sync);assert(Math.abs(sync[0]-sync[1])<.039);assert(sync[0]>0);
    for(const [width,height] of [[1600,960],[1280,768],[960,640]]){
      await p.setViewportSize({width,height});
      await p.waitForTimeout(180);
      const oversize=await p.evaluate(()=>['.topbar','#hView','#hSource','#hTimeline','#hProps','#hHistory','#hFooter','#hView .viewport-header']
          .filter(s=>{const e=document.querySelector(s),b=e.getBoundingClientRect();return e.scrollWidth>e.clientWidth+2||b.left<0||b.right>innerWidth+1||b.bottom>innerHeight+1||b.width===0;}));
      console.log(width,oversize);
      await shot('depth-'+width);
      if(oversize.length)errors.push('layout '+width+' '+oversize);
    }
    await p.setViewportSize({width:1440,height:880});
    await click('#hExport');
    await shot('export');
    const links=await p.locator('#hLinks a').evaluateAll(a=>a.map(e=>e.href));
    for(const ext of ['depth','sensor','timing','diagnostics','joints','fbx','blend']){
      const href=links.find(u=>u.includes('/'+ext+'?'));assert(href,ext);
      const result=await p.request.head(href);
      assert(result.ok()&&Number(result.headers()['content-length'])>0,ext);
    }
    await p.keyboard.press('Escape');
    await click('#flBody'); await click('#flHands');
    await p.waitForSelector('#hFov:enabled');
    await p.locator('#fileInput').setInputFiles({name:'local.zip',mimeType:'application/zip',buffer:Buffer.from('test')});
    await p.waitForFunction(()=>hPreset.value==='lidar'&&hName.textContent==='local.zip');
    await p.selectOption('#hHand','right');await p.check('#hStabilize');
    await click('#flHands');await click('#flLidar');
    assert.equal(await p.inputValue('#hHand'),'right');assert(await p.isChecked('#hStabilize'));
    assert.equal(await p.locator('#hName').innerText(),'local.zip');
    await click('#flBody');await click('#flLidar');
    await shot('selected');assert.equal(await p.inputValue('#hPreset'),'lidar');
    console.log('switched, preserved selection, checked downloads');
    assert.deepEqual(errors,[]);
    console.log('OK');
  }catch(e){console.error(e);await shot('failed');process.exitCode=1;}
  finally{await browser.close();}
})();
