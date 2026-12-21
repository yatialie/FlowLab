"""Reuse the original RGB inputs and pre-v8 measurements. Does not load any annotations or output poses."""
from record import ROOT as R,sha
from pathlib import Path
import numpy as np
import json,shutil,os,sys
V=R.parent/'AutoHandsNext'
def source(k):
 if k=='Repeated':return V/'Check/Reprojection7/Test.mp4',V/'Check/Reprojection7/Run'
 src=V/'Data'/(k+'.mp4')
 if not src.exists():src=V/'Bench/unseen'/(k+'.mp4')
 return src,V/'Runs'/k
def copy(k):
 src,base=source(k);root=R/'Runs'/k;dest=R/'Data'/(k+'.mp4')
 if not dest.is_file():os.link(src,dest)
 digest=sha(dest);assert digest==sha(src)
 stage=base/'Selected' if (base/'Selected/Active').is_dir() else base
 old=stage/'Playback' if (stage/'Playback/fusion.npz').exists() else stage/'Active'
 if (stage/'Tracked/fusion.npz').is_file() and np.load(stage/'Tracked/fusion.npz')['optical_extension'].any():old=stage/'Tracked'
 if k in ('Arcade','Lab','Repeated'):assert sha(stage/'Rechecked/fusion.npz' if k!='Repeated' else stage/'Playback/fusion.npz')==sha(old/'fusion.npz')
 root.mkdir(exist_ok=True)
 receipt={'input':digest,'baseline':str(old),'files':{}}
 for a,b in [(base/'fusion.npz','initial.npz'),(stage/'fusion.npz','raw.npz'),(stage/'evidence.npz','evidence.npz'),(stage/'flow.npz','flow.npz'),(stage/'Active/fusion.npz','prior.npz'),(old/'fusion.npz','observations.npz'),(old/'optics.json','optics.json')]:
  if not a.is_file():continue
  if not (root/b).exists():shutil.copyfile(a,root/b)
  assert sha(root/b)==sha(a);receipt['files'][b]=sha(a)
 (root/'input.json').write_text(json.dumps(receipt,indent=2))
 print('COPIED',k,old,len(receipt['files']),flush=True)
if __name__=='__main__':
 for k in sys.argv[1:]:copy(k)