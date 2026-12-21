"""Collect the same automatic workflow in a local suite. This tool never edits motion."""
from publish import *
from record import capture,encode,verify,available,probe,validate,PLAYER
from viewport import audit
from stages import step
import time
labels['Cases']='卡片装拆'
labels['Crochet']='钩针近景'
def maps(name):
 if name=='Crochet':
  d=Path((R/'Check/crochet_run.txt').read_text(encoding='utf8').strip());return d,d/'constant.mp4'
 return (R/'Runs'/name if name=='Cases' else R/'Reruns'/name),R/'Data'/(name+'.mp4')
def config(name):
 d,video=maps(name);dest=d/'Export'
 clean=R/'Review/Final';proof=R/'Check/Final'
 track=dest/(name+'.ahp')
 return d,video,dest,clean,proof,track
def compatible(name,track):
 return (R/'Check'/(name+'-proof.json')).exists() and json.loads((R/'Check'/(name+'-proof.json')).read_text())['capture']['file']==sha(track)
def show(name):
 d,video,dest,clean,proof,track=config(name)
 if compatible(name,track):print('identical verified stream',name);return
 t=time.time();proof.mkdir(parents=True,exist_ok=True);clean.mkdir(parents=True,exist_ok=True)
 images=capture(d,track,proof,name,'final',2560)
 encode(video,images,clean,name,labels[name],available())
 print('SCREEN',name,round(time.time()-t,2),flush=True)
def audit_case(name):
 d,video,dest,clean,proof,track=config(name)
 if compatible(name,track):print('same proof',name);return
 info=verify(video,proof/name,clean,name)
 audit(name,'final',d,proof/name,proof)
 print('SYNC',name,info,flush=True)
def released(name):
 d,video,dest,clean,proof,track=config(name)
 if compatible(name,track):proof=R/'Check';clean=R/'Review/HD'
 p=json.loads((proof/(name+'-proof.json')).read_text())
 v=json.loads((clean/(name+'-sync.json')).read_text())
 assert p['capture']['file']==sha(track) and p['capture']['app']==sha(PLAYER) and p['pose']['allFrames'] and p['pose']['frames']==v['total'] and v['blackFrames']==0
 folder=newdir(OUT/'Cases'/name)
 for pth in dest.iterdir():
  if pth.is_file() and pth.suffix in ['.ahp','.npz','.blend','.fbx','.csv','.json']:copy(pth,folder/pth.name)
 for tail in ['-UE.mp4','-Compare.mp4','-sync.json']:
  file=name+tail;copy(clean/file,OUT/('Checks' if tail.endswith('json') else 'Clips')/file)
 for tail in ['-viewport.json','-viewport.csv','-proof.json','-luma.csv']:
  file=name+tail;copy(proof/file,OUT/'Checks'/file)
 for suffix in ['-between.json','-strain.json']:
  p=d/('final'+suffix)
  if p.exists():copy(p,OUT/'Checks'/(name+suffix))
 copy(proof/name/'poses.bin',folder/'poses.bin')
 copy(track,R/'Player/Windows/NightShift/Content/Takes'/track.name)
 copy(track,OUT/'Player/Windows/NightShift/Content/Takes'/track.name)
 cmd(folder/'Play.cmd',f'start "" "%~dp0..\\..\\Player\\Windows\\NightShift.exe" -Take={name} -LoopReel -Info -windowed -ResX=1600 -ResY=900 -NoSplash -NoScreenMessages')
 if name in ALL:
  old=R/'Runs'/name;before=newdir(OUT/'Checks/FirstPass'/name)
  for f in [name+'.ahp','summary.json','review.csv','tracking.csv']:copy(old/'Export'/f,before/f)
  for f in ['base.npz','camera.npz','ahead.npz','return.npz','fusion.npz','aligned.npz','sealed.json','render_state.json','optics.json','demo-between.json','play-between.json']:
   if (old/f).exists():copy(old/f,before/f)
  for f in ['sealed.json','render_state.json']:
   if (folder/f).exists():copy(folder/f,before/('source-'+f))
 if name=='Cases':
  copy(d/'unseen.json',OUT/'Checks/unseen.json')
 print('RELEASED',name,flush=True)
if __name__=='__main__':
 for n in sys.argv[2:]:
  fn=sys.argv[1]
  if fn=='show':show(n)
  elif fn=='audit':audit_case(n)
  elif fn=='release':released(n)
  elif fn=='run':
   show(n);audit_case(n);released(n)