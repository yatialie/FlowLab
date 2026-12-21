'use strict';
const $=id=>document.getElementById(id),v=$('v'),all=DATA.cases,labels=DATA.labels;
const fmt=n=>n===null||n===undefined?'—':Number(n).toFixed(1);
const percent=q=>fmt(q.percent)+'%', pad=(x,n=2)=>String(x).padStart(n,'0');
let test=null,frame=0,filter='all',queued=null,advance=true,revision=0;
function button(text,handler,cls=''){
 const b=document.createElement('button'); b.className=cls;b.textContent=text;b.onclick=handler;return b;
}
const status=['无输出','推算','检出'];
const rgb=['#747f92','#e1ad58','#53baa6'];
const mark=(id,text)=>$(id).textContent=text;
const body=()=>test.mode==='body';
function drawList(scroll=false){
 const root=$('list'),top=root.scrollTop;root.replaceChildren();
 $('filters').replaceChildren();
 for(const [k,title] of [['all','全部'],['body','全身'],['hands','手部']]){
  const rows=all.filter(c=>k==='all'||k===c.mode);
  $('filters').append(button(title+' '+rows.length,()=>{
   filter=k;
   if(!rows.includes(test))choose(rows[0].id,0);
   else drawList(true);
  },filter===k?'on':''));
 }
 let last='',chosen;
 for(const c of all.filter(c=>filter==='all'||c.mode===filter)){
  if(last!==c.group){
   last=c.group;
   const h=document.createElement('div');h.className='section';h.innerHTML='<span>'+last+'</span><span>命中率</span>';root.append(h);
  }
  const el=button('',()=>choose(c.id,0),'case'+(c===test?' on':''));
  el.dataset.id=c.id;el.innerHTML='<span class="num">'+c.id+'</span><strong>'+c.title+'</strong><span class="num">'+percent(c.score)+'</span>';
  el.title=c.title+' · '+c.frames+' 帧';
  root.append(el); if(test===c)chosen=el;
 }
 root.scrollTop=top;
 if(scroll&&chosen){
  if(root.scrollWidth>root.clientWidth+4)root.scrollLeft=Math.max(0,chosen.offsetLeft-32);
  else if(chosen.offsetTop+chosen.offsetHeight>root.offsetTop+root.clientHeight+top||chosen.offsetTop<root.offsetTop+top)
    root.scrollTop=chosen.offsetTop-root.offsetTop-root.clientHeight/2;
 }
}
function metric(name,value,unit,color=''){
 return '<div class="stat"><span>'+name+'</span><b class="'+color+'">'+value+'</b><small>'+unit+'</small></div>';
}
function drawStats(){
 const c=test,b=body(),q=c.score,s=c.status;
 $('stats').innerHTML=metric(b?'关节命中率 · < 100 mm':'指尖命中率 · < 20 mm',percent(q),q.hit+' / '+q.total,'mint')+
  metric(b?'关节平均误差':'指尖平均误差',fmt(c.pose.mean),'mm')+
  metric(b?'路线误差中位数':'腕部误差中位数',fmt((b?c.travel:c.wrist).median),'mm')+
  metric('需复核',c.flagged+' 帧',c.events.length+' 段提醒',c.flagged?'gold':'');
 mark('foot',b?'主体框检出 '+s[2]+' 帧，推算 '+s[1]+' 帧，无输出 '+s[0]+' 帧。'+(c.support?'支撑脚移动提醒 '+c.slides+' / '+c.slide.n+' 个有效单脚间隔。':'本段没有符合条件的支撑区间。'):
      '按单手帧统计，检出 '+s[2]+'，推算 '+s[1]+'，无输出 '+s[0]+'。道具仅出现在原片。');
 mark('count',c.events.length+' 段 · 同一帧可有多项提醒');
 $('events').replaceChildren();$('jump').disabled=!c.events.length;
 if(!c.events.length)$('events').innerHTML='<p>本段没有触发提醒。仍可逐帧核对原片。</p>';
 for(const e of c.events){
  const b=button('',()=>seek(e.start));
  b.innerHTML='<span class="num">F'+e.start+(e.end===e.start?'':'–'+e.end)+'</span>'+labels[e.key];
  b.title=e.first;b.dataset.a=e.start;b.dataset.b=e.end;$('events').append(b);
 }
}
function drawTimeline(){
 const root=$('tracks');
 root.innerHTML='<span>定位</span><input id="range" type="range" min="0" max="'+(test.frames-1)+'" value="0" aria-label="帧号">';
 $('range').oninput=()=>seek(Number($('range').value));
 const lines=body()?['主体框','检查']:['左手','右手','检查'];
 for(const [i,label] of lines.entries()){
  const name=document.createElement('span');name.textContent=label;root.append(name);
  const a=document.createElement('div');a.className='bars';
  for(const r of test.rows){
   const x=document.createElement('i'),alerts=Object.keys(r.flags).filter(k=>!['estimated','missing'].includes(k)).map(k=>labels[k]);
   x.style.background=label==='检查'?(alerts.length?'#e88272':'#2d4255'):rgb[r.status[i]];
   x.title='F'+r.frame+' '+(label==='检查'?alerts.join('、')||'无提醒':label+' '+status[r.status[i]]);
   a.append(x);
  }
  a.onpointerdown=ev=>{a.setPointerCapture(ev.pointerId);slide(ev)};
  a.onpointermove=ev=>{if(a.hasPointerCapture(ev.pointerId))slide(ev)};
  const slide=ev=>seek(Math.floor((ev.clientX-a.getBoundingClientRect().left)*test.frames/a.clientWidth));
  root.append(a);
 }
}
function locationHash(){return '#'+test.id+'-'+frame}
function remember(){if(location.hash!==locationHash())history.replaceState(null,'',locationHash())}
function show(at){
 frame=Math.max(0,Math.min(test.frames-1,at));
 const r=test.rows[frame],b=body();
 mark('frame','F'+pad(frame,3)+' / '+pad(test.frames-1,3));
 mark('time',(frame/30).toFixed(2)+' s');
 $('range').value=frame;
 for(const track of document.querySelectorAll('.bars')){
  track.querySelector('.cursor')?.classList.remove('cursor');track.children[frame].classList.add('cursor');
 }
 for(const item of $('events').children)if(item.dataset.a)item.classList.toggle('on',frame>=+item.dataset.a&&frame<=+item.dataset.b);
 mark('status',r.status.map((s,i)=>(b?'主体框':(i?'右手':'左手'))+status[s]).join(' · '));
 let part='<p><strong class="mint">'+r.hits+' / '+r.errors.length+'</strong> '+(b?'关节':'指尖')+'命中';
 if(r.avg!==undefined)part+='　平均误差 '+fmt(r.avg)+' mm</p><p>最大偏差　'+r.worst+' '+fmt(r.peak)+' mm';
 part+='</p>';
 if(b&&r.path!==null)part+='<p>骨盆路线误差　'+fmt(r.path)+' mm</p>';
 if(!b)part+='<p>腕部误差　左 '+fmt(r.wrist[0])+'　右 '+fmt(r.wrist[1])+' mm</p>';
 const alerts=Object.entries(r.flags).map(([key,v])=>labels[key]+' · '+v.join('，'));
 $('detail').innerHTML=part+(alerts.length?'<div class="gold">'+alerts.join('　')+'</div>':'<span class="muted">当前帧无提醒</span>');
}
function seek(i){
 v.pause();show(i);queued=frame;remember();
 if(v.readyState>=1)v.currentTime=(frame+.25)/30;
}
function choose(id,start=0){
 const c=all.find(s=>s.id===id)||all[0];
 if(filter!=='all'&&c.mode!==filter)filter='all';
 v.pause();test=c;revision++;
 mark('code',c.id);mark('title',c.title);mark('info',c.group+'　/　'+c.frames+' 帧　/　30 fps');
 $('raw').href='../Library/'+c.id+'/rgb.mp4';
 $('clip').href='Clips/'+c.id+'.mp4';
 $('fbx').href='../Runs/'+DATA.run+'/'+c.id+'/Manny/'+c.asset.split('/').pop()+'.fbx';
 drawStats();drawTimeline();drawList(true);
 queued=Math.max(0,Math.min(c.frames-1,start));show(queued);remember();
 v.src=$('clip').getAttribute('href');v.load();
 v.loop=advance;v.playbackRate=+$('speed').value;
}
v.onloadedmetadata=()=>{if(queued!==null)v.currentTime=(queued+.25)/30;v.playbackRate=+$('speed').value};
v.onseeked=()=>{if(!v.seeking){queued=null;show(Math.floor(v.currentTime*30+.0001))}};
v.onplay=()=>{mark('play','暂停');queued=null};
v.onpause=()=>{mark('play','播放');remember()};
v.onerror=()=>mark('status','请保留报告和 Clips 文件夹的位置');
function follow(){
 if(!v.paused&&!v.seeking&&queued===null){
  const i=Math.min(test.frames-1,Math.floor(v.currentTime*30+.0001));if(i!==frame)show(i);
 }
 requestAnimationFrame(follow);
}
function play(){if(v.paused){if(v.ended||frame===test.frames-1)v.currentTime=0;v.play().catch(()=>{});}else v.pause()}
$('play').onclick=play;v.onclick=play;
$('prev').onclick=()=>seek(frame-1);$('next').onclick=()=>seek(frame+1);
$('jump').onclick=()=>{const e=test.events.find(x=>x.start>frame)||test.events[0];if(e)seek(e.start)};
$('loop').onclick=()=>{v.loop=advance=!advance;$('loop').setAttribute('aria-pressed',advance);mark('loop',advance?'循环开':'循环关')};
$('speed').onchange=()=>v.playbackRate=+$('speed').value;
$('full').onclick=()=>v.requestFullscreen();$('rules').onclick=()=>$('help').showModal();
$('closeHelp').onclick=()=>$('help').close();
onkeydown=e=>{
 if($('help').open||e.target.tagName==='SELECT'||e.ctrlKey||e.altKey||e.metaKey)return;
 if(e.code==='Space')play();else if(e.code==='ArrowRight')seek(frame+1);else if(e.code==='ArrowLeft')seek(frame-1);
 else if(e.code==='KeyN')$('jump').click();else return;
 e.preventDefault()
};
const totals=DATA.summary;
$('totals').innerHTML='<div>全身关节命中率<strong>'+percent(totals.body.score)+'</strong></div><div>手部指尖命中率<strong>'+percent(totals.hands.score)+'</strong></div><div>单机位 · UE 5.9<span>'+(totals.body.frames+totals.hands.frames)+' 帧</span></div>';
function initial(){
 const m=location.hash.match(/^#([BH]\d\d)-(\d+)$/);
 if(m)choose(m[1],Number(m[2]));else choose('B11',10);
}
onhashchange=initial;initial();follow();
