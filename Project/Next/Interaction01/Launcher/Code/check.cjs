// Pass the fresh synthetic directory printed by test_launch.py. No native or engine launch.
'use strict';
const path=require('node:path'),fs=require('node:fs');
const assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const {chromium}=require(process.env.PLAYWRIGHT_CORE||'playwright-core');
const base=path.resolve(__dirname,'../../../../../Results/Interaction01/Launcher/Test');
const out=fs.realpathSync(process.argv[2]);
assert(out.startsWith(base+path.sep+'Form-'));
const form=JSON.parse(fs.readFileSync(path.join(out,'testdata.json'),'utf8'));
(async()=>{
  const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||
    path.join(process.env.ProgramFiles,'Google/Chrome/Application/chrome.exe'),
    args:['--disable-background-networking','--disable-gpu','--disable-sync','--disable-component-update','--mute-audio']});
  try {
    const errors=[];
    const p=await browser.newPage({viewport:{width:1136,height:770}});
    p.on('pageerror',e=>errors.push(e.message));
    await p.route(/^https?:/,r=>{errors.push('network');return r.abort()});
    p.setDefaultTimeout(4000);
    await p.addInitScript(job=>{
      window.saved=[];
      window.pywebview={api:{invoke:async(action,arg)=>{
        let value;
        if(action==='choose') value=arg==='job'?job:((({roi,pose,hfov,...rest})=>rest)(job.views[0]));
        if(action==='create'){
          window.saved.push(arg);
          value={name:'本机测试',status:'saved',running:false,review:false,step:'',reasons:[]};
        }
        return {ok:true,value};
      }}};
    },form);
    await p.goto(pathToFileURL(path.join(out,'test.html')).href);
    const click=id=>p.locator('#'+id).click();
    const shot=async name=>{
      await p.screenshot({path:path.join(out,name+'.png')});
      const clipped=await p.evaluate(()=>[...document.querySelectorAll('header,main,aside,.bar,.dims,footer')]
        .filter(e=>e.offsetWidth&&e.scrollWidth>e.clientWidth+1).map(e=>e.id||e.className||e.tagName));
      assert.deepEqual(clipped,[]);
    };
    await shot('start');
    await click('pickEmpty');
    await p.waitForSelector('#frame');
    await p.locator('#source .dims input').nth(0).fill('9');
    await p.locator('#source .dims input').nth(1).fill('12');
    await p.locator('#source .dims input').nth(2).fill('28');
    for(const [width,height,reverse] of [[1136,770,false],[960,640,true],[1440,890,true]]) {
      await p.setViewportSize({width,height});
      const box=await p.locator('#frame').boundingBox();
      const project=(u,v)=>[box.x+box.width*u,box.y+box.height*v];
      let a=project(.2,.2),b=project(.7,.75);
      if(reverse) [a,b]=[b,a];
      await p.mouse.move(...a); await p.mouse.down(); await p.mouse.move(...b,{steps:6}); await p.mouse.up();
      const rect=await p.locator('#roiRow input').evaluateAll(es=>es.map(e=>Number(e.value)));
      assert(rect.every((v,i)=>Math.abs(v-[256,144,640,396][i])<=3),JSON.stringify(rect));
      await shot('mono-'+width);
    }
    await click('save');
    const mono=await p.evaluate(()=>window.saved[0]);
    assert.equal(mono.stage,'save');
    assert.equal(mono.edition,'Vision2');
    assert.match(await p.locator('#notice').innerText(),/需人工复核/);
    assert.equal(mono.form.views.length,1);
    assert.deepEqual(Object.keys(mono.form.views[0]).sort(),['roi','token']);
    assert.deepEqual(mono.form.target.size_cm,[9,12,28]);
    await click('stereo');
    await click('run');
    await p.waitForSelector('#error:not([hidden])');
    assert.equal(await p.evaluate(()=>window.saved.length),1);
    await click('import');
    await p.waitForFunction(()=>document.querySelector('#fov').value==='62');
    await p.selectOption('#stage','ue');
    await p.selectOption('#edition','Vision');
    await p.locator('[data-index="1"]').click();
    for(const [width,height] of [[1136,770],[960,640],[860,590]]) {
      await p.setViewportSize({width,height});
      await shot('stereo-'+width);
    }
    await click('run');
    const [saved,count]=await p.evaluate(()=>[window.saved.at(-1),window.saved.length]);
    assert.equal(count,2);
    assert.equal(saved.stage,'ue');
    assert.equal(saved.edition,'Vision');
    assert.equal(saved.form.views.length,2);
    assert.deepEqual(saved.form.target,form.target);
    assert.deepEqual(saved.form.source,form.source);
    for(let i=0;i<2;i++) for(const key of ['token','pose','hfov','roi']) assert.deepEqual(saved.form.views[i][key],form.views[i][key]);
    assert.deepEqual(errors,[]);
    fs.writeFileSync(path.join(out,'ui-check.json'),JSON.stringify({views:2,errors,tests:count,roi:mono.form.views[0].roi},null,2));
    console.log('Browser OK',out);
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
