"""Compare postprocessing options relative to the same input, not to manually annotated poses."""
from pathlib import Path
import numpy as np,sys,json
from fusion import project,norm
def st(x):
 x=x[np.isfinite(x)]
 return {} if not x.size else {k:round(float(v),6) for k,v in zip(('mean','rms','p50','p95','p99','p100'),[np.mean(x),np.sqrt(np.mean(x*x)),*np.percentile(x,[50,95,99,100])])}
def get(file):
 a=dict(np.load(file));ok=a['valid'];fps=float(a['fps']);w=a['size'];f=a['focal']
 smooth=~a['cuts'][1:,None]&ok[1:]&ok[:-1];both=ok.all(1)
 def diff(x):return norm(np.diff(x,axis=0))
 def acc(x):return norm(np.diff(x,n=2,axis=0))
 base=a['kps'];p=project(base,f,w);ref=a['image']
 ctr=a['P'][:,:,0];d=a['handDelta']
 pix=norm(p[:,:,4::4]-ref[:,:,4::4])
 chosen=ok&both[:,None]
 out=dict(both=int(both.sum()),any=int(ok.any(1).sum()),collisions=int((a['intersections']>0).sum()),tipToInputTargetPx=st(pix[chosen]),avoidanceMm=st(a['surfaceDeltaMm'][chosen]),handMm=st(norm(d[chosen])*10),wristStepMm=st(10*diff(ctr)[smooth]),wristSecondDifferenceMm=st(10*acc(ctr)[smooth[1:]&smooth[:-1]]),avoidanceStepMm=st(10*diff(d)[smooth]),avoidanceSecondDifferenceMm=st(10*acc(d)[smooth[1:]&smooth[:-1]]))
 path=file.with_name(file.stem+'-between.json')
 if path.is_file():out['overlaps']=json.loads(path.read_text())['samples']
 return out,a
def compare(sources,dest=None):
 results={}
 for j,file in enumerate(sources):
  k=Path(file);out,a=get(k)
  if j==0:ref=a
  else:
   for name in ('valid','obs','angles','Q','image','target','digitDelta'):
    assert np.array_equal(ref[name],a[name],equal_nan=True),name
   ok=a['valid']
   delta=a['kps']-ref['kps'];rigidity=norm(delta-delta[:,:,:1])
   d=project(a['kps'],a['focal'],a['size'])-project(ref['kps'],a['focal'],a['size'])
   out['vsFirst']=dict(identicalRotationsAndVisibility=True,peakInternalChangeMm=float(rigidity.max()*10),movedFrames=int((norm(delta).max((1,2))>.0001).sum()),peakShiftMm=float(norm(delta).max()*10),peakTipShiftPx=float(norm(d[:,:,4::4][ok]).max()))
   assert out['vsFirst']['peakInternalChangeMm']<.001
  results[k.parent.name+'/'+k.stem]=out
  print(file,out['collisions'],[(f,out[f]['rms'],out[f]['p100']) for f in ('tipToInputTargetPx','avoidanceMm','wristStepMm','wristSecondDifferenceMm','avoidanceStepMm')],out.get('vsFirst',''),flush=True)
 if dest:Path(dest).write_text(json.dumps(results,indent=2))
 return results
if __name__=='__main__':compare(sys.argv[2:],sys.argv[1])