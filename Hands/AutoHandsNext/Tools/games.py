"""Local game review build. This module names test cases but cannot change any pose."""
from record import *
from viewport import audit
from viewer import case,write
from concurrent.futures import ThreadPoolExecutor
from shutil import copy2
from pathlib import Path
import json,sys,time
from stages import step
R=ROOT
OUT=Path((R/'Release.txt').read_text(encoding='utf8').strip());MOV=OUT/'Clips';QA=OUT/'Checks'
titles={'Arcade':'BONEWORKS','Lab':'Half-Life: Alyx'}
def paths(k):
 source=R/'Data'/(k+'.mp4');root=R/'Runs'/k;store=root/'Final';dest=OUT/'Cases'/k
 path=next(p for p in [root/'Selected/Tracked',root/'Selected/Playback'] if (p/'delivery.npz').exists())
 folder=R/'Check/Game'
 # The second pass changes only the automatic, rigid clearance and its release.
 if (R/'Revision/approved.json').exists():
  path=root/'Selected/Rechecked'
  store=R/'Revision/Cases'/k
  folder=R/'Revision/Viewport'
 return source,root,store,dest,path,folder
def record(k):
 src,root,store,dest,path,cache=paths(k);track=store/(k+'.ahp')
 return capture(path,track,cache,k,'delivery',2560)
def encode_case(k):
 src,root,store,dest,path,cache=paths(k)
 proof=json.loads((cache/(k+'-proof.json')).read_text())
 assert sha(store/(k+'.ahp'))==proof['capture']['file'] and proof['capture']['app']==sha(PLAYER)
 st=time.time();encode(src,cache/k,MOV,k,titles[k]+'   /   60 fps',available(),1920,store/'Hands.npz')
 print('ENCODED',k,round(time.time()-st,2),flush=True)
def check_case(k):
 src,root,store,dest,path,cache=paths(k)
 verify(src,cache/k,MOV,k)
 audit(k,'delivery',path,cache/k,QA)
 for filename in [k+'-proof.json',k+'-luma.csv']:
  copy2(cache/filename,QA/filename)
 copy2(MOV/(k+'-sync.json'),QA/(k+'-sync.json'))
 print('ALL FRAMES DECODED',k,flush=True)
def data(k):
 src,root,store,dest,path,cache=paths(k)
 dest.mkdir(exist_ok=True,parents=True)
 for f in store.iterdir():
  if f.is_file():copy2(f,dest/f.name)
 for g in (R/'Player/Windows/NightShift',R/'NightShift'):
  folder=g/'Content/Takes';folder.mkdir(exist_ok=True,parents=True)
  copy2(store/(k+'.ahp'),folder/(k+'.ahp'))
 copy2(R/'Check'/(k+'-source.json'),QA/(k+'-source.json'))
 copy2(root/'observations.json',QA/(k+'-passes.json'))
 for report in ['play-between.json','final-between.json','depth-between.json']:
  if (path/report).is_file():copy2(path/report,QA/(k+'-'+report))
 cmd='@echo off\r\nstart "" "%~dp0..\\..\\Windows\\NightShift.exe" -Take='+k+' -LoopReel -Info -windowed -ResX=1600 -ResY=900 -NoSplash -NoScreenMessages\r\n'
 (dest/'Play.cmd').write_bytes(cmd.encode('ascii'))
 if (cache/k/'poses.bin').exists() and (cache/(k+'-proof.json')).exists():copy2(cache/k/'poses.bin',dest/'UE-pose.bin')
 # Keep detections before the learned correction and before confidence gating for audit.
 first=QA/'Unfiltered'/k;first.mkdir(exist_ok=True,parents=True)
 for q in ('ahead.npz','return.npz','fusion.npz','optics.json','auxiliary.npz'):
  if (root/q).exists():copy2(root/q,first/q)
 copy2(root/'Selected/Active/fusion.npz',first/'reconstructed.npz')
 print('DATA',k,flush=True)
def review(keys):
 entries=[]
 for k in keys:
  src,root,store,dest,path,cache=paths(k)
  phase='连续测试' if k=='Arcade' else '暗部压力测试'
  caption=('BONEWORKS · 37 分 45 秒至 40 分 45 秒。' if k=='Arcade' else 'Half-Life: Alyx · 32 分 10 秒至 34 分 10 秒。')
  caption+='按原片时间戳取样为 60 fps。没有游戏骨骼标注，检出率和手数抽查无法给出指尖的毫米误差。'
  item=case(k,titles[k],dest,MOV,OUT,phase,caption)
  entries.append(item)
 write(OUT/'Review.html',entries)
 (R/'Gallery.txt').write_text(str(OUT/'Review.html'),encoding='utf8')
def player():
 src=R/'Player/Windows'
 for p in src.rglob('*'):
  if not p.is_file():continue
  rel=p.relative_to(src)
  if 'Saved' in rel.parts or p.name.startswith('Manifest_'):continue
  dest=OUT/'Windows'/rel;dest.parent.mkdir(exist_ok=True,parents=True)
  copy2(p,dest)
 print('PLAYER',flush=True)
def process():
 # The game viewport and each encoder run as separate applications, never shared clocks.
 record('Arcade');data('Arcade');data('Lab');player()
 with ThreadPoolExecutor(2) as ex:
  second=ex.submit(record,'Lab')
  encode_case('Arcade');review(['Arcade'])
  review1=ex.submit(check_case,'Arcade')
  second.result();data('Lab');encode_case('Lab');review(['Arcade','Lab'])
  review1.result();check_case('Lab')
 print('CLIPS COMPLETE',flush=True)
if __name__=='__main__':
 op=sys.argv[1]
 if op=='all':process()
 elif op=='index':review(sys.argv[2:])
 elif op=='player':player()
 else:
  for tag in sys.argv[2:]:{'capture':record,'encode':encode_case,'check':check_case,'data':data}[op](tag)
