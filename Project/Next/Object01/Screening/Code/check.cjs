// node check.cjs [trial or preview Review.html]. No argument verifies the packaged S3 page.
'use strict';
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const {pathToFileURL,fileURLToPath}=require('node:url');
const {chromium}=require(process.env.PLAYWRIGHT_CORE||'playwright-core');
const root=path.resolve(__dirname,'../../../../..');
const deliver=path.join(root,'Deliveries/FlowLab-Object01');
const test=path.join(root,'Results/Object01/Review/Test');
const official=path.join(deliver,'S3/Review.html');
const html=fs.realpathSync(process.argv[2]||official);
assert(html===official||html.startsWith(test+path.sep));
fs.mkdirSync(test,{recursive:true});
const out=fs.mkdtempSync(path.join(test,'Browser-'));
console.log(out);
const report={checks:[],errors:[]};

async function testPage(p) {
  p.setDefaultTimeout(6500);
  p.on('pageerror',e=>report.errors.push(e.message));
  await p.route(/^https?:/,route=>{report.errors.push('外部请求');return route.abort()});
  // Observe presentation timestamps in the browser, independently of the frame input.
  await p.addInitScript(()=>{
    document.addEventListener('loadedmetadata',e=>{
      const video=e.target;
      if(!video.matches('video[hidden]')) return;
      if(video.ticket!=null) video.cancelVideoFrameCallback(video.ticket);
      video.pts=null;
      function sample(time,meta) {
        video.pts=meta.mediaTime;
        video.ticket=video.requestVideoFrameCallback(sample);
      }
      video.ticket=video.requestVideoFrameCallback(sample);
    },true);
  });
  await p.goto(pathToFileURL(html).href);
  const manifest=await p.locator('#data').evaluate(e=>JSON.parse(e.textContent));
  assert.equal(Boolean(manifest.trial||manifest.preview),html!==official);
  const [main,old]=manifest.reels;
  const videos=manifest.reels.flatMap(r=>[...r.cameras,...r.cases]);
  if(!manifest.trial) {
    assert.equal(main.frames,170);
    assert.equal(main.fps,30);
    const cases=['Normal','Small','Offset','Both'];
    const sourcePath=t=>fs.realpathSync(fileURLToPath(new URL(t.url,p.url())));
    const ue=(...parts)=>path.join(root,'Results/Object01/UE',...parts);
    assert.deepEqual(main.cameras.map(sourcePath),['A','B'].map(c=>ue('S3Source','Input',c+'.mp4')));
    assert.deepEqual(main.cases.map(sourcePath),cases.map(c=>ue('S3-'+c,'UE.mp4')));
    assert.equal(main.start,96);
    assert.deepEqual(main.marks,[[27,'初触候选'],[30,'约束握紧'],[40,'提起候选'],[96,'最高点'],
      [134,'落桌候选'],[145,'解除约束'],[151,'撤手']]);
    if(!manifest.preview) assert.equal(manifest.play,'S3-Play3');
    if(manifest.play!==null) {
      assert(['S3-Play','S3-Play2','S3-Play3'].includes(manifest.play));
      assert.equal(manifest.interactive.frames,897);
      assert.equal(sourcePath(manifest.interactive),ue(manifest.play,'UE.mp4'));
    } else assert.equal(manifest.interactive,null);
  }
  if(manifest.interactive) videos.push(manifest.interactive);
  const sha=require('node:crypto').createHash;
  for (const {url,sha256} of videos) {
    assert(!/^[\\/]|:/.test(url));
    const file=fileURLToPath(new URL(url,p.url()));
    assert(fs.realpathSync(file).startsWith(path.join(root,'Results/Object01/UE')+path.sep));
    assert.equal(sha('sha256').update(fs.readFileSync(file)).digest('hex'),sha256);
  }
  assert.equal(fileURLToPath(await p.locator('#old').evaluate(a=>a.href)),path.join(deliver,'Review.html'));
  report.trial=manifest.trial;
  report.preview=Boolean(manifest.preview);
  report.play=manifest.play||null;
  report.videos=videos.length;
  const click=id=>p.locator('#'+id).click();
  const shot=name=>p.screenshot({path:path.join(out,name+'.png')});
  async function at(n,reel=main) {
    await p.waitForFunction(({n,fps})=>{
      const videos=[...document.querySelectorAll('video[hidden]')];
      return document.querySelector('#studio').dataset.frame===String(n) &&
        videos.length===2 && videos.every(v=>v.paused&&!v.seeking&&v.readyState>=2&&
          v.pts!=null&&Math.abs(v.pts*fps-n)<.01);
    },{n,fps:reel.fps});
    assert.equal(await p.locator('#frame').inputValue(),String(n));
    const times=await p.locator('video[hidden]').evaluateAll(vs=>vs.map(v=>v.pts));
    report.checks.push({frame:n,times});
  }
  await at(main.start);
  for(const [width,height] of [[1540,930],[1280,768],[960,640]]) {
    await p.setViewportSize({width,height});
    const bad=await p.evaluate(()=>[...document.querySelectorAll('body,header,nav,.label,canvas,.controls,#marks,.note')]
      .filter(el=>el.scrollWidth>el.clientWidth+1||el.getBoundingClientRect().bottom>innerHeight+1)
      .map(el=>el.id||el.className||el.tagName));
    await shot('review-'+width);
    assert.deepEqual(bad,[]);
  }
  await p.setViewportSize({width:1280,height:768});
  for (const [f] of main.marks) {
    await p.locator(`#marks button[value="${f}"]`).click();
    await at(f);
    if(!manifest.trial) await shot('mark-'+f);
  }
  await click('home'); await at(0);
  await p.keyboard.press('ArrowRight'); await at(1);
  await p.keyboard.press('ArrowLeft'); await at(0);
  await p.keyboard.press('End'); await at(main.frames-1);
  await p.locator('#frame').fill(String(main.start)); await p.keyboard.press('Enter'); await at(main.start);
  for(const cam of [1,0]) {
    await p.selectOption('#camera',{index:cam});
    await at(main.start);
    for(let i=0;i<main.cases.length;i++) {
      await p.selectOption('#take',{index:i});
      await at(main.start);
      const urls=await p.locator('video[hidden]').evaluateAll(vs=>vs.map(v=>v.getAttribute('src')));
      assert.deepEqual(urls,[main.cameras[cam].url,main.cases[i].url]);
      await shot(`camera-${cam+1}-case-${i+1}`);
    }
  }
  await p.locator('#seek').evaluate(el=>{el.value=5;el.dispatchEvent(new Event('input'));});
  await at(5);
  await p.selectOption('#speed','.5');
  await click('play');
  await p.waitForFunction(()=>Number(document.querySelector('#studio').dataset.frame)>10);
  await p.keyboard.press('Space');
  const n=Number(await p.locator('#frame').inputValue());
  assert(n>10);
  await at(n);
  await click('legacy'); await at(79,old);
  assert.equal(await p.locator('#take').inputValue(),'B + C 双机');
  await shot('failure-79');
  await click('prev'); await at(78,old);
  await click('next'); await at(79,old);
  await p.selectOption('#camera',{index:1}); await at(79,old);
  if (manifest.interactive) {
    await click('interactive');
    assert(await p.locator('#studio').isHidden());
    await p.waitForFunction(()=>document.querySelector('#demo').readyState>=1);
    const independent=await p.locator('#demo').evaluate(async v=>{
      await v.play();
      await new Promise(ok=>v.requestVideoFrameCallback(ok));
      v.pause();
      return [v.getAttribute('src'),v.duration];
    });
    assert.equal(independent[0],manifest.interactive.url);
    assert(Math.abs(independent[1]*manifest.interactive.fps-manifest.interactive.frames)<.1);
    if(manifest.play) assert((await p.locator('#summary').textContent()).startsWith(manifest.play+' · '));
    await shot('interactive');
  } else assert(await p.locator('#interactive').isHidden());
  await click('current'); await at(main.start);
  // Simulate one missing file in this tab only and verify recovery without changing a file.
  await p.locator('video[hidden]').first().evaluate(v=>{v.src='ReviewAssets/missing-test.mp4'});
  await p.waitForFunction(()=>!!document.querySelector('video[hidden]').error);
  await click('next');
  await p.waitForSelector('#warning:not([hidden])');
  await click('retry'); await at(Math.min(main.frames-1,main.start+1));
  assert.deepEqual(report.errors,[]);
}

(async()=>{
  const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||
    path.join(process.env.ProgramFiles,'Google/Chrome/Application/chrome.exe'),
    args:['--disable-gpu','--disable-accelerated-video-decode','--mute-audio',
      '--disable-sync','--disable-background-networking','--disable-component-update']});
  try {
    const p=await browser.newPage();
    try { await testPage(p); }
    catch(e) {
      await p.screenshot({path:path.join(out,'diagnostic.png')});
      report.errors.push(e.message);
      throw e;
    }
    console.log('OK',report.videos,'videos,',report.checks.length,'paired frame checks');
  } finally {
    fs.writeFileSync(path.join(out,'checks.json'),JSON.stringify(report,null,2));
    await browser.close();
  }
})().catch(e=>{console.error(e);process.exitCode=1;});
