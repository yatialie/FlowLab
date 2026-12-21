"""For a rotated padded full-frame scan, verify associations on the original corners.
Retain the original camera solution and independent phase-1 measurements unchanged.
"""
from stages import R,step
from record import sha
from pathlib import Path
import numpy as np,json,sys,time
from reacquire8 import enrich
from splice8 import translate
from fusion import norm,intervals
from identity8 import conflict
def scan(src,root):
 root=Path(root);meas=np.load(root/'observations.npz');stride=max(1,int(round(float(meas['fps'])/10)))
 step('periphery',Path(src).resolve(),root.resolve(),'rotate','orthogonal.npz','fah-s',stride)
def estimate(base):
 base=Path(base);start=time.time()
 d,raw,p,wide,upright=[dict(np.load(base/name))for name in ('observations.npz','raw.npz','prior.npz','supplemental.npz','orthogonal.npz')]
 saved={k:v.copy()for k,v in d.items()}
 d,raw,report=enrich(d,raw,p,[wide,upright])
 d,raw,report=translate(d,raw,saved,report)
 return d,raw,report
def study(folder):
 base=Path(folder);d,raw,info=estimate(folder);h=d['valid']
 default=np.load(base/'joined.npz');before=default['valid'];original=np.load(base/'Calibrated/fusion.npz')['valid']
 tentative=h&~original
 now=base/'Rotated';now.mkdir(exist_ok=True)
 want=['xyz','uv','valid','obs','score','confidence','source','cuts','size','fps','focal']
 np.savez_compressed(now/'proposals.npz',**{k:d[k]for k in want})
 (now/'recheck.json').write_text(json.dumps(info,indent=1))
 print('ROTATED',base.name,'previous',int(before.sum()),'extra',int((h&~before).sum()),'otherwise absent',int(tentative.sum()),'lost',int((~h&before).sum()),flush=True)
if __name__=='__main__':
 for f in sys.argv[1:]:study(f)
