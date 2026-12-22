import {$} from "/static/js/utils.js";

const base="/hands/ue/jobs";
async function call(path,body) {
  const response=await fetch(base+path,body?{method:"POST",body,headers:{"X-FlowLab-UI":"1"}}:{});
  const data=await response.json().catch(()=>({}));
  if(!response.ok)throw Error(data.error || (response.status===413?"文件超过桌面导入上限。":"未能访问本机任务。"));
  return data;
}

export function install({active,handFile,handJob,attachPair}) {
  const sheet=document.createElement("link");sheet.rel="stylesheet";sheet.href="/hands/ue/static/bridge.css";document.head.append(sheet);
  const toolbar=document.createElement("div");
  toolbar.id="fbTools";
  toolbar.innerHTML='<button id="fbStart" title="选择原片，自动识别并在 UE 5.9 中生成 Manny 动画"><svg viewBox="0 0 20 20"><path d="m2 5 8-4 8 4v9l-8 5-8-5Zm0 0 8 5 8-5m-8 5v9"/></svg><span>一键生成 UE 动画</span></button><button id="fbTasks" title="UE 动画记录">UE 记录</button>';
  $("flModes").after(toolbar);
  const dlg=document.createElement("dialog");
  dlg.id="fbDialog";
  dlg.innerHTML='<header><strong>UE 动画记录</strong><span>Unreal Engine 5.9　/　Manny</span><button class="editor-icon" id="fbClose" aria-label="关闭">✕</button></header>'+
    '<section id="fbSelected"><div id="fbName"></div><p id="fbStatus" role="status"></p><progress id="fbProgress" max="100"></progress><div id="fbPath"></div><div id="fbOps"></div></section>'+
    '<p id="fbError" role="alert" hidden></p><video id="fbMovie" controls playsinline hidden></video><div id="fbHistory"></div>'+
    '<footer><div><b id="fbKind"></b><div id="fbRouteRow"><label>全身重定向<select class="input" id="fbRoute"><option value="MMR">Blender · FlowHMR 2 MMR + 足部防滑</option><option value="UE">UE 直接重定向 · 旧版对照</option></select></label></div><span id="fbHint"></span><label><input type="checkbox" id="fbReview" checked>录制重定向后的 UE 实机对比</label></div><button id="fbNew" class="btn-primary small">选择另一段原片</button></footer>';
  document.body.append(dlg);
  const picker=document.createElement("input");
  picker.id="fbFile";picker.type="file";picker.accept=".mp4,.m4v,.mov,.mkv,.avi,.webm";picker.hidden=true;
  document.body.append(picker);
  const busy=d=>["running","stopping"].includes(d?.status);
  const label=d=>d.paired?(d.pairFallback?"双机 · 已回退":"双机 LiDAR"):d.preset==="lidar"?"手部 · LiDAR":d.mode==="hands"?"手部":d.route==="MMR"?"全身 · Blender":"全身 · UE 直转";
  const phone=()=>active()&&$("hPreset").value==="lidar";
  function pick(){
    picker.accept=phone()?".zip":active()?".mp4,.m4v,.mov,.mkv,.avi,.webm,.zip":".mp4,.m4v,.mov,.mkv,.avi,.webm";
    picker.click();
  }
  const route=$("fbRoute");
  route.onchange=()=>{if(dlg.open)show();};
  const updateRoute=()=>{
    $("fbRouteRow").hidden=active();
    $("fbStart").title=active()?"手部动作导入 UE 5.9 · Manny":route.value==="MMR"?
      "全身动捕 → Blender · FlowHMR 2 MMR → 足部防滑 → UE 5.9":"全身动捕 → UE 直接重定向";
  };
  new MutationObserver(updateRoute).observe($("flHands"),{attributes:true,attributeFilter:["aria-pressed"]});
  updateRoute();
  const msg=(id,text)=>$(id).textContent=text;
  let current=null,working=null,bodyFile=null,timer=null,uploading=false,rows=[];
  function warn(note="") {msg("fbError",note);$("fbError").hidden=!note;}
  function guard(fn) {return async(...args)=>{try{await fn(...args);}catch(e){warn(e.message);if(!dlg.open)dlg.showModal();}};}
  window.addEventListener("change",e=>{
    if(e.target===$("fileInput")&&!active()&&e.target.files.length)bodyFile=e.target.files[0];
  },true);
  $("dropzone").addEventListener("drop",e=>{bodyFile=e.dataTransfer.files[0];},true);
  $("fileRemove").addEventListener("click",()=>{bodyFile=null;});
  const source=()=>active()?handFile():$("fileRow").classList.contains("hidden")?null:bodyFile;
  function show() {
    updateRoute();
    msg("fbKind",active()?"手部 · "+$("hPreset").selectedOptions[0].text:"全身 · 固定机位 · 自动选主角 · HaMeR");
    msg("fbHint",phone()?"导入 Stray Scanner ZIP。已识别的同参数动作可直接转为 Manny。":active()?"选择视频后自动处理，使用独立工程 FlowBridge。":
      route.value==="MMR"?"新任务先在 Blender 烘焙，再导入 UE 5.9 的 Manny 骨架。":"本次直接在 UE 转换，重启后默认使用 Blender。");
    msg("fbNew",phone()?"选择另一个 ZIP":"选择另一段原片");
    if(!dlg.open)dlg.showModal();
  }
  $("fbClose").onclick=()=>dlg.close();
  dlg.onclose=()=>{$("fbMovie").pause();};
  function movieOff() {
    const video=$("fbMovie");
    video.hidden=true;video.pause();video.removeAttribute("src");video.load();
  }
  function tools() {
    const percent=working?working.progress+"%":"";
    msg("fbTasks",working?"UE "+percent:"UE 记录");
    route.disabled=$("fbNew").disabled=$("fbReview").disabled=uploading||!!working;
    $("fbStart").disabled=uploading;
  }
  function action(name,fn,primary=false) {
    const b=document.createElement("button");b.textContent=name;
    b.className=(primary?"btn-primary":"btn-secondary")+" small";
    b.onclick=guard(fn);$("fbOps").append(b);return b;
  }
  function select(d) {
    if(d?.id!==current?.id)movieOff();
    current=d;tools();
    $("fbSelected").hidden=!d;
    if(!d)return;
    msg("fbName",label(d)+"　/　"+d.name);
    const suffix=d.ab?"　·　同源复测":d.elapsed?"　·　用时 "+d.elapsed+" 秒":"";
    msg("fbStatus",d.message+(busy(d)?"　"+d.progress+"%　·　请保持窗口开启":d.status==="done"?"　·　"+d.frames+" 帧　·　"+Number(d.fps.toFixed(3))+" fps"+suffix:""));
    $("fbProgress").hidden=!busy(d);$("fbProgress").value=d.progress;
    $("fbPath").hidden=!d.asset;
    msg("fbPath",d.asset||"");
    $("fbOps").replaceChildren();
    const prefix="/"+d.id;
    if(busy(d))action("停止当前任务",async()=>{await call(prefix+"/stop",{});await refresh(d.id);}).disabled=d.status==="stopping";
    if(d.asset) {
      action("在 UE 中打开",async e=>{
        const b=e.currentTarget;
        const open=window.pywebview?.api?.open_flow_take;
        if(!open)throw Error("请从 01_FlowHMR.cmd 启动桌面软件后打开动画。");
        b.disabled=true;b.textContent="正在打开 UE…";
        try {
          const result=await open(d.id);
          if(!result?.ok)throw Error(result?.error||"UE 启动失败，请核对动画和工程。");
        }finally{
          setTimeout(()=>{b.disabled=false;b.textContent="在 UE 中打开";},5000);
        }
      },true);
      if(d.route==="MMR")action("打开 Blender",async()=>{
        const open=window.pywebview?.api?.open_flow_blender;
        if(!open)throw Error("请从 01_FlowHMR.cmd 启动桌面软件。");
        const result=await open(d.id);
        if(!result?.ok)throw Error(result?.error||"Blender 启动失败。");
      });
      action("运行关卡",()=>call(prefix+"/open/play",{}));
      if(d.video)action("同步对比",()=>{
        const v=$("fbMovie");
        if(!v.hidden){movieOff();return;}
        v.src=base+prefix+"/file/video";v.hidden=false;v.play().catch(()=>{});
      });
      const a=document.createElement("a");
      a.className="btn-secondary small";a.href=base+prefix+"/file/fbx";a.download=d.fbx;a.textContent="保存 FBX";
      $("fbOps").append(a);
    }
    action("打开目录",()=>call(prefix+"/open/folder",{}));
  }
  function history() {
    const list=$("fbHistory");list.replaceChildren();
    if(!rows.length)list.textContent="还没有 UE 动画。点顶部的一键生成按钮，选择原始视频即可开始。";
    for(const d of rows) {
      const row=document.createElement("button");
      row.setAttribute("aria-current",String(d.id===current?.id));
      const tag=document.createElement("span"),title=document.createElement("strong"),note=document.createElement("span");
      tag.textContent=label(d);title.textContent=d.name;
      note.textContent=busy(d)?"处理中":d.status==="done"?d.frames+" 帧 · "+new Date(d.created*1000).toLocaleTimeString("zh-CN",{hour12:false}):"未完成";
      row.append(tag,title,note);row.onclick=()=>{warn();select(d);history();};
      list.append(row);
    }
  }
  async function refresh(key) {
    clearTimeout(timer);
    try {
      rows=await call("");working=rows.find(busy);
      select(rows.find(d=>d.id===key)||working||rows.find(d=>d.mode===(active()?"hands":"body"))||rows[0]);
      history();
    }finally{
      if(working)timer=setTimeout(guard(()=>refresh(current?.id)),1250);
    }
  }
  async function start(file,reuse=false) {
    if(!file||working||uploading)return;
    warn();show();
    if(!reuse&&(!file.size||file.size>=1024**3))throw Error("请选择非空且小于 1 GiB 的素材。");
    const form=new FormData();
    form.set("mode",active()?"hands":"body");
    if(!active())form.set("route",route.value);
    if(active()) {
      const zip=/\.zip$/i.test(file.name);
      if(!zip&&!$("hFov").checkValidity())throw Error("水平视角须在 10° 至 155° 之间。");
      form.set("preset",zip?"lidar":$("hPreset").value);form.set("quality",$("hQuality").value);
      form.set("fov",zip?"":$("hFov").value);form.set("blend","0");
      if(zip){
        if(reuse||file===handFile())attachPair(form);
        form.set("hand",$("hHand").value);form.set("stabilize",Number($("hStabilize").checked));
      }
    }
    form.set("review",Number($("fbReview").checked));
    if(reuse)form.set("reuse",file.id);else form.set("video",file);
    uploading=true;tools();movieOff();
    $("fbSelected").hidden=false;msg("fbName",file.name);msg("fbStatus","正在复制原始素材到本机独立任务…");
    $("fbOps").replaceChildren();$("fbPath").hidden=true;$("fbProgress").hidden=true;
    try { const d=await call("",form);await refresh(d.id); }
    catch(e){await refresh();throw e;}
    finally{uploading=false;tools();}
  }
  picker.onchange=guard(async()=>{
    const f=picker.files[0];picker.value="";if(f)await start(f);
  });
  $("fbNew").onclick=pick;
  $("fbStart").onclick=guard(async()=>{
    if(working){show();await refresh(working.id);return;}
    const f=source(),job=handJob();
    if(f)await start(f);
    else if(phone()&&job?.status==="done"&&job.preset==="lidar")await start(job,true);
    else pick();
  });
  $("fbTasks").onclick=guard(async()=>{warn();show();await refresh();});
  refresh().catch(()=>{});
}
