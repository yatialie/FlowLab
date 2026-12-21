import { $, formatBytes } from "/static/js/utils.js";
import { createTransport } from "./transport.js";
import { createStage } from "./stage.js";
import { sourceOverlay } from "./overlay.js";

const root=document.body, workspace=document.querySelector(".workspace");
const template=$("handWorkspace").content;
const move=(id,host)=>host.append(template.getElementById(id));
document.querySelector(".workspace-tab").replaceWith(template.getElementById("flModes"));
for (const id of ["hSource","hView","hTimeline"]) move(id,workspace);
for (const id of ["hHistory","hProps"]) move(id,workspace.querySelector(".properties-editor"));
for (const id of ["hFooter","hSave"]) move(id,root);

const set=(id,text)=>$(id).textContent=text;
const show=(id,visible)=>$(id).hidden=!visible;
const btn=(label,fn,cls="")=>{
  const b=document.createElement("button");b.type="button";b.className=cls;
  b.textContent=label;b.onclick=fn;return b;
};
function error(text="") {
  set("hError",text);show("hError",!!text);
  if(text)$("hError").scrollIntoView({block:"nearest"});
}
function protect(fn) {
  return async (...args)=>{try{return await fn(...args);}catch(e){error(e.message);}};
}
const endpoint=(id,kind)=>"/hands/jobs/"+id+"/media/"+kind;
async function api(path,body) {
  const r=await fetch("/hands/jobs"+path,body?{method:"POST",body,headers:{"X-FlowLab-UI":"1"}}:{});
  const data=await r.json().catch(()=>({}));
  if(!r.ok)throw Error(data.error || (r.status===413?"文件过大，请选择小于 1 GB 的素材。":"本机服务暂时不可用，请刷新。"));
  return data;
}
const stateLabels={running:"识别中",stopping:"停止中",done:"已完成",failed:"未完成",interrupted:"已中断",cancelled:"已停止"};
const presets={near:"8.2 近景",game:"8.1 游戏",real:"8.1 实录"};
const evidence=["无输出","直接检出","跨帧推算"];
const qualifiers=["","","弱证据","时序","暗部补检","光流","暂不显示","边缘补检","遮挡"];
const formats={fbx:"FBX 动画",blend:"Blender 工程",motion:"UE 动作流 · AHP",npz:"手部数据 · NPZ",ue:"UE 录像",compare:"同步对比视频",track:"跟踪状态 · CSV",fingers:"手指证据 · CSV",review:"复查点 · CSV",report:"识别报告 · MD"};
let job=null, file=null, sourceUrl="", blob=null, screen="mesh", side="both";
let stage=null, loading=null, stageReady=false, hasOpened=false, selecting=0, listing=0;
let running=null, submitting=false, timer=0, results=[], lastSide="";
const active=()=>root.classList.contains("fl-hands");
const busy=j=>j?.status==="running"||j?.status==="stopping";
const has=k=>job?.files?.includes(k);
const transport=createTransport(onFrame,error);
const landmarks=sourceOverlay();
const hMenu=btn("导出手部动作…",()=>save(),"h-menu");
$("menuFbx").after(hMenu);
function overlay(message) { set("hOverlay",message);show("hOverlay",!!message); }
function selectButtons(group,key,value) {
  for(const b of $(group).querySelectorAll("button")) b.setAttribute("aria-pressed",String(b.dataset[key]===value));
}
function updateActions() {
  const canStart=!!(file||job?.source);
  $("hStart").disabled=!canStart || !!running || submitting;
  set("hStart",submitting?"正在导入…":busy(job)?"正在识别…":running?"查看运行中的任务":job?"重新识别":"开始手部识别");
  if(running && running!==job?.id) $("hStart").disabled=false;
  for(const id of ["hImport","hClear","hDefaults","hPreset","hQuality","hFov","hRecord"]) $(id).disabled=submitting;
  $("hBlend").disabled=submitting || $("hPreset").value==="near";
  $("flHands").classList.toggle("busy",!!running);
  $("hExport").disabled=hMenu.disabled=!job?.files?.length;
  $("hLaunch").disabled=!has("motion");
  for(const b of $("hViews").children) {
    const k=b.dataset.screen;
    b.disabled=k==="mesh" ? !stageReady : k==="source" ? !sourceUrl : !has(k);
  }
  for(const b of document.querySelectorAll("#hFocus button,#hTools button"))b.disabled=!stageReady;
  $("hExpand").disabled=!sourceUrl;
  $("hStop").disabled=job?.status!=="running";
}
function options(d) {
  if(d) {
    $("hPreset").value=d.preset;
    $("hQuality").value=d.quality;
    $("hFov").value=d.fov??"";
    $("hRecord").checked=d.movie;
    $("hBlend").checked=d.blend;
  }
  const near=$("hPreset").value==="near";
  if(near)$("hBlend").checked=true;
  show("hFixed",near);
  set("hLensNote",job?.angle?"本次水平视角 "+Number(job.angle).toFixed(1)+"° · 留空自动估算":"可填 10° 至 155°，留空自动估算。");
  set("hState","AutoHands "+presets[$("hPreset").value]+($("hQuality").value==="full"?"   ·   FAH-L":"   ·   FAH-S"));
  updateActions();
}
$("hDefaults").onclick=()=>{$("hForm").reset();options();};
$("hPreset").onchange=$("hQuality").onchange=()=>options();

function describe() {
  const d=job;
  show("hStatus",!!d);
  if(!d)return;
  $("hStatus").dataset.status=d.status;
  set("hMessage",d.message);
  set("hPercent",d.progress+"%");
  $("hProgress").value=d.progress;
  const seconds=d.elapsed??(busy(d)?(Date.now()/1000-d.created):0);
  set("hElapsed",seconds?Math.floor(seconds/60)+" 分 "+Math.floor(seconds%60)+" 秒":"");
  set("hDetail",busy(d)?[d.detail,"请保持窗口开启"].filter(Boolean).join(" · "):d.status==="done"?
    [d.files?.includes("fbx")?"FBX":"",d.files?.includes("blend")?"Blender":"","AHP",d.files?.includes("ue")?"UE 录像":""].filter(Boolean).join("  ·  "):"");
  show("hStop",busy(d));
  set("hFolder",d.status==="done"?"打开输出目录":"打开任务目录");
}

function onFrame(i) {
  const t=job?.tracks;
  if(!t)return;
  landmarks.paint(i);
  set("hFrame","第 "+(i+1)+" 帧 · F"+i);
  $("hFrame").title="界面从第 1 帧计数，UE 录像和 CSV 从 F0 计数";
  const pair=t.L[i]+t.R[i]+(job.states?.L[i]||"")+(job.states?.R[i]||"");
  if(lastSide!==pair) {
    lastSide=pair;
    for(const k of ["L","R"]) {
      const type=Number(t[k][i]), tag=$("hTag"+k);
      const state=job.states?.[k][i], detail=qualifiers[state];
      tag.textContent=evidence[type]+(detail?" · "+detail:"");
      tag.style.color=state==="2"?"var(--model-warning)":["var(--muted)","var(--direct)","var(--estimated)"][type];
    }
  }
  const current=$("hMarks").querySelector("[aria-current=true]");
  if(current && current.dataset.frame!==String(i)) current.removeAttribute("aria-current");
  $("hMark"+i)?.setAttribute("aria-current","true");
  if(screen!=="mesh" || !stageReady) return;
  const shown=stage.frame(i,t);
  overlay(shown?"":(side==="both"?"双手":side==="L"?"左手":"右手")+"在这一帧没有输出");
}
function tracks() {
  const rows=job?.tracks;
  show("hTracking",!!rows);show("hEmptyTrack",!rows);show("hReview",!!rows);
  $("hHands").replaceChildren();$("hMarks").replaceChildren();lastSide="";set("hFrame","");
  if(!rows)return;
  for(const k of ["L","R"]) {
    const block=document.createElement("div");
    block.innerHTML='<div class="h-between"><span class="h-side">'+(k==="L"?"左手":"右手")+' <small>'+k+
      '</small></span><b id="hTag'+k+'"></b></div><div class="h-summary"></div>';
    for(const value of ["1","2","0"]) {
      const span=document.createElement("span");
      span.textContent=rows[k].split(value).length-1;
      block.lastElementChild.append(span);
    }
    $("hHands").append(block);
  }
  set("hMarkCount",job.marks.length);
  for (const frame of job.marks) {
    const b=btn(String(frame+1),()=>transport.seek(frame));
    b.id="hMark"+frame;b.dataset.frame=frame;b.title="第 "+(frame+1)+" 帧";
    $("hMarks").append(b);
  }
  $("hPrevMark").disabled=$("hNextMark").disabled=!job.marks.length;
  $("hInferred").disabled=!rows.L.includes("2")&&!rows.R.includes("2");
}
function nextMark(dir) {
  const marks=job.marks;
  const target=dir>0?marks.find(i=>i>transport.frame):marks.findLast(i=>i<transport.frame);
  transport.seek(target??(dir>0?marks[0]:marks.at(-1)));
}
$("hPrevMark").onclick=()=>nextMark(-1);
$("hNextMark").onclick=()=>nextMark(1);
$("hInferred").onclick=()=>{
  const {L,R}=job.tracks;
  for(let j=1;j<=L.length;j++) {
    const i=(transport.frame+j)%L.length;
    if([L,R].some(row=>row[i]==="2"&&row[i-1]!=="2"))return transport.seek(i);
  }
};
function showView(key) {
  screen=key;
  const mesh=key==="mesh";
  const url=mesh?null:key==="source"?sourceUrl:endpoint(job.id,key);
  selectButtons("hViews","screen",key);
  $("hStage").classList.toggle("video",!mesh);
  $("hStage").classList.toggle("source",key==="source");
  $("hExpand").title=key==="source"?"返回 3D 视图":"放大原片";
  show("hMovie",!mesh);
  transport.view(url);
  landmarks.paint(transport.frame);
  updateActions();
  overlay(mesh?(stageReady?"":job?.status==="done"?"正在加载动作…":"导入视频或选择历史任务"):"");
  if(mesh && stageReady) {stage.resize();onFrame(transport.frame);}
}
$("hExpand").onclick=()=>{
  if(screen==="source"&&stageReady)showView("mesh");
  else if(screen==="source")wide(true);
  else if(sourceUrl)showView("source");
};
function wide(expanded) {
  root.classList.toggle("h-wide",expanded);
  $("hMax").setAttribute("aria-pressed",String(expanded));
  $("hMax").title=expanded?"恢复布局 (Esc)":"放大视图 (双击视口)";
}
$("hMax").onclick=$("hStage").ondblclick=e=>{
  if(!e.target.closest("#hTools,#hFocus"))wide(!root.classList.contains("h-wide"));
};
for(const b of $("hViews").children) b.onclick=()=>showView(b.dataset.screen);
function focus(k) {
  side=k;selectButtons("hFocus","side",k);
  set("hViewInfo",({both:"双手",L:"左手",R:"右手"})[k]+" · Contour8");
  if(stageReady){stage.focus(k);onFrame(transport.frame);}
}
for(const b of $("hFocus").children) b.onclick=()=>focus(b.dataset.side);
$("hFit").onclick=()=>focus(side);
for(const id of ["hGrid","hSkin","hBones","hFollow"]) {
  $(id).onclick=()=>{
    if(!stageReady)return;
    const enabled=$(id).getAttribute("aria-pressed")!=="true";
    const other=id==="hSkin"?"hBones":"hSkin";
    if(["hSkin","hBones"].includes(id)&&!enabled && $(other).getAttribute("aria-pressed")==="false") $(other).click();
    $(id).setAttribute("aria-pressed",String(enabled));
    stage.toggle(id.slice(1).toLowerCase(),enabled);
  };
}

function resetSource(d,chosen) {
  transport.pause();
  if(blob)URL.revokeObjectURL(blob);
  blob=chosen?URL.createObjectURL(chosen):null;
  job=d;file=chosen;
  sourceUrl=blob || (d?.source?endpoint(d.id,"source"):"");
  const item=d||chosen;
  error();stageReady=false;stage?.load(null);tracks();describe();
  void landmarks.load(d);
  show("hDrop",!item);show("hClip",!!item);show("hSourceNote",!!item&&!sourceUrl);
  set("hSourceNote","原片已移走");
  set("hName",item?.name??"");$("hName").title=item?.name??"";
  set("hMeta",d?.frames?[d.width+" × "+d.height,Number(d.fps.toFixed(3))+" fps",d.frames+" 帧"].join(" · "):chosen?formatBytes(chosen.size):"");
  $("hSourceVideo").style.removeProperty("--ratio");
  options(d);
  transport.reset(d,sourceUrl);
  showView(d?.status==="done"?"mesh":sourceUrl?"source":"mesh");
  if(d) localStorage.setItem("flowlab-hand-last",d.id);
  if(!d) localStorage.removeItem("flowlab-hand-last");
  renderHistory();
}
$("hSourceVideo").addEventListener("loadedmetadata",()=>{
  const v=$("hSourceVideo");
  v.style.setProperty("--ratio",v.videoWidth+"/"+v.videoHeight);
  if(!job?.frames) set("hMeta",[v.videoWidth+" × "+v.videoHeight,v.duration.toFixed(2)+" 秒",file?formatBytes(file.size):""].filter(Boolean).join(" · "));
});
$("hSourceVideo").onerror=()=>{
  if(!sourceUrl)return;
  show("hSourceNote",true);set("hSourceNote","原片暂时无法预览，可尝试识别或转为 H.264。");
};
function choose(f) {
  if(submitting)return;
  if(f && !/\.(mp4|m4v|mov|avi|mkv|webm)$/i.test(f.name))return error("请选择支持的视频格式。");
  if(f && f.size>=1024**3)return error("导入上限为 1 GB，请先截取片段。");
  if(f && !f.size)return error("视频是空文件。");
  ++selecting;resetSource(null,f);
}
$("hClear").onclick=()=>choose(null);
$("hImport").onclick=$("hDrop").onclick=()=>$("fileInput").click();
$("hDrop").onkeydown=e=>{if(["Enter"," "].includes(e.key)){e.preventDefault();$("fileInput").click();}};
$("fileInput").addEventListener("change",e=>{
  if(!active())return;
  e.stopImmediatePropagation();
  const f=e.target.files[0];e.target.value="";if(f)choose(f);
},true);
$("menuImport").addEventListener("click",e=>{
  if(!active())return;
  e.stopImmediatePropagation();e.target.closest("details").open=false;$("hImport").click();
},true);
for(const host of [$("hSource"),$("hStage")]) {
  host.addEventListener("dragover",e=>{e.preventDefault();host.classList.add("drag");});
  host.addEventListener("dragleave",()=>host.classList.remove("drag"));
  host.addEventListener("drop",e=>{
    e.preventDefault();host.classList.remove("drag");
    if(e.dataTransfer.files.length)choose(e.dataTransfer.files[0]);
  });
}

// A representative starting frame is selected for inspection only. The entire
// recording is reachable via the first-frame control and both uncut tracks.
function poster(t) {
  if(!t)return 0;
  let start=0,max=0,best=0;
  for(let i=0;i<t.L.length;i++) {
    if(t.L[i]!=="1"||t.R[i]!=="1")start=i+1;
    else if(i-start+1>max) {max=i-start+1;best=Math.floor((start+i)/2);}
  }
  return max ? best : Math.max(0,Array.from(t.L).findIndex((v,i)=>v!=="0"||t.R[i]!=="0"));
}
async function openJob(key,at) {
  if(submitting)return;
  const ticket=++selecting;
  const d=await api("/"+key);
  if(ticket!==selecting)return;
  resetSource(d,null);
  if(d.status!=="done")return;
  const initial=Math.min(at??poster(d.tracks),d.frames-1);
  transport.seek(initial);
  try {
    if(!has("motion")||!d.tracks)throw Error("本次缺少可预览的动作流或跟踪表。");
    loading??=createStage($("hCanvas"),$("hAxis")).catch(e=>{loading=null;throw e;});
    const [viewer,buffer]=await Promise.all([loading,fetch(endpoint(key,"motion")).then(r=>{
      if(!r.ok)throw Error("无法读取动作流。");return r.arrayBuffer();
    })]);
    if(ticket!==selecting)return;
    stage=viewer;stage.load(buffer,d.frames);stageReady=true;
    updateActions();
    focus("both");
    if(screen==="mesh")overlay("");
    onFrame(transport.frame);
  }catch(e){
    if(ticket!==selecting)return;
    stageReady=false;
    if(has("ue")||sourceUrl)showView(has("ue")?"ue":"source");else overlay("无法载入动作");
    error(e.message);
  }
}

function renderHistory() {
  const list=$("hRuns"), scroll=list.scrollTop;
  set("hTotal",results.length);
  list.replaceChildren();
  for(const d of results) {
    const row=btn("",protect(()=>openJob(d.id)),"run"+(job?.id===d.id?" current":""));
    row.disabled=submitting;
    row.title=d.name;
    row.setAttribute("aria-current",String(job?.id===d.id));
    row.innerHTML='<span class="run-thumb"></span><span class="run-info"><span class="run-name"></span><span class="run-sub"></span></span><span class="run-state"></span>';
    if(d.source) {
      const img=new Image();img.alt="";img.loading="lazy";
      img.onload=()=>row.firstChild.classList.add("ready");
      img.src="/hands/jobs/"+d.id+"/thumb";row.firstChild.append(img);
    }
    row.querySelector(".run-name").textContent=d.name;
    row.querySelector(".run-sub").textContent=presets[d.preset]+" · "+new Date(d.created*1000).toLocaleString("zh-CN",{month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hour12:false});
    row.lastChild.textContent=stateLabels[d.status];row.lastChild.classList.add(d.status);
    list.append(row);
  }
  if(!results.length)list.textContent="暂无手部任务";
  list.scrollTop=scroll;
}
async function history(initial=false) {
  const ticket=++listing;
  const rows=await api("");
  if(ticket!==listing)return;
  results=rows;
  running=results.find(busy)?.id || null;
  renderHistory();updateActions();
  clearTimeout(timer);
  if(running)timer=setTimeout(poll,900);
  if(initial && !job && !file) {
    const saved=localStorage.getItem("flowlab-hand-last");
    const first=running || rows.find(d=>d.id===saved)?.id || rows.find(d=>d.status==="done")?.id || rows[0]?.id;
    if(first) await openJob(first);
    else resetSource(null,null);
  }
}
async function poll() {
  const key=running;if(!key)return;
  try {
    const data=await api("/"+key);
    if(key!==running)return;
    if(!busy(data)) {
      running=null;updateActions();
      if(job?.id===key)await openJob(key);
      await history();return;
    }
    if(job?.id===key){job=data;describe();updateActions();}
  }catch(e){error(e.message);}
  if(running===key)timer=setTimeout(poll,1000);
}
$("hRefresh").onclick=protect(()=>history(!job&&!file));
$("hForm").onsubmit=protect(async e=>{
  e.preventDefault();
  if(submitting)return;
  if(running)return openJob(running);
  if(!file && !job?.source)return;
  const data=new FormData(e.target);
  if(file)data.append("video",file);else data.set("reuse",job.id);
  data.set("blend",Number($("hBlend").checked));
  data.set("movie",Number($("hRecord").checked));
  submitting=true;++selecting;error();updateActions();transport.pause();
  try {
    const d=await api("",data);
    submitting=false;
    await history();
    await openJob(d.id);
    $("hStatus").scrollIntoView({block:"nearest"});
  }finally{submitting=false;updateActions();}
});
$("hStop").onclick=protect(async()=>{
  if(!busy(job))return;
  $("hStop").disabled=true;
  await api("/"+job.id+"/stop",{});
  clearTimeout(timer);await poll();
});
function save() {
  if(!job?.files?.length)return;
  set("hSaveTitle",job.name);
  $("hLinks").replaceChildren();
  for(const [k,label] of Object.entries(formats)) if(has(k)) {
    const a=document.createElement("a");a.className="btn-secondary small";
    a.href=endpoint(job.id,k)+"?save";a.download="";a.textContent=label;$("hLinks").append(a);
  }
  $("hSave").showModal();
}
$("hExport").onclick=save;
$("hFolder").onclick=$("hOpenExport").onclick=protect(()=>api("/"+job.id+"/open/folder",{}));
$("hLaunch").onclick=protect(()=>api("/"+job.id+"/open/play",{}));

async function mode(hands) {
  if(hands===active())return;
  if(hands) {
    if(!$("iconPause").classList.contains("hidden"))$("btnPlay").click();
    $("previewVideo").pause();
  }else transport.pause();
  root.classList.toggle("fl-hands",hands);
  $("flBody").setAttribute("aria-pressed",String(!hands));
  $("flHands").setAttribute("aria-pressed",String(hands));
  document.querySelectorAll(".editor-menu[open]").forEach(menu=>menu.open=false);
  if(!hands)return;
  stage?.resize();transport.paint();
  if(!hasOpened){hasOpened=true;await history(true);}
}
$("flBody").onclick=protect(()=>mode(false));
$("flHands").onclick=protect(()=>mode(true));
import("/hands/ue/static/bridge.js").then(m=>m.install({active,handFile:()=>file}));
window.addEventListener("keydown",e=>{
  if(!active()||e.isComposing||e.altKey||e.ctrlKey||e.metaKey||document.querySelector("dialog:modal"))return;
  if(e.code==="Escape"&&root.classList.contains("h-wide")) {wide(false);return;}
  if(!["Space","ArrowLeft","ArrowRight","Home","Numpad1","Numpad3","Numpad5","Numpad7"].includes(e.code))return;
  e.stopImmediatePropagation();
  if(e.target.closest("input:not(#hSeek),textarea,select,[contenteditable],[role=separator],#hDrop"))return;
  e.preventDefault();
  if(e.code==="Space"&&!e.repeat)transport.toggle();
  if(e.code==="ArrowLeft")transport.step(-1);
  if(e.code==="ArrowRight")transport.step(1);
  if(e.code==="Home")focus(side);
},true);
