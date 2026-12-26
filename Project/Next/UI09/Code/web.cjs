// Run with a local playwright-core install. Always start an isolated loopback server and a new UI09/Test store.
const {chromium}=require(process.env.PLAYWRIGHT_CORE || 'playwright-core');
const fs=require('node:fs');
const path=require('node:path');
const {spawn}=require('node:child_process');
const {createInterface}=require('node:readline');
const assert=require('node:assert/strict');
const root=path.resolve(__dirname,'../../../..');
const base=path.join(root,'Results/UI09/Test');
fs.mkdirSync(base,{recursive:true});
const folder=fs.mkdtempSync(path.join(base,'Web-'));
const server=spawn(path.join(root,'FlowHMR/runtime/python.exe'),['-B','-I','-X','utf8','-u','-c',`
import sys, threading, logging
sys.path.insert(0,'Tools/Desktop')
from flask import Flask
from werkzeug.serving import make_server
import UI09
app=Flask('ui09_web')
UI09.install(app)
logging.getLogger('werkzeug').setLevel(logging.ERROR)
srv=make_server('127.0.0.1',0,app,threaded=True)
print(srv.server_port)
threading.Thread(target=srv.serve_forever,daemon=True).start()
sys.stdin.read()
srv.shutdown()
`],{cwd:root,windowsHide:true,env:{...process.env,FLOWLAB_WORKFLOW_DIR:folder},stdio:['pipe','pipe','inherit']});
console.log(folder);
const sizes=[[1540,930],[1280,768],[960,640]];
async function run() {
  const port=await new Promise((ok,fail)=>{
    server.once('error',fail);
    server.once('exit',()=>fail(Error('服务未启动')));
    createInterface({input:server.stdout}).once('line',line=>ok(Number(line)));
  });
  assert(port>0 && port<65536);
  const origin='http://127.0.0.1:'+port;
  const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||path.join(process.env.ProgramFiles,'Google/Chrome/Application/chrome.exe'),
    headless:true,args:['--disable-sync','--disable-background-networking','--disable-gpu']});
  try {
    const p=await browser.newPage({viewport:{width:1540,height:930}});
    const errors=[];
    p.setDefaultTimeout(9000);
    p.on('pageerror',e=>{errors.push(e.message); console.error(e.message)});
    await p.route('**/*',route=>{
      if (new URL(route.request().url()).origin===origin) return route.continue();
      errors.push('external request'); return route.abort();
    });
    const click=sel=>p.locator(sel).first().click();
    const command=(cmd,key)=>click(`[data-do="${cmd}"]`+(key!=null?`[data-key="${key}"]`:''));
    const shot=async(name,width,height)=>{
      await p.setViewportSize({width,height});
      await p.waitForTimeout(180);
      const bad=await p.evaluate(()=>[...document.querySelectorAll('body,.top,.summary,.controls,#grid,.tasks,#heading,.headline,.steps,.step,.split,#viewer,#info,#tabs,#panel,#editor')]
        .filter(el=>el.offsetWidth&&(el.scrollWidth>el.clientWidth+2 || el.getBoundingClientRect().right>innerWidth+1))
        .map(el=>[el.id||el.className,el.clientWidth,el.scrollWidth]));
      await p.screenshot({path:path.join(folder,`${name}-${width}.png`)});
      if(bad.length) errors.push([name,width,bad]);
    };
    const response=p.waitForResponse(r=>r.url().endsWith('/api/state'));
    await p.goto(origin+'/workflow/');
    const state=await (await response).json();
    console.log('catalog',state.requirements?.length,state.jobs?.length,state.warning);
    await p.waitForSelector('#list');
    for(const size of sizes) await shot('board',...size);
    const multi=state.requirements.find(r=>r.actions.length>1);
    if(multi) {
      await command('toggle',multi.id);
      await shot('expanded',1280,768);
      await command('toggle',multi.id);
    }
    const real=state.requirements.flatMap(r=>r.actions).find(a=>a.evidence.some(e=>e.kind==='ue'));
    if(real) {
      await command('quick','ue');
      await command('open',real.id);
      await p.waitForTimeout(550);
      for(const size of sizes) await shot('action',...size);
      await command('tab','files');
      await shot('files',960,640);
      await command('tab','jobs');
      await shot('jobs',1280,768);
      await command('list');
      await command('clear');
    }
    if(!process.argv.includes('--shots')) await exercise(p,command,shot,errors,state,origin);
    assert.deepEqual(errors,[]);
    console.log('Web OK');
  } finally { await browser.close(); }
}
run().catch(e=>{ console.error(e); process.exitCode=1; }).finally(()=>server.stdin.end());
async function exercise(p,command,shot,errors,state,origin) {
  const fill=(name,value)=>p.locator(`#editor [name="${name}"]`).fill(value);
  const select=(name,value)=>p.locator(`#editor select[name="${name}"]`).selectOption(value);
  async function save(status=200) {
    const answer=p.waitForResponse(r=>r.url().endsWith('/api/update')&&r.request().method()==='POST');
    await p.locator('#save').click();
    const response=await answer, result=await response.json();
    assert.equal(response.status(),status,result.error);
    await p.locator(status===200?'#modal:not([open])':'#failure:not([hidden])').waitFor({state:'attached'});
    return result;
  }
  const project='工作台本机回归';
  const long='中文场景与动作名称测试'.repeat(12);
  await command('create');
  await fill('project',project);
  await fill('scene',long);
  await fill('title',long);
  await fill('actions','连续动作一\n连续动作二');
  await select('priority','高');
  await shot('create',960,640);
  const initial=await save();
  const req=initial.requirements.find(r=>r.project===project);
  assert.equal(req.actions.length,2);
  await command('rename',req.id);
  await fill('title','隔离需求');
  await save();
  await command('add',req.id);
  await fill('title',long);
  await fill('owner','交互检验');
  const row=(await save()).requirements.find(r=>r.id===req.id);
  assert.equal(row.actions.length,3);
  const id=row.actions[2].id;
  const action=s=>s.requirements.find(r=>r.id===req.id).actions.find(a=>a.id===id);
  await p.locator('[data-filter="project"]').selectOption(project);
  await p.locator('[data-filter="scene"]').selectOption(long);
  await p.locator('[data-filter="owner"]').selectOption('交互检验');
  await p.locator('[data-filter="priority"]').selectOption('高');
  await p.locator('[data-filter="stage"]').selectOption('plan');
  await p.locator('[data-filter="status"]').selectOption('待规划');
  await p.locator('[data-filter="acceptance"]').selectOption('未决');
  assert.match(await p.locator('#range').innerText(),/1 项需求.*1 个动作/);
  await shot('filtered',960,640);
  await command('open',id);
  await command('action');
  await fill('owner','回归负责人');
  await select('stage','solve');
  await fill('next','重新检查');
  await fill('blocker','缺少输入');
  await fill('input','原始输入');
  await select('fromStep','solve');
  await shot('edit',960,640);
  const blocked=action(await save());
  assert.equal(blocked.owner,'回归负责人');
  assert.equal(blocked.status,'阻塞');
  assert.equal(blocked.stage,'solve');
  assert(blocked.blockedSince);
  assert.equal(blocked.acceptance,'待复验');
  await command('list');
  await command('clear');
  await p.locator('#query').fill(project);
  await command('quick','blocked');
  assert.match(await p.locator('#range').innerText(),/1 项需求.*1 个动作/);
  await command('open',id);
  assert.equal(await p.locator('[data-do=accept]').count(),0);
  await command('missing');
  assert.match(await p.locator('#fields').innerText(),/解除卡点/);
  await command('cancel');
  await command('action');
  await fill('blocker','');
  await select('status','已完成');
  const ready=action(await save());
  assert.equal(ready.blockedSince,'');
  await command('conditionAdd');
  await fill('title','方向');
  const condition=action(await save()).conditions[0];
  await command('condition',condition.id);
  await select('acceptance','已通过');
  await fill('note','测试条件记录');
  assert.equal(action(await save()).conditions[0].acceptance,'已通过');
  await command('step','interaction');
  await select('status','已跳过');
  await save(400);
  await fill('note','测试空手动作');
  assert.equal(action(await save()).steps[4].status,'已跳过');
  await command('step','plan');
  await select('status','已完成');
  await select('acceptance','已通过');
  assert.equal(action(await save()).steps[0].acceptance,'已通过');
  await command('reject');
  await fill('note','退回测试');
  assert.equal(action(await save()).acceptance,'退回');
  await command('recheck');
  await fill('note','仅从末道工序复验');
  await select('fromStep','review');
  assert.equal(action(await save()).stage,'review');
  await command('tab','history');
  await command('preview',blocked.version);
  await p.waitForSelector('#heading .version.amber');
  assert.equal(await p.locator('[data-do=accept]').count(),0);
  await command('restore');
  await fill('note','恢复阻塞版本');
  const restored=action(await save());
  assert.equal(restored.blocker,blocked.blocker);
  assert.equal(restored.acceptance,'待复验');
  assert(restored.version>blocked.version);
  assert(restored.history.some(h=>h.version===blocked.version));
  await shot('restored',960,640);
  await command('list');
  await command('rename',req.id);
  await fill('scene','隔离场景');
  await save();
  await command('open',id);
  await command('action');
  await fill('title','隔离回归 · 任务关联');
  await fill('blocker','');
  await fill('next','对照本机导出记录，检查动作与原片');
  await save();
  await command('tab','jobs');
  const pair=state.jobs.find(j=>j.status==='done' && j.category!=='参考基准' &&
    ['source','ue'].every(kind=>j.evidence.some(e=>e.kind===kind && e.media==='video' && e.url)));
  const task=pair||
    state.jobs.find(j=>j.category!=='参考基准' && j.evidence.some(e=>e.url));
  if(task) {
    await p.locator('#jobMode').selectOption(task.mode);
    await p.locator('#jobText').fill(task.title);
    await command('linkJob',task.id);
    const linked=action(await save());
    assert(linked.jobIds.includes(task.id)&&linked.evidence.some(e=>e.jobId===task.id));
    await p.locator('#linked summary').first().click();
    const url=await p.locator('#linked a').first().getAttribute('href');
    assert(url.startsWith('/workflow/files/'));
    assert((await p.request.head(origin+url)).ok());
    await p.locator('#jobText').fill('');
    await p.locator('#panel').evaluate(el=>el.scrollTop=0);
    await p.locator('#toast').waitFor({state:'hidden'});
    await shot('linked',1280,768);
    await command('tab','history');
    await shot('history',1280,768);
    await command('list');
    await command('clear');
    await p.locator('#query').fill(project);
    await shot('progress',1280,768);
    await command('open',id);
    await verifyProgress(p,command,task.id);
    if(pair) {
      await command('action');
      await select('status','已完成');
      await select('stage','review');
      await save();
      for(const step of linked.steps) {
        await command('step',step.id);
        await select('status','已完成');
        await select('acceptance','已通过');
        await save();
      }
      await command('accept');
      await fill('note','仅隔离界面测试，不作项目裁定');
      const passed=action(await save());
      assert.equal(passed.acceptance,'已通过');
      await command('list');
      await command('quick','accepted');
      assert.match(await p.locator('#range').innerText(),/1 项需求.*1 个动作/);
      assert.match(await p.locator('#rows .ratio').innerText(),/1 \/ 3/);
      await command('open',id);
      await command('revoke');
      await fill('note','撤销隔离测试');
      assert.equal(action(await save()).acceptance,'待复验');
      console.log('仅测试动作通过、计数、撤销通过');
    } else console.log('无满足验收前置的任务，未测通过与撤销');
    await command('tab','jobs');
    await command('unlinkJob',task.id);
    const unlinked=action(await save());
    assert(!unlinked.jobIds.includes(task.id)&&!unlinked.evidence.some(e=>e.jobId===task.id));
  } else errors.push('本机无可关联产物');
  await command('action');
  await fill('owner','冲突草稿');
  const elsewhere=await p.request.get(origin+'/workflow/api/state');
  const revision=(await elsewhere.json()).revision;
  const other=await p.request.post(origin+'/workflow/api/update',{headers:{'X-FlowLab-UI':'1'},data:{
    revision,op:'updateAction',actionId:id,patch:{owner:'并发变更'}}});
  assert(other.ok());
  await save(409);
  await p.locator('#save:disabled').waitFor({state:'attached'});
  assert.equal(await p.locator('#editor [name=owner]').inputValue(),'冲突草稿');
  await command('cancel');
  await command('reload');
  await p.locator('#info').getByText('并发变更').waitFor();
  await p.reload();
  await p.locator('#query').fill(project);
  await p.waitForSelector('#rows tr');
  assert.match(await p.locator('#grid').innerText(),/并发变更/);
  await shot('persist',960,640);
  console.log('隔离写入、七字段联合筛选、条件、工序、退回、复验、恢复、关联与解绑、冲突、重载通过');
}
// Only intercept reads in this isolated page. No production task is started or modified.
async function verifyProgress(p,command,jobId) {
  const endpoint='**/workflow/api/state';
  const refresh=async status=>{
    await p.route(endpoint,async route=>{
      const response=await route.fetch();
      const json=await response.json();
      const item=json.jobs.find(j=>j.id===jobId);
      delete item.progress;
      Object.assign(item,status);
      await route.fulfill({response,json});
    },{times:1});
    await p.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')));
  };
  await p.evaluate(()=>window.savedReview=document.querySelector('#viewer').firstElementChild);
  await command('action');
  await p.locator('#editor [name="owner"]').fill('保留草稿');
  await refresh({status:'running',statusLabel:'进行中',progress:37});
  await p.locator('#jobProgress').getByText(/进行中 37%/).waitFor();
  assert.equal(await p.locator('#editor [name=owner]').inputValue(),'保留草稿');
  assert(await p.evaluate(()=>!!window.savedReview&&window.savedReview===document.querySelector('#viewer').firstElementChild));
  await command('cancel');
  await refresh({status:'failed',statusLabel:'失败'});
  await p.locator('#jobProgress').getByText('失败',{exact:true}).waitFor();
  assert(!/%/.test(await p.locator('#jobProgress').innerText()));
  assert(await p.evaluate(()=>window.savedReview===document.querySelector('#viewer').firstElementChild));
  await p.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')));
  await p.waitForFunction(()=>!document.querySelector('#jobProgress').textContent.includes('失败'));
  console.log('模拟轮询 37%、失败无百分比、保留草稿和播放器节点通过');
}
