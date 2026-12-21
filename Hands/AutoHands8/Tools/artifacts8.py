"""Compare temporal statistics across versions or intermediate pose streams without refitting."""
from pathlib import Path
from velocity8 import measure
from record import ROOT as R
import numpy as np,sys,os
def brief(q):
 st={k:q[k]['max']for k in ('fingers','wrist','tips')}
 return list(st.values()),q['flagged'],[q[k]['exceed']for k in st]
for path in sys.argv[1:]:
 f=Path(path)
 d=dict(np.load(f))
 if f.parent.name=='Calibrated':
  mask=f.parent.parent/'association_decision.npz'
  if mask.is_file():d['valid']=np.load(mask)['valid'][:,::-1]
 m=measure(d); print(path,*brief(m),m['maxFrames'][:3],flush=True)
