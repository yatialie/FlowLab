"""Capture an RGB stream without using any annotation. Forward/reverse pass and confidence evidence."""
from stages import *
from fusion import path_indices
from guard import apply as guard
import time,json,numpy as np
from record import sha
from passes import estimates
def votes(d):
 a=dict(np.load(d/'fusion.npz'))
 output={}
 for tag in ('ahead','return'):
  raw=dict(np.load(d/(tag+'.npz')))
  ids=path_indices(raw,a['cuts']);ok=ids>=0
  for k in ('xyz','uv','score','visibility','track'):
   if k not in raw:continue
   s=raw[k];v=np.full((*ids.shape,*s.shape[1:]),np.nan,'f')
   v[ok]=s[ids[ok]]
   output[tag+'_'+k]=v
 np.savez(d/'evidence.npz',**output)
def estimate(video,d,quality='full',fixed=None):
 d=Path(d);d.mkdir(parents=True,exist_ok=True);video=Path(video)
 start=time.perf_counter()
 if (d/'observations.json').exists() and (d/'evidence.npz').exists() and (d/'fusion.npz').exists():
  record=json.loads((d/'observations.json').read_text())
  if record.get('sha256')==sha(video) and record.get('quality')==quality and record.get('override')==fixed:
   print('REUSE',d,flush=True);return
 estimates(video,d,fov=fixed,baseline=False,quality=quality)
 step('fusion',video,d)
 guard(d);votes(d)
 m=dict(sha256=sha(video),quality=quality,seconds=round(time.perf_counter()-start,3),override=fixed)
 (d/'observations.json').write_text(json.dumps(m,indent=2))
 print('READY OBSERVATION',d.name,m['seconds'],flush=True)
if __name__=='__main__':
 for key in sys.argv[1:]:
  src=R/'Data'/(key+'.mp4');d=R/'Runs'/key
  if not src.exists():src=R/'Bench/unseen'/(key+'.mp4')
  print('START',key,time.ctime(),flush=True)
  estimate(src,d)
