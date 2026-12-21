"""Promote only the complete packaged captures. Preserve the previous evaluation data separately."""
from games import *
from evaluation7 import audit_presence
from record import FLAGS,sha
from pathlib import Path
from shutil import copy2
import json,sys,os,subprocess as sp
T=R/'Revision'
get=lambda p:json.loads(p.read_text(encoding='utf8'))
def install(inp,out):
 out.parent.mkdir(exist_ok=True,parents=True)
 if out.is_file() and out.stat().st_size==inp.stat().st_size and sha(out)==sha(inp):return
 temp=out.with_name(out.name+'.AutoHands7-update')
 copy2(inp,temp)
 assert sha(temp)==sha(inp),inp
 try:temp.replace(out)
 except PermissionError as e:raise PermissionError(str(out)+' is currently open. Release file unchanged.') from e
def verify_game(k):
 q=T/'Checks';v=T/'Clips';dest=T/'Cases'/k
 rec=get(q/(k+'-proof.json'));sync=get(q/(k+'-sync.json'));report=get(dest/'summary.json');running=get(q/'Running.json')[k]
 assert k in titles and running['seconds']==report['duration']
 assert sha(dest/(k+'.ahp'))==rec['capture']['file']==running['clip']
 assert rec['capture']['app']==sha(PLAYER)==running['exe']
 assert report['frames']==sync['total']==rec['pose']['frames']==running['frames']
 assert sync['fullDecode'] and rec['pose']['allFrames'] and not sync['blackFrames'] and max(sync['maxMeanAbsoluteLumaDelta'])<6
 assert len(report['between'])==8 and not any(x['hitFrames'] for x in report['between'])
 for tag,key in [('Compare','video'),('UE','ue')]:
  assert probe(v/(k+'-'+tag+'.mp4'))==sync[key]
 assert sha(dest/'UE-pose.bin')==sha(T/'Viewport'/k/'poses.bin')
 return dict(ahp=running['clip'],app=running['exe'],duration=report['duration'],frames=report['frames'])
def promote():
 receipt={k:verify_game(k) for k in titles}
 print('BOTH VERIFIED',receipt,flush=True)
 for k in titles:
  play=T/'Cases'/k/'Play.cmd'
  play.write_bytes(play.read_bytes().replace(b'-ResX=1600 -ResY=900',b'-ResX=1920 -ResY=1080'))
  path=R/'Runs'/k/'Final'
  backup=QA/'Previous'/k
  for name in ['delivery-between.json','summary.json']:install(path/name,backup/name)
 for x in (T/'Checks').iterdir():
  if x.is_file():install(x,QA/x.name)
 for k in titles:
  case=T/'Cases'/k
  for p in case.iterdir():
   if p.is_file():install(p,OUT/'Cases'/k/p.name)
  for track in [R/'Player/Windows/NightShift',R/'NightShift',OUT/'Windows/NightShift']:
   install(case/(k+'.ahp'),track/'Content/Takes'/(k+'.ahp'))
  for suffix in ('-UE.mp4','-Compare.mp4','-sync.json'):install(T/'Clips'/(k+suffix),MOV/(k+suffix))
  print('STAGED',k,flush=True)
 launch=OUT/'02_UE.cmd'
 launch.write_bytes(launch.read_bytes().replace(b'-ResX=1600 -ResY=900',b'-ResX=1920 -ResY=1080'))
 (T/'approved.json').write_text(json.dumps(receipt,indent=2))
 for k in titles:
  audit_presence(k)
  for name in ['final-between.json','depth-between.json','clear-between.json','ordered-between.json']:
   p=paths(k)[4]/name
   if p.exists():install(p,QA/(k+'-'+name))
 review(list(titles))
 for key,seconds,filename in [('Arcade',42.5,'Arcade-42.jpg'),('Lab',77.5,'Lab-77.jpg')]:
  sp.run(['ffmpeg','-nostdin','-v','error','-y','-ss',str(seconds),'-threads','3','-i',str(MOV/(key+'-Compare.mp4')),'-filter_threads','2','-frames:v','1','-vf','scale=1920:-2:flags=lanczos','-q:v','2',str(QA/filename)],creationflags=FLAGS,check=True)
 print('PUBLISHED',OUT,flush=True)
if __name__=='__main__':promote()