/* Local, read-only evidence viewer. Only URLs in the served catalogue can be opened. */
(() => {
  'use strict';
  const mounts = new WeakMap();
  const label = {source:'原片', skeleton:'骨骼', ue:'UE 实机', report:'报告', download:'文件'};
  const icons = {
    play:'M7 4 20 12 7 20Z', pause:'M8 5V19 M16 5V19', first:'M4 5V19 M13 6 6 12 13 18Z M20 6 13 12 20 18Z',
    prev:'M5 5V19 M19 5 8 12 19 19Z', next:'M19 5V19 M5 5 16 12 5 19Z',
    expand:'M8 4H4V8 M16 4H20V8 M4 16V20H8 M16 20H20V16',
    shrink:'M4 8H8V4 M16 4V8H20 M4 16H8V20 M16 20V16H20',
    mute:'M4 9H7L12 5V19L7 15H4Z M16 10L21 15 M21 10L16 15',
    sound:'M4 9H7L12 5V19L7 15H4Z M16 9Q19 12 16 15 M19 6Q25 12 19 18'
  };
  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  const number = v => v !== '' && v != null && Number.isFinite(Number(v));
  const rate = v => number(v) && +v > 0 && +v <= 480 ? +v : 0;
  const array = a => Array.isArray(a) ? a.filter(x => x && typeof x === 'object') : [];
  function node(tag, cls, text) {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = text;
    return el;
  }
  function icon(button, id, hint) {
    button.title = hint;
    button.setAttribute('aria-label', hint);
    button.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+icons[id]+'"/></svg>';
  }
  function localUrl(item) {
    if (!item.url || item.missing) return '';
    try {
      const url = new URL(item.url, document.baseURI);
      return url.origin === location.origin && /^https?:$/.test(url.protocol) && !url.username && !url.password ?
        url.href : '';
    } catch { return ''; }
  }
  function entry(raw, index) {
    const href = localUrl(raw);
    const format = String(raw.format || '').toLowerCase();
    const ahp = raw.kind === 'skeleton' && (format === 'ahp' || format === 'ahp1' || /\.ahp(?:[?#]|$)/i.test(href));
    const media = ahp ? 'ahp' : raw.media || (/\.(mp4|webm|mov)(?:[?#]|$)/i.test(href) ? 'video' : 'download');
    const compare = !!raw.compare || raw.kind === 'comparison' ||
      (raw.kind === 'report' && media === 'video' && /对照|对比|同步|compare/i.test(raw.title));
    const reference = /^morning-\d+$/i.test(raw.group || '') && raw.kind==='report' && media==='video';
    const role = reference ? '原有 UE 试玩参考' : compare ? '对照成片' : label[raw.kind] || '资料';
    return {...raw, href, index, compare, role, reference, media, title:raw.title || role,
      group:String(raw.group || raw.jobId || ''), playable:['video','audio','image','ahp'].includes(media)};
  }
  function groupByClock(items) {
    const result = new Map();
    // Game01 supplies independent UE pose readbacks. A delayed take has no
    // aligned UE video in the catalog; never treat its first row as source F0.
    for (const e of items) if (e.kind==='report' && /^game01-r01-B\d+$/i.test(e.group) &&
        e.title.includes('实机逐帧骨骼') && items.some(x=>x.group===e.group && x.kind==='ue' && x.href)) {
      Object.assign(e,{kind:'skeleton', media:'body', playable:true,role:'骨骼'});
    }
    for (const e of items.filter(e => e.playable)) {
      const key = e.group || 'default';
      if (!result.has(key)) result.set(key, {key, members:[], title:e.groupTitle || e.groupLabel || e.group || '当前动作'});
      result.get(key).members.push(e);
    }
    for (const g of result.values()) {
      g.attachments=items.filter(e=>(e.group||'default')===g.key);
      const rows = g.members.filter(e => e.href);
      const tracks = [];
      for (const kind of ['source','skeleton','ue']) {
        const matches = rows.filter(e => e.kind === kind && !e.compare && e.media !== 'image');
        if (!matches.length) continue;
        // Never silently pair different ungrouped takes or versions.
        if (matches.length === 1 || g.key !== 'default')
          tracks.push(...matches.slice(0,kind==='source' ? 2 : 1));
      }
      g.views = [];
      if (tracks.length > 1) g.views.push({title:'同步', tracks});
      const ordered = [...rows.filter(e => e.compare), ...rows.filter(e => !e.compare)];
      for (const row of ordered) {
        const repeated = ordered.some(e => e !== row && e.role === row.role);
        const suffix = row.title.split('·').pop().trim();
        g.views.push({title:repeated || row.role === '报告' ? suffix : row.role, tracks:[row]});
      }
      if (g.members.length === 1 || (!g.title || g.title === '当前动作') && g.key !== 'default') {
        g.title = g.members[0].title;
      } else if (g.title===g.key && g.members[0].title.includes('·')) {
        g.title += '　'+g.members[0].title.split('·')[0].trim();
      }
    }
    const order = g=>!g.views.length ? 3 : g.members.some(e=>e.reference) ? 2 :
      g.members.some(e=>e.compare || e.kind==='source' || e.kind==='ue') ? 0 : 1;
    return [...result.values()].sort((a,b) => order(a)-order(b));
  }
  function stamp(t) {
    const ms = Math.round(t*1000);
    return [Math.floor(ms/60000), Math.floor(ms/1000)%60].map(x => String(x).padStart(2,'0')).join(':')
      +'.'+String(ms%1000).padStart(3,'0');
  }

  // AHP1 stores 33 transforms per hand, right first, XYZW local rotations.
  // Only real pivot positions are drawn; no artificial fingertip extension.
  function multiply(a,b) {
    const [x,y,z,w] = a, [u,v,s,t] = b;
    return [w*u+x*t+y*s-z*v, w*v-x*s+y*t+z*u, w*s+x*v-y*u+z*t, w*t-x*u-y*v-z*s];
  }
  function turn(q, point) {
    return multiply(multiply(q,[...point,0]),[-q[0],-q[1],-q[2],q[3]]).slice(0,3);
  }
  function decodeAHP(buffer) {
    if (buffer.byteLength < 32) throw Error('骨骼文件不完整');
    const head = new DataView(buffer);
    const count = head.getUint32(8,true), bones = head.getUint32(12,true);
    const fps = rate(head.getFloat32(16,true)), stride = bones*7+1, offset = (bones+1)*32;
    if (head.getUint32(0,true)!==0x31504841 || head.getUint32(4,true)!==1 || !count || !fps ||
        bones!==66 || buffer.byteLength!==offset+count*stride*4) throw Error('AHP 骨骼格式或帧数不符');
    const words = new TextDecoder('ascii');
    const name = i => words.decode(new Uint8Array(buffer,32*(1+i),32)).split('\0')[0];
    for (const side of [0,1]) {
      const suffix = side ? '_L' : '_R';
      const expected = ['wrist','forearm',...['Index','Middle','Ring','Little','Thumb'].flatMap(s =>
        [1,2,3].map(k => s+'0'+k))];
      if (expected.some((bone,i)=>name(side*33+i)!==bone+suffix)) throw Error('骨骼顺序不符');
    }
    const data = new Float32Array(buffer,offset);
    function hand(frame,side) {
      const at = frame*stride + 1 + side*33*7;
      const points = [], rotations = [];
      for (const i of [1,0,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16]) {
        const pos = at+i*7;
        const xyz = data.subarray(pos,pos+3), q = data.subarray(pos+3,pos+7);
        if (![...xyz,...q].every(Number.isFinite) || Math.abs(Math.hypot(...q)-1)>.01) {
          throw Error('当前帧的骨骼变换无效');
        }
        const parent = i===1 ? -1 : i===0 ? 1 : (i-2)%3===0 ? 0 : i-1;
        if (parent<0) {
          if (Math.hypot(...xyz)>250) return null; // exporter's parked hand
          points[i] = [...xyz]; rotations[i] = [...q];
        } else {
          points[i] = turn(rotations[parent],xyz).map((v,j) => v+points[parent][j]);
          rotations[i] = multiply(rotations[parent],q);
        }
      }
      return points;
    }
    // If the shot opens on an empty frame, use the first sustained visible
    // hand span as the initial inspection point. Never remove parked frames.
    function visible(i) {
      for (const side of [0,1]) {
        const at = i*stride + 1 + side*33*7 + 7;
        if (Math.hypot(...data.subarray(at,at+3))<=250) return true;
      }
      return false;
    }
    function preview() {
      if (visible(0)) return 0;
      let first=0;
      for (let i=1;i<count;) {
        if (!visible(i)) {i++;continue;}
        const start=i;
        while (i<count && visible(i)) i++;
        const middle = Math.floor((start+i-1)*.5);
        if (!first) first=middle;
        if (i-start>=fps*.2) return middle;
      }
      return first;
    }
    return {count, fps, hand, preview};
  }
  function decodeBody(buffer, fps) {
    const [fields,...lines]=new TextDecoder().decode(buffer).trim().split(/\r?\n/);
    const head=fields.split(','), first=head.indexOf('root');
    const trunk=['pelvis','spine_02','spine_05','neck_02','head'];
    const paths=[trunk];
    for (const side of ['l','r']) {
      paths.push(['spine_05','clavicle_'+side,'upperarm_'+side,'lowerarm_'+side,'hand_'+side]);
      paths.push(['pelvis','thigh_'+side,'calf_'+side,'foot_'+side,'ball_'+side]);
    }
    const keys=[...new Set(paths.flat())], idx=keys.map(key=>head.indexOf(key));
    if (!fps || first!==8 || !lines.length || idx.some(i=>i<first)) throw Error('全身骨骼格式或帧率不符');
    const data=lines.map((line,j)=>{
      const row=line.split(',');
      if (+row[0]!==j || row.length!==first+(head.length-first)*7) throw Error('骨骼时钟与轨道不符');
      return idx.map(i=>{
        const k=first+(i-first)*7, parts=row.slice(k,k+3);
        if (!parts.every(number)) throw Error('关节坐标无效');
        return parts.map(Number);
      });
    });
    return {count:data.length,fps,preview:()=>0,body:data,links:paths.map(path=>path.map(k=>keys.indexOf(k)))};
  }
  function drawBody(ctx, w, h, data, frame, angle) {
    const values=data.body[frame];
    // Orthographic local inspection of UE XYZ. Keep a fixed scale while
    // moving and crouching; the video panels retain the true camera framing.
    const pos=values.map(([x,y,z])=>[x*Math.cos(angle)-y*Math.sin(angle),-z]);
    const scale=Math.max(.05, Math.min((w-28)/182,(h-36)/188));
    const point = id => [w/2+(pos[id][0]-pos[0][0])*scale, h-22+pos[id][1]*scale];
    ctx.lineWidth=clamp(w/130,1.6,3.6);ctx.lineJoin='round';ctx.lineCap='round';
    for (const [i,ids] of data.links.entries()) {
      ctx.beginPath();ctx.moveTo(...point(ids[0]));
      for (const k of ids.slice(1)) ctx.lineTo(...point(k));
      ctx.strokeStyle=i===0?'#d8e5ed':i<=2?'#8dc5ff':'#68e7c5';
      ctx.stroke();
    }
    for (let i=0;i<pos.length;i++) {
      ctx.beginPath();ctx.arc(...point(i),i===4?clamp(scale*9,4,12):2.1,0,Math.PI*2);
      ctx.fillStyle=i===4?'#a7bfc9':'#e5f3f2';ctx.fill();
    }
  }
  function plot(canvas, skeleton, frame, angle, states) {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    const dpr = Math.min(2,window.devicePixelRatio || 1);
    const ctx = canvas.getContext('2d');
    canvas.width = Math.round(w*dpr); canvas.height = Math.round(h*dpr);
    ctx.scale(dpr,dpr);
    ctx.lineWidth = 1; ctx.strokeStyle = '#1d2a2e';
    for (let i=0; i<w; i+=24) { ctx.beginPath();ctx.moveTo(i,0);ctx.lineTo(i,h);ctx.stroke(); }
    for (let i=0; i<h; i+=24) { ctx.beginPath();ctx.moveTo(0,i);ctx.lineTo(w,i);ctx.stroke(); }
    if (skeleton.body) {
      drawBody(ctx,w,h,skeleton,frame,angle);
      canvas.setAttribute('aria-label','UE 全身骨骼，拖动旋转');
      return;
    }
    const hands = [];
    for (const side of [1,0]) {
      const pts = skeleton.hand(frame,side);
      if (pts) hands.push({pts,side});
    }
    ctx.font = '12px system-ui, sans-serif';
    if (!hands.length) {
      ctx.fillStyle = '#a8b9bf'; ctx.textAlign='center'; ctx.fillText('本帧无手部输出', w/2,h/2+4);
      canvas.setAttribute('aria-label','本帧无手部输出'); return;
    }
    const cell = w/hands.length;
    hands.forEach(({pts,side},i) => {
      const tint = side ? '#8dc5ff' : '#68e7c5';
      const xy = pts.map(([x,y,z]) => [x*Math.cos(angle)-y*Math.sin(angle), -z]);
      const ranges = [0,1].map(axis => {
        const values = xy.map(pt=>pt[axis]);
        return [Math.min(...values), Math.max(...values)];
      });
      const sc = Math.min((cell-26)/Math.max(8,ranges[0][1]-ranges[0][0]),
        (h-32)/Math.max(8,ranges[1][1]-ranges[1][0]));
      const point = j => [cell*(i+.5), h*.5+3].map((mid,axis) =>
        mid+(xy[j][axis]-(ranges[axis][0]+ranges[axis][1])*.5)*sc);
      const status=states?.[frame]?.[side];
      const name=(side?'左手':'右手')+(status && cell>85 ? ' · '+status : '');
      ctx.fillStyle = tint; ctx.fillText(name, i*cell+8,16);
      ctx.lineCap = 'round'; ctx.lineJoin='round';
      ctx.lineWidth = 1; ctx.strokeStyle = tint+'70';
      ctx.beginPath();ctx.moveTo(...point(14));
      for (const j of [2,5,8,11]) ctx.lineTo(...point(j));
      ctx.stroke();
      ctx.strokeStyle=tint;ctx.lineWidth=clamp(w/175,1.5,3);
      for (let j=2;j<=14;j+=3) {
        ctx.beginPath();ctx.moveTo(...point(0));
        for (let k=0;k<3;k++) ctx.lineTo(...point(j+k));
        ctx.stroke();
      }
      for (let j=0;j<17;j++) if (j!==1) {
        ctx.fillStyle = j===0 ? tint : '#e0f2ef';
        ctx.beginPath();ctx.arc(...point(j),j===0?3.8:2.2,0,Math.PI*2);ctx.fill();
      }
    });
    canvas.setAttribute('aria-label',hands.map(h=>h.side?'左手':'右手').join('、')+'骨骼，拖动旋转');
  }

  async function readStates(g, signal) {
    const file = g.attachments.find(e=>e.href && /直接、推算与缺失|握姿与观测/.test(e.title));
    if (!file) return null;
    const response=await fetch(file.href,{signal,credentials:'same-origin',redirect:'error'});
    if (!response.ok || Number(response.headers.get('Content-Length'))>4*1024*1024) return null;
    const [head,...lines]=(await response.text()).trim().split(/\r?\n/);
    const titles=head.split(','), grip=titles.indexOf('grip'), source=titles.indexOf('hand_source');
    const right=titles.indexOf('right'), left=titles.indexOf('left');
    if (titles[0]!=='frame' || (source<0 && (right<0 || left<0))) return null;
    const names={detected:'直检',observed:'直检',inferred:'推算',estimated:'推算',missing:'缺失'};
    return lines.map((line,i)=>{
      const values=line.split(',');
      if (+values[0]!==i) return null;
      if (source>=0) return [Number(values[grip])>=1?'约束握姿':'适配',null];
      return [names[values[right]],names[values[left]]];
    });
  }

  function mount(host, action = {}) {
    mounts.get(host)?.();
    const all = array(action.evidence).map(entry);
    const issues = array(action.issues), groups = groupByClock(all);
    const root = node('section','flr9');
    root.tabIndex = 0;
    root.setAttribute('aria-label','动作证据复审');
    root.innerHTML = `
      <div class="fr-head">
        <span class="fr-version"></span>
        <select class="fr-choose" aria-label="选择证据组"></select>
        <div class="fr-layout" role="group" aria-label="选择画面"></div>
        <button type="button" class="fr-expand"></button>
      </div>
      <div class="fr-grid"></div>
      <div class="fr-message" role="status" hidden></div>
      <div class="fr-transport">
        <div class="fr-timeline">
          <input type="range" aria-label="审片时间轴" min="0" max="0" step="1" value="0">
          <div class="fr-marks"></div>
        </div>
        <div class="fr-buttons">
          <button type="button" class="fr-first"></button>
          <button type="button" class="fr-prev"></button>
          <button type="button" class="fr-play"></button>
          <button type="button" class="fr-next"></button>
          <label class="fr-position">F<input type="number" min="0" step="1" aria-label="跳转到帧" value="0"><span></span></label>
          <output class="fr-time">00:00.000</output>
          <span class="fr-rate"></span>
          <button type="button" class="fr-audio"></button>
          <select class="fr-speed" aria-label="播放速度">
            <option value="0.25">0.25×</option><option value="0.5">0.5×</option>
            <option value="1" selected>1×</option><option value="1.5">1.5×</option><option value="2">2×</option>
          </select>
        </div>
      </div>
      <div class="fr-issues"></div>
      <div class="fr-note" hidden></div>
      <details class="fr-files"><summary></summary><div></div></details>`;
    host.replaceChildren(root);
    const $ = sel => root.querySelector(sel);
    const select = $('.fr-choose'), layout = $('.fr-layout'), stage = $('.fr-grid');
    const bar = $('.fr-timeline input'), frameInput = $('.fr-position input');
    const speed = $('.fr-speed'), sound = $('.fr-audio'), play = $('.fr-play'), msg = $('.fr-message');
    const issuePanel = $('.fr-issues'), note = $('.fr-note'), marks = $('.fr-marks');
    const ac = new AbortController();
    const on = (el, type, fn) => el.addEventListener(type,fn,{signal:ac.signal});
    let scene = null, playing = false, frame = 0, fps = 30, total = 0, tick = 0;
    let current, group, requested = 0, notices = [], angle = -.28, muted = true;
    let objects = [], turn = 0, started = 0, offset = 0, removed = false, lastWidth = -1;
    const live = () => objects.filter(o => o.video && !o.error);
    const show = (el, text) => { el.textContent=text; el.hidden=!text; };
    const issueFrame = issue => number(issue.frame) ? Math.round(+issue.frame) :
      number(issue.seconds) ? Math.round(+issue.seconds*fps) : null;
    function report(text='') {
      show(msg,[...notices,...objects.filter(o=>o.error).map(o=>o.entry.title+' · '+o.error), text].filter(Boolean).join('　'));
    }
    function draw(o) {
      if (!o.skeleton) return;
      const at = Math.round(frame*o.skeleton.fps/fps);
      if (at < o.skeleton.count) {
        try {
          plot(o.canvas, o.skeleton, at, angle, o.states);
          show(o.wait,'');
        } catch (e) { show(o.wait,e.message); }
      } else show(o.wait,'骨骼已结束');
    }
    function update(next, force=false) {
      const value = clamp(Math.round(next),0,Math.max(0,total-1));
      if (frame===value && !force) return;
      frame = value;
      bar.value = String(frame);
      bar.style.setProperty('--fr-progress', (frame/Math.max(1,total-1))*100+'%');
      if (document.activeElement!==frameInput || force) frameInput.value = frame;
      $('.fr-time').textContent = stamp(frame/fps);
      for (const o of objects) draw(o);
      for (const b of issuePanel.querySelectorAll('[data-frame]'))
        b.setAttribute('aria-pressed',String(total>0 && Number(b.dataset.frame)===frame && (!b.dataset.group || b.dataset.group===group?.key)));
    }
    function setTime(o, t) {
      if (!o.ready || !o.video || o.error) return;
      try { o.video.currentTime = clamp(t,0,Math.max(.001,o.video.duration-.001)); }
      catch { report('当前媒体不支持定位'); }
    }
    function pause(settle=true) {
      playing=false; turn++; cancelAnimationFrame(tick);
      for (const o of live()) o.video.pause();
      icon(play,'play','播放 · 空格');
      if (settle && total) for (const o of live()) setTime(o,(frame+.12)/fps);
    }
    function seek(next) {
      pause(false);
      requested = next;
      if (!total) return;
      update(next,true);
      for (const o of live()) setTime(o,(frame+.12)/fps);
    }
    function animate(now) {
      if (!playing || removed) return;
      if (document.hidden || !root.isConnected || !root.getClientRects().length) { pause(); return; }
      const media = live(), primary = media[0]?.video;
      const seconds = primary ? primary.currentTime : (now-started)*Number(speed.value)/1000 + offset;
      if (primary?.ended || seconds*fps>=total) { seek(total-1); return; }
      update(Math.floor(seconds*fps+.001));
      for (const o of media.slice(1)) {
        const v = o.video;
        if (!v.seeking && Math.abs(v.currentTime-seconds)>Math.max(1.25/fps,.025)) setTime(o,seconds);
      }
      tick=requestAnimationFrame(animate);
    }
    async function start() {
      if (!total || play.disabled || playing || removed) return;
      if (frame===total-1) seek(0);
      const token=++turn;
      playing=true; started=performance.now(); offset=frame/fps;
      icon(play,'pause','暂停 · 空格');
      report();
      try {
        await Promise.all(live().map((o,i)=>{
          o.video.muted=muted || !!i;
          o.video.playbackRate=Number(speed.value);
          return o.video.play();
        }));
        if (token===turn && playing) tick=requestAnimationFrame(animate);
      } catch {
        if (token===turn) { pause(); report('播放失败，请检查本地视频或切换证据。'); }
      }
    }
    function viewIssue(issue) {
      const target = groups.find(g=>g.key===issue.group ||
        (issue.evidenceId && g.members.some(e=>e.id===issue.evidenceId)));
      if (target && target!==group) choose(target,0,0);
      const index=issueFrame(issue);
      if (index!=null) {
        seek(index);
        if (total && (index>=total || index<0)) report('问题帧超出当前片段，已定位到边界。');
      }
      show(note,[issue.title,issue.note].filter(Boolean).join(' · '));
    }
    function problems() {
      marks.replaceChildren(); issuePanel.replaceChildren();
      if (!issues.length) return;
      issuePanel.append(node('span','fr-problem-label','问题定位'));
      for (const issue of issues) {
        const i = issueFrame(issue);
        const b = node('button','fr-issue'); b.type='button';
        b.title = [issue.title,issue.note].filter(Boolean).join(' · ');
        if (i!=null) {
          b.dataset.frame=i; b.dataset.group=issue.group || '';
          b.append(node('span','fr-index','F'+i));
          if (i>=0 && i<total && (!issue.group || issue.group===group.key)) {
            const dot = node('button','fr-dot'); dot.type='button';
            dot.style.left = (100*i/Math.max(1,total-1))+'%';
            dot.title='F'+i+' · '+b.title; dot.setAttribute('aria-label',dot.title);
            dot.onclick=()=>viewIssue(issue);
            marks.append(dot);
          }
        }
        b.append(node('span','fr-summary',issue.title || '查看记录'));
        b.onclick=()=>viewIssue(issue); issuePanel.append(b);
      }
    }
    function prepare() {
      const ready = objects.filter(o=>o.ready && !o.error && (o.video || o.skeleton));
      const busy = objects.some(o=>!o.ready && !o.error);
      const actual = ready.map(o=>o.skeleton?.fps || rate(o.entry.fps)).filter(Boolean);
      fps = actual[0] || (current?.tracks[0].reference ? 60 : rate(action.fps)) || 30;
      notices = [];
      if (current?.tracks[0].reference)
        notices.push('原有 UE 试玩参考 · 仅供核对场景，不计入本次制作验收。');
      const durations = ready.map(o => o.video?.duration ?? o.skeleton.count/o.skeleton.fps);
      total = !busy && durations.length ? Math.max(1,Math.round(Math.min(...durations)*fps)) : 0;
      if (total && requested==null) {
        const skeleton=ready.find(o=>o.skeleton)?.skeleton;
        requested = skeleton ? Math.round(skeleton.preview() * fps / skeleton.fps) : 0;
        if (requested>=total) requested=0;
      }
      const approx = !actual.length && !rate(action.fps) && !current?.tracks[0].reference;
      if (total && approx) notices.push('未记录帧率，按 30 fps 估算帧号。');
      if (total && Math.max(...durations)-Math.min(...durations)>1/fps)
        notices.push('各路长度不同，联播显示共同片段。');
      if (total && actual.some(v=>Math.abs(v-fps)>.02))
        notices.push('各路帧率不同，按时间同步。');
      bar.max = frameInput.max = String(Math.max(0,total-1));
      $('.fr-position span').textContent='/ '+(total ? total-1 : '—');
      $('.fr-rate').textContent=total ? (approx?'约 ':'')+Number(fps.toFixed(2))+' fps' : '';
      $('.fr-transport').hidden=!objects.some(o=>o.video || o.canvas);
      for (const el of [bar, frameInput, play, $('.fr-first'), $('.fr-next'), $('.fr-prev'), speed]) el.disabled=!total;
      sound.hidden = !live().length;
      sound.disabled = !total;
      problems();
      report();
      if (total) seek(requested);
      else update(0,true);
    }
    function disposeScene() {
      pause(false);
      scene?.abort();
      for (const o of objects) {
        clearTimeout(o.timeout);
        if (o.video) { o.video.pause();o.video.removeAttribute('src');o.video.load(); }
      }
      objects=[]; stage.replaceChildren();
    }
    function pane(e, signal) {
      const box = node('div','fr-pane'), waiting=node('div','fr-wait','读取中…');
      const multiple = current.tracks.filter(t=>t.kind===e.kind).length>1;
      const title=node('div','fr-caption',multiple ? e.title.split('·').pop().trim() : e.role);
      const item={entry:e,wait:waiting};
      objects.push(item);
      stage.append(box);
      function done(error='') {
        if (signal.aborted || item.error || item.ready && !error) return;
        clearTimeout(item.timeout);
        if (playing) pause(false);
        item.error=error; item.ready=!error;
        show(waiting,error);
        if (error) waiting.classList.add('fr-failed');
        prepare();
      }
      item.timeout=setTimeout(()=>done('读取超时'),20000);
      if (e.media==='ahp' || e.media==='body') {
        const body = e.media==='body';
        const canvas=item.canvas=node('canvas','fr-skeleton');
        box.append(canvas); canvas.setAttribute('role','img');
        title.textContent=body ? '全身还原 · UE 回读' : '骨骼 · 手部局部';
        canvas.title=body ? '全身主要骨关节中心，拖动旋转' : '手腕与指关节中心，拖动旋转';
        canvas.addEventListener('pointerdown',event=>canvas.setPointerCapture(event.pointerId),{signal});
        canvas.addEventListener('pointermove',event=>{
          if (canvas.hasPointerCapture(event.pointerId)) { angle+=event.movementX*.014; draw(item); }
        },{signal});
        readStates(group,signal).then(states=>{
          if (!signal.aborted && states) { item.states=states; draw(item); }
        }).catch(()=>{ /* Optional evidence must not interrupt AHP playback. */ });
        fetch(e.href,{signal,credentials:'same-origin',redirect:'error'}).then(async response=>{
          if (!response.ok || Number(response.headers.get('Content-Length'))>120*1024*1024)
            throw Error('骨骼文件不可用或过大');
          const buffer=await response.arrayBuffer();
          if (signal.aborted || item.error) return;
          item.skeleton = body ? decodeBody(buffer,rate(e.fps)) : decodeAHP(buffer);
          done();
        }).catch(err=>done(err.name==='Error' ? err.message : '无法读取骨骼'));
      } else if (e.media==='image') {
        const img=node('img'); img.alt=e.title; box.append(img);
        img.addEventListener('load',()=>done(),{signal});
        img.addEventListener('error',()=>done('图片不可用'),{signal}); img.src=e.href;
      } else {
        const v=item.video=node(e.media);
        v.muted=true;v.playsInline=true;v.preload='auto';
        v.setAttribute('aria-label',e.title); box.append(v);
        v.addEventListener('loadeddata',()=> {
          if (!Number.isFinite(v.duration) || v.duration<=0) return done('无法读取时长');
          if (v.videoWidth && objects.length===1) stage.style.setProperty('--fr-aspect',String(v.videoWidth/v.videoHeight));
          done();
        },{signal});
        v.addEventListener('error',()=>done('文件缺失或无法解码'),{signal});
        v.addEventListener('click',()=>playing ? pause() : start(),{signal});
        v.addEventListener('ended',()=>{
          if (playing && live()[0]===item) seek(total-1);
        },{signal});
        v.src=e.href;
      }
      title.title=e.title;
      box.append(title,waiting);
    }
    function choose(g, viewIndex=0, position=null) {
      disposeScene();
      scene = new AbortController();
      group=g; current=g?.views[viewIndex]; requested=position; total=0;
      select.value=g?.key || '';
      layout.replaceChildren();
      show(note,'');
      g?.views.forEach((view,i)=>{
        const b=node('button','fr-view',view.title);
        b.type='button'; b.title=view.tracks.map(e=>e.title).join(' + ');
        b.setAttribute('aria-pressed',String(i===viewIndex));
        b.onclick=()=>choose(g,i,frame);
        layout.append(b);
      });
      stage.style.setProperty('--fr-aspect', current?.tracks[0].compare ? '3.5556' : '1.7778');
      stage.dataset.count=current?.tracks.length || 0;
      if (current) {
        for (const e of current.tracks) pane(e,scene.signal);
      } else {
        stage.append(node('div','fr-empty',!all.length ? '还没有审片资料' :
          g ? '这组文件缺失，暂时无法播放' : '暂无可播放画面，请查看下方文件'));
      }
      prepare();
    }
    function cleanup() {
      if (removed) return;
      removed=true; ac.abort(); resize.disconnect(); detach.disconnect(); intersect?.disconnect();
      disposeScene();
      if (document.fullscreenElement===root) document.exitFullscreen().catch(()=>{});
      root.remove();
      mounts.delete(host);
    }
    const resize = new ResizeObserver(()=>{
      if (!root.clientWidth) { if (playing) pause(); return; }
      if (root.clientWidth!==lastWidth) { lastWidth=root.clientWidth; objects.forEach(draw); }
    });
    resize.observe(root);
    const detach = new MutationObserver(()=>{ if (!root.isConnected) cleanup(); });
    detach.observe(document.body,{childList:true,subtree:true});
    const intersect = window.IntersectionObserver ? new IntersectionObserver(entries=>{
      if (!entries[0].isIntersecting && playing) pause();
    }) : null;
    intersect?.observe(stage);
    mounts.set(host,cleanup);
    $('.fr-version').textContent='V'+(action.version || 1);
    $('.fr-version').title='当前审片版本';
    for (const g of groups) select.add(new Option(g.title+(!g.views.length?' · 缺失':''),g.key));
    select.hidden=!groups.length;
    icon($('.fr-prev'),'prev','上一帧 · ←');
    icon($('.fr-next'),'next','下一帧 · →');
    icon($('.fr-first'),'first','回到首帧 F0 · Home');
    icon(sound,'mute','打开主轨声音');
    icon($('.fr-expand'),'expand','放大审片');
    on(select,'change',()=>choose(groups.find(g=>g.key===select.value)));
    on(play,'click',()=>playing ? pause() : start());
    on($('.fr-first'),'click',()=>seek(0));
    on($('.fr-prev'),'click',()=>seek(frame-1));
    on($('.fr-next'),'click',()=>seek(frame+1));
    on(bar,'input',()=>seek(+bar.value));
    on(frameInput,'change',()=>seek(number(frameInput.value)?+frameInput.value:frame));
    on(speed,'change',()=>{
      offset=frame/fps;started=performance.now();
      live().forEach(o=>o.video.playbackRate=+speed.value);
    });
    on(sound,'click',()=>{
      muted=!muted;
      const active = live()[0];
      if (active) active.video.muted=muted;
      icon(sound,muted?'mute':'sound',muted?'打开主轨声音':'静音');
    });
    on(root,'keydown',event=>{
      if (!total || event.ctrlKey || event.metaKey || event.altKey || event.target.closest('input,select,textarea')) return;
      if (event.key==='ArrowLeft') seek(frame-1);
      else if (event.key==='ArrowRight') seek(frame+1);
      else if (event.key==='Home') seek(0);
      else if (event.key==='End') seek(total-1);
      else if (event.code==='Space' && !event.target.closest('button,summary,a')) playing ? pause() : start();
      else return;
      event.preventDefault();event.stopPropagation();
    });
    on(document,'visibilitychange',()=>{ if (document.hidden) pause(); });
    on(window,'pagehide',()=>pause(false));
    on($('.fr-expand'),'click',async()=>{
      try {
        if (document.fullscreenElement===root) await document.exitFullscreen();
        else await root.requestFullscreen();
      } catch { report('当前窗口不支持全屏，可在文件列表单独查看。'); }
    });
    on(document,'fullscreenchange',()=>{
      const full=document.fullscreenElement===root;
      icon($('.fr-expand'),full?'shrink':'expand',full?'退出全屏':'放大审片');
      requestAnimationFrame(()=>objects.forEach(draw));
    });
    $('.fr-files').hidden=!all.length;
    const missing=all.filter(e=>!e.href).length;
    $('.fr-files summary').textContent='证据与输出文件 · '+all.length+(missing ? '　缺失 '+missing : '');
    for (const item of all) {
      const row=node('div','fr-file');
      const name=node('span','fr-filename',item.title); name.title=item.note || item.title;
      row.append(node('span','fr-type',item.role),name);
      if (item.href) {
        const link=node('a','',item.media==='download'?'下载':'单独打开');
        link.href=item.href;link.target='_blank';link.rel='noopener noreferrer';row.append(link);
      } else row.append(node('span','fr-failed','缺失'));
      $('.fr-files > div').append(row);
    }
    choose(groups[0]);
    return cleanup;
  }
  window.FlowReview = Object.freeze({mount});
})();
