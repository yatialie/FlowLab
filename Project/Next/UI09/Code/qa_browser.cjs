// Run via qa.py only. A fresh persistent profile belongs to this single QA invocation.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_CORE || 'playwright-core');
const out = fs.realpathSync(process.argv[2]);
const origin = process.argv[3] || '';
const base = path.resolve(__dirname,'../../../../Results/UI09/Test/QA');
assert.equal(path.dirname(out).toLowerCase(), base.toLowerCase());
assert.equal(path.join(out,'Workflow'), process.env.FLOWLAB_WORKFLOW_DIR);
assert(!origin || /^http:\/\/127\.0\.0\.1:\d+$/.test(origin));
assert(!fs.existsSync(path.join(out,'browser.json')));
const sizes = [[960,640],[1280,768],[1540,930]];
const checks = [], errors = [], blocked = [];
const prefix = 'QA-Web-'+path.basename(out);
const owned = new Set();
const selector = (cmd,id) => '[data-do="'+cmd+'"]'+(id?'[data-key="'+id+'"]':'');
async function test(name, fn) {
  try { checks.push({check:name,state:'ok',details:await fn()}); }
  catch(e) {
    const state=e.message.startsWith('待测')?'pending':'fail';
    checks.push({check:name,state,details:e.message.slice(0,800)});
    console.log(name,state,e.message.slice(0,800));
  }
}
const shot=(p,name)=>p.screenshot({path:path.join(out,'Screens',name+'.png'),animations:'disabled'});
async function limits(frame) {
  return frame.locator('body').evaluate(el=>{
    const root=el.ownerDocument.documentElement;
    const buttons=[...el.querySelectorAll('header button, #modal[open] button, .fr-buttons button')];
    const cut=buttons.filter(b=>{
      const r=b.getBoundingClientRect();
      return r.width && r.height && (r.left< -1 || r.right>root.clientWidth+1 || r.top< -1 || r.bottom>root.clientHeight+1);
    });
    return {width:root.clientWidth,extra:root.scrollWidth-root.clientWidth,
      outside:cut.map(b=>b.title||b.textContent||b.className)};
  });
}
async function loadBoard(p){
  const dialog=p.locator('#flWorkflowWindow');
  if(!await dialog.isVisible()) await p.locator('#flWorkflow').click();
  const f=p.frameLocator('#flWorkflowFrame');
  await f.locator('#list:not([hidden]),#work:not([hidden])').first().waitFor({timeout:22000});
  if(await f.locator('#work').isVisible()) await f.locator(selector('list')).click();
  await f.locator('#query').fill('');
  await f.locator(selector('clear')).click();
  return f;
}
async function openItem(f,word,key){
  await f.locator('#query').fill(word);
  const button=f.locator('.nameBtn'+selector('open',key));
  if(!await button.count()) await f.locator('#grid tr button.iconBtn[data-do="toggle"]').first().click();
  await button.first().click();
  await f.locator('#work').waitFor();
}
async function saveEdit(p,f){
  const answer=p.waitForResponse(r=>r.url()===origin+'/workflow/api/update' && r.request().method()==='POST');
  await f.locator('#save').click();
  const r=await answer;
  assert.equal(r.status(),200);
  await f.locator('#modal').waitFor({state:'hidden'});
  return r.json();
}
async function state(p){
  const r=await p.request.get(origin+'/workflow/api/state');
  assert.equal(r.status(),200);
  return r.json();
}
const findAction=(s,id)=>s.requirements.flatMap(r=>r.actions).find(a=>a.id===id);
async function inspectGate(p,f,name){
  const before=await state(p);
  await openItem(f,'牙缸','object01-cup-take');
  const info=f.locator('#info');
  assert.equal(await info.locator(selector('accept')).count(),0,'阻塞时仍提供验收通过');
  await info.locator(selector('missing')).click();
  await f.locator('#modal[open]').waitFor();
  const text=await f.locator('#fields').innerText();
  for(const phrase of ['解除卡点','工序','条件未通过'])assert(text.includes(phrase),'缺项说明未列出 '+phrase);
  assert(!await f.locator('#save').isVisible(),'只读缺项对话框仍可保存');
  await shot(p,name+'-missing');
  await f.locator('#modal .modalFoot '+selector('cancel')).click();
  for(const tab of ['jobs','files','history','review']) await f.locator('#tabs '+selector('tab',tab)).click();
  await f.locator(selector('list')).click();
  await f.locator('#query').fill('手电');
  await f.locator(selector('clear')).click();
  const after=await state(p);
  assert.equal(before.revision,after.revision,'只读浏览改变 revision');
  assert.deepEqual(before.requirements,after.requirements,'列表或详情浏览改变了需求内容');
  return {revision:after.revision,missing:text};
}
async function jobRoundTrip(p,f,a,name) {
  const snap=await state(p);
  const job=snap.jobs.find(j=>j.category==='历史作业' && j.mode==='lidar' && j.status==='done' &&
    j.evidence.some(e=>e.kind==='ue' && !e.missing));
  if(!job)throw Error('待测：缺少真实可用的历史 LiDAR 作业');
  await f.locator('#tabs '+selector('tab','jobs')).click();
  await f.locator('#jobText').fill(job.id);
  await f.locator('#jobs '+selector('linkJob',job.id)).click();
  const linked=findAction(await saveEdit(p,f),a.id);
  assert.deepEqual(linked.jobIds,[job.id]);
  assert(linked.evidence.some(e=>e.jobId===job.id) && linked.acceptance!=='已通过');
  await p.reload({waitUntil:'domcontentloaded'});
  f=await loadBoard(p);
  await openItem(f,name,a.id);
  await f.locator('#tabs '+selector('tab','jobs')).click();
  const row=f.locator('#linked');
  assert((await row.innerText()).includes(job.title),'刷新后关联作业标题不符');
  assert(!/已失效|未找到任务/.test(await row.innerText()),'有效作业错误标为失效');
  await shot(p,name+'-linked');
  await row.locator(selector('unlinkJob',job.id)).click();
  const unlinked=findAction(await saveEdit(p,f),a.id);
  assert.equal(unlinked.jobIds.length,0);
  assert(!unlinked.evidence.some(e=>e.jobId===job.id));
  assert(unlinked.version>linked.version && unlinked.history.some(h=>h.snapshot.jobIds.includes(job.id)));
  const end=await state(p);
  assert.deepEqual(end.jobs.find(j=>j.id===job.id),job,'工作台操作改变了旧作业');
  assert.deepEqual(findAction(end,a.id).jobIds,[]);
  return {mode:job.mode,linkedVersion:linked.version,unlinkedVersion:unlinked.version};
}
async function edit(p,f,name){
  await f.locator(selector('create')).click();
  for (const [key,value] of Object.entries({project:prefix,scene:'隔离场景',title:name,actions:'提杯\n转腕'}))
    await f.locator('#editor [name="'+key+'"]').fill(value);
  const s=await saveEdit(p,f);
  const req=s.requirements.find(r=>r.project===prefix && r.title===name);
  assert(req && req.actions.length===2);
  const a=req.actions[0]; owned.add(a.id); owned.add(req.id);
  await f.locator('#query').fill(name);
  const row=f.locator('tr').filter({has:f.locator(selector('rename',req.id))});
  assert.equal((await row.locator('.ratio').textContent()).replace(/\s/g,''),'0/2');
  assert(!/\d\s*%/.test(await row.innerText()),'需求出现虚构百分比');
  await row.locator(selector('rename',req.id)).click();
  await f.locator('#editor [name=title]').fill(name+' 改');
  await saveEdit(p,f);
  await openItem(f,name,a.id);
  await f.locator(selector('action')).click();
  await f.locator('#editor [name=owner]').fill('独立 QA');
  await f.locator('#editor [name=stage]').selectOption('solve');
  await f.locator('#editor [name=blocker]').fill('素材待核');
  await shot(p,name+'-edit');
  await saveEdit(p,f);
  await f.locator('#tabs '+selector('tab','history')).click();
  await f.locator('#panel '+selector('preview')).first().click();
  assert.match(await f.locator('#heading').innerText(),/只读/);
  await f.locator('#heading '+selector('latest')).click();
  await p.reload({waitUntil:'domcontentloaded'});
  f=await loadBoard(p);
  await f.locator('#query').fill(name+' 改');
  await f.locator('.nameBtn').first().waitFor();
  assert.match(await f.locator('#grid').innerText(),/素材待核/);
  if(name==='1540x930'){
    await openItem(f,name,a.id);
    await test(name+' 真实作业关联、重载和解绑',()=>jobRoundTrip(p,f,a,name));
  }
  return '新建、多动作、改名、工序、卡点、只读历史、整页重载';
}
async function player(p,f,key,term,frame,name) {
  await openItem(f,term,key);
  await f.locator('#tabs '+selector('tab','review')).click();
  const viewer=f.locator('#viewer');
  const input=viewer.locator('.fr-position input');
  await input.waitFor();
  const tracks=viewer.locator('.fr-grid video');
  const canvas=viewer.locator('canvas.fr-skeleton');
  if (await tracks.count()<2 || !await canvas.count()) throw Error('待测：当前组原片、AHP 骨骼或 UE 证据不全');
  const wait=async(fn,why)=>{
    for (let i=0;i<100;i++) { if (await fn()) return; await p.waitForTimeout(110); }
    throw Error(why);
  };
  await wait(()=>tracks.evaluateAll(vs=>vs.length>=2 && vs.every(v=>v.readyState>=2 && !v.error)),'视频未就绪');
  await wait(async()=>/骨骼/.test(await canvas.first().getAttribute('aria-label')||''),'AHP 默认未定位到有手区间');
  const initial=Number(await input.inputValue());
  await shot(p,name+'-initial');
  await viewer.locator('.fr-first').click();
  assert.equal(Number(await input.inputValue()),0,'回到首帧失败');
  const seek=async i=>{ await input.fill(String(i));await input.press('Tab'); };
  await seek(frame);
  const fps=term==='牙缸'?30:60;
  await wait(()=>tracks.evaluateAll((vs,t)=>vs.every(v=>!v.seeking && Math.abs(v.currentTime-t)<.025),frame/fps),
             '视频定位超过容差');
  await wait(async()=>/骨骼/.test(await canvas.first().getAttribute('aria-label')||''),'有解帧骨骼没有绘制');
  const times=await tracks.evaluateAll(vs=>vs.map(v=>v.currentTime));
  assert(Math.max(...times)-Math.min(...times)<=1/fps,'暂停帧不同步');
  await shot(p,name+'-player');
  const layout=await limits(f);
  await viewer.locator('.fr-next').click();
  assert.equal(Number(await input.inputValue()),frame+1);
  await viewer.locator('.fr-play').click();
  await wait(async()=>Number(await input.inputValue())>frame+2,'播放未推进');
  await viewer.locator('.fr-play').click();
  const marks=viewer.locator('.fr-marks button');
  if(await marks.count()) {
    const target=(await marks.first().getAttribute('aria-label')||'').match(/^F(\d+)/);
    await marks.first().click();
    if(target) assert.equal(Number(await input.inputValue()),Number(target[1]));
  }
  let issue79;
  if(term==='牙缸') {
    const issue=viewer.locator('.fr-issue[data-frame="79"]').first();
    const expected=await issue.getAttribute('data-group');
    await issue.click();
    await wait(async()=>Number(await input.inputValue())===79 &&
      await issue.getAttribute('aria-pressed')==='true','F79 问题点未命中');
    await wait(()=>tracks.evaluateAll(vs=>vs.length>0 && vs.every(v=>v.readyState>=2 && !v.seeking &&
              Math.abs(v.currentTime-79/30)<1/30)),'F79 参考组未加载或媒体未同步');
    const selected=await viewer.locator('.fr-choose').inputValue();
    if(expected)assert.equal(selected,expected);
    issue79={group:selected,times:await tracks.evaluateAll(vs=>vs.map(v=>v.currentTime)),
             note:await viewer.locator('.fr-note').textContent()};
    assert(issue79.note && /悬空/.test(issue79.note),'F79 缺少问题说明');
    await shot(p,name+'-F79');
    await viewer.locator('.fr-note').scrollIntoViewIfNeeded();
    await shot(p,name+'-F79-note');
  }
  await f.locator('#tabs '+selector('tab','files')).click();
  assert(await f.locator('#panel a[href^="/workflow/files/"]').count()>=3,'产物链接不足');
  await f.locator(selector('list')).click();
  assert(layout.extra<=1 && !layout.outside.length,JSON.stringify(layout));
  return {times,layout,initial,issue79};
}
async function reference(p,f,name){
  await openItem(f,'morning-01-01','morning-01-01');
  const player=f.locator('#viewer');
  const v=player.locator('video').first();
  await v.waitFor();
  await v.evaluate(video=>video.readyState>=2 ? true : new Promise((ok,fail)=>{
    video.addEventListener('loadeddata',()=>ok(true),{once:true});
    video.addEventListener('error',()=>fail(Error('参考视频失败')),{once:true});
    setTimeout(()=>fail(Error('参考视频等待超时')),9000);
  }));
  const index=player.locator('.fr-position input');
  assert.equal(Number(await index.inputValue()),0,'普通场次参考应从 F0 开始');
  const info=await f.locator('#info').innerText();
  assert(/黑[屏场].*3\s*秒/.test(info) && info.includes('无声'),'第一场没有明确注明开场黑场与无声');
  assert.equal(await f.locator('#info '+selector('accept')).count(),0,'只有参考片时不应展示通过入口');
  await shot(p,name+'-reference');
  await player.locator('.fr-play').click();
  await p.waitForTimeout(500);
  assert(Number(await index.inputValue())>0,'场次参考未推进');
  await player.locator('.fr-play').click();
  await index.fill('100');
  await index.press('Tab');
  await p.waitForTimeout(300);
  assert(Math.abs(await v.evaluate(x=>x.currentTime)-100/60)<1/60,'场次参考帧定位失败');
  assert.match(await player.locator('.fr-message').innerText(),/不计入/);
  await shot(p,name+'-reference-F100');
  await index.fill('210');
  await index.press('Tab');
  await p.waitForTimeout(320);
  assert(Math.abs(await v.evaluate(x=>x.currentTime)-210/60)<1/60);
  await shot(p,name+'-reference-F210');
  await f.locator(selector('list')).click();
  return '参考片从 F0 起播';
}
async function desktop(ctx,width,height) {
  const name=width+'x'+height;
  const p=await ctx.newPage();
  await p.setViewportSize({width,height});
  p.setDefaultTimeout(7000);
  p.on('pageerror',e=>errors.push({name,error:e.message.slice(0,300)}));
  try {
    await p.goto(origin+'/',{waitUntil:'domcontentloaded'});
    if(await p.locator('#flWorkflowWindow').isVisible())
      await p.frameLocator('#flWorkflowFrame').locator(selector('close')).click();
    await test(name+' 原桌面', async()=>{
      await p.locator('#flBody').click();
      await p.locator('#bodyImport').waitFor();
      for(const el of ['#historyList','#historyRefresh','#menuFbx','#fileInput','#flWorkflow'])
        assert.equal(await p.locator(el).count(),1,el);
      const [chooser]=await Promise.all([p.waitForEvent('filechooser'),p.locator('#bodyImport').click()]);
      assert.equal(await chooser.element().getAttribute('id'),'bodyModelFile');
      const [history]=await Promise.all([p.waitForResponse(r=>r.url().startsWith(origin+'/api/jobs?')),
        p.locator('#historyRefresh').click()]);
      assert.equal(history.status(),200,'全身历史刷新失败');
      await shot(p,name+'-body');
      for (const el of ['#flHands','#flLidar']) {
        await p.locator(el).click();
        assert.equal(await p.locator(el).getAttribute('aria-pressed'),'true');
        for (const key of ['#hStart','#hRuns','#hExport','#fbStart']) assert(await p.locator(key).count(),key);
        await shot(p,name+'-'+el.slice(3));
      }
      return '角色文件选择器、全身历史刷新、手部与 LiDAR，未上传或识别';
    });
    await test(name+' 总览与返回',async()=>{
      const f=await loadBoard(p);
      await f.locator('#grid tbody tr').first().waitFor();
      assert.match(await f.locator('#range').innerText(),/45\s*项需求.*79\s*个动作/);
      await shot(p,name+'-overview');
      const layout=await limits(f);
      const prior=await p.locator('#flLidar').getAttribute('aria-pressed');
      await f.locator(selector('close')).click();
      await p.locator('#flWorkflowWindow').waitFor({state:'hidden'});
      assert.equal(await p.locator('#flLidar').getAttribute('aria-pressed'),prior);
      assert(layout.extra<=1 && !layout.outside.length,JSON.stringify(layout));
      return layout;
    });
    await test(name+' 牙缸审片',async()=>player(p,await loadBoard(p),'object01-cup-take','牙缸',56,name));
    await test(name+' 查看缺项和只读操作',async()=>inspectGate(p,await loadBoard(p),name));
    if(width===1540) {
      await test(name+' 手电审片',async()=>player(p,await loadBoard(p),'object01-torch-focus','手电',59,name+'-torch'));
      await test(name+' 场次参考',async()=>reference(p,await loadBoard(p),name));
      await test(name+' 旧手部历史与导出',async()=>{
        const f=await loadBoard(p);
        await f.locator(selector('close')).click();
        await p.locator('#flHands').click();
        const old=p.locator('#hRuns .run').filter({has:p.locator('.done')});
        await old.first().waitFor();
        const count=await old.count();
        await old.first().click();
        await p.locator('#hExport:enabled').click();
        await p.locator('#hSave[open] #hLinks a').first().waitFor();
        const links=await p.locator('#hLinks a').count();
        await shot(p,name+'-history-export');
        await p.locator('#hSave form button').click();
        return {count,links};
      });
    }
    await shot(p,name+'-end');
  } finally {
    if(checks.some(c=>c.state!=='ok' && c.check.startsWith(name))) await shot(p,name+'-review').catch(()=>{});
    await p.close();
  }
}
(async()=>{
  let ctx;
  try {
    ctx=await chromium.launchPersistentContext(path.join(out,'Chrome'),{
      executablePath:process.env.CHROME_PATH,headless:true,acceptDownloads:false,serviceWorkers:'block',
      locale:'zh-CN',args:['--disable-background-networking','--disable-sync','--disable-component-update',
        '--disable-gpu','--disable-accelerated-video-decode','--disable-breakpad','--no-first-run',
        '--use-angle=swiftshader','--enable-unsafe-swiftshader','--mute-audio']});
    await ctx.route('**/*',route=>{
      const req=route.request(),u=new URL(req.url());
      if(['data:','blob:','about:'].includes(u.protocol)) return route.continue();
      if(origin && u.origin===origin){
        if(['GET','HEAD','OPTIONS'].includes(req.method()))return route.continue();
        if(req.method()==='POST' && u.pathname==='/workflow/api/update'){
          const x=req.postDataJSON();
          if((x.op==='createRequirement' && x.project===prefix) ||
             (x.op==='updateRequirement' && owned.has(x.requirementId)) ||
             (['updateAction','linkJob','unlinkJob'].includes(x.op) && owned.has(x.actionId))) return route.continue();
        }
      }
      blocked.push({method:req.method(),path:u.origin===origin?u.pathname:'非本机来源'});
      return route.abort();
    });
    for(const [width,height] of sizes) {
      if(!origin){
        await test('Chrome 自检 '+width+'x'+height,async()=>{
          const p=await ctx.newPage();
          try {
            await p.setViewportSize({width,height});
            await p.setContent('<!doctype html><meta charset="utf-8"><h1>UI09 · 浏览器环境自检</h1><p>测试窗口 '+width+' × '+height+'。尚未打开工作台。</p>');
            const size=await p.evaluate(()=>[innerWidth,innerHeight]);
            assert.deepEqual(size,[width,height]);
            await shot(p,'preflight-'+width+'x'+height);
            return size;
          } finally {await p.close();}
        });
      } else await test(width+'x'+height+' 浏览器场景',()=>desktop(ctx,width,height));
    }
    if(origin) for(const [width,height] of sizes) await test(width+'x'+height+' 编辑刷新',async()=>{
      const p=await ctx.newPage();
      p.setDefaultTimeout(9000);
      try {
        await p.setViewportSize({width,height});
        await p.goto(origin+'/',{waitUntil:'domcontentloaded'});
        return await edit(p,await loadBoard(p),width+'x'+height);
      } finally {await p.close();}
    });
    if(errors.length) checks.push({check:'浏览器运行错误',state:'fail',details:errors});
    if(blocked.length) checks.push({check:'隔离边界拦截请求',state:'fail',details:blocked});
  } catch(e) {console.error(e.stack);process.exitCode=1;}
  finally {
    if(ctx)await ctx.close();
    fs.writeFileSync(path.join(out,'browser.json'),JSON.stringify({product:!!origin,checks,blocked,errors},null,2),{flag:'wx'});
  }
})();
