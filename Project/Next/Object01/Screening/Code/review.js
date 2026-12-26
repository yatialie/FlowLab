'use strict';
const $ = id => document.getElementById(id);
const data = JSON.parse($('data').textContent);
const names = ['原片','实机'];
const views = [$('left'),$('right')].map(el=>el.getContext('2d',{alpha:false}));
const tracks = views.map(()=>{
  const v=document.createElement('video');
  v.muted=true;
  v.playsInline=true;
  v.preload='auto';
  v.hidden=true;
  document.body.append(v);
  return v;
});
let group, shown=0, target=0, playing=false, loop=false, controller, watchdog;
const last=()=>group.frames-1;
const format=n=>`${Math.floor(n/60)}:${(n%60).toFixed(3).padStart(6,'0')}`;

function display(index) {
  shown=target=index;
  $('frame').value=index;
  $('seek').value=index;
  $('time').value=format(index/group.fps);
  $('studio').dataset.frame=index;
  for (const mark of $('marks').children) mark.classList.toggle('active', +mark.value===index);
}

function stop() {
  controller?.abort();
  clearTimeout(watchdog);
  for (const v of tracks) v.pause();
  playing=false;
  $('play').classList.remove('playing');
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
  const stamps=[-1,-1];
  const buffers=views.map(({canvas})=>{
    const next=document.createElement('canvas');
    next.width=canvas.width; next.height=canvas.height;
    return next.getContext('2d',{alpha:false});
  });
  playing=true;
  $('play').classList.add('playing');
  $('play').setAttribute('aria-label','暂停');
  $('status').textContent='同帧播放';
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
      if (stamps[0]===stamps[1] && stamps[i]>shown && stamps[i]<=last()) {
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
  const selected=[group.cameras[$('camera').selectedIndex],group.cases[$('take').selectedIndex]];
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

function selectGroup(mode) {
  stop();
  const old=mode==='legacy', solo=mode==='interactive';
  $('demo').pause();
  $('studio').hidden=solo;
  $('solo').hidden=!solo;
  $('tips').hidden=solo;
  for (const tab of document.querySelectorAll('nav button')) tab.setAttribute('aria-pressed',tab.id===mode);
  group=data.reels[old?1:0];
  document.body.classList.toggle('legacy',old);
  document.body.classList.toggle('native43',!solo &&
    [...group.cameras,...group.cases].every(t=>t.width*3===t.height*4));
  if (solo) {
    $('demoError').hidden=true;
    $('demo').src=data.interactive.url;
    $('clock').textContent='独立时钟　·　'+format(data.interactive.frames/data.interactive.fps);
    $('badge').textContent=data.trial?'旧版实录':data.preview?'隔离预览':'交互实录';
    $('summary').textContent=data.trial?'CupLab R1 · 旧版按 E 交互试跑':data.play+' · 按 E 拿起及放回';
    $('limit').textContent=data.play==='S3-Play'?
      '一版留档。侧后方可见试验场黑边，牙刷顶部出画。此片使用独立时钟。':
      data.play==='S3-Play2'?'二版留档。每轮约 2.14 毫米的落点偏差会带入下一轮，长时间可能累积。此片使用独立时钟。':
      '独立时钟。放回时程序将杯底平滑对准原位。游戏接管与松开由程序控制，不能据此判定皮肤接触时刻。';
    return;
  }
  $('origin').textContent=old||data.trial?'剧情第 08 场':'CupLab R1';
  $('version').textContent=old?'S2-BC':data.trial?'S2 · A 机识别':'S3 · 双机适配';
  $('clock').textContent=`${group.frames} 帧　·　${+group.fps.toFixed(3)} fps　·　${format(group.frames/group.fps)}`;
  $('camera').replaceChildren(...group.cameras.map(t=>new Option(t.label)));
  $('take').replaceChildren(...group.cases.map(t=>new Option(t.label)));
  $('take').disabled=group.cases.length===1;
  $('seek').max=$('frame').max=last();
  $('last').textContent='/ '+last();
  $('marks').replaceChildren(...group.marks.map(([frame,text])=>{
    const button=document.createElement('button'), id=document.createElement('b');
    id.textContent='F'+frame;
    button.value=frame;
    button.append(id,text);
    button.onclick=()=>seek(frame);
    return button;
  }));
  $('badge').textContent=old?'旧版失败':data.trial?'隔离试跑':data.preview?'隔离预览':'UE 受控测试';
  $('summary').textContent=old?'F79 起右手消失，牙缸悬空。':data.trial?
    '当前使用旧版 S1 / S2 视频检查审片功能，未载入 S3 成果。':
    '原片为 CupLab R1 已有的按 E 程序动画，非剧情 08 或真人录像。';
  $('limit').textContent=old?
    '原剧情走向水池，没有演出完整放回。B、C 双机辅助回放无法证实松手，不能把手部失跟算作放下。':
    data.trial?'原片可切换机位，实机由 A 机识别结果驱动。持握时使用程序约束，旧剧情无法证实松手。':
    'FlowLab 8.2 仅用双机 RGB 和标定。握姿由几何约束生成，程序接管和松开不代表皮肤接触时刻。';
  load(group.start);
}

$('current').textContent=data.trial?'旧素材 · 界面试跑':data.preview?'S3 · 四档预览':'S3 · 受控拿放';
$('interactive').hidden=!data.interactive;
$('launch').textContent=data.trial||data.preview?'':'同目录 Play.cmd 启动按 E 交互，Replay.cmd 按原时钟回放。V 换视角，1 / 2 换尺寸，T 换位置，空格暂停，R 重来。';
$('demo').onerror=()=>{ $('demoError').hidden=false; };
for (const tab of document.querySelectorAll('nav button')) tab.onclick=()=>selectGroup(tab.id);
$('camera').onchange=$('take').onchange=()=>load(target);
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
  if (document.hidden) { $('demo').pause(); if (playing) seek(shown); }
});
window.addEventListener('pagehide',stop);
selectGroup('current');
