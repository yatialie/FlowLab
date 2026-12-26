// A preview path checks both standard replays and the confirmed interactive run.
'use strict';
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const {pathToFileURL,fileURLToPath}=require('node:url');
const {createHash}=require('node:crypto');
const {chromium}=require(process.env.PLAYWRIGHT_CORE||'playwright-core');
const root=path.resolve(__dirname,'../../../../..');
const test=path.join(root,'Results/Object01/Review/Test');
const delivery=path.join(root,'Deliveries/FlowLab-Object01');
const official=path.join(delivery,'S4/Review.html');
const html=fs.realpathSync(process.argv[2]||official);
const preview=html!==official;
assert(!preview||html.startsWith(test+path.sep+'S4-'));
fs.mkdirSync(test,{recursive:true});
const out=fs.mkdtempSync(path.join(test,'Check-S4-'));
console.log(out);
const report={preview,frames:[],errors:[]};

async function verify(p) {
  p.setDefaultTimeout(7000);
  p.on('pageerror',e=>report.errors.push(e.message));
  await p.route(/^https?:/,r=>{ report.errors.push('网络请求');return r.abort(); });
  await p.addInitScript(()=>{
    document.addEventListener('loadedmetadata',e=>{
      const v=e.target;
      if(!v.matches('video[hidden]')) return;
      if(v.ticket!=null) v.cancelVideoFrameCallback(v.ticket);
      v.pts=null;
      function sample(t,m) {
        v.pts=m.mediaTime;
        v.ticket=v.requestVideoFrameCallback(sample);
      }
      v.ticket=v.requestVideoFrameCallback(sample);
    },true);
  });
  await p.goto(pathToFileURL(html).href);
  const model=await p.locator('#data').evaluate(el=>JSON.parse(el.textContent));
  assert.equal(model.preview,preview);
  const {group,interactive}=model;
  const expected=['S4-Normal',...(preview?[]:['S4-Small','S4-Offset','S4-Both']),'S3-Normal'];
  assert.equal(group.cases.length,expected.length);
  assert.equal(group.cameras.length,2);
  assert.equal(group.start,96);
  assert.equal(interactive.frames,897);
  const file=url=>fileURLToPath(new URL(url,p.url()));
  function check(track,relative) {
    const expectedFile=path.join(root,'Results/Object01/UE',relative);
    assert.equal(file(track.url),expectedFile);
    assert.equal(fs.realpathSync(expectedFile),expectedFile);
    assert.equal(createHash('sha256').update(fs.readFileSync(expectedFile)).digest('hex'),track.sha256);
  }
  group.cameras.forEach((t,i)=>check(t,`S3Source/Input/${'AB'[i]}.mp4`));
  group.cases.forEach((t,i)=>check(t,expected[i]+'/UE.mp4'));
  if(interactive) check(interactive,'S4-Play/UE.mp4');
  assert.equal(file(await p.locator('#old').getAttribute('href')),path.join(delivery,'S3/Review.html'));
  const shot=name=>p.screenshot({path:path.join(out,name+'.png')});
  const click=id=>p.locator('#'+id).click();
  async function at(n) {
    await p.waitForFunction(n=>document.querySelector('#studio').dataset.frame===String(n) &&
      [...document.querySelectorAll('video[hidden]')].every(v=>v.pts!=null&&v.paused&&!v.seeking&&
        v.readyState>=2&&Math.abs(v.pts*30-n)<.01),n);
    const observed=await p.evaluate(()=>({
      times:[...document.querySelectorAll('video[hidden]')].map(v=>v.pts),
      urls:[...document.querySelectorAll('video[hidden]')].map(v=>v.getAttribute('src')),
      index:document.querySelector('#take').selectedIndex,
      camera:document.querySelector('#camera').selectedIndex,
      cup:document.querySelector('#cup').classList.contains('on'),
      fingers:document.querySelector('#finger').classList.contains('on')
    }));
    const version=expected[observed.index], s4=version.startsWith('S4-');
    assert.deepEqual(observed.urls,[group.cameras[observed.camera].url,group.cases[observed.index].url]);
    assert.equal(observed.cup,s4?n>=36&&n<134:n>=30&&n<145);
    assert.equal(observed.fingers,n>=30&&n<145);
    report.frames.push({n,version,camera:observed.camera,times:observed.times});
  }
  await at(96);
  for(const [width,height] of [[1540,930],[1280,768],[960,640]]) {
    await p.setViewportSize({width,height});
    await shot('S4-'+width);
    assert.deepEqual(await p.evaluate(()=>[...document.querySelectorAll('body,main,.screens,.label,#boundary,.controls,#marks,.note')]
      .filter(e=>e.scrollWidth>e.clientWidth+1||e.getBoundingClientRect().bottom>innerHeight+1)
      .map(e=>e.id||e.className||e.tagName)),[]);
  }
  await p.setViewportSize({width:1280,height:768});
  const jump=async n=>{ await p.locator(`#marks button[value="${n}"]`).click(); await at(n); };
  for (const n of [27,30,36,37,40,96,134,145,151,153]) {
    await jump(n);
    if([30,36,134,145,153].includes(n)) await shot('F'+n);
    if([30,36,134,145,153].includes(n)) { await click('prev'); await at(n-1); }
  }
  assert.match(await p.locator('#summary').textContent(),/缩小移位.*40\.72/);
  await jump(96);
  for (const cam of [1,0]) {
    await p.selectOption('#camera',{index:cam});
    await at(96);
    for (const [i,name] of expected.entries()) {
      await p.selectOption('#take',{index:i});
      await at(96);
      await shot('AB'[cam]+'-'+name);
    }
  }
  await jump(134);
  await shot('F134-S3');
  await p.selectOption('#take',{index:0});
  await at(134);
  if(!preview) {
    await p.selectOption('#take',{index:expected.indexOf('S4-Both')});
    await jump(153); await shot('Both-F153');
    await click('prev'); await at(152); await shot('Both-F152');
  }
  await click('home'); await at(0);
  await p.keyboard.press('End'); await at(169);
  await p.selectOption('#speed','.5');
  await click('home'); await at(0);
  await click('play');
  await p.waitForFunction(()=>Number(document.querySelector('#studio').dataset.frame)>5);
  await click('play');
  const n=Number(await p.locator('#frame').inputValue());
  assert(n>5); await at(n);
  if(interactive) {
    await click('interactive');
    assert(await p.locator('#studio').isHidden());
    await p.waitForFunction(()=>document.querySelector('#demo').readyState>=1);
    const sample=await p.locator('#demo').evaluate(async v=>{
      await v.play();
      await new Promise(ok=>v.requestVideoFrameCallback(ok));
      v.pause();
      return [v.getAttribute('src'),v.duration];
    });
    assert.equal(sample[0],interactive.url);
    assert(Math.abs(sample[1]*interactive.fps-interactive.frames)<.1);
    report.interactive=interactive.frames;
    await shot('S4-Play');
    await click('current'); await at(n);
  } else assert(await p.locator('#interactive').isHidden());
  assert.deepEqual(report.errors,[]);
}

(async()=>{
  const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||
    path.join(process.env.ProgramFiles,'Google/Chrome/Application/chrome.exe'),
    args:['--disable-gpu','--disable-accelerated-video-decode','--mute-audio',
      '--disable-sync','--disable-background-networking','--disable-component-update']});
  try {
    const p=await browser.newPage();
    try { await verify(p); }
    catch(e) {
      await p.screenshot({path:path.join(out,'diagnostic.png')});
      report.errors.push(e.message);
      throw e;
    }
    console.log('OK',report.frames.length,'paired frame checks');
  } finally {
    fs.writeFileSync(path.join(out,'checks.json'),JSON.stringify(report,null,2));
    await browser.close();
  }
})().catch(e=>{console.error(e);process.exitCode=1;});
