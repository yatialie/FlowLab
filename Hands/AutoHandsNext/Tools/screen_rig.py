"""Controlled occlusion regression through retargeting. Reference poses are opened only after both exports."""
from pathlib import Path
import os,sys,json,time,shutil,subprocess as sp
import numpy as np
from record import ROOT as R,sha
from articulation import solve
from stages import step
from fusion import norm,unit
D=R/'Check/StressRig';BASE=R/'Runs/Screen'
old=R.parent/'AutoHands'
def run():
 os.environ['AUTO_DEVICE']='cpu'
 src=R/'Data/Screen.mp4'
 end=json.loads((R/'Check/heldout_end.json').read_text())
 assert sha(BASE/'Selected/Tracked/fusion.npz')==end['motion']
 for key,origin in [('before',BASE),('current',BASE/'Selected/Tracked')]:
  path=D/key;path.mkdir(exist_ok=True,parents=True)
  for name in ('fusion.npz','optics.json'):
   if (path/name).exists():assert sha(origin/name)==sha(path/name)
   else:shutil.copy2(origin/name,path/name)
  if key=='before':
   for script,args in [('sleeve',[src,path]),('solve',[path,'motion']),('separate',[path,'motion','play']),('stabilize',[path]),('subcheck',[4,path/'final.npz'])]:
    print('V6',script,flush=True)
    sp.run([sys.executable,'-u',str(old/'Tools'/(script+'.py')),*map(str,args)],cwd=old,env=dict(os.environ),check=True)
  else:solve(src,path)
 print('MASKED RIG EXPORTED',flush=True)
def measure():
 import cv2
 from heldout_result import read_ref,tips
 p,u,c=read_ref();poly=np.load(R/'Bench/heldout_panel.npy')
 visible=((u>=0)&(u<np.array([1920,1080]))).all(-1)&(p[...,2]>.05)&(c>=.5)
 standard=visible[:,:,0]&(visible.sum(-1)>=8)
 vt=standard[...,None]&visible[:,:,tips]
 hit=np.zeros_like(visible)
 for i,z in enumerate(poly):
  if np.all(z==-1):continue
  for j in range(2):hit[i,j]=[cv2.pointPolygonTest(z.astype('f'),tuple(q.astype('f')),True)>4. for q in u[i,j]]
 parts=dict(all=vt,occluded=vt&hit[:,:,tips],bothHidden=vt&hit[:,:,tips]&hit[:,:,:1])
 inv=np.argsort(np.r_[0,5:21,1:5]);report={}
 for key,tag in [('before','final'),('current','delivery')]:
  path=D/key
  x=dict(np.load(path/(tag+'.npz')))
  y=x['kps'][:,::-1][:,:,inv]/(100*float(x['scale']))
  v=x['valid'][:,::-1];obs=x['obs'][:,::-1]
  err=norm((p-p[:,:,:1])-(y-y[:,:,:1]))[:,:,tips]*1000
  angle=np.rad2deg(np.arccos(np.sum(unit(y[:,:,tips]-y[:,:,tips-3])*unit(p[:,:,tips]-p[:,:,tips-3]),-1).clip(-1,1)))
  stats={}
  for kind,m in parts.items():
   n=int(m.sum());tracked=m&v[...,None];score=tracked&(err<20.)
   median=lambda x:round(float(np.median(x)),3) if x.size else None
   stats[kind]=dict(count=n,tracked=int(tracked.sum()),hits=int(score.sum()),directHits=int((score&obs[...,None]).sum()),rate=round(float(100*score.sum()/n),3),medianMmWhenTracked=median(err[tracked]),medianAngleWhenTracked=median(angle[tracked&visible[:,:,tips-3]]))
  assert stats['occluded']['count']==985
  stats['observationsSha256']=sha(path/'fusion.npz');stats['rigSha256']=sha(path/(tag+'.npz'))
  stats['scale']=float(x['scale']);stats['intersections']=json.loads((path/(tag+'-between.json')).read_text())['samples']
  report[key]=stats
  print('POST RIG',key,stats['occluded'],stats['bothHidden'],flush=True)
 (R/'Check/rig_mask_test.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':
 if 'measure' not in sys.argv:run()
 measure()