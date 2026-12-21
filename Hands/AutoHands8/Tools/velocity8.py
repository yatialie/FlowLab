"""Compare rigid rotations, local hinges and visually salient temporal jumps in the delivered skeleton."""
import json,sys
from pathlib import Path
import numpy as np
from record import ROOT as R,sha
from damping8 import unwrap,logm,norm,transpose
from stream import resolve
def measure(d):
 fps=float(d['fps']);valid=d['valid'];ok=valid[1:]&valid[:-1]&~d['cuts'][1:,None]
 local=unwrap(d['Q'])
 q=norm(logm(transpose(local[:-1])@local[1:]))*180./np.pi
 wrist=q[:,:,0];angle=q[:,:,2:].max(-1)
 tip=norm(np.diff(d['kps'][:,:,4::4]-d['kps'][:,:,:1],axis=0)).max(-1)*10
 scale=60./fps
 def stats(x,lim):
  b=x[ok];hits=(x>lim*scale)&ok
  return dict(max=round(float(b.max(initial=0)),3),p99=round(float(np.percentile(b,99)),3)if len(b)else None,exceed=int(hits.sum()),unit=lim*scale)
 alarms=((angle>28*scale)|(tip>36*scale))&ok
 alarms=alarms.any(1)
 return dict(fingers=stats(angle,28),wrist=stats(wrist,27),tips=stats(tip,36),flagged=int(alarms.sum()),maxFrames=[[int(i+1),int(j),round(angle[i,j],2),round(wrist[i,j],2),round(float(tip[i,j]),1)] for i,j in zip(*np.nonzero(((angle>34*scale)|(wrist>48*scale)|(tip>65*scale))&ok))])
def compare(k,src='Rate'):
 root=R/('Runs'if k in ('Repeated','Screen')else 'Full')/k
 source=root/('Screened'if (root/'screening-applied.txt').exists()else 'Calibrated')/'delivery.npz'
 path=R/'Trials'/src/k
 d=dict(np.load(path/'stable.npz'))
 p=measure(dict(np.load(source)));q=measure(d)
 for x in (p,q):print(k,{name:r for name,r in x.items() if name!='maxFrames'})
 print('residual',len(q['maxFrames']),q['maxFrames'][:10])
 (path/'motion_audit.json').write_text(json.dumps(dict(before=p,current=q,original=sha(source),final=sha(path/'stable.npz')),indent=1))
if __name__=='__main__':
 for k in sys.argv[1:]:compare(k)
