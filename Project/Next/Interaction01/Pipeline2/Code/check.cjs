// Local verification of generated review pages. Browser does not execute any production tools.
'use strict';
const {chromium}=require(process.env.PLAYWRIGHT_CORE||'playwright-core');
const {pathToFileURL,fileURLToPath}=require('node:url');
const path=require('node:path'),fs=require('node:fs'),assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const root=path.resolve(__dirname,'../../../../..');
const base=path.join(root,'Results/Interaction01/Pipeline2/Test');
fs.mkdirSync(base,{recursive:true});
const out=fs.mkdtempSync(path.join(base,'Browser-')),errors=[],results=[];
console.log(out);
async function check(browser,dir,index) {
  const file=path.resolve(dir,'Review.html'), page=pathToFileURL(file).href;
  const receipt=JSON.parse(fs.readFileSync(path.resolve(dir,'pipeline.json'),'utf8'));
  const p=await browser.newPage({viewport:{width:1280,height:768},acceptDownloads:false});
  p.on('pageerror',e=>errors.push(e.message));
  await p.route(/^https?:/,r=>{errors.push('unexpected network');return r.abort();});
  p.setDefaultTimeout(6000);
  await p.addInitScript(()=>{
    document.addEventListener('loadedmetadata',e=>{
      const v=e.target;
      if(!v.matches('video[hidden]')) return;
      if(v.ticket!=null) v.cancelVideoFrameCallback(v.ticket);
      v.pts=null;
      const next=(t,m)=>{ v.pts=m.mediaTime; v.ticket=v.requestVideoFrameCallback(next); };
      v.ticket=v.requestVideoFrameCallback(next);
    },true);
  });
  await p.goto(page);
  const data=await p.locator('#data').evaluate(e=>JSON.parse(e.textContent));
  assert.equal(data.status,receipt.status);
  const entry={status:data.status,frames:data.frames,fps:data.fps,pairs:[],links:[]};
  results.push(entry);
  const shot=n=>p.screenshot({path:path.join(out,`${index}-${n}.png`)});
  const show=async n=>{
    await p.waitForFunction(({n,fps,tracks})=>{
      const videos=[...document.querySelectorAll('video[hidden]')];
      return videos.length===tracks&&document.querySelector('#studio').dataset.frame===String(n)&&
        videos.every(v=>v.readyState>=2&&v.paused&&!v.seeking&&v.pts!==null&&Math.abs(v.pts*fps-n)<.11);
    },{n,fps:data.fps,tracks:data.movie?2:1});
    entry.pairs.push(await p.locator('video[hidden]').evaluateAll(vs=>vs.map(v=>v.pts)));
  };
  if (data.frames) await show(0);
  await p.locator('summary').click();
  const links=await p.locator('#files a').evaluateAll(ls=>ls.map(a=>a.href));
  const signed=Object.assign({},...Object.values(receipt.stages).map(s=>s.files||{}));
  for(const href of links) {
    const target=fileURLToPath(href);
    const key=path.relative(path.dirname(file),target).split(path.sep).join('/');
    assert(!key.startsWith('..')&&fs.statSync(target).isFile());
    if(key!=='pipeline.json') assert.equal(createHash('sha256').update(fs.readFileSync(target)).digest('hex'),signed[key]);
    entry.links.push(key);
  }
  assert(Object.keys(signed).filter(k=>k.endsWith('.ahp')).every(k=>entry.links.includes(k)));
  await shot('files');
  await p.locator('summary').click();
  if(data.frames) {
    for(const [width,height] of [[1540,930],[1280,768],[960,640]]) {
      await p.setViewportSize({width,height});
      await shot(String(width));
      assert.deepEqual(await p.evaluate(()=>[...document.querySelectorAll('main,nav,.buttons,#evidence')]
        .filter(e=>e.clientWidth&&e.scrollWidth>e.clientWidth+1).map(e=>e.className||e.tagName)),[]);
    }
    if(data.cameras.length>1) {
      await p.selectOption('#camera',{index:1}); await show(0);
    }
    if(data.changes.length>1) {
      await p.click('#after'); await show(data.changes[1]);
      await p.click('#prior'); await show(0);
    }
    await p.click('#next'); await show(1);
    await p.keyboard.press('End'); await show(data.frames-1);
    await p.click('#home'); await show(0);
    await p.selectOption('#speed','.5');
    await p.click('#play');
    await p.waitForFunction(()=>+document.querySelector('#studio').dataset.frame>0);
    await p.click('#play');
    await show(Number(await p.locator('#frame').inputValue()));
  }
  console.log(data.status,entry.links.filter(n=>n.endsWith('ahp')),entry.pairs.length);
  await p.close();
}
(async()=>{
  const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||
    path.join(process.env.ProgramFiles,'Google/Chrome/Application/chrome.exe'),
    args:['--disable-gpu','--disable-accelerated-video-decode','--mute-audio',
      '--disable-sync','--disable-background-networking','--disable-component-update']});
  try {
    const dirs=process.argv.slice(2);
    assert(dirs.length,'请指定一个或多个批次目录');
    for(const [i,item] of dirs.entries()) await check(browser,item,i+1);
    assert.deepEqual(errors,[]);
  } catch(e) {
    errors.push(e.message);
    for(const ctx of browser.contexts()) for(const p of ctx.pages()) await p.screenshot({path:path.join(out,'failure.png')}).catch(()=>{});
    throw e;
  } finally {
    fs.writeFileSync(path.join(out,'checks.json'),JSON.stringify({results,errors},null,2));
    await browser.close();
  }
})().catch(e=>{console.error(e);process.exitCode=1;});
