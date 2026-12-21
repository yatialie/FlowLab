"""Add original-source bookmarks to the existing offline AutoHands review application."""
from courtyard_delivery import *
from urllib.parse import quote
def index():
 w=work()
 stats=read(E/'Assessment.json');summary=stats['current'];spans=read(E/'scenes-tracking.json')
 text=f"原录像 02:10 至 05:40，单机位。不使用游戏骨骼数据。每秒抽查一次，{summary['visible']} 个明确有手的时刻中手数相符 {summary['matched']} 个。{summary['empty']} 个无手时刻中误报 {summary['falseOnEmpty']} 个，另有 {summary['excluded']} 个存疑。只记录可见的玩家手，不计背景角色。"
 entry=case('Courtyard','逃生：试炼 · 释放囚犯',T,C,D,'单机位实测',text)
 entry['audit']=read(E/'audit.json')
 if receipt.name=='Courtyard-field.json':
  for row,old in zip(entry['audit'],read(E/'Initial/audit.json')):
   assert row[:2]==old[:2];row[2]=old[3]
  entry['phase']='单机位 · 近景版'
  text+=' 此版加入前景深度和快速动作检查，已看过本片的初测结果。'
 entry['chapters']=spans
 status=states(dict(np.load(T/'Hands.npz')))
 for i,real,before,current,seen in entry['audit']:
  assert int(np.sum(~np.isin(status[i],[0,6])))==current
 entry['bench']=text
 check=validate_tables(T,entry,6300)
 store(E/'timeline.json',check)
 page=D/'Review.html';write(page,[entry]);p=page.read_text(encoding='utf8')
 p=p.replace('AutoHands 8.1 · 第一人称同步对照','逃生：试炼 · 原片与 UE 5.9 同步对照').replace('人工只记录玩家手数，并且不参与识别。','人工抽查手数及大致位置，只用于评分。')
 p=p.replace('id="pair" target="_blank">打开对比视频','id="pair" target="_blank">全片对比').replace('>UE 原片</a>','>UE 单画面</a>')
 p=p.replace('</style></head>', CSS+'</style></head>').replace('<div id="current">',HTML+'<div id="current">')
 p=p.replace(' trackAudit();',' trackAudit();highlightScene(frame);')
 p=p.replace('window.addEventListener(\'hashchange\',openPoint);',JS+'\n'+'''window.addEventListener('hashchange',openPoint);''')
 assert 'highlightScene(frame);'in p and 'id="scenes"' in p and 'function highlightScene('in p
 if receipt.name=='Courtyard-field.json':
  p=p.replace('>8.1</span>','>8.2 预览</span>').replace('旧版','初测').replace('>UE 单画面</a>', '>UE 单画面</a><a href="实测说明.md">实测说明</a>')
 page.write_text(p,encoding='utf8')
CSS="""
#scenes{display:flex;align-items:center;gap:9px;flex-wrap:wrap;margin:11px 0 4px;padding:6px 0 11px;border-bottom:1px solid var(--line)}
#scenes label{font-size:13px;color:var(--dim)}
#scenes select{width:231px;max-width:100%;font-size:14px}
#scenes button{padding:6px 9px;border:1px solid var(--line);font-size:14px;white-space:nowrap}
#scenes a{font-size:14px}
#scenes .lead{margin-left:auto}
#tracker{color:var(--dim);font-size:13px}
@media(max-width:950px){#tracker{display:none}}
@media(max-width:650px){#scenes .lead{margin-left:0}#scenes label{display:none}#scenes select{flex:1 0 100%;width:100%}#scenes button{font-size:13px}#scenes{gap:6px}}
"""
HTML="""
<section id="scenes" aria-label="按原片动作定位">
<label for="chapter">动作定位</label><select id="chapter" aria-label="动作定位"></select>
<button type="button" id="chapterPrev" aria-label="上一段操作">上一段</button>
<button type="button" id="chapterNext" aria-label="下一段操作">下一段</button>
<button type="button" id="again" aria-pressed="false">循环本段</button>
<span id="tracker" role="status"></span>
<a class="lead" href="Clips/Outlast-43s.mp4" target="_blank">43 秒动作摘录 ↗</a>
</section>
"""
JS="""
const chapterData=cases[0].chapters||[],ch=$('chapter'),repeatButton=$('again');
let loopIndex=-1,priorChapter=-2;
ch.add(new Option('选择原片操作（共 '+chapterData.length+' 段）','-1'));
chapterData.forEach((s,i)=>ch.add(new Option(time(s.a/30)+'   '+s.title,''+i)));
function setLoop(i){loopIndex=i;repeatButton.setAttribute('aria-pressed',String(i>=0));repeatButton.textContent=i>=0?'取消循环':'循环本段'}
function highlightScene(f){
 const k=chapterData.findIndex(s=>f>=s.a&&f<s.b);
 if(loopIndex>=0&&k!==loopIndex){
  const r=chapterData[loopIndex];
  if(!v.paused&&f>=r.b&&f<r.b+9){v.currentTime=(r.a+.1)/30;return}
  setLoop(-1)
 }
 if(k===priorChapter)return;
 priorChapter=k;ch.value=String(k);
 $('tracker').textContent=k<0?'完整时间轴':chapterData[k].title+' · '+(chapterData[k].b-chapterData[k].a)/30+' 秒';
}
function locate(i){
 if(i<0||i>=chapterData.length){ch.value=String(priorChapter);return}
 const s=chapterData[i];setLoop(-1);seek(s.a);ch.blur()
}
ch.onchange=()=>locate(Number(ch.value));
$('chapterNext').onclick=()=>{let i=chapterData.findIndex(s=>s.a>frame);locate(i<0?0:i)};
$('chapterPrev').onclick=()=>{let i=chapterData.findLastIndex(s=>s.a<(priorChapter>=0?chapterData[priorChapter].a:frame));locate(i<0?chapterData.length-1:i)};
repeatButton.onclick=()=>{
 if(loopIndex>=0){setLoop(-1);return}
 let next=priorChapter>=0?priorChapter:chapterData.findIndex(s=>s.a>=frame);
 if(next<0)next=0;
 locate(next);setLoop(next);v.play().catch(()=>{setLoop(-1)})
};
"""
if __name__=='__main__':index()
