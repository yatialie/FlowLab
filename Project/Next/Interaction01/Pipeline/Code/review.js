'use strict';
const $ = id => document.getElementById(id);
const data = JSON.parse($('data').textContent);
const names = ['原片','实机'];
const views = (data.movie?[$('left'),$('right')]:[$('left')]).map(el=>el.getContext('2d',{alpha:false}));
const tracks = views.map(()=>{
  const v=document.createElement('video');
  v.muted=true;
  v.playsInline=true;
  v.preload='auto';
  v.hidden=true;
  document.body.append(v);
  return v;
});
const group=data;
let shown=0, target=0, playing=false, loop=false, controller, watchdog;
const last=()=>group.frames-1;
const format=n=>`${Math.floor(n/60)}:${(n%60).toFixed(3).padStart(6,'0')}`;

function display(index) {
  shown=target=index;
  $('frame').value=index;
  $('seek').value=index;
  $('time').value=format(index/group.fps);
  $('studio').dataset.frame=index;
  evidence(index);
}

function stop() {
  controller?.abort();
  clearTimeout(watchdog);
  for (const v of tracks) v.pause();
  playing=false;
  $('play').textContent='播放';
  $('play').setAttribute('aria-label','播放');
  $('status').textContent='已暂停';
}

function failure(message) {
  stop();
  $('warning').firstElementChild.textContent=message;
  $('warning').hidden=false;
  $('loading').hidden=true;
  $('status').textContent='未对齐';
  $('transport').disabled=true;
  delete $('studio').dataset.frame;
  views.forEach(ctx=>ctx.clearRect(0,0,ctx.canvas.width,ctx.canvas.height));
}

function waitFor(v, type, signal) {
  return new Promise((resolve,reject)=>{
    const finish=()=>{ clearTimeout(timer); v.removeEventListener(type,ok); v.removeEventListener('error',bad); signal.removeEventListener('abort',bad); };
    const ok=()=>{ finish(); resolve(); };
    const bad=()=>{ finish(); reject(new Error(names[tracks.indexOf(v)]+'加载失败，请检查视频路径或编码。')); };
    const timer=setTimeout(bad,10000);
    signal.addEventListener('abort',bad,{once:true});
    v.addEventListener(type,ok);
    v.addEventListener('error',bad);
  });
}

async function seek(index,resume=false) {
  stop();
  controller=new AbortController();
  const {signal}=controller;
  const n=target=Math.min(last(),Math.max(0,Math.round(index)));
  $('warning').hidden=true;
  $('status').textContent='对齐中';
  delete $('studio').dataset.frame;
  try {
    await Promise.all(tracks.map(async(v,i)=>{
      if (v.error) throw Error(names[i]+'无法读取，请检查本机视频。');
      if (v.readyState<1) await waitFor(v,'loadedmetadata',signal);
      if (Math.abs(v.duration*group.fps-group.frames)>.2) throw Error(names[i]+'时长发生变化，请重新核对文件。');
      // Seek inside the requested frame rather than on a rounded sample boundary.
      const seconds=(n+.2)/group.fps;
      if (Math.abs(v.currentTime-seconds)>.00001 || v.seeking) {
        v.currentTime=seconds;
        if (v.seeking) await waitFor(v,'seeked',signal);
      }
      if (v.readyState<2) await waitFor(v,'loadeddata',signal);
      if (v.seeking || Math.abs(v.currentTime-seconds)*group.fps>.25) throw Error('帧定位失败，请重新加载。');
    }));
    if (signal.aborted) return;
    views.forEach((ctx,i)=>ctx.drawImage(tracks[i],0,0));
    display(n);
    $('transport').disabled=false;
    $('loading').hidden=true;
    $('status').textContent='已暂停';
    if (resume) await play();
  } catch (error) {
    if (!signal.aborted) failure(error.message);
  }
}

// The two decoders advance independently. Present a pair only when both
// decoded samples carry the same frame number. A late sample cannot shift a pane.
async function play() {
  if (playing) return seek(shown);
  if (shown===last()) return seek(0,true);
  if (!tracks[0].requestVideoFrameCallback) return failure('请用新版 Chrome 或 Edge 查看。');
  const {signal}=controller;
  const stamps=tracks.map(()=>-1);
  const buffers=views.map(({canvas})=>{
    const next=document.createElement('canvas');
    next.width=canvas.width; next.height=canvas.height;
    return next.getContext('2d',{alpha:false});
  });
  playing=true;
  $('play').textContent='暂停';
  $('play').setAttribute('aria-label','暂停');
  $('status').textContent=data.movie?'同帧播放':'原片播放';
  const guard=()=>{
    clearTimeout(watchdog);
    watchdog=setTimeout(()=>{ if (!signal.aborted) seek(shown+1,true); },700);
  };
  tracks.forEach((v,i)=>{
    v.playbackRate=+$('speed').value;
    const sample=(_,meta)=>{
      if (signal.aborted) return;
      stamps[i]=Math.round(meta.mediaTime*group.fps);
      buffers[i].drawImage(v,0,0);
      if (stamps.every(f=>f===stamps[i]) && stamps[i]>shown && stamps[i]<=last()) {
        views.forEach((ctx,k)=>ctx.drawImage(buffers[k].canvas,0,0));
        display(stamps[i]);
        guard();
      }
      id=v.requestVideoFrameCallback(sample);
    };
    let id=v.requestVideoFrameCallback(sample);
    signal.addEventListener('abort',()=>v.cancelVideoFrameCallback(id),{once:true});
    v.addEventListener('ended',()=>loop?seek(0,true):seek(last()),{signal});
    v.addEventListener('error',()=>failure(names[i]+'解码失败，请检查视频。'),{signal});
  });
  try {
    await Promise.all(tracks.map(v=>v.play()));
    if (!signal.aborted) guard();
  } catch {
    if (!signal.aborted) failure('浏览器暂停了本机视频，请重新加载。');
  }
}

function load(frame) {
  stop();
  $('transport').disabled=true;
  $('loading').hidden=false;
  const selected=[group.cameras[$('camera').selectedIndex],group.movie].filter(Boolean);
  selected.forEach((item,i)=>{
    views[i].canvas.width=item.width;
    views[i].canvas.height=item.height;
    const v=tracks[i];
    if (v.getAttribute('src')!==item.url || v.error) {
      v.src=item.url;
      v.load();
    }
  });
  seek(frame);
}

$('retry').onclick=()=>load(target);
$('prev').onclick=()=>seek(target-1);
$('next').onclick=()=>seek(target+1);
$('home').onclick=()=>seek(0);
$('seek').oninput=e=>seek(+e.target.value);
$('frame').onchange=e=>seek(+e.target.value);
$('frame').onfocus=()=>{ if (playing) seek(shown); };
$('frame').onkeydown=e=>{ if (e.key==='Enter') e.target.blur(); };
$('speed').onchange=e=>tracks.forEach(v=>v.playbackRate=+e.target.value);
$('loop').onclick=()=>{ loop=!loop; $('loop').setAttribute('aria-pressed',loop); };
$('play').onclick=()=>{ if ($('studio').dataset.frame) play(); };
$('left').onclick=$('right').onclick=()=>$('play').click();
$('full').onclick=async()=>{
  try { if (document.fullscreenElement) await document.exitFullscreen(); else await $('studio').requestFullscreen(); }
  catch { $('status').textContent='无法进入全屏'; }
};
document.addEventListener('keydown',e=>{
  if (e.altKey||e.ctrlKey||e.metaKey||e.target.matches('input[type=number],select,summary')||$('transport').disabled||$('studio').hidden) return;
  const keys={ArrowLeft:'prev',ArrowRight:'next',Home:'home',' ':'play'};
  if (e.key==='End') { e.preventDefault(); seek(last()); }
  else if (keys[e.key]) { e.preventDefault(); $(keys[e.key]).click(); }
});
document.addEventListener('visibilitychange',()=>{
  if (document.hidden) { if (playing) seek(shown); }
});
window.addEventListener('pagehide',stop);
const statuses={ok:'完成',partial:'部分结果',rejected:'已拒绝',failed:'失败',interrupted:'已中断',running:'运行中'};
const confidence=['缺失','推算','观测'], phases=['未知','自由','触碰候选','持有','松开','离开'];
const owners={L:'左手',R:'右手',LR:'双手'};
const changes=[...new Set([...data.changes,...data.waits])].sort((a,b)=>a-b);
const labels={input:'输入核验',hands:'8.2 手部',vision:'视觉解算',transfer:'动画适配',ue:'UE 回放',play:'按键测试'};
function add(parent,tag,text,style='') {
  const el=document.createElement(tag);
  el.className=style;
  el.textContent=text;
  parent.append(el);
  return el;
}
function facts(row) {
  const parts=[];
  const pair=(label,level,phase)=>parts.push([
    label+' '+confidence[level]+(phase==null?'':' · '+phases[phase+1]),['failed','partial','ok'][level]]);
  if (row.raw.length) {
    const hands=row.raw[$('camera').selectedIndex];
    if(hands) {
      pair('8.2 左',hands[0]);
      pair('8.2 右',hands[1]);
    }
  }
  if(row.prop!=null) {
    pair('道具',row.prop);
    pair('解算左',...row.L);
    pair('解算右',...row.R);
  }
  if(row.visible!=null) {
    parts.push([!row.visible?'目标隐藏':row.owner?'接管 · '+owners[row.owner]:'目标无接管',row.visible?'':'partial']);
    parts.push(['回放手部 · '+(['隐藏','左','右','双手'][+row.hands[0]+2*row.hands[1]]),'']);
  }
  return parts;
}
function evidence(n) {
  $('evidence').replaceChildren();
  for(const [label,style] of facts(data.samples[n])) add($('evidence'),'span',label,style);
  let lo=0, hi=changes.length;
  while(lo+1<hi) {
    const mid=(lo+hi)>>1;
    if(changes[mid]<=n) lo=mid; else hi=mid;
  }
  $('marks').selectedIndex=lo;
  $('prior').disabled=n===0;
  $('after').disabled=hi===changes.length;
}
function timeline() {
  const wait=new Set(data.waits);
  $('marks').replaceChildren();
  for (const n of changes) {
    const text=facts(data.samples[n]).map(a=>a[0]).join('　');
    $('marks').append(new Option(`F${n}　${wait.has(n)?'等待点　':''}${text}`,n));
  }
}
$('marks').onchange=e=>seek(+e.target.value);
$('prior').onclick=()=>seek(changes[$('marks').selectedIndex-(+($('marks').value)==shown?1:0)]||0);
$('after').onclick=()=>seek(changes[$('marks').selectedIndex+1]??last());
$('camera').onchange=()=>{timeline();load(target);};
$('result').textContent=statuses[data.status];
$('result').className=data.status;
if(data.demo) $('demo').href=data.demo.url;
$('demo').hidden=!data.demo;
for(const [step,title] of Object.entries(labels)) {
  const status=data.stages[step]||(step==='hands'&&Object.entries(data.stages).find(([k,v])=>k.startsWith('hands/')&&v!=='ok')?.[1]);
  if(!status && step==='play') continue;
  add($('progress'),'span',title+' · '+(statuses[status]||'未执行'),status||'');
}
const notes=[...new Set(data.reasons)];
if(data.cameras.length>1) notes.push('双机按共同帧号对齐，未验证曝光同步。');
if(data.demo&&!data.waits.length) notes.push('无等待点，未测试中途继续。');
if(data.space==='estimated'&&!notes.some(s=>s.includes('单机'))) notes.unshift('估计空间 · 深度与尺度未实测。');
if(!data.movie && data.frames) notes.push('只显示原片和已核实的证据。');
$('message').className=notes.length?'warn':'';
$('message').textContent=notes.join('　')||'已按原片时钟对齐。动画效果仍需复核。';
for(const item of data.files) {
  const a=add($('files'),'a',item.name);
  a.href=item.url; a.setAttribute('download','');
  if(item.name.endsWith('.ahp')) {
    const raw=item.name.startsWith('hands/');
    const link=add($('downloads'),'a',raw?'8.2 原始骨骼 · 机位 '+(1+Number(item.name.split('/')[1])):'适配后骨骼');
    link.href=item.url;
    link.download=raw?'Original-'+item.name.split('/')[1]+'.ahp':'Performance.ahp';
  }
}
$('replay').hidden=!data.movie;
$('absent').hidden=!!data.movie;
if(!data.frames) $('studio').hidden=true;
else {
  $('camera').replaceChildren(...data.cameras.map(t=>new Option(t.label)));
  $('camera').disabled=data.cameras.length===1;
  $('seek').max=$('frame').max=last();
  $('last').textContent='/ '+last();
  $('clock').textContent=`${data.frames} 帧 · ${+data.fps.toFixed(4)} fps`;
  timeline();
  load(0);
}
