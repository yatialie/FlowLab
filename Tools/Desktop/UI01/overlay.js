// 21 source landmarks per hand. Never bridge a missing observation here.
import { $ } from "/static/js/utils.js";

export function sourceOverlay() {
  const toggle=$("hPoints");
  const small=$("hSourceOverlay"),large=$("hMainOverlay");
  let uv=null,job=null,frame=0;
  function draw(canvas,video) {
    const w=canvas.clientWidth,h=canvas.clientHeight;
    if (!w||!h) return;
    const ctx=canvas.getContext("2d");
    const ratio=Math.max(1,devicePixelRatio);
    const width=Math.round(w*ratio),height=Math.round(h*ratio);
    if(canvas.width!==width || canvas.height!==height) {canvas.width=width;canvas.height=height;}
    ctx.setTransform(ratio,0,0,ratio,0,0);
    ctx.clearRect(0,0,w,h);
    if(!uv||!toggle.checked||!job?.tracks||!video.videoWidth||video.error)return;
    const s=Math.min(w/video.videoWidth,h/video.videoHeight);
    const ww=video.videoWidth*s,hh=video.videoHeight*s;
    const unit=Math.max(1,Math.max(ww,hh)/680);
    ctx.save();ctx.translate((w-ww)/2,(h-hh)/2);
    ctx.beginPath();ctx.rect(0,0,ww,hh);ctx.clip();
    ctx.lineCap="round";ctx.lineJoin="round";
    for(const [idx,k] of ["L","R"].entries()) {
      const type=job.tracks[k][frame];
      if(!type||type==="0")continue;
      const offset=(frame*2+idx)*42;
      const pts=Array.from({length:21},(_,i)=>[uv[offset+2*i]*ww,uv[offset+2*i+1]*hh]);
      const color=k==="L"?"#57c6ff":"#ffad51";
      ctx.beginPath();
      for(let j=1;j<=20;j++) {
        const a=pts[j%4===1 ? 0 : j-1],b=pts[j];
        if(!a.every(Number.isFinite)||!b.every(Number.isFinite))continue;
        ctx.moveTo(...a);ctx.lineTo(...b);
      }
      ctx.setLineDash(type==="2"?[2*unit,2*unit]:[]);
      ctx.strokeStyle="#0d1219aa";ctx.lineWidth=2.4*unit;ctx.stroke();
      ctx.strokeStyle=color;ctx.lineWidth=1.2*unit;ctx.stroke();ctx.setLineDash([]);
      for (const point of pts) {
        if(!point.every(Number.isFinite))continue;
        ctx.beginPath();ctx.arc(...point,1.2*unit,0,Math.PI*2);
        ctx.fillStyle=type==="1"?"white":color;ctx.fill();
      }
    }
    ctx.restore();
  }
  function paint(i=frame) {
    frame=i;
    draw(small,$("hSourceVideo"));
    draw(large,$("hMovie"));
  }
  const observer=new ResizeObserver(()=>paint());
  for(const el of [small,large])observer.observe(el);
  for(const id of ["hSourceVideo","hMovie"])$(id).addEventListener("loadedmetadata",()=>paint());
  toggle.onchange=()=>paint();
  async function load(d) {
    job=d;uv=null;frame=0;
    $("hPointsLabel").hidden=true;paint();
    if(!d?.tracks||!d.source||!d.files?.includes("npz"))return;
    try{
      const r=await fetch("/hands/jobs/"+d.id+"/points");
      if(!r.ok)return;
      const points=new Float32Array(await r.arrayBuffer());
      if(d!==job||points.length!==d.frames*84)return;
      uv=points;$("hPointsLabel").hidden=false;paint();
    }catch{ /* Missing optional landmarks must not block 3D or UE playback. */ }
  }
  return {load,paint};
}
