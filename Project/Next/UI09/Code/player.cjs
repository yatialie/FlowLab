// Real UI09 Flask media routes, a new empty board directory and a headless browser.
const fs = require('node:fs');
const path = require('node:path');
const {spawn} = require('node:child_process');
const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_CORE || 'playwright-core');
const root = path.resolve(__dirname,'../../../..');
const base = path.join(root,'Results/UI09/Test/Player');
fs.mkdirSync(base,{recursive:true});
const out = fs.mkdtempSync(path.join(base,'review-'));
console.log('Evidence',out);
const server = spawn(path.join(root,'FlowHMR/runtime/python.exe'),['-B','-u','-c',`
from flask import Flask
from werkzeug.serving import make_server
import sys
sys.path.insert(0, 'Tools/Desktop')
import UI09
app = Flask(__name__)
UI09.install(app)
@app.get('/test-viewer')
def test_viewer():
    return """<!doctype html><meta charset=utf-8><style>body{background:#0f1418;margin:12px}#stage{max-width:100%}</style>
        <link rel=stylesheet href=/workflow/player.css>
        <script src=/workflow/player.js></script><main id=stage></main>"""
service=make_server('127.0.0.1',0,app,threaded=True)
print("PORT",service.server_port)
service.serve_forever()
`],{cwd:root,env:{...process.env,FLOWLAB_WORKFLOW_DIR:out,PYTHONDONTWRITEBYTECODE:'1'},
    stdio:['ignore','pipe','pipe'],windowsHide:true});
const evidence = {checks:[],errors:[],writes:[]};
server.stderr.on('data',data=>fs.appendFileSync(path.join(out,'http.log'),data));
function startup() {
  return new Promise((resolve,reject)=>{
    const deadline = setTimeout(()=>reject(Error('No service')),25000);
    server.once('exit',code=>{clearTimeout(deadline);reject(Error('Service stopped '+code));});
    let line = '';
    server.stdout.on('data',buf=>{
      line+=buf;
      const m=line.match(/PORT (\d+)\s/);
      if (m) {clearTimeout(deadline);resolve('http://127.0.0.1:'+m[1]);}
    });
  });
}
const passed = s => {evidence.checks.push(s);console.log('OK',s)};
(async()=>{
  let browser, p;
  try {
    const uri = await startup();
    browser = await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH ||
      'C:/Program Files/Google/Chrome/Application/chrome.exe',
      args:['--disable-background-networking','--disable-sync','--disable-gpu']});
    p = await browser.newPage({viewport:{width:950,height:760}});
    p.setDefaultTimeout(13000);
    p.on('pageerror',e=>evidence.errors.push(e.message));
    p.on('request',r=>{if (!['GET','HEAD'].includes(r.method())) evidence.writes.push(r.url());});
    const snapshot = file => p.screenshot({path:path.join(out,file+'.png'),fullPage:true});
    const group = key => p.locator('.fr-choose').selectOption(key);
    const ready = async n => {
      await p.waitForFunction(count=>{
        const videos=[...document.querySelectorAll('.flr9 video')];
        return !document.querySelector('.fr-play').disabled && videos.length===count &&
          videos.every(v=>v.readyState>=2 && !v.seeking);
      },n);
    };
    const seek = async frame=>{
      const input=p.locator('.fr-position input');
      await input.fill(String(frame));
      await input.press('Enter');
      await input.blur();
    };
    const status=()=>p.evaluate(()=>({
      frame:+document.querySelector('.fr-position input').value,
      max:+document.querySelector('.fr-position input').max,
      group:document.querySelector('.fr-choose').value,
      fps:document.querySelector('.fr-rate').textContent,
      media:[...document.querySelectorAll('.flr9 video')].map(v=>({t:v.currentTime,paused:v.paused,speed:v.playbackRate})),
      hands:document.querySelector('.fr-skeleton')?.getAttribute('aria-label'),
      message:document.querySelector('.fr-message').textContent
    }));
    const aligned=async (frame,fps,n)=>{
      await ready(n);
      const s=await status();
      assert.equal(s.frame,frame);
      // At the last frame Chromium may settle the clock on duration.
      assert.ok(s.media.every(item=>Math.min(s.max,Math.floor(item.t*fps))===frame && item.paused),JSON.stringify(s));
      assert.ok(s.fps.includes(String(fps)));
    };
    await p.goto(uri+'/test-viewer');
    const meta=await p.evaluate(async()=>{
      const state=await (await fetch('/workflow/api/state')).json();
      const actions=state.requirements.flatMap(x=>x.actions);
      window.cup=actions.find(x=>x.id==='object01-cup-take');
      window.torch=actions.find(x=>x.id==='object01-torch-focus');
      window.morning=actions.find(x=>x.id!=='object01-cup-take' &&
        x.evidence.some(e=>e.group?.startsWith('morning-')&&!e.missing));
      window.body=state.jobs.find(job=>job.id==='game01-r01-B01');
      window.delayed=state.jobs.find(job=>job.id==='game01-r01-B07');
      window.showAction=a=>window.release=window.FlowReview.mount(document.querySelector('#stage'),a);
      if (cup) window.showAction(cup);
      return {cup:cup?.id,torch:torch?.id,morning:window.morning?.id,body:window.body?.id,
        delayed:window.delayed?.id,warnings:state.warning};
    });
    evidence.catalog=meta;
    assert.ok(meta.cup && meta.torch, JSON.stringify(meta));
    await aligned(58,30,2);
    assert.equal((await status()).group,'S1-A');
    await snapshot('opening');
    assert.match((await status()).hands,/右手/);
    await p.locator('.fr-first').click();
    await aligned(0,30,2);
    assert.equal((await status()).max,173);
    assert.match((await status()).hands,/无手部/);
    passed('A 主视角、AHP1 和 UE 同屏，缺失帧标记');
    await p.locator('.fr-issue[data-frame="44"]').first().click();
    await aligned(44,30,2);
    assert.match((await status()).hands,/右手/);
    await snapshot('A44');
    await p.locator('.fr-next').click();
    await aligned(45,30,2);
    await p.locator('.fr-prev').click();
    await aligned(44,30,2);
    await p.locator('.fr-issue[data-frame="48"]').first().click();
    await aligned(48,30,2);assert.equal((await status()).group,'S1-B');
    passed('切换机位、问题帧定位和逐帧准确');
    await group('S2-Normal');await ready(2);await seek(58);await aligned(58,30,2);
    await snapshot('S2-58');
    await p.getByRole('button',{name:'对照成片',exact:true}).click();
    await aligned(58,30,1);
    await p.locator('.fr-speed').selectOption('0.5');
    await p.locator('.fr-play').click();
    await p.waitForFunction(()=>+document.querySelector('.fr-position input').value>=62);
    assert.equal((await status()).media[0].speed,.5);
    await p.locator('.fr-play').click();
    await ready(1);
    passed('S2 进度延续、成片、半速和暂停');
    await group('S2-BC');await ready(3);await seek(53);await aligned(53,30,3);
    await p.locator('.fr-speed').selectOption('1');
    await p.locator('.fr-play').click();
    await p.waitForFunction(()=>+document.querySelector('.fr-position input').value>=65);
    const times=(await status()).media.map(v=>v.t);
    evidence.driftMs=1000*(Math.max(...times)-Math.min(...times));
    assert.ok(evidence.driftMs<100,'Drift '+evidence.driftMs);
    await p.evaluate(()=>document.querySelector('#stage').hidden=true);
    await p.waitForFunction(()=>[...document.querySelectorAll('video')].every(v=>v.paused));
    await p.evaluate(()=>document.querySelector('#stage').hidden=false);
    await ready(3);
    await seek(58);await aligned(58,30,3);
    passed('BC 双路原片、骨骼和 UE 四栏同步，隐藏暂停');
    await snapshot('BC58');
    for (const w of [736,520,360,320]) {
      await p.setViewportSize({width:w,height:880});
      const overflow=await p.evaluate(()=>[...document.querySelectorAll('html,.flr9,.fr-head,.fr-buttons,.fr-grid,.fr-issues')].filter(el=>el.scrollWidth>el.clientWidth+2).map(el=>el.className||'html'));
      assert.deepEqual(overflow,[],w+'px layout');
      if (w===360) await snapshot('mobile');
    }
    passed('320 至 950 像素宽度检查');
    await p.setViewportSize({width:950,height:760});
    await p.evaluate(()=>{window.old=[...document.querySelectorAll('video')];window.showAction(torch);});
    await ready(2);assert.match((await status()).hands,/右手/);
    await snapshot('torch');
    await seek(179);await aligned(179,60,2);
    assert.ok(await p.evaluate(()=>window.old.every(v=>v.paused && !v.hasAttribute('src'))));
    await p.locator('.fr-next').click();await aligned(179,60,2);
    await p.getByRole('button',{name:'骨骼',exact:true}).click();await ready(0);
    await p.locator('.fr-play').click();
    await p.waitForFunction(()=>+document.querySelector('.fr-position input').value<100);
    passed('60 Hz 手电、末帧边界、骨骼单播及跨动作清理');
    if (meta.morning) {
      await p.evaluate(()=>window.showAction(window.morning));
      await aligned(0,60,1);await seek(15);await aligned(15,60,1);
      assert.match((await status()).message,/原有 UE 试玩参考/);
      await snapshot('morning');passed('原有 UE 试玩参考 60 Hz 独立定位');
    }
    if (meta.body && meta.delayed) {
      await p.evaluate(()=>window.showAction(window.body));
      await ready(2);await seek(32);await aligned(32,30,2);
      assert.match((await status()).hands,/全身/);
      await snapshot('body');
      await p.evaluate(()=>window.showAction(window.delayed));
      await ready(1);
      assert.equal(await p.locator('.fr-skeleton').count(),0);
      assert.equal(await p.locator('.fr-view[aria-pressed=true]').textContent(),'对照成片');
      passed('Game01 B01 视频还原全身回读，B07 错位片段只显示合成对照');
    }
    await p.evaluate(()=>{
      const old=cup.evidence.find(e=>e.kind==='source');
      window.showAction({...cup,version:2,issues:[{title:'无定位信息'}],evidence:[
        {...old,missing:true},{...old,kind:'ue',url:'javascript:alert(1)'},
        {...old,title:'<img src=x onerror=alert(1)>',kind:'skeleton',format:'ahp'}
      ]});
    });
    await p.waitForFunction(()=>document.querySelector('.fr-message').textContent.includes('格式'));
    assert.equal(await p.locator('.fr-files a').count(),1);
    assert.equal(await p.locator('.flr9 img').count(),0);
    await p.evaluate(()=>window.showAction({issues:[{title:'无资料',frame:14,group:'empty'}]}));
    await p.locator('.fr-issue').click();
    assert.ok(await p.locator('.fr-empty').isVisible());
    await p.evaluate(()=>{
      for(let k=0;k<5;k++)window.showAction(k%2?cup:torch);
      window.release();window.release();
    });
    assert.equal(await p.locator('.flr9').count(),0);
    passed('文件缺失、错误骨骼、无证据、同源限制及连续销毁');
    assert.deepEqual(evidence.errors,[]);
    assert.deepEqual(evidence.writes,[]);
  } catch (e) {
    evidence.failure=e.stack;
    if (p) await p.screenshot({path:path.join(out,'failure.png'),fullPage:true}).catch(()=>{});
    throw e;
  } finally {
    if(browser) await browser.close();
    server.kill();
    fs.writeFileSync(path.join(out,'result.json'),JSON.stringify(evidence,null,2));
  }
})().catch(e=>{console.error(e);process.exitCode=1});
