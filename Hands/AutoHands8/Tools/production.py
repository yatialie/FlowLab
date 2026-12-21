"""Single V7 path for a new clip, a batch or the local application.
No task name, timestamps or annotation files enter the solver.
"""
from pathlib import Path
import os,sys,json,shutil,time
from stages import *
from post import bake
import numpy as np
def select(video,base):
 from domain import produce
 from follow import run
 base=Path(base)
 produce(video,base);run(video,base)
 q=np.load(base/'Tracked/fusion.npz')
 return base/('Tracked' if q['optical_extension'].any() else 'Playback')
def collision_count(work,key):
 p=Path(work)/(key+'-between.json')
 return len(json.loads(p.read_text())['intersections'])
def copy_stage(work,a,b):
 for ext in ('.npz','-between.json'):shutil.copyfile(work/(a+ext),work/(b+ext))
def finish_pose(work):
 work=Path(work)
 if collision_count(work,'final')>0:
  step('depth',work)
  step('subcheck',4,work/'depth.npz')
 else:copy_stage(work,'final','depth')
 if collision_count(work,'depth')>0:
  step('ordering',work)
  step('subcheck',4,work/'delivery.npz')
 else:copy_stage(work,'depth','delivery')
def solve(video,work):
 work=Path(work)
 d=dict(np.load(work/'fusion.npz'))
 if not d['valid'].any():raise ValueError('没有可稳定播放的手部轨迹。保留候选供检查。')
 step('sleeve',video,work)
 step('solve',work,'motion')
 step('separate',work,'motion','play')
 step('stabilize',work)
 step('subcheck',4,work/'final.npz')
 finish_pose(work)
def export(work,folder,label,blend=True,fbx=True):
 work=Path(work);folder=Path(folder)
 step('quality',work,'delivery',label,folder)
 if blend or fbx:bake(work,folder,label,fbx)
 for file in ['delivery-between.json','presence.json','optics.json']:
  shutil.copy2(work/file,folder/file)
 for file in ['domain.json','exposure.json']:
  if (work.parent/file).exists():shutil.copy2(work.parent/file,folder/file)
 print('PERFORMANCE',folder,flush=True)
def start(video,root,folder,label,blend=True,fbx=True):
 work=select(video,root)
 solve(video,work);export(work,folder,label,blend,fbx);return work
if __name__=='__main__':
 action,src,folder,label=sys.argv[1:5]
 if action=='start':start(sys.argv[5],src,folder,label)
 elif action=='solve':solve(sys.argv[5],src);export(src,folder,label)
 elif action=='export':export(src,folder,label)
 else:raise ValueError(action)