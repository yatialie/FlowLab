(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const icons = {
    plus:'M10 3v14M3 10h14', x:'M5 5l10 10M5 15 15 5', back:'m9 4-6 6 6 6M3 10h14',
    refresh:'M17 8a7 7 0 1 0-.6 6M17 3v5h-5', clear:'M3 8a7 7 0 1 1 .6 6M3 3v5h5M10 6v4l3 2',
    search:'M14 8.5a5.5 5.5 0 1 1-11 0 5.5 5.5 0 0 1 11 0ZM13 13l4.5 4.5',
    sort:'m6 7 4-4 4 4M6 13l4 4 4-4', right:'m7 5 5 5-5 5', down:'m5 7 5 5 5-5',
    edit:'m4 12 9-9a1 1 0 0 1 1.5 0l2.5 2.5a1 1 0 0 1 0 1.5l-9 9-5 1zM11 5l4 4',
    check:'m4 10 4 4 8-9', clock:'M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0ZM10 5.5v5l3 1.5',
    block:'M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0ZM7.8 7v6m4.4-6v6',
    screen:'M2 3.5h16v11H2zM7 17h6M10 15v2M8.5 6.5l4 2.5-4 2.5z',
    file:'M4 2h8l4 4v12H4ZM12 2v5h4M7 10h6m-6 3h5', branch:'M3 3v6q0 2 2 2h10m-4-4 4 4-4 4',
    history:'M3 8a7 7 0 1 1 .6 6M3 3v5h5M10 6v4l3 2', open:'M11 3h6v6M17 3l-8 8M8 4H3v13h13v-5',
    link:'M7 8 5 10a3.5 3.5 0 0 0 5 5l2-2M8 7l2-2a3.5 3.5 0 0 1 5 5l-2 2M7 13l6-6',
    person:'M13.5 6a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0ZM3 17c0-7 14-7 14 0',
    retry:'M4 8h8a4 4 0 0 1 0 8H7M8 4 4 8l4 4',
    download:'M10 2v10m-4-4 4 4 4-4M3 13v4h14v-4',
    flag:'M4 18V3c4-3 8 3 13 0v8c-5 3-9-3-13 0',
  };
  const icon = name => name ? `<svg class="ico" viewBox="0 0 20 20" aria-hidden="true"><path d="${icons[name]}"/></svg>` : '';
  document.querySelectorAll('[data-icon]').forEach(el => el.insertAdjacentHTML('afterbegin',icon(el.dataset.icon)));
  const escapeMap = {'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'};
  const esc = v => String(v ?? '').replace(/[&<>"']/g, ch => escapeMap[ch]);
  const clip = (v, cls='') => `<span class="clip ${cls}" title="${esc(v)}">${esc(v)}</span>`;
  const button = (cmd, label, glyph='', cls='btn', key='', tip='') =>
    `<button type="button" class="${cls}" data-do="${cmd}" data-key="${esc(key)}" title="${esc(tip||label)}" aria-label="${esc(tip||label)}">${icon(glyph)}${esc(label)}</button>`;
  const unique = list => [...new Set(list.filter(Boolean))];
  const byId = list => [...new Map((list || []).map(item=>[item.id,item])).values()];
  const modes = {body:'全身动捕',hands:'手部动捕',lidar:'LiDAR'};
  const stages = {plan:'需求规划',capture:'模拟 / 实采',solve:'识别',retarget:'角色适配',interaction:'交互',ue:'UE 实机',review:'验收交付'};
  const statuses = ['待规划','进行中','已完成','失败','阻塞'];
  const results = ['未决','待复验','退回','已通过'];
  const priorities = ['高','中','低'];
  const colors = new Map([['阻塞','amber'],['进行中','blue'],['失败','red'],['已完成','cyan'],['已通过','mint'],['待复验','amber'],['退回','red']]);
  const verdict = s => s==='未决'?'待验':s;
  const stateTag = (s, dot=false) => `<span class="tag ${colors.get(s)||''}${dot?' dot':''}">${esc(verdict(s)||'待验')}</span>`;
  const accepted = a => a.acceptance === '已通过';
  const blocked = a => a.status === '阻塞' || !!a.blocker;
  const needsFix = a => a.acceptance === '退回' || a.status === '失败' || linked(a).some(x=>x.failed);
  const reviewable = a => !accepted(a) && !blocked(a) && !needsFix(a) && !linked(a).some(x=>x.running) &&
    (a.acceptance === '待复验' || a.status === '已完成' || a.stage === 'review' || linked(a).some(x=>x.ready));
  const hasUE = a => a.evidence?.some(e=>e.kind==='ue' && e.media==='video' && e.url && !e.missing &&
    !e.compare && !e.reference && (!e.jobId || job(e.jobId)?.category!=='参考基准'));
  const hasReference = a => a.evidence?.some(e=>e.kind==='report' && e.media==='video' &&
    (e.reference || /^morning-\d+$/.test(e.group)) && e.url && !e.missing);
  const quick = [
    ['all','全部动作',()=>true,'',''],['review','待复核',reviewable,'clock','blue'],
    ['blocked','卡住',blocked,'block','amber'],['fix','待返工',needsFix,'retry','red'],
    ['ue','有实机',hasUE,'screen','cyan'],['accepted','已验收',accepted,'check','mint']
  ];
  const pad = n => String(n).padStart(2,'0');
  function when(value,full=false) {
    if (!value || !Number.isFinite(Date.parse(value))) return '—';
    if (/^\d{4}-\d{2}-\d{2}$/.test(value)) return full ? value : value.slice(5);
    const d = new Date(value);
    return `${full ? d.getFullYear()+'-' : ''}${pad(d.getMonth()+1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
  }
  function duration(a) {
    const minutes = Math.floor((Date.now()-Date.parse(a.blockedSince))/60000);
    if (!(minutes >= 0)) return '';
    return minutes >= 1440 ? `${Math.floor(minutes/1440)} 天` : minutes >= 60 ? `${Math.floor(minutes/60)} 小时` : minutes ? `${minutes} 分钟` : '不足 1 分钟';
  }
  const latest = (r,actions) => [r?.updatedAt,...actions.map(a=>a.updatedAt)].filter(Boolean)
    .sort((a,b)=>Date.parse(b)-Date.parse(a))[0];
  let data, currentId='', version=null, tab='review', chip='all', order='', direction=1;
  let busy=false, disconnected=false, pending=null, hiddenByHost=false;
  let cleanup, mounted='', messageTimer, generation=0;
  let jobMode='', jobText='', submitEdit=null, editorRevision;
  const expanded = new Set();
  const filter = {};
  const current = () => data?.requirements.find(r=>r.actions.some(a=>a.id===currentId));
  const live = () => current()?.actions.find(a=>a.id===currentId);
  const snapshot = () => live()?.history?.find(h=>h.version===version);
  const active = () => snapshot()?.snapshot || live();
  const job = key => data.jobs.find(j=>j.id===key);
  const jobNames = {
    failed:'失败',error:'失败',running:'进行中',processing:'处理中',queued:'排队中',pending:'等待中',
    done:'已完成',completed:'已完成',success:'已完成',interrupted:'已中断',stopping:'正在停止',cancelled:'已停止'
  };
  function jobStatus(j) {
    const label=j.statusLabel||jobNames[j.status]||j.status||'状态未知';
    const measure=Number.isFinite(j.progress)&&j.progress>=0&&j.progress<=100 ? ` ${j.progress}%`:'';
    const reference=j.category==='参考基准';
    const failed=!reference && ['失败','已中断','已停止','已失效','未找到'].includes(label);
    const running=!reference && ['进行中','处理中','等待中','排队中','正在停止'].includes(label);
    const ready=!reference && ['已完成','已导出'].includes(label);
    const exported=ready && (label==='已导出' || j.evidence?.some(e=>e.kind==='download' && e.url && !e.missing && /FBX|动作导出|动画导出/i.test(e.title)));
    const color=failed?'red':running?'blue':ready?'cyan':'sub';
    return {label,measure,failed,running,ready,exported,reference,color};
  }
  function linked(a) {
    return (a.jobIds||[]).map(id=>{
      const j=job(id)||{id,title:id,status:'已失效'};
      return {id,title:j.title,...jobStatus(j)};
    });
  }
  function jobProgress(actions,detail=false) {
    const lines=new Map();
    for(const a of actions) {
      for(const x of linked(a)) {
        const status=x.exported?'已导出':x.label;
        const result=x.ready && !accepted(a) && !needsFix(a) && !blocked(a) ? ' · 待复核':'';
        const text=(x.reference?'参考基准 · ':'')+status+x.measure+result;
        const rank=x.failed?0:x.running?1:x.ready?2:3;
        lines.set(x.id,{text,color:x.color,title:x.title,rank});
      }
    }
    const values=[...lines.values()].sort((a,b)=>a.rank-b.rank);
    if(!values.length) return '';
    if(detail) return values.map(x=>`<button class="jobLive line" data-do="tab" data-key="jobs" title="${esc(x.title)}">${icon('link')}
      ${clip(x.title)}<span class="${x.color}">${esc(x.text)}</span></button>`).join('');
    const tip=values.map(x=>`${x.title} · ${x.text}`).join('\n');
    return `<div class="jobLine ${values[0].color}" title="${esc(tip)}">${icon('link')}${esc(values[0].text)}${values.length>1?' +'+(values.length-1):''}</div>`;
  }
  // Give an actionable preview. The server checks media identity and availability on submission.
  function missingForReview(a) {
    const reasons=[];
    if(blocked(a)) reasons.push('请先解除卡点并完成制作');
    else if(a.status!=='已完成') reasons.push('动作制作尚未完成');
    if(a.acceptance==='退回') reasons.push('返工后请发起复验');
    const tasks=linked(a).filter(x=>!x.reference);
    if(tasks.some(x=>x.failed)) reasons.push('部分关联任务失败、停止或失效，请核对任务');
    else if(tasks.some(x=>!x.ready&&x.label!=='有审片记录')) reasons.push('关联任务尚未完成');
    const steps=a.steps.filter(s=>!(s.id==='interaction'&&s.status==='已跳过'&&s.note?.trim()) &&
      (s.status!=='已完成'||!accepted(s)));
    if(steps.length) reasons.push('工序待完成或验收 · '+steps.map(s=>s.title).join('、'));
    const conditions=a.conditions.filter(c=>!accepted(c));
    if(conditions.length) reasons.push('条件未通过 · '+conditions.map(c=>c.title).join('、'));
    const materials=a.evidence.filter(e=>!e.compare&&!e.reference &&
      (!e.jobId||job(e.jobId)?.category!=='参考基准') && ['source','ue','skeleton'].includes(e.kind));
    if(materials.some(e=>e.missing||!e.url)) reasons.push('原片、骨骼或实机资料缺失，请核对产物');
    const valid=materials.filter(e=>e.media==='video'&&e.url&&!e.missing);
    if(!valid.some(e=>e.kind==='source' && valid.some(f=>f.kind==='ue' && f.group===e.group && f.jobId===e.jobId && f.url!==e.url)))
      reasons.push('缺少同组原片和独立 UE 实机视频');
    return reasons;
  }
  function decisions(a) {
    if(accepted(a)) return `<div class="line decisions">${button('revoke','撤销验收','retry')}${button('recheck','复验','refresh')}</div>`;
    const reasons=missingForReview(a);
    const first=reasons.length?button('missing','查看缺项','file'):button('accept','验收通过','check','btn primary');
    return `${reasons.length?clip(reasons[0],'gate amber'):''}<div class="line decisions">${first}
      ${a.acceptance==='退回'?'':button('reject','退回','retry','btn negative')}${button('recheck','复验','refresh')}</div>`;
  }
  function toast(text) {
    clearTimeout(messageTimer);
    $('toast').textContent=text;
    $('toast').hidden=false;
    messageTimer=setTimeout(()=>$('toast').hidden=true,3200);
  }
  function options(list,value,placeholder='') {
    const labels = Array.isArray(list) ? list.map(n=>[n,n]) : Object.entries(list);
    return (placeholder ? `<option value="">${esc(placeholder)}</option>`:'') +
      labels.map(([id,label])=>`<option value="${esc(id)}"${id===value?' selected':''}>${esc(list===results?verdict(label):label)}</option>`).join('');
  }
  function renderFilters() {
    const all = data.requirements;
    const fields = [
      ['project','项目',unique(all.map(r=>r.project))],
      ['scene','场景',unique(all.filter(r=>!filter.project||r.project===filter.project).map(r=>r.scene))],
      ['status','制作状态',statuses],['acceptance','验收',results],
      ['owner','负责人',unique(all.flatMap(r=>r.actions.map(a=>a.owner||'未分配')))],
      ['stage','工序',stages],['priority','优先级',priorities]
    ];
    $('filters').innerHTML = fields.map(([id,label,values])=>{
      if(Array.isArray(values) && filter[id] && !values.includes(filter[id])) values.push(filter[id]);
      return `<select aria-label="${label}" data-filter="${id}" title="${esc(filter[id] ? `${label} · ${id==='stage'?stages[filter[id]]:filter[id]}` : `全部${label}`)}" class="${filter[id]?'chosen':''}">${options(values,filter[id],label)}</select>`;
    }).join('');
  }
  function clearFilters() {
    Object.keys(filter).forEach(k=>delete filter[k]);
    chip='all';
    $('query').value='';
    renderFilters();
    renderList(true);
  }
  function matchRows() {
    const words = $('query').value.trim().toLowerCase().split(/\s+/);
    const groups=[];
    for (const r of data.requirements) {
      if (['project','scene','priority'].some(k=>filter[k] && r[k]!==filter[k])) continue;
      const title = [r.id,r.project,r.scene,r.title].join(' ').toLowerCase();
      const actions = r.actions.filter(a=>{
        if (['status','acceptance','stage'].some(k=>filter[k] && a[k]!==filter[k])) return false;
        if (filter.owner && (a.owner||'未分配')!==filter.owner) return false;
        const text = [title,a.id,a.title,a.owner,a.blocker,a.next].join(' ').toLowerCase();
        return words.every(w=>text.includes(w));
      });
      if (actions.length || (!r.actions.length && words.every(w=>title.includes(w)) &&
          !filter.stage && !filter.owner && !filter.acceptance && !filter.status)) groups.push({r,actions});
    }
    return groups;
  }
  function distribute(actions,key) {
    const names = new Map();
    for (const a of actions) {
      const value = key==='stage' ? stages[a.stage]||'待规划' : key==='acceptance'?verdict(a[key]):a[key]||'未分配';
      names.set(value,(names.get(value)||0)+1);
    }
    return [...names].map(([v,n])=>actions.length>1?`${v} ${n}`:v);
  }
  function stageMarks(a) {
    if(!a || !a.steps?.some(s=>s.status!=='待规划')) return '';
    const labels=a.steps.map(s=>`${s.title} · ${s.status} / ${s.acceptance}`).join('\n');
    return `<span class="stageMarks" role="img" title="${esc(labels)}" aria-label="${esc(labels)}">${a.steps.map(s=>{
      const tone=needsFix(s)?'red':blocked(s)?'amber':accepted(s)?'mint':colors.get(s.status)||'';
      return `<i class="${tone}"></i>`;
    }).join('')}</span>`;
  }
  function tableRow(r, actions, child=false) {
    const one = actions.length===1 && actions[0];
    const open = expanded.has(r.id);
    const total = r.actions.length;
    const count = r.actions.filter(accepted).length;
    const conds = one?.conditions||[];
    const actors = distribute(actions,'owner');
    const phases = distribute(actions,'stage');
    const states = unique(actions.map(a=>a.status));
    const verdicts = unique(actions.map(a=>a.acceptance));
    const issue = actions.find(blocked);
    const focus = issue || actions.find(needsFix) || actions.find(reviewable) || actions.find(a=>!accepted(a)) || one;
    const date = latest(child?null:r,actions);
    const key = child ? one.id : r.id;
    const label = child ? one.title : r.title;
    const action = one ? 'open' : total ? 'toggle':'add';
    const show = one ? one.id : key;
    const display = phases.length ? phases.map(p=>clip(p)).join('') : '待规划';
    const labelText = `${r.project} · ${r.scene}`;
    const hint = actions.length!==total ? `符合筛选 ${actions.length} / ${total} 个动作` : '';
    return `<tr class="${child?'child':open?'parent':''}" data-row="${action}" data-key="${esc(show)}">
      <td><div class="line title">
        ${child ? icon('branch') : total ? `<button data-do="toggle" class="iconBtn" data-key="${esc(r.id)}" aria-expanded="${open}" aria-label="${open?'收起':'展开'}动作">${icon(open?'down':'right')}</button>` : icon('flag')}
        <div class="grow"><button class="nameBtn" data-do="${action}" data-key="${esc(show)}" title="${esc(label+' · '+key)}">${esc(label)}</button>
        ${clip(child ? `${one.id} · V${one.version}` : labelText,'sub')}</div></div></td>
      <td>${child ? '' : `<span class="priority p${priorities.indexOf(r.priority)}">${icon('flag')}${esc(r.priority||'—')}</span>`}</td>
      <td>${child ? (conds.length?`条件 ${conds.filter(accepted).length} / ${conds.length}`:`V${esc(one.version)}`) :
        total ? `<span title="${esc(hint||'当前需求验收进度')}" class="ratio"><b>${count}</b> / ${total}</span>
          <progress aria-label="已验收动作" max="${total}" value="${count}"></progress>${hint?clip('匹配 '+actions.length,'sub'):''}`:'待规划'}</td>
      <td><div class="phases">${display}${stageMarks(one)}${jobProgress(actions)}</div></td>
      <td class="mixed">${states.length>1 ? clip(distribute(actions,'status').join(' · '),issue?'amber':'') : stateTag(states[0]||'待规划',true)}
        ${verdicts.length>1 ? clip(distribute(actions,'acceptance').join(' · '),actions.some(needsFix)?'red':'sub') : `<div>${stateTag(verdicts[0])}</div>`}</td>
      <td>${clip(actors.join(' · ')||'—')}</td>
      <td>${issue?clip(`${duration(issue)?duration(issue)+' · ':''}${issue.blocker||'阻塞'}`,'amber'):''}
        ${clip(focus?.next || (issue?'待补充下一步':'—'),issue?'sub':'')}
        ${!issue && actions.some(hasUE)?`<span class="micro">${icon('screen')}独立实机</span>`:
          !issue && actions.some(hasReference)?`<span class="micro">${icon('screen')}已有试玩参考</span>`:''}</td>
      <td class="time" title="${esc(when(date,true))}">${esc(when(date))}</td>
      <td><div class="line rowActions">${child ? button('open','','right','iconBtn',one.id,'进入动作') :
        button('rename','','edit','iconBtn',r.id,'编辑需求')+button('add','','plus','iconBtn',r.id,'添加动作')}</div></td>
    </tr>`;
  }
  function renderList(reset=false) {
    const groups=matchRows(), all=groups.flatMap(g=>g.actions);
    const test=quick.find(([key])=>key===chip)[2];
    const visible=groups.map(({r,actions})=>({r,actions:actions.filter(test)}))
      .filter(g=>g.actions.length||(!g.r.actions.length && chip==='all'));
    if (order) {
      const rank = ({r,actions})=>order==='priority'?(r.priority?priorities.indexOf(r.priority):4):Date.parse(latest(r,actions))||0;
      visible.sort((a,b)=>direction*(rank(a)-rank(b)));
    }
    document.querySelectorAll('[data-do="sort"]').forEach(b=>{
      b.closest('th').setAttribute('aria-sort',order===b.dataset.key?(direction===1?'ascending':'descending'):'none');
    });
    $('total').textContent=visible.length;
    $('counters').innerHTML=quick.map(([key,label,fn,glyph,cls])=>
      `<button data-do="quick" data-key="${key}" class="${cls}" aria-pressed="${key===chip}">${icon(glyph)}${label}<b>${all.filter(fn).length}${key==='accepted'?' / '+all.length:''}</b></button>`).join('');
    $('rows').innerHTML=visible.map(({r,actions})=>tableRow(r,actions)+(expanded.has(r.id)?actions.map(a=>tableRow(r,[a],true)).join(''):'')).join('');
    $('empty').hidden=!!visible.length;
    if(visible.length) $('empty').replaceChildren();
    if(!visible.length) $('empty').innerHTML=data.requirements.length?
      `没有匹配的需求${button('clear','清空筛选','','linkBtn')}`:`暂无需求${button('create','新建需求','plus','linkBtn')}`;
    $('range').textContent=`${visible.length} 项需求　·　${visible.reduce((n,g)=>n+g.actions.length,0)} 个动作`;
    if(reset) $('grid').scrollTop=0;
  }

  const names = {
    createRequirement:'新建需求',updateRequirement:'编辑需求',addAction:'添加动作',updateAction:'编辑动作',
    updateStep:'更新工序',updateCondition:'更新条件',addCondition:'添加条件',linkJob:'关联任务',unlinkJob:'解绑任务',
    accept:'验收通过',revoke:'撤销验收',reject:'退回返工',recheck:'发起复验',restore:'恢复此版'
  };
  function stopViewer() {
    $('viewer').querySelectorAll('video,audio').forEach(v=>v.pause());
    try { cleanup?.(); } catch { toast('播放器未正常关闭，请重新打开审片'); }
    cleanup=null;
    mounted='';
    $('viewer').replaceChildren();
  }
  function mountViewer(a) {
    if(tab!=='review'||hiddenByHost||document.hidden||!a) { stopViewer(); return; }
    const key=JSON.stringify([a.id,a.version,version,a.evidence,a.issues]);
    if(key===mounted) return;
    stopViewer();
    try {
      cleanup=window.FlowReview.mount($('viewer'),a);
      mounted=key;
    } catch {
      $('viewer').innerHTML=`<div class="empty">审片器暂不可用${button('retry','重试','refresh')}${button('tab','查看产物','file','btn','files')}</div>`;
    }
  }
  function renderWork() {
    const a=active(), r=current(), h=snapshot();
    const conditions=a.conditions||[], history=live().history||[];
    const jobs=a.jobIds||[], items=a.evidence||[];
    const warning=h ? `历史版本 V${h.version} · 只读` : '';
    const heading=`<div class="line crumb">
        ${button('list','需求清单','back','linkBtn')}${icon('right')}${clip([r.project,r.scene,r.title].join(' / '),'trail')}
        <span class="space"></span>${clip(a.id,'id')}
      </div>
      <div class="line headline"><h2 title="${esc(a.title)}">${esc(a.title)}</h2>
        <span class="version ${h?'amber':''}">${warning||'V'+esc(a.version)}</span>
        ${stateTag(a.status,true)}${stateTag(a.acceptance)}
        <span class="space"></span>
        ${h ? button('latest','回到当前版','back')+button('restore','恢复此版','history','btn primary') :
          button('action','编辑动作','edit')+button('tab','关联任务','link','btn','jobs')}
      </div>
      <div class="steps">${(a.steps||[]).map((s,i)=>
        `<button class="step ${a.stage===s.id?'here':''}" aria-current="${a.stage===s.id?'step':'false'}" data-do="step" data-key="${esc(s.id)}" title="${esc([s.title,s.note].filter(Boolean).join(' · '))}">
          <strong><small>${pad(i+1)}</small>${esc(stages[s.id]||s.title)}</strong>
          <span>${stateTag(s.status)}<i> / </i>${stateTag(s.status==='已跳过'?'免验':s.acceptance)}</span></button>`).join('')}</div>`;
    $('heading').innerHTML=heading;
    const tabs=[['review','同步审片','screen'],['files','产物','file',items.length],['jobs','任务','link',jobs.length],['history','版本历史','history',history.length]];
    $('tabs').innerHTML=tabs.map(([key,label,glyph,n])=>
      `<button data-do="tab" data-key="${key}" aria-pressed="${tab===key}">${icon(glyph)}${label}${n!=null?`<small>${n}</small>`:''}</button>`).join('');
    const detail=(label,v,cls='')=>`<dt>${label}</dt><dd class="${cls}">${esc(v||'—')}</dd>`;
    const last=history[0];
    $('info').innerHTML=`<section>
      <div class="line"><h3>动作详情</h3><span class="space"></span><small title="${esc(when(a.updatedAt,true))}">${esc(when(a.updatedAt))}</small></div>
      ${h?'':`<div id="jobProgress">${jobProgress([a],true)}</div>`}
      <dl>${detail('负责人',a.owner||'未分配')}${blocked(a)?detail('卡点',[a.blocker||'阻塞',h?'':duration(a)].filter(Boolean).join(' · '),'amber blocker'):''}
        ${detail('下一步',a.next)}${detail('输入',a.input)}</dl>
      ${h?'':`<div class="line modes">${Object.entries(modes).map(([key,name])=>button('mode',name,'open','btn',key)).join('')}</div>`}
      </section>
      <section><div class="line"><h3>动作验收</h3><span class="space"></span>${stateTag(a.acceptance,true)}</div>
      <p class="hint">负责人 → 总设计师验收 → 用户确认效果</p>
      ${a.decision?`<p class="record">${esc(a.decision)}</p>`:''}
      ${h ? `<p>后续操作 · ${esc(names[h.op]||h.op)} ${esc(h.note)}</p>` : `
        ${last?.note&&!a.decision?`<p class="record">${esc(names[last.op]||last.op)} · ${esc(last.note)}</p>`:''}
        <div id="decisions">${decisions(a)}</div>`}
      </section>
      <section><div class="line"><h3>验收条件</h3><span class="sub">${conditions.filter(accepted).length} / ${conditions.length}</span><span class="space"></span>
        ${h?'':button('conditionAdd','添加条件','plus','linkBtn')}</div>
        ${conditions.map(c=>`<button class="condition" data-do="condition" data-key="${esc(c.id)}"><span>${esc(c.title)}${c.note?`<small>${esc(c.note)}</small>`:''}</span>${stateTag(c.acceptance)}${icon('right')}</button>`).join('')||'<p class="hint">未设附加条件</p>'}
      </section>`;
    $('viewer').hidden=tab!=='review';
    $('panel').hidden=tab==='review';
    mountViewer(a);
    if(tab==='review') return;
    const panel=$('panel');
    if(tab==='files') panel.innerHTML=`<div class="panelTitle line"><h3>版本产物</h3><span class="sub">${items.length} 项</span></div>${files(items)}`;
    if(tab==='jobs') {
      panel.innerHTML=`<div class="panelTitle line"><h3>已关联任务</h3><span class="sub">${jobs.length} 项</span></div>
        <div id="linked">${jobs.map(id=>jobLine(h?
          {id,title:job(id)?.title||id,status:a.jobStates?.[id],evidence:items.filter(e=>e.jobId===id)}:
          job(id)||{id,title:id,status:'已失效'},true)).join('')||'<p class="hint">尚未关联任务</p>'}</div>
        ${h ? '' : `<div class="line panelTitle"><h3>本机任务</h3><span class="space"></span>
        <select id="jobMode" aria-label="任务类型">${options(modes,jobMode,'全部类型')}</select>
        <input type="search" aria-label="搜索任务" id="jobText" placeholder="搜索名称、编号或来源" value="${esc(jobText)}"></div>
        <div id="jobs"></div>`}`;
      renderJobs(data.jobs);
    }
    if(tab==='history') panel.innerHTML=`<div class="line panelTitle"><h3>版本历史</h3><span class="space"></span>
      ${h?button('latest','当前版 V'+live().version,'back','linkBtn'):`<span class="sub">当前版 V${esc(a.version)}</span>`}</div>
      ${history.map(item=>`<div class="entry line"><div class="grow">
        <div class="line"><b>V${esc(item.version)}</b>${stateTag(item.snapshot?.acceptance)}<small>${when(item.at,true)}</small></div>
        <p>${esc(item.note || item.snapshot?.decision || item.snapshot?.blocker || item.snapshot?.next || item.snapshot?.title)}</p>
        <small>变更操作 · ${esc(names[item.op]||item.op)}</small></div>
        ${button('preview','查看此版','screen','btn',item.version)}${button('restore','恢复','','btn',item.version)}</div>`).join('')||'<div class="empty">当前为初始版本，修改后可在这里查看和恢复旧版。</div>'}`;
  }
  function files(items=[]) {
    const kinds={source:'原片',skeleton:'骨骼',ue:'UE 实机',report:'报告',download:'文件'};
    return items.map(e=>{
      const href=typeof e.url==='string' && /^\/workflow\/[a-zA-Z0-9]/.test(e.url) && !e.missing ? e.url:'';
      const download=e.media==='download';
      return `<div class="line fileRow">${icon('file')}<span class="type">${esc(kinds[e.kind]||'资料')}</span>
        <div class="grow">${esc(e.title)}${e.note?`<small>${esc(e.note)}</small>`:''}</div>
        ${href?`<a class="linkBtn" href="${esc(href)}" target="_blank" rel="noopener noreferrer"${download?' download':''}>${icon(download?'download':'open')}${download?'下载':'打开'}</a>`:'<span class="amber">缺失</span>'}</div>`;
    }).join('')||'<div class="empty">暂无产物</div>';
  }
  function taskMeta(j) {
    const x=jobStatus(j);
    const details=[modes[j.mode]||j.module,j.category,x.label+x.measure,j.updatedAt&&when(j.updatedAt)].filter(Boolean);
    return esc(details.join(' · '));
  }
  function jobLine(j,linked) {
    const items=j.evidence||[];
    return `<div class="entry">
      <div class="line"><div class="grow"><b>${esc(j.title)}</b><small data-task="${esc(j.id)}">${taskMeta(j)}</small></div>
      ${version!==null ? '' : linked ? button('unlinkJob','解绑','','btn',j.id) : button('linkJob','关联','link','btn',j.id)}</div>
      <details><summary>任务产物 · ${items.length}</summary>${files(items)}</details></div>`;
  }
  function renderJobs(jobs) {
    if(!$('jobs')) return;
    const list=jobs.filter(j=>!active().jobIds.includes(j.id) && (!jobMode||j.mode===jobMode) &&
      [j.id,j.title,j.category,j.module].join(' ').toLowerCase().includes(jobText.trim().toLowerCase()));
    $('jobs').innerHTML=list.map(j=>jobLine(j,false)).join('')||'<div class="empty">没有可关联的任务</div>';
  }

  const field=(label,name,value='',type='',required=false)=>`<label class="field">${label}${
    type==='area' ? `<textarea name="${name}" rows="3" maxlength="2000"${required?' required':''}>${esc(value)}</textarea>` :
    type ? `<select name="${name}">${options(type,value)}</select>` :
    `<input name="${name}" value="${esc(value)}" maxlength="200"${required?' required':''}>`}</label>`;
  const pair=(...parts)=>`<div class="pair">${parts.join('')}</div>`;
  const hint=text=>`<p class="hint">${esc(text)}</p>`;
  const fromStep=()=>field('复验起点','fromStep','capture',stages);
  const changes=(form,record,keys)=>Object.fromEntries(keys.filter(k=>form[k]!==String(record[k]??'')).map(k=>[k,form[k]]));
  function dialog(title,fields,submit,confirm='保存') {
    $('dialogTitle').textContent=title;
    $('fields').innerHTML=fields;
    $('failure').hidden=true;
    $('save').textContent=confirm;
    $('save').hidden=!submit;
    $('save').disabled=false;
    $('editor').querySelector('.modalFoot [data-do="cancel"]').textContent=submit?'取消':'关闭';
    submitEdit=submit;
    editorRevision=data.revision;
    $('modal').showModal();
    $('fields').querySelector('input,textarea,select')?.focus();
    $('fields').scrollTop=0;
  }
  function editRequirement(r) {
    const op=r?'updateRequirement':'createRequirement';
    const fields=pair(field('项目','project',r?.project||filter.project,'',true),field('场景','scene',r?.scene||filter.scene,'',true))+
      field('需求名称','title',r?.title,'',true)+field('优先级','priority',r?.priority??'中',
        r&&!r.priority?{'':'未指定',高:'高',中:'中',低:'低'}:priorities)+
      (r?'':field('动作清单（每行一个，可稍后添加）','actions','','area'));
    dialog(names[op],fields,v=>r ? {op,requirementId:r.id,patch:changes(v,r,['project','scene','title','priority'])} :
      {op,...v,actions:v.actions.split(/\r?\n/).map(x=>x.trim()).filter(Boolean)},r?'保存':'创建需求');
  }
  function editAction(r,a) {
    const op=a?'updateAction':'addAction';
    const fields=field('动作名称','title',a?.title,'',true)+field('负责人','owner',a?.owner)+
      (a ? pair(field('当前工序','stage',a.stage,stages),field('制作状态','status',a.status,statuses))+
        field('卡点（清空可解除）','blocker',a.blocker) : '')+
      field('下一步','next',a?.next)+field('输入说明','input',a?.input,'area')+
      (a ? `<div id="fromInput" hidden>${fromStep()}${hint('修改输入后，将从所选工序开始复验。')}</div>`:'');
    dialog(names[op],fields,v=>{
      if(!a) return {op,requirementId:r.id,...v};
      const patch=changes(v,a,['title','owner','next','stage','status','blocker','input']);
      if('blocker' in patch && patch.blocker) patch.status='阻塞';
      if('blocker' in patch && !patch.blocker && v.status==='阻塞') patch.status='进行中';
      return {op,actionId:a.id,patch,...('input' in patch?{fromStep:v.fromStep}:{})};
    },a?'保存':'添加动作');
    if(a) {
      const f=$('editor').elements;
      f.input.oninput=()=>$('fromInput').hidden=f.input.value.trim()===(a.input||'');
      f.blocker.oninput=()=>{
        if(f.blocker.value.trim()) f.status.value='阻塞';
        else if(f.status.value==='阻塞') f.status.value='进行中';
      };
      f.status.onchange=()=>{
        if(f.status.value!=='阻塞' && f.blocker.value.trim()) {
          f.status.value='阻塞';
          f.blocker.focus();
          fail('请先清空卡点，再修改制作状态。');
        }
      };
    }
  }
  function editStep(id) {
    const a=active(), s=a.steps.find(x=>x.id===id);
    const title=s.title||stages[id];
    if(snapshot()) return dialog(title,`<p>${esc(s.status)} / ${esc(s.acceptance)}</p>${hint(s.note||'无备注')}`);
    const states=id==='interaction'?[...statuses,'已跳过']:statuses;
    dialog('工序 · '+title,pair(field('运行状态','status',s.status,states),field('工序验收','acceptance',s.acceptance,results))+
      field(id==='interaction'?'备注（跳过交互时必填原因）':'工序备注','note',s.note,'area')+
      hint('工序验收与动作验收分开记录。'),v=>({op:'updateStep',actionId:a.id,stepId:id,patch:changes(v,s,['status','acceptance','note'])}));
  }
  function editCondition(id) {
    const a=active(), c=a.conditions.find(x=>x.id===id);
    if(snapshot()) return dialog(c.title,`<p>${esc(c.acceptance)}</p>${hint(c.note||'无备注')}`);
    if(!c) return dialog('添加条件',field('条件名称','title','','',true),v=>({op:'addCondition',actionId:a.id,...v}),'添加条件');
    dialog('条件 · '+c.title,field('验收状态','acceptance',c.acceptance,results)+field('说明','note',c.note,'area'),
      v=>({op:'updateCondition',actionId:a.id,conditionId:id,...v}));
  }
  function decide(op,key) {
    const target=Number(key)||version;
    const label=names[op];
    const instructions={
      accept:'请确认制作已完成、各工序与条件已通过、原片及独立实机视频可用。交互可注明原因跳过。',
      reject:'退回后标记为待返工，保留当前版本与证据。',
      revoke:'撤销后，当前动作将不再计入已验收。',
      recheck:'所选工序与后续工序将进入复验。',
      restore:`将 V${target} 恢复到新版本，并从所选工序开始复验。当前版本保留在历史中。`
    };
    dialog(label,`<strong>${esc(live().title)}</strong>`+hint(instructions[op])+
      (op==='restore'||op==='recheck'?fromStep():'')+field(op==='accept'?'验收结论':'原因说明','note','','area',true),
      v=>({op,actionId:currentId,...v,...(op==='restore'?{version:target}:{})}),label);
  }
  function confirmJob(op,id) {
    const j=job(id), title=names[op];
    dialog(title,`<strong>${esc(j?.title||id)}</strong><p class="hint">${j?taskMeta(j):'任务已失效'}</p>
      <p>动作 · ${esc(live().title)}</p>`+hint(op==='linkJob'?'关联已有产物将触发复验，不会启动重算。':'将解除关联并复验，保留原任务和产物。'),
      ()=>({op,actionId:currentId,jobId:id}),title);
  }
  function fail(message) {
    $('failure').hidden=false;
    $('failure').textContent=message;
  }
  async function request(payload) {
    const response=await fetch('/workflow/api/'+(payload?'update':'state'),{
      method:payload?'POST':'GET',cache:'no-store',credentials:'same-origin',mode:'same-origin',
      headers:payload?{'Content-Type':'application/json','X-FlowLab-UI':'1'}:{},
      body:payload?JSON.stringify(payload):undefined,signal:AbortSignal.timeout(20000)
    });
    const result=await response.json().catch(()=>null);
    if(!response.ok) throw Object.assign(new Error(result?.error || `工作台请求失败 (${response.status})`),{status:response.status});
    if(!Number.isInteger(result?.revision)||!Array.isArray(result.requirements)||!Array.isArray(result.jobs)) throw Error('未能读取工作台数据');
    result.requirements=byId(result.requirements);
    for(const r of result.requirements) r.actions=byId(r.actions);
    return result;
  }
  function describe(error) {
    return error.name==='TimeoutError'?'连接超时，请检查本机服务。' :
      error instanceof TypeError?'无法连接本机工作台。':error.message;
  }
  async function submit(event) {
    event.preventDefault();
    if(busy||!submitEdit) return;
    const values=Object.fromEntries([...new FormData($('editor'))].map(([k,v])=>[k,v.trim()]));
    const payload=submitEdit(values);
    if(payload.patch&&!Object.keys(payload.patch).length) return $('modal').close();
    busy=true;
    generation++;
    $('failure').hidden=true;
    $('fields').inert=true;
    $('save').disabled=true;
    try {
      const result=await request({revision:editorRevision,...payload});
      $('modal').close();
      const isNew=payload.op==='createRequirement', newAction=payload.op==='addAction';
      if(isNew||newAction) {
        currentId='';
        order='';
        expanded.add(isNew?result.requirements.at(-1).id:payload.requirementId);
        Object.keys(filter).forEach(k=>delete filter[k]);
        chip='all';
        $('query').value='';
      }
      version=null;
      apply(result);
      if(isNew||newAction) {
        const id=isNew?result.requirements.at(-1).id:payload.requirementId;
        [...$('rows').querySelectorAll('[data-do="add"]')].find(b=>b.dataset.key===id)?.scrollIntoView({block:'center'});
      }
      toast(`${names[payload.op]} · 已保存`);
    } catch(error) {
      if(error.status===409) {
        try {
          const fresh=await request();
          pending=fresh;
          notify();
          // Reapply only a field patch, never a decision, to a different revision.
          const old=live();
          const other=fresh.requirements.flatMap(r=>r.actions).find(a=>a.id===currentId);
          const r=fresh.requirements.find(r=>r.id===payload.requirementId);
          if(payload.op==='createRequirement' || (payload.requirementId && JSON.stringify(r)===JSON.stringify(data.requirements.find(x=>x.id===payload.requirementId))) ||
             (old && other && JSON.stringify(old)===JSON.stringify(other))) {
            editorRevision=fresh.revision;
            fail('其他项目有更新。已核对当前内容未变，请再次确认保存。');
          } else {
            fail('此项已在别处修改，草稿仍在。请复制需要保留的内容，关闭后加载更新再编辑。');
            submitEdit=null;
          }
        } catch { fail('版本冲突，暂时无法读取新版。请稍后重试。'); }
      } else fail(describe(error));
    } finally {
      $('fields').inert=false;
      $('save').disabled=!submitEdit;
      busy=false;
    }
  }

  function show() {
    if(!live()) currentId='';
    if(!snapshot()) version=null;
    $('list').hidden=!!currentId;
    $('work').hidden=!currentId;
    if(currentId) renderWork();
    else { stopViewer(); renderList(); }
  }
  function notify() {
    const message=disconnected || (pending?'本机记录有更新，加载后可查看新版。':data?.warning);
    $('notice').hidden=!message;
    $('notice').innerHTML=message?`<span>${esc(message)}</span>${button('reload',pending?'加载更新':'重试','refresh','linkBtn')}`:'';
    $('sync').textContent=disconnected?'连接中断':pending?'有更新':'本机已同步';
    $('sync').classList.toggle('ok',!disconnected&&!pending);
  }
  function apply(fresh) {
    data=fresh;
    pending=null;
    disconnected=false;
    $('loading').hidden=true;
    document.querySelector('[data-do="create"]').disabled=false;
    renderFilters();
    show();
    notify();
  }
  // Job progress has its own clock. A running task never replaces the viewer,
  // history snapshot, form, search box, or the revision used to save that form.
  function syncJobs(jobs) {
    const changed=JSON.stringify(data.jobs)!==JSON.stringify(jobs);
    if(!changed) return;
    const previous=data.jobs;
    data.jobs=jobs;
    if(!currentId) return renderList();
    if(version!==null) return;
    if($('jobProgress')) $('jobProgress').innerHTML=jobProgress([live()],true);
    if($('decisions')) $('decisions').innerHTML=decisions(live());
    if(tab!=='jobs') return;
    const changedFiles=jobs.length!==previous.length||jobs.some((j,i)=>j.id!==previous[i].id||
      JSON.stringify(j.evidence)!==JSON.stringify(previous[i].evidence));
    if(changedFiles) {
      const opened=new Set([...$('panel').querySelectorAll('details[open]')].map(el=>el.parentNode.querySelector('[data-task]').dataset.task));
      const position=$('panel').scrollTop;
      if(live().jobIds.length) $('linked').innerHTML=live().jobIds.map(id=>jobLine(job(id)||{id,title:id,status:'已失效'},true)).join('');
      renderJobs(jobs);
      for(const el of $('panel').querySelectorAll('[data-task]')) {
        if(opened.has(el.dataset.task)) el.closest('.entry').querySelector('details').open=true;
      }
      $('panel').scrollTop=position;
    } else for(const el of $('panel').querySelectorAll('[data-task]')) {
      const j=job(el.dataset.task);
      if(j) el.innerHTML=taskMeta(j);
    }
  }
  async function refresh(manual=false,returning=false) {
    if(busy||hiddenByHost||(!manual&&document.hidden)) return;
    const token=++generation;
    try {
      const fresh=await request();
      if(token!==generation||busy||hiddenByHost) return;
      disconnected=false;
      const changed=JSON.stringify(fresh)!==JSON.stringify(data);
      if(!data||manual) apply(fresh);
      else if(returning||$('modal').open||currentId||document.activeElement?.matches('select,input,textarea')) {
        syncJobs(fresh.jobs);
        const a=live(), label=$('info').querySelector('.blocker');
        if(label && a && !snapshot()) label.textContent=[a.blocker||'阻塞',duration(a)].filter(Boolean).join(' · ');
        pending=JSON.stringify(fresh)!==JSON.stringify(data)?fresh:null;
        notify();
      } else if(changed) apply(fresh);
      else {
        pending=null;
        if(data.requirements.some(r=>r.actions.some(a=>a.blockedSince)) && !document.activeElement?.closest('#grid')) renderList();
        notify();
      }
    } catch(error) {
      if(token!==generation) return;
      if(!data) $('loading').textContent='无法读取需求清单，请重试。';
      disconnected=describe(error);
      notify();
    }
  }
  function host(mode) {
    if(parent===window) {
      if(mode) toast('请从动捕桌面进入工作台，再切换模式。');
      else location.assign('/');
      return;
    }
    parent.postMessage(mode?{type:'flowlab:mode',mode,actionId:currentId,title:live().title}:{type:'flowlab:close'},location.origin);
    stopViewer();
  }
  window.addEventListener('message',event=>{
    if(parent===window||event.origin!==location.origin||event.source!==parent) return;
    const msg=event.data;
    if(msg?.type==='flowlab:hide') {
      hiddenByHost=true;
      stopViewer();
    } else if(msg?.type==='flowlab:return') {
      hiddenByHost=false;
      if(!$('modal').open&&currentId&&msg.actionId===currentId&&Object.hasOwn(modes,msg.mode)) {
        tab='jobs';
        jobMode=msg.mode;
        renderWork();
      } else if(currentId) mountViewer(active());
      refresh(false,true);
    }
  });
  document.addEventListener('visibilitychange',()=>{
    if(document.hidden) stopViewer();
    else if(!hiddenByHost) {
      if(currentId) mountViewer(active());
      refresh();
    }
  });
  window.addEventListener('pagehide',stopViewer);
  function route(cmd,key) {
    const r=data?.requirements.find(item=>item.id===key);
    switch(cmd) {
      case 'close': return host();
      case 'mode': return host(key);
      case 'reload': return refresh(true);
      case 'retry': return mountViewer(active());
      case 'cancel': return $('modal').close();
      case 'create': return editRequirement();
      case 'rename': return editRequirement(r);
      case 'add': return editAction(r);
      case 'action': return editAction(current(),live());
      case 'missing': return dialog('验收缺项',missingForReview(live()).map(s=>`<p>${esc(s)}</p>`).join('')+
        hint('可编辑动作、点击上方工序或在右侧更新条件。参考基准仅用于对照。'));
      case 'step': return editStep(key);
      case 'condition': case 'conditionAdd': return editCondition(key);
      case 'linkJob': case 'unlinkJob': return confirmJob(cmd,key);
      case 'accept': case 'reject': case 'revoke': case 'restore': case 'recheck': return decide(cmd,key);
      case 'preview': version=Number(key); tab='review'; break;
      case 'latest': version=null; break;
      case 'tab': tab=key; break;
      case 'list':
        currentId='';
        version=null;
        if(pending) return apply(pending);
        break;
      case 'open':
        currentId=key;
        version=null;
        jobMode=jobText='';
        tab='review';
        $('info').scrollTop=0;
        break;
      case 'toggle':
        if(expanded.has(key)) expanded.delete(key); else expanded.add(key);
        renderList();
        return;
      case 'sort':
        direction=order===key?-direction:key==='updated'?-1:1;
        order=key;
        return renderList(true);
      case 'quick':
        chip=chip===key?'all':key;
        return renderList(true);
      case 'clear': return clearFilters();
      default: return;
    }
    show();
    $('panel').scrollTop=0;
  }
  document.addEventListener('click',e=>{
    if(busy||$('viewer').contains(e.target)) return;
    const control=e.target.closest('[data-do],[data-row]');
    if(!control) return;
    const {do:cmd,row,key}=control.dataset;
    if(!cmd && !window.getSelection().isCollapsed) return;
    route(cmd||row,key);
  });
  $('editor').addEventListener('submit',submit);
  $('modal').addEventListener('cancel',e=>{if(busy) e.preventDefault();});
  $('query').addEventListener('input',()=>renderList(true));
  $('filters').addEventListener('change',e=>{
    const field=e.target.dataset.filter;
    filter[field]=e.target.value;
    if(field==='project') delete filter.scene;
    renderFilters();
    renderList(true);
    $('filters').querySelector(`[data-filter="${field}"]`)?.focus();
  });
  $('panel').addEventListener('input',e=>{
    if(e.target.id==='jobMode') jobMode=e.target.value;
    else if(e.target.id==='jobText') jobText=e.target.value;
    else return;
    renderJobs(data.jobs);
  });
  refresh(true);
  setInterval(()=>refresh(),15000);
})();
