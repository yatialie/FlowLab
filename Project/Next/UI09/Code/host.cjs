// Isolated 01 backend, temporary browser storage. Never start recognition, UE or a package build.
const fs = require('node:fs');
const path = require('node:path');
const net = require('node:net');
const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const {chromium} = require(process.env.PLAYWRIGHT_CORE || 'playwright-core');
const root = path.resolve(__dirname, '../../../..');
const live = process.argv.includes('--live');
const dir = path.join(root, live ? 'Results/UI09/Acceptance' : 'Results/UI09/Test/Host');
fs.mkdirSync(dir,{recursive:true});
const out = fs.mkdtempSync(path.join(dir,'check-'));
const host = '127.0.0.1';
const port = Number(live ? fs.readFileSync(path.join(root,'FlowHMR/.cache/flowlab-port.txt'),'ascii').trim() :
  process.env.FLOWLAB_HOST_TEST_PORT || 60749);
const url = 'http://'+host+':'+port;
const legacy = process.argv.includes('--public');
const smoke = process.argv.includes('--smoke');
const stats = {port,live,legacy,smoke,checks:[],failures:[],writes:[]};
const wait = t => new Promise(r=>setTimeout(r,t));
const ok = name => {console.log('OK',name);stats.checks.push(name)};
let app,browser,log;
async function service(){
  if(!live){
    await new Promise((resolve,reject)=>{
      const socket=net.createServer();
      socket.once('error',reject);
      socket.listen(port,host,()=>socket.close(resolve));
    });
    log=fs.openSync(path.join(out,'backend.log'),'wx');
    const cwd=path.join(root,'FlowHMR');
    const env={...process.env,FLOWLAB_BODY:'Lab52',FLOWLAB_DESKTOP:'1',FLOWLAB_UI:'1',
      FLOWLAB_PUBLIC:legacy?'1':'0',FLOWLAB_WORKFLOW_DIR:path.join(out,'state'),
      PYTHONPATH:path.join(root,'Tools/Desktop'),PYTHONUTF8:'1',PYTHONDONTWRITEBYTECODE:'1',
      CUDA_VISIBLE_DEVICES:'-1'};
    app=spawn(path.join(cwd,'runtime/python.exe'),['-B','-u','app.py','--host',host,'--port',String(port),
      '--device','cpu','--work_dir',path.join(out,'body'),'--sam-chunk-default','24'],
      {env,cwd,stdio:['ignore',log,log],windowsHide:true});
  }
  for(let i=0;i<160;i++){
    if(app && app.exitCode!==null)throw Error('backend exited '+app.exitCode);
    try{const r=await fetch(url+'/hands/version',{signal:AbortSignal.timeout(1000)});
        if(r.ok){const data=await r.json();if(data.paired){stats.version=data.version;ok('01 启动');return;}}}catch{}
    await wait(300);
  }
  throw Error('01 service unavailable');
}
async function run(){
  console.log(out);
  await service();
  const rootText=await (await fetch(url+'/')).text();
  assert.equal(rootText.split('/workflow/host.js').length-1,legacy?0:1);
  if(legacy){
    assert.equal((await fetch(url+'/workflow/')).status,404);
    ok('FLOWLAB_PUBLIC 不启用 UI09');return;
  }
  const state=await (await fetch(url+'/workflow/api/state')).json();
  assert.ok(Array.isArray(state.requirements),JSON.stringify(state).slice(0,200));
  const js=await fetch(url+'/workflow/host.js');
  assert.equal(js.status,200);ok('宿主脚本和工作台服务已注册');
  browser=await chromium.launchPersistentContext(path.join(out,'browser'),{
    executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',
    headless:true,args:['--disable-background-networking','--disable-sync','--disable-gpu','--enable-unsafe-swiftshader'],
    viewport:{width:1560,height:940}});
  const page=browser.pages()[0]||await browser.newPage();
  page.setDefaultTimeout(13000);
  page.on('pageerror',e=>stats.failures.push(e.message));
  page.on('request',r=>{if(!['GET','HEAD'].includes(r.method()))stats.writes.push(r.url())});
  await page.route('**/*',r=>{
    const req=r.request();
    if(req.method()!=='GET'&&req.method()!=='HEAD')return r.abort();
    return r.continue();
  });
  const shot=name=>page.screenshot({path:path.join(out,name+'.png')});
  const shown=async s=>page.locator(s).waitFor({state:'visible'});
  const mode=async id=>page.locator('#'+id+'[aria-pressed=true]').waitFor({state:'visible'});
  const act=async s=>page.locator(s).click();
  await page.goto(url+'/',{waitUntil:'domcontentloaded'});
  for(const id of ['flWorkflow','flBody','flHands','flLidar','bodyImport','fbStart','fbTasks'])await shown('#'+id);
  // The library is intentionally hidden unless the native file picker is available.
  assert.equal(await page.locator('#bodyLibrary').count(),1);
  assert.equal(await page.locator('#flWorkflowFrame').count(),0);
  await mode('flBody');ok('初开保留原全身动捕及角色、UE 入口');
  if(live){
    await page.setViewportSize({width:1830,height:1040});
    await page.evaluate(()=>document.fonts.ready);
    await wait(1000);
    await shot('01-Desktop');
    await act('#flWorkflow');
    const frame=await (await page.waitForSelector('#flWorkflowFrame')).contentFrame();
    page.setDefaultTimeout(20000);
    await frame.waitForSelector('#sync.ok');
    await frame.evaluate(()=>document.fonts.ready);
    const data=await (await fetch(url+'/workflow/api/state')).json();
    stats.requirements=data.requirements.length;
    stats.actions=data.requirements.flatMap(r=>r.actions).length;
    stats.jobs=data.jobs.length;
    stats.revision=data.revision;
    await shot('02-Board');
    const toggle=async key=>{
      const button=frame.locator('[data-do="toggle"][aria-expanded][data-key="'+key+'"]');
      if(await button.getAttribute('aria-expanded')!=='true')await button.click();
    };
    const open=async id=>frame.locator('button[data-do="open"][data-key="'+id+'"]').first().click();
    const panel=frame.locator('#viewer');
    const ready=async count=>frame.waitForFunction(n=>{
      const controls=document.querySelector('#viewer .fr-play');
      const movies=[...document.querySelectorAll('#viewer video')];
      return controls&&!controls.disabled&&movies.length===n&&movies.every(v=>v.readyState>=2&&!v.seeking&&v.videoWidth>0);
    },count);
    const seek=async f=>{
      const input=panel.locator('.fr-position input');
      await input.fill(String(f));await input.press('Enter');await input.blur();
    };
    const settled=async (f,n,rate,group)=>{
      await ready(n);
      await frame.waitForFunction(([f,hz])=>Number(document.querySelector('#viewer .fr-position input').value)===f&&
        [...document.querySelectorAll('#viewer video')].every(v=>v.paused&&!v.seeking&&Math.floor(v.currentTime*hz)===f),[f,rate]);
      await wait(320);
      const info=await panel.evaluate(p=>({frame:+p.querySelector('.fr-position input').value,
        group:p.querySelector('.fr-choose').value,t:p.querySelector('.fr-time').textContent,
        videos:[...p.querySelectorAll('video')].map(v=>[v.currentTime,v.videoWidth,v.videoHeight]),
        bones:p.querySelector('.fr-skeleton')?.getAttribute('aria-label')||''}));
      if(group)assert.equal(info.group,group);
      (stats.playback ||= []).push(info);
    };
    await toggle('object01-cup');
    await frame.locator('[data-do="open"][data-key="object01-cup-take"]').first().waitFor();
    await shot('03-Scene08');
    await open('object01-cup-take');
    await panel.locator('.fr-choose').selectOption('S2-BC');
    await ready(3);await seek(58);await settled(58,3,30,'S2-BC');
    assert.ok(stats.playback[0].bones);await shot('04-Cup58');
    ok('第 08 场牙缸双机、骨骼和独立 UE 同帧 F58');
    await panel.locator('.fr-issue[data-frame="79"]').first().click();
    await settled(79,3,30,'S2-BC');await shot('05-Cup79');
    ok('从问题点跳转至 F79，保留手部丢失与悬空失败段');
    await frame.locator('[data-do="list"]').first().click();
    await frame.locator('#query').fill('花卷');
    await toggle('morning-40');await toggle('morning-41');
    await shot('06-BunScenes');await open('morning-40-03');
    await ready(1);
    const maxFrame=Number(await panel.locator('.fr-position input').getAttribute('max'));
    const midpoint=Math.floor(maxFrame/2);
    await seek(midpoint);await settled(midpoint,1,60);
    await shot('07-Bun40');
    ok('第 40、41 场可筛选，双人承托旧版试玩参考可播放和定位');
    await frame.locator('[data-do="close"]').first().click();
    await page.locator('#flWorkflowWindow').waitFor({state:'hidden'});
    await mode('flBody');
    const after=await (await fetch(url+'/workflow/api/state')).json();
    stats.finalRevision=after.revision;
    assert.equal(after.revision,data.revision);assert.deepEqual(stats.writes,[]);
    assert.deepEqual(stats.failures,[]);
    ok('只读返回原编辑器，工作台版本未变');
    return;
  }
  for(const width of [1560,1280,1180,1080,1000,960,820]){
    await page.setViewportSize({width,height:width>1180?940:720});
    await wait(100);
    const issue=await page.evaluate(()=>{
      let rects=[...document.querySelectorAll('.brand button:not(.hidden),.brand .logo,.brand summary,.topbar-actions > *')].map(el=>[el.id||el.tagName,el.getBoundingClientRect()]).filter(([_,b])=>b.width>0&&b.height>0);
      let errors=rects.filter(([_,b])=>b.left<0||b.right>innerWidth+1).map(([id])=>id);
      for(let [i,[a,x]] of rects.entries())for(let [b,y] of rects.slice(i+1)){
        if(Math.min(x.right,y.right)-Math.max(x.left,y.left)>2&&Math.min(x.bottom,y.bottom)-Math.max(x.top,y.top)>2)errors.push([a,b]);
      }
      return errors;
    });
    if([1560,960,1180].includes(width)||issue.length)await shot('host-'+width);
    assert.deepEqual(issue,[],String(width)+' '+JSON.stringify(issue));
  }
  ok('820–1560 顶部按钮无越界和重叠');
  await page.setViewportSize({width:1450,height:920});
  await act('#flHands');await mode('flHands');await shown('#hHistory');await shown('#hExport');
  await act('#flLidar');await mode('flLidar');await shown('#hPairBox');
  await act('#flBody');await mode('flBody');ok('手部、LiDAR、历史、导出与全身切换');
  if(smoke)return;
  await act('#flHands');await mode('flHands');
  const sample=path.join(root,'Hands/AutoHands8/Tests/Outlast-Smoke.mp4');
  await page.locator('#fileInput').setInputFiles(sample);
  await page.waitForFunction(()=>hName.textContent==='Outlast-Smoke.mp4' && hSourceVideo.readyState>=2);
  const retained=await page.locator('#hSourceVideo').evaluate(el=>el.currentSrc);
  assert.ok(retained.startsWith('blob:'));
  await act('#h_btnPlay');
  await page.waitForFunction(()=>!h_iconPause.classList.contains('hidden'));
  await act('#flWorkflow');
  const board=page.frameLocator('#flWorkflowFrame');
  await board.locator('#query').waitFor();
  assert.ok(await board.locator('header .logo').evaluate(el=>el.getBoundingClientRect().width<100));
  await shot('board');
  const post=async data=>board.locator('body').evaluate((_,d)=>parent.postMessage(d,location.origin),data);
  const close=async()=>page.locator('#flWorkflowWindow').waitFor({state:'hidden'});
  await page.evaluate(()=>window.postMessage({type:'flowlab:close'},location.origin));
  await post({type:'flowlab:mode',mode:'constructor'});
  await wait(150);assert.equal(await page.locator('dialog#flWorkflowWindow:modal').count(),1);
  ok('拒绝宿主伪造消息和未知模式');
  const query=board.locator('#query');
  await page.waitForFunction(()=>h_iconPause.classList.contains('hidden')&&hSourceVideo.paused);
  const term=state.requirements[0]?.title?.slice(0,2)||'测试';
  await query.fill(term);
  await board.locator('[data-do="close"]').first().click();
  await close();await mode('flHands');
  assert.equal(await page.locator('#hSourceVideo').evaluate(el=>el.currentSrc),retained);
  await page.keyboard.press('Space');
  await page.waitForFunction(()=>!h_iconPause.classList.contains('hidden'));
  await page.keyboard.press('Space');
  await page.waitForFunction(()=>h_iconPause.classList.contains('hidden'));
  ok('切换暂停播放，未提交原片保留，返回后空格快捷键可用');
  await act('#flWorkflow');
  assert.equal(await query.inputValue(),term);
  await query.fill('');
  ok('关闭与返回保留筛选');
  await board.locator('[data-do="create"]').click();
  const raw=board.locator('#modal input:not([type=hidden])').first();
  await raw.fill('保留草稿');
  await post({type:'flowlab:mode',mode:'hands',actionId:'avoid-reload',title:'错误切换'});
  await wait(100);
  assert.equal(await raw.inputValue(),'保留草稿');
  assert.equal(await page.locator('dialog#flWorkflowWindow:modal').count(),1);ok('有编辑弹窗时不切换或丢失草稿');
  await board.locator('#modal [data-do="cancel"]').last().click();
  const tag='host-'+Date.now();
  await page.evaluate(t=>{document.body.dataset.hostCheck=t},tag);
  for(const [key,id] of [['hands','flHands'],['lidar','flLidar'],['body','flBody']]){
    await post({type:'flowlab:mode',mode:key,actionId:'host-target',title:'测试动作 <b>只显示文字</b>'});
    await close();await mode(id);await shown('#flWorkflowGoal');
    assert.equal(await page.locator('#flWorkflowGoal b').innerText(),'测试动作 <b>只显示文字</b>');
    await shot('goal-'+key);
    await act('#flWorkflowGoal button:first-of-type');
    await query.waitFor();
  }
  assert.equal(await page.evaluate(()=>document.body.dataset.hostCheck),tag);
  ok('动作进入三种动捕后往返，无刷新、自动提交或 HTML 注入');
  // Exercise real action buttons in addition to forged, malformed and plain-text messages.
  const row=board.locator('button[data-do="open"]').first();
  if(!await row.count())await board.locator('button[data-do="toggle"]').first().click();
  await row.click();
  const actionName=await board.locator('#heading h2').textContent();
  await shot('action');
  for(const [key,id] of [['hands','flHands'],['lidar','flLidar'],['body','flBody']]){
    await board.locator('[data-do="mode"][data-key="'+key+'"]').click();
    await close();await mode(id);
    assert.equal(await page.locator('#flWorkflowGoal b').textContent(),actionName);
    await shot('target-'+key);
    await act('#flWorkflowGoal button:first-of-type');
    await board.locator('#jobMode:has(option[value="'+key+'"]:checked)').waitFor();
    assert.equal(await board.locator('#jobMode').inputValue(),key);
    assert.equal(await board.locator('#heading h2').textContent(),actionName);
  }
  await shot('link');
  if(await board.locator('[data-do="linkJob"]').count()){
    await board.locator('[data-do="linkJob"]').first().click();
    await board.locator('#modal[open]').waitFor();
    await shot('confirm');
    await board.locator('#modal [data-do="cancel"]').last().click();
    ok('关联须选择并确认，取消后未发请求');
  }
  ok('真实动作按钮进入三种编辑器，回到同一动作和对应任务列表');
  await board.locator('[data-do="mode"][data-key="lidar"]').click();
  await close();await mode('flLidar');await act('#flWorkflow');await shown('#flWorkflowFrame');
  await page.reload({waitUntil:'domcontentloaded'});await query.waitFor();
  await board.locator('[data-do="close"]').first().click();await close();
  await mode('flLidar');
  await page.reload({waitUntil:'domcontentloaded'});await shown('#flWorkflow');
  await mode('flLidar');
  assert.equal(await page.locator('#flWorkflowFrame').count(),0);
  ok('记住上次选择，回到动捕后不提前加载 iframe');
  const after=await (await fetch(url+'/workflow/api/state')).json();
  assert.equal(stats.writes.filter(p=>p.includes('/workflow/')).length,0);
  if(!live)assert.equal(after.revision,state.revision);ok('未写工作台或关联任何历史作业');
  assert.deepEqual(stats.failures,[]);
}
run().catch(e=>{console.error(e);stats.error=String(e);process.exitCode=1}).finally(async()=>{
  if(browser)await browser.close();
  if(app&&app.exitCode===null)app.kill();
  if(log!=null)fs.closeSync(log);
  fs.writeFileSync(path.join(out,'checks.json'),JSON.stringify(stats,null,2));
  console.log('RESULTS',out);
});
