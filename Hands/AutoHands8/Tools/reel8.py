"""Replication and packaged-game recordings. All case selection is outside inference."""
from pathlib import Path
from record import ROOT as R,PLAYER,sha,probe
import numpy as np,sys,os,time,json,shutil,subprocess as sp
import engine8
from live8 import perform,certify
from viewer import case,write
from stages import step
from compare_presence8 import profile as count_audit
from datetime import datetime,timezone
D=Path((R/'Release.txt').read_text(encoding='utf8').strip())
T=D/'Cases';Q=D/'Checks';C=D/'Clips';V=R/'Check/Capture'
LABELS={'Campaign':'Battlefield 1 · The Runner','Arcade':'BONEWORKS','Lab':'Half-Life: Alyx'}
TITLES={'Campaign':'BATTLEFIELD 1','Arcade':'BONEWORKS','Lab':'Half-Life: Alyx'}
def get(file):return json.loads(Path(file).read_text(encoding='utf8'))
def setup(k):
 root=R/'Full'/k
 work=root/('Screened' if (root/'screening-applied.txt').is_file()else 'Calibrated')
 return R/'Data'/(k+'.mp4'),root,work,T/k
def copy(src,dest):
 if not src.exists():raise FileNotFoundError(src)
 if src.resolve()==dest.resolve():return
 dest.parent.mkdir(exist_ok=True,parents=True);shutil.copy2(src,dest)
def prepare(k,refresh=False):
 src,root,work,case_dir=setup(k)
 if not(root/'measured.json').exists() or refresh:engine8.read_video(src,root)
 assert get(root/'measured.json')['sha256']==sha(src)
 # Optional reuse of the additional crop scan only on a bitwise-equivalent selection.
 prior=R/'Runs'/k
 rescan=False;report=dict(cache=False)
 if (prior/'supplemental.npz').is_file() and not refresh:
  with np.load(prior/'observations.npz')as a,np.load(root/'observations.npz')as b:
   identical={x:bool(np.array_equal(a[x],b[x],equal_nan=True))for x in ('score','obs','uv','xyz','valid','cuts','focal','size')}
   same=np.array_equal((a['score']>.46)&a['obs'],(b['score']>.46)&b['obs'])
   cfg=json.loads(str(np.load(prior/'supplemental.npz')['settings']))
   report.update(identical=identical,selection=same,input=sha(src))
   if same and cfg['sha']==sha(src) and abs(cfg['focal']-float(b['focal']))<.0001:
    copy(prior/'supplemental.npz',root/'supplemental.npz')
    report['cache']=True
   else:rescan=True
 print('RETEST',k,report,flush=True)
 (Q/(k+'-cache.json')).write_text(json.dumps(report,indent=1))
 engine8.evidence(src,root)
 return root
def upgrade(k):
 src,root,work,dest=setup(k)
 if not (work/'precontact.npz').exists():assert engine8.certify_angles(work)
 engine8.export_details(work,root,dest,k)
 publish(k)
def output(k):
 src,root,work,dest=setup(k)
 engine8.solve_export(src,root,dest,k,'game')
 publish(k)
def publish(k):
 src,root,work,dest=setup(k)
 from motion_review8 import inspect
 inspect(work,dest)
 take=('00_' if k=='Campaign' else '')+k
 for to in [R/'NightShift/Content/Takes',R/'Player/Windows/NightShift/Content/Takes']:
  copy(dest/(k+'.ahp'),to/(take+'.ahp'))
 (dest/'Play.cmd').write_bytes(('@echo off\r\nstart "" "%~dp0..\\..\\Windows\\NightShift.exe" -Take='+take+' -LoopReel -Info -windowed -ResX=1920 -ResY=1080 -NoSplash -NoScreenMessages\r\n').encode('ascii'))
 for file in ['clear-between.json','final-between.json','depth-between.json','ordered-between.json','prerelease-between.json']:
  if(work/file).exists():copy(work/file,Q/(k+'-'+file))
 for file in ('input-rgb.json','measured.json','boundary.json'):
  if(root/file).is_file():copy(root/file,Q/(k+'-'+file))
 copy(R/'Check'/(k+'-source.json'),Q/(k+'-source.json'))
 print('READY',k,flush=True)
def player():
 base=R/'Player/Windows'
 for file in base.rglob('*'):
  key=file.relative_to(base)
  if not file.is_file() or 'Saved' in key.parts or file.name.startswith('Manifest_'):continue
  dst=D/'Windows'/key
  if not dst.exists()or sha(dst)!=sha(file):copy(file,dst)
def capture(k,check=True):
 src,root,work,dest=setup(k)
 output_dir=perform(src,work,dest,V,C,k,TITLES[k]+'   /   60 fps',check=check)
 (R/'Check'/(k+'-viewport-path.txt')).write_text(str(output_dir))
 if check:receipt(k)
def receipt(k,verify=False):
 src,root,work,dest=setup(k)
 mark=R/'Check'/(k+'-viewport-path.txt');view=Path(mark.read_text())if mark.exists()else V
 if verify:certify(src,work,dest,view,C,k)
 for f in ('-proof.json','-viewport.json','-viewport.csv','-luma.csv'):copy(view/(k+f),Q/(k+f))
 copy(C/(k+'-sync.json'),Q/(k+'-sync.json'))
 print('DECODED ALL',k,flush=True)
def review(names):
 entries=[]
 for k in names:
  src,root,work,dest=setup(k)
  meta=get(Q/(k+'-source.json'))
  s=int(meta['offsetSeconds']);e=s+int(meta['sampledSeconds'])
  seconds=lambda t:f'{t//60:02d} 分 {t%60:02d} 秒'
  phase='常规第一人称 · 新测试' if k=='Campaign' else '旧片回归 · VR'
  text=f"原始录像取自 {seconds(s)} 至 {seconds(e)}，保留整段时序。左右按原始显示时间戳对齐到 60 fps。画面中的手部轨迹没有游戏内部骨骼真值。"
  trial=Q/'Initial'/(k+'-count.csv')
  if trial.exists()and work.name=='Screened':
   phase='常规第一人称 · 去重后'
   text+=' 这是在首次盲测后加了通用重复轨迹检查的版本。动作和角度未手工调整，首次盲测记录可单独查看。'
  item=case(k,LABELS[k],dest,C,D,phase,text)
  # Human visibility counts are loaded into the viewer only after export has finished.
  table=R/'Check'/(k+'-count.csv')
  if table.is_file():
   import csv
   with table.open(encoding='utf-8-sig')as f:
    item['audit']=[[-1 if row[c]=='X' else int(row[c])for c in ('frame','source_count','prior','new','new_direct')]for row in csv.DictReader(f)]
   if trial.exists()and work.name=='Screened':
    with trial.open(encoding='utf-8-sig')as f:item['initial']={row['frame']:int(row['new'])for row in csv.DictReader(f)}
   for frame,truth,previous,current,visible in item['audit']:
    assert sum(int(item['trace'][frame*2+h][0] not in (0,6))for h in [0,1])==current
  entries.append(item)
 write(D/'Review.html',entries)
 (R/'Gallery.txt').write_text(str(D/'Review.html'),encoding='utf8')
def run(k):
 prepare(k);output(k);capture(k)
if __name__=='__main__':
 op=sys.argv[1]
 if op=='review':review(sys.argv[2:])
 elif op=='player':player()
 else:
  for k in sys.argv[2:]:
   {'prepare':prepare,'upgrade':upgrade,'output':output,'capture':capture,'publish':publish,'run':run,'check':lambda f:receipt(f,True),'receipt':receipt}[op](k)
