'use strict';
const $=id=>document.getElementById(id);
const canvas=$('frame'), pen=canvas.getContext('2d');
const coordinates=[...document.querySelectorAll('#roiRow input')];
const rgb=[...document.querySelectorAll('#colors input[type=number]')];
let views=[null,null],index=0,dual=false,ready=false,busy=false,running=false,drag=null,poll;
const current=()=>views[index];
const geo={source:'box',target:'box'};
const parsed=input=>input.value.trim()===''?null:Number(input.value);
const titles={input:'核对输入',vision:'解算手和道具',transfer:'适配动画',ue:'独立 UE 回放',play:'交互测试'};
const labels={saved:'任务已保存',running:'正在处理',ok:'本批次运行完成',partial:'已生成部分结果',rejected:'未通过检查',failed:'运行失败',interrupted:'运行中断'};

function error(text='') {
  $('error').textContent=text;
  $('error').hidden=!text;
}
function enabled() {
  const locked=busy||running||!ready;
  document.querySelector('main').inert=locked;
  $('import').disabled=locked;
  $('save').disabled=$('run').disabled=locked;
  const v=current();
  coordinates.forEach(input=>input.disabled=!v);
  $('reset').disabled=!v?.roi;
}
async function call(action,argument=null) {
  const response=await window.pywebview.api.invoke(action,argument);
  if(!response.ok) throw Error(response.message);
  return response.value;
}
async function action(message,fn) {
  if(busy||running||!ready) return;
  error();
  const old=$('status').textContent;
  $('status').textContent=message;
  busy=true;
  enabled();
  try {
    await fn();
  } catch(e) { error(e.message); }
  finally {
    if($('status').textContent===message) $('status').textContent=old;
    busy=false;
    enabled();
  }
}

function setShape(name,shape,values=[]) {
  const block=$(name);
  geo[name]=shape;
  const round=shape==='cylinder', inherited=name==='target'&&$('same').checked;
  for(const b of block.querySelectorAll('[data-shape]')) {
    b.setAttribute('aria-pressed',shape===b.dataset.shape);
    b.disabled=inherited;
  }
  const dims=block.querySelector('.dims');
  dims.classList.toggle('round',round);
  dims.replaceChildren();
  for(const [i,text] of (round?['直径 X / Y','高度 Z']:['长度 X','宽度 Y','高度 Z']).entries()) {
    const field=document.createElement('label'),el=document.createElement('input');
    field.textContent=text;
    el.type='number';el.min='0';el.step='any';el.placeholder='cm';
    el.value=values[round&&i===1?2:i]??'';
    el.disabled=inherited;
    if(name==='source') el.oninput=synchronize;
    field.append(el);
    dims.append(field);
  }
}
function dimensions(name) {
  const d=[...$(name).querySelectorAll('.dims input')].map(parsed);
  return geo[name]==='cylinder'?[d[0],d[0],d[1]]:d;
}
function synchronize() {
  if($('same').checked) setShape('target',geo.source,dimensions('source'));
}
function shape(name) {
  const size_cm=dimensions(name);
  if(size_cm.some(x=>!Number.isFinite(x)||x<=0)) throw Error((name==='source'?'源':'目标')+'道具的尺寸必须是正数，单位厘米。');
  return {shape:geo[name],size_cm};
}
function setRGB(values) {
  values.forEach((v,i)=>rgb[i].value=v);
  $('color').value='#'+values.map(v=>v.toString(16).padStart(2,'0')).join('');
}
function readRGB() {
  const values=rgb.map(parsed);
  if(!values.every(v=>Number.isInteger(v)&&v>=0&&v<=255)) throw Error('目标颜色 R、G、B 均须为 0–255 的整数。');
  return values;
}
for(const name of ['source','target']) {
  for(const b of $(name).querySelectorAll('[data-shape]')) b.onclick=()=>{
    if(b.dataset.shape!==geo[name]) setShape(name,b.dataset.shape,dimensions(name));
    if(name==='source') synchronize();
  };
}
$('same').onchange=()=>{
  if($('same').checked) synchronize();
  else setShape('target',geo.target,dimensions('target'));
};
$('color').oninput=e=>setRGB(e.target.value.slice(1).match(/../g).map(v=>parseInt(v,16)));
rgb.forEach(input=>input.onchange=()=>{try{setRGB(readRGB());error();}catch(e){error(e.message);}});
setRGB([117,184,174]);
setShape('source','box');
synchronize();

function calibration() {
  const v=current();
  if(!v) return;
  v.angle=$('fov').value.trim();
  v.transform=$('pose').value.trim();
}
function paint(rect) {
  const v=current();
  if(!v) return;
  pen.drawImage(v.bitmap,0,0,canvas.width,canvas.height);
  if(!rect) return;
  const [x,y,w,h]=rect;
  const sx=canvas.width/v.width, sy=canvas.height/v.height;
  const scale=canvas.width/Math.max(1,canvas.clientWidth);
  pen.save();
  pen.fillStyle='#06111962';
  pen.beginPath();
  pen.rect(0,0,canvas.width,canvas.height);
  pen.rect(x*sx,y*sy,w*sx,h*sy);
  pen.fill('evenodd');
  pen.strokeStyle='#78ffd6';
  pen.lineWidth=2*scale;
  pen.strokeRect(x*sx,y*sy,w*sx,h*sy);
  pen.fillStyle='#c0ffec';
  for(const a of [x,x+w]) for(const b of [y,y+h]) pen.fillRect(a*sx-3*scale,b*sy-3*scale,6*scale,6*scale);
  pen.restore();
}
function updateRect(rect) {
  coordinates.forEach((input,i)=>input.value=rect?.[i]??'');
  $('reset').disabled=!rect;
  paint(rect);
}
function drawView() {
  const v=current();
  $('file').textContent=v?v.name:'尚未选择视频';
  $('file').title=v?.name||'';
  $('info').textContent=v?`${v.width} × ${v.height} · ${v.frames} 帧 · ${+v.fps.toFixed(3)} fps`:'';
  $('pick').textContent=v?'更换视频':'选择 MP4';
  $('mono').setAttribute('aria-pressed',!dual);
  $('stereo').setAttribute('aria-pressed',dual);
  $('cameras').hidden=!dual;
  document.querySelectorAll('[data-index]').forEach((b,i)=>{
    b.setAttribute('aria-pressed',i===index);
    b.textContent='机位 '+(i+1)+(views[i]?.roi?' ✓':'');
  });
  $('cameraHelp').textContent=dual?'双机须逐机填写视场角和位姿':'单机可选，未知请留空';
  $('fov').placeholder=dual?'必填':'自动估计';
  $('fov').value=v?.angle||'';
  $('pose').value=v?.transform||'';
  $('fov').disabled=$('pose').disabled=!v;
  $('hint').textContent=(dual?'请确认双机已同步。':'单机深度为估计值。')+
    ($('stage').value==='ue'?'使用 8.2 和 UE。':'使用 8.2 识别。');
  $('notice').textContent=$('edition').value==='Vision2'?'诊断轨迹需人工复核，不能直接作为成品验收。':'原版结果也需人工复核。';
  $('pickEmpty').hidden=!!v;
  canvas.hidden=!v;
  if(v) {
    canvas.width=v.bitmap.naturalWidth;
    canvas.height=v.bitmap.naturalHeight;
  }
  updateRect(v?.roi);
  enabled();
}
function switchView(stereo,i) {
  calibration();
  dual=stereo;
  index=i;
  drag=null;
  drawView();
}
function freshSelection(text) {
  $('status').textContent=text;
  $('status').dataset.state='';
  $('detail').textContent=$('detail').title='保存时创建新目录，原文件保持不变';
  $('folder').hidden=$('review').hidden=true;
}
$('mono').onclick=()=>switchView(false,0);
$('stereo').onclick=()=>switchView(true,index);
$('edition').onchange=$('stage').onchange=()=>switchView(dual,index);
document.querySelectorAll('[data-index]').forEach(b=>b.onclick=()=>switchView(true,+b.dataset.index));
function point(e) {
  const rect=canvas.getBoundingClientRect(), v=current();
  const map=(x,width,total)=>Math.max(0,Math.min(total,Math.round(x*total/width)));
  return [map(e.clientX-rect.left,rect.width,v.width),map(e.clientY-rect.top,rect.height,v.height)];
}
function rectangle(e) {
  const [x,y]=point(e);
  return [Math.min(x,drag.x),Math.min(y,drag.y),Math.abs(x-drag.x),Math.abs(y-drag.y)];
}
canvas.onpointerdown=e=>{
  if(e.button!==0||!current()) return;
  canvas.setPointerCapture(e.pointerId);
  const [x,y]=point(e);
  drag={x,y,id:e.pointerId};
};
canvas.onpointermove=e=>{ if(drag?.id===e.pointerId) updateRect(rectangle(e)); };
canvas.onpointerup=e=>{
  if(drag?.id!==e.pointerId) return;
  const rect=rectangle(e);
  drag=null;
  canvas.releasePointerCapture(e.pointerId);
  if(Math.min(...rect.slice(2))<6) error('框选范围过小，请至少框出 6 × 6 像素。');
  else {current().roi=rect;error();}
  switchView(dual,index);
};
canvas.onpointercancel=()=>{drag=null;updateRect(current()?.roi);};
$('reset').onclick=()=>{ current().roi=null;switchView(dual,index); };
coordinates.forEach(el=>el.oninput=()=>{
  const rect=coordinates.map(parsed);
  current().roi=rect;
  $('reset').disabled=false;
  paint(rect.every(Number.isFinite)?rect:null);
});
new ResizeObserver(()=>{if(!drag&&current()) paint(current().roi);}).observe(canvas);

async function viewOf(item) {
  const bitmap=new Image();
  bitmap.src=item.image;
  await bitmap.decode();
  return {...item,bitmap,angle:item.hfov==null?'':String(item.hfov),transform:item.pose?item.pose.join(', '):''};
}
$('pick').onclick=$('pickEmpty').onclick=()=>action('正在核对视频与首帧…',async()=>{
  const item=await call('choose','video');
  if(!item) return;
  views[index]=await viewOf(item);
  drawView();
  freshSelection('请在首帧拖框，圈住道具');
});
$('import').onclick=()=>action('正在读取任务…',async()=>{
  const job=await call('choose','job');
  if(!job) return;
  const loaded=await Promise.all(job.views.map(viewOf));
  dual=loaded.length===2;
  views=[loaded[0],loaded[1]||null];
  index=0;
  if(job.edition) {
    $('edition').value=job.edition;
    $('stage').value=job.stage;
  }
  const t=job.target||job.source;
  $('same').checked=t.shape===job.source.shape&&t.size_cm.every((x,i)=>x===job.source.size_cm[i]);
  setShape('source',job.source.shape,job.source.size_cm);
  setShape('target',t.shape,t.size_cm);
  setRGB(t.color||[178,149,86]);
  drawView();
  freshSelection('已导入，核对首帧和道具尺寸');
});
function form() {
  calibration();
  const items=views.slice(0,dual?2:1).map((v,i)=>{
    if(!v||!v.roi||v.roi.some(x=>!Number.isInteger(x))) throw Error(`请选择机位 ${i+1} 的视频并框选道具。`);
    const entry={token:v.token,roi:v.roi};
    if(v.angle) entry.hfov=Number(v.angle);
    if(v.transform) {
      const pose=v.transform.split(/[\s,，]+/).map(Number);
      if(pose.length!==7||!pose.every(Number.isFinite)) throw Error(`机位 ${i+1} 的位姿需要 7 个数。`);
      entry.pose=pose;
    }
    if(dual&&(entry.hfov==null||entry.pose==null)) throw Error(`请补齐机位 ${i+1} 的视场角与世界位姿。`);
    return entry;
  });
  return {views:items,source:shape('source'),target:{...shape('target'),color:readRGB()}};
}
function showStatus(r) {
  if(!r) return;
  clearTimeout(poll);
  const step=r.step.startsWith('hands/')?'手部识别 · 机位 '+(Number(r.step.split('/')[1])+1):titles[r.step];
  running=r.running;
  $('status').dataset.state=r.status;
  $('status').textContent=[r.edition,labels[r.status]||r.status,step,r.name].filter(Boolean).join(' · ');
  const note=r.reasons.join('　')||(running?'处理期间请勿启动其他重任务。':r.status==='saved'?'已生成 Input 下的 job.json 和视频副本。':
      r.status==='failed'?'请打开目录查看 launcher.log。':'可打开审片页查看已核对结果。');
  $('detail').textContent=$('detail').title=note;
  $('folder').hidden=running;
  $('review').hidden=!r.review;
  enabled();
  if(running) poll=setTimeout(refresh,1400);
}
async function refresh() {
  try { showStatus(await call('status')); }
  catch(e) { error(e.message); if(running) poll=setTimeout(refresh,2400); }
}
for(const id of ['save','run']) $(id).onclick=()=>action('正在验证并创建新目录…',async()=>{
  const result=await call('create',{form:form(),stage:id==='run'?$('stage').value:'save',edition:$('edition').value});
  showStatus(result);
});
for(const id of ['folder','review']) $(id).onclick=()=>action('正在打开…',()=>call('open',id));
for(const id of ['overview','register','calibrate']) $(id).onclick=async()=>{
  error();
  try {await call('open',id);} catch(e){ error(e.message); }
};
function connect() {
  if(ready||!window.pywebview?.api?.invoke) return;
  ready=true;
  $('status').textContent='选择视频或导入任务';
  drawView();
  refresh();
}
window.addEventListener('pywebviewready',connect);
drawView();
connect();
