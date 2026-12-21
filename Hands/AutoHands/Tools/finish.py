"""Universal retargeter with boundary ambiguity rejection and continuous collision check."""
from pathlib import Path
import shutil,numpy as np,sys,json,time
from stages import *
from post import bake
from guard import apply as guard
def finish(video,d,folder,label,blend=True,fbx=True,steps=4):
 step('sleeve',video,d);step('solve',d,'motion');step('separate',d,'motion','play')
 export(d,folder,label,blend,fbx,steps)
def export(d,folder,label,blend=True,fbx=True,steps=4):
 step('stabilize',d)
 step('subcheck',steps,d/'final.npz')
 step('quality',d,'final',label,folder)
 if blend or fbx:bake(d,folder,label,fbx)
def repeat(name):
 original=R/'Runs'/name;d=R/'Reruns'/name
 d.mkdir(exist_ok=True,parents=True)
 update=guard(d,original)
 shutil.copy2(original/'optics.json',d/'optics.json')
 if update:finish(R/'Data'/(name+'.mp4'),d,d/'Export',name)
 else:
  src='demo' if name in ('Tiles','Staple') else 'play'
  for before,after in ((src+'.npz','play.npz'),(src+'-between.json','play-between.json'),('contour.npz' if src=='demo' else 'motion.npz','motion.npz')):
   shutil.copy2(original/before,d/after)
  export(d,d/'Export',name)
 print('REPROCESSED',name,flush=True)
if __name__=='__main__':
 for name in sys.argv[1:]:repeat(name)
