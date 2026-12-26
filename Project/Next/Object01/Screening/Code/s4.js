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
const group=data.group;
let shown=0, target=0, playing=false, loop=false, controller, watchdog;
const last=()=>group.frames-1;
const format=n=>`${Math.floor(n/60)}:${(n%60).toFixed(3).padStart(6,'0')}`;

function display(index) {
  shown=target=index;
  boundary(index);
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

const selected=()=>group.cases[$('take').selectedIndex];
function boundary(frame) {
  const {attach,locked}=data.timelines[selected().edition];
  const inside=span=>frame>=span[0] && frame<span[1];
  $('cup').classList.toggle('on',inside(attach));
  $('finger').classList.toggle('on',inside(locked));
  const prop=inside(attach)?'已接管':frame<attach[0]?'未接管':'已解绑';
  const fingers=inside(locked)?'已锁定':frame<locked[0]?'未锁定':'已解锁';
  $('phase').textContent='杯子'+prop+' · 手指'+fingers;
}

function comparison(frame) {
  const release=selected().edition;
  const {marks,attach,locked,peakMm}=data.timelines[release];
  $('version').textContent=release==='S4'?'统一世界轴':'前版';
  $('cup').textContent=`接管 F${attach[0]}–${attach[1]-1}`;
  $('finger').textContent=`锁指 F${locked[0]}–${locked[1]-1}`;
  $('marks').replaceChildren(...marks.map(([n,text])=>{
    const button=document.createElement('button'), id=document.createElement('b');
    button.value=n;
    id.textContent='F'+n;
    button.append(id,text);
    if(n===153 && release==='S4') {
      button.className='risk';
      button.title=`F152 到 F153，缩小移位档腕部位移最大，达 ${peakMm} 毫米。`;
    }
    button.onclick=()=>seek(n);
    return button;
  }));
  $('badge').textContent=release==='S4'?'撤手复查':'S3 前版';
  $('summary').textContent=release==='S4'?
    `F152 → F153 撤手加快。缩小移位档最明显，腕部位移 ${peakMm} 毫米。`:
    'S3 标准杯 · 程序接管与手型锁定时段重合。';
  $('limit').textContent=release==='S4'?
    'S4 沿用双机识别，将手腕和杯子统一到 UE 世界轴。程序接管、几何锁指都不能证明皮肤接触。':
    '此处使用 S3 自身的动作标记。切回 S4 可对照同帧的世界轴和接管边界。';
  load(frame);
}

function switchMode(solo) {
  stop();
  $('demo').pause();
  $('studio').hidden=$('tips').hidden=solo;
  $('solo').hidden=!solo;
  $('current').setAttribute('aria-pressed',!solo);
  $('interactive').setAttribute('aria-pressed',solo);
  document.body.classList.toggle('native43',!solo);
  if(solo) {
    const clip=data.interactive;
    $('demoError').hidden=true;
    $('demo').src=clip.url;
    $('clock').textContent='独立时钟　·　'+format(clip.frames/clip.fps);
    $('badge').textContent='S4 交互';
    $('summary').textContent='按 E 拿起和放回 · 游戏控制杯子的接管与释放';
    $('limit').textContent='这段实录按实际按键时序播放，与原片的帧号分开。';
    return;
  }
  $('clock').textContent=`${group.frames} 帧　·　${group.fps} fps　·　${format(group.frames/group.fps)}`;
  comparison(Number($('frame').value));
}

$('scope').textContent=data.preview?'隔离预览':'双机识别 · 受控测试';
$('origin').textContent='CupLab R1';
$('camera').replaceChildren(...group.cameras.map(t=>new Option(t.label)));
$('take').replaceChildren(...group.cases.map(t=>new Option(t.label)));
$('camera').onchange=()=>load(target);
$('take').onchange=()=>comparison(target);
$('seek').max=$('frame').max=last();
$('frame').value=group.start;
$('last').textContent='/ '+last();
$('interactive').hidden=!data.interactive;
$('demo').onerror=()=>{ $('demoError').hidden=false; };
$('current').onclick=()=>switchMode(false);
$('interactive').onclick=()=>switchMode(true);
$('launch').textContent=data.preview?'':'Play.cmd 启动按 E 交互，Replay.cmd 按原时钟回放。V 换视角，1 / 2 换尺寸，T 换位置，空格暂停，R 重来。';
switchMode(false);
