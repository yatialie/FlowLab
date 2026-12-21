import { $ } from "/static/js/utils.js";

export function clock(seconds) {
  const ms=Math.round(seconds*1000);
  return String(Math.floor(ms/60000)).padStart(2,"0")+":"+
    String(Math.floor(ms/1000)%60).padStart(2,"0")+"."+String(ms%1000).padStart(3,"0");
}

export function createTransport(onFrame, onError) {
  const controls=$("hControls"), slider=$("hSeek"), canvas=$("hLanes");
  const source=$("hSourceVideo"), movie=$("hMovie");
  // Reuse the body editor's localized playback controls, with independent IDs and handlers.
  for (const elem of $("controls").children) {
    if (elem.id==="displayFps") continue;
    const clone=elem.cloneNode(true);
    for (const el of [clone,...clone.querySelectorAll("[id]")]) if(el.id) el.id="h_"+el.id;
    if (clone.dataset.frameAction) {
      clone.dataset.jump=clone.dataset.frameAction;
      delete clone.dataset.frameAction;
    }
    controls.appendChild(clone);
  }
  const speed=$("h_speed"), play=$("h_btnPlay");
  let count=0, fps=0, job=null, current=0, playing=false, drawing=0;
  let primary=source, token=0, startTime=0, startFrame=0, useVideo=false;
  const VIDEO_RATE=1000; // Scrub unprocessed video in milliseconds, never present guessed frame numbers.
  function paint() {
    const w=canvas.clientWidth, h=canvas.clientHeight;
    if(!w||!h)return;
    const scale=devicePixelRatio;
    if(canvas.width!==Math.round(w*scale)||canvas.height!==Math.round(h*scale)) {
      canvas.width=Math.round(w*scale);canvas.height=Math.round(h*scale);
    }
    const ctx=canvas.getContext("2d");
    const css=getComputedStyle(canvas), color=key=>css.getPropertyValue("--"+key).trim();
    ctx.setTransform(scale,0,0,scale,0,0);
    ctx.clearRect(0,0,w,h);
    const tick=20, lane=(h-tick)/2;
    const colors=[color("missing"),color("direct"),color("estimated")];
    const x=i=>Math.round(i/Math.max(count-1,1)*(w-2))+1;
    for(const [j,side] of ["L","R"].entries()) {
      const y=tick+lane*j;
      ctx.fillStyle=color("editor-head");ctx.fillRect(0,y,w,lane-2);
      const row=job?.tracks?.[side];
      if (!row)continue;
      let start=0;
      for(let i=1;i<=row.length;i++) {
        if(row[i]===row[start]) continue;
        ctx.fillStyle=colors[Number(row[start])];
        ctx.globalAlpha=row[start]==="0" ? .38 : .88;
        ctx.fillRect(x(start),y+2,Math.max(1,x(i)-x(start)),lane-6);
        start=i;
      }
      ctx.globalAlpha=1;
    }
    if(!count)return;
    const target=count/Math.max(2,Math.floor(w/68));
    const base=Math.pow(10,Math.floor(Math.log10(target)));
    const interval=Math.max(1,[1,2,5,10].find(n=>n*base>=target)*base);
    ctx.font="11px Consolas,monospace";
    for(let f=0;f<count;f+=interval) {
      const px=x(f);
      ctx.fillStyle=color("tick-line");ctx.fillRect(px,11,1,h-11);
      ctx.fillStyle=color("muted");
      ctx.fillText(job?.frames ? f+1 : (f/fps).toFixed(1)+"s",px+3,12);
    }
    ctx.fillStyle=color("estimated");
    for(const f of job?.marks||[]) {
      const px=x(f);
      ctx.beginPath();ctx.moveTo(px-4,14);ctx.lineTo(px+4,14);ctx.lineTo(px,20);ctx.fill();
    }
    const px=x(current);
    ctx.fillStyle="#578fd4";ctx.fillRect(px-1,14,2,h);
    const text=job?.frames?String(current+1):(current/fps).toFixed(1)+"s";
    const width=ctx.measureText(text).width+12, left=Math.max(0,Math.min(w-width,px-width/2));
    ctx.fillRect(left,0,width,15);ctx.fillStyle="white";ctx.fillText(text,left+6,11);
  }
  function ready() {
    for(const e of controls.querySelectorAll("button, select")) e.disabled=!count;
    slider.max=Math.max(0,count-1);slider.disabled=!count;
    $("hFPS").textContent=job?.fps ? Number(job.fps.toFixed(3))+" FPS" : "";
    play.title="播放或暂停 (空格)";
  }
  function update(i,force=false) {
    const value=Math.max(0,Math.min(Math.max(count-1,0),Math.round(i)));
    if(current===value&&!force)return;
    current=value;
    slider.value=value;
    const time=clock(value/(fps||1));
    $("hClock").textContent=time;
    $("h_frameLabel").textContent=!count ? "– / –" : job?.frames ?
      (value+1)+" / "+count : time.slice(0,5)+" / "+clock(count/fps).slice(0,5);
    slider.setAttribute("aria-valuetext", $("h_frameLabel").textContent);
    paint();onFrame(value);
  }
  function align(video) {
    if(!video.hasAttribute("src") || !fps || video.error) return;
    // Land just inside the selected frame rather than on a video decoder boundary.
    const time=(current+(job?.frames ? .18 : 0))/fps;
    if(Math.abs(video.currentTime-time)>.0005) video.currentTime=time;
  }
  function pause() {
    playing=false;++token;cancelAnimationFrame(drawing);
    source.pause();movie.pause();
    $("h_iconPause").classList.add("hidden");
    $("h_iconPlay").classList.remove("hidden");
    align(source);align(movie);
  }
  function seek(i) {
    if (playing) pause();
    update(i,true);
    align(source);align(movie);
  }
  const step=dir=>seek(current+dir*(job?.frames?1:40));
  function tick() {
    if(!playing)return;
    const seconds=useVideo ? primary.currentTime :
      (performance.now()-startTime)/1000*Number(speed.value)+startFrame/fps;
    if((useVideo&&primary.ended)||seconds*fps>=count) {
      if($("hRepeat").getAttribute("aria-pressed")==="true") {seek(0);void toggle();}
      else seek(count-1);
      return;
    }
    update(Math.floor(seconds*fps+.0001));
    if(useVideo && primary===movie && source.readyState>=2 && !source.seeking &&
       Math.abs(source.currentTime-seconds)>Math.max(.045,1.5/fps)) source.currentTime=seconds;
    drawing=requestAnimationFrame(tick);
  }
  async function toggle() {
    if(playing)return pause();
    if(!count)return;
    if(current>=count-1)seek(0);
    const t=++token;
    playing=true;
    $("h_iconPlay").classList.add("hidden");
    $("h_iconPause").classList.remove("hidden");
    useVideo=primary.hasAttribute("src")&&!primary.error;
    if(useVideo) {
      primary.playbackRate=Number(speed.value);
      if(primary===movie && source.hasAttribute("src")&&!source.error) {
        source.playbackRate=primary.playbackRate;
        source.play().catch(()=>{});
      }
      try { await primary.play(); }
      catch { if (t===token) { useVideo=false; onError("视频无法播放，时间轴将单独运行。"); } }
    }
    if(t!==token)return;
    startTime=performance.now();startFrame=current;tick();
  }
  function media(video,url) {
    video.pause();
    if(url) video.src=url;
    else video.removeAttribute("src");
    video.load();
  }
  function reset(next,url,at=0) {
    pause();job=next;primary=source;
    count=next?.frames || 0;fps=next?.fps || 0;
    media(movie,null);media(source,url);
    ready();seek(at);
  }
  function view(url) {
    pause();
    primary=url?movie:source;
    media(movie,url);align(movie);
  }
  source.onloadedmetadata=()=>{
    if(!job?.frames && Number.isFinite(source.duration)) {
      count=Math.max(1,Math.floor(source.duration*VIDEO_RATE));fps=VIDEO_RATE;
      ready();update(0,true);
    }
    align(source);
  };
  movie.onloadedmetadata=()=>align(movie);
  movie.onerror=()=>{ if(movie.hasAttribute("src"))onError("无法解码这段录像，可在输出目录中打开。"); };
  source.onclick=play.onclick=toggle;
  $("hRepeat").onclick=()=>{
    const button=$("hRepeat");
    button.setAttribute("aria-pressed",String(button.getAttribute("aria-pressed")!=="true"));
  };
  speed.onchange=()=>{
    if(!playing)return;
    source.playbackRate=movie.playbackRate=Number(speed.value);
    startFrame=current;startTime=performance.now();
  };
  slider.oninput=()=>seek(Number(slider.value));
  for(const button of controls.querySelectorAll("[data-jump]")) {
    button.onclick=()=>({first:()=>seek(0),last:()=>seek(count-1),previous:()=>step(-1),next:()=>step(1)})[button.dataset.jump]();
  }
  new ResizeObserver(paint).observe(canvas);
  window.addEventListener("flowhmr:themechange",paint);
  ready();
  return {reset,view,pause,seek,step,toggle,paint, get frame(){return current;}};
}
