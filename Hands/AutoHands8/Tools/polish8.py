"""Repair the residual intervals after the coarse mesh, depth, and smoothing stages.
All choices are rechecked on the skinned surface; no pose reference or frame IDs are inputs."""
from pathlib import Path
from clearance import localize,query,windows,directions,sample_matrices,collisions
from rigid import cost_filter
from contact8 import repair,pairs0
from separate import check
from fusion import intervals,runs,norm,unit,project
from scipy.ndimage import maximum_filter1d
import numpy as np,json,sys,time,shutil
from stages import step
def slide(m,ids,focus,ext,steps,amp,span):
 local=localize(m,int(ids[0]),int(ids[-1])+1)
 z,t,ok=sample_matrices(local,None,steps);prev=collisions(z,ok)
 current=np.logical_and(prev>0,(t+ids[0]>=focus[0])&(t+ids[0]<=focus[1]))
 idx=np.flatnonzero(current)
 if not len(idx):return
 hot=idx[np.argsort(-prev[idx])[:6]]
 pulse=.5+.5*np.cos(np.pi*np.clip(np.maximum(focus[0]-ids,ids-focus[1])/ext,0,1))
 if ids[0]>0 and m['valid'][ids[0]-1].all():pulse[0]=0.
 if ids[-1]<len(m['valid'])-1 and m['valid'][ids[-1]+1].all():pulse[-1]=0.
 envelope=np.interp(t,np.arange(len(ids)),pulse)
 if envelope[hot].min()<.11:return
 ray=local['kps'][:,:,::4].mean(2);dirs=directions(ray,240)
 lengths=np.array([.023,.049,.089,.149,.235,.35,.50,.71,.92,1.21,1.51,1.86,2.12,2.38,2.66,3.10,3.70,4.4,5.2])
 candidates=(dirs[None]*lengths[:,None,None]).reshape(-1,3)
 clear=query(z[hot],candidates,envelope[hot])
 candidates=candidates[(clear==0).all(0)]
 if not len(candidates):return
 # Penalize all optical changes, with strict limits on velocity and image projection.
 # At very close range a centimetre may cover more pixels. Try this last, with a stricter physical budget.
 close=span<0
 if close:
  candidates=candidates[norm(candidates)<=2.40]
  if not len(candidates):return
 seq=cost_filter(local,candidates,pulse,float(m['focal']),m['size'],float(m['fps']),4.35,.0275 if close else .0175,.031 if close else .023)
 enforce=ok.all(1)&((prev==0)|current)
 for a in range(0,len(seq),48):
  picks=candidates[seq[a:a+48]]
  valid=query(z[enforce],picks,envelope[enforce])
  for v in picks[(valid==0).all(0)]:
   change=pulse[:,None,None]*np.array([.5,-.5])[None,:,None]*v
   total=local['handDelta']+change
   if (norm(total)>4.3502).any():continue
   step1=norm(np.diff(total,axis=0));step0=norm(np.diff(local['handDelta'],axis=0))
   if (step1>np.maximum(step0+.016,41./float(m['fps']))).any():continue
   cand=localize(m,int(ids[0]),int(ids[-1])+1)
   cand['P']+=change[:,:,None];cand['kps']+=change[:,:,None];cand['handDelta']+=change
   # Limit the combined position change, even when two envelopes overlap.
   cum=cand['kps']-amp[ids]
   if norm(cum).max()>1.6:continue
   delta=norm(project(cand['kps'][:,:,4::4],m['focal'],m['size'])-project(amp[ids,:,4::4],m['focal'],m['size']))
   if delta.max()>(.028 if close else .019)*m['size'][0]:continue
   z1,_,act=sample_matrices(cand,None,steps)
   check0=collisions(z1,act)
   if (check0[enforce]>0).any() or check0.sum()>=prev.sum():continue
   for key in ('P','kps','handDelta'):m[key][ids]=cand[key]
   return dict(start=int(ids[0]),stop=int(ids[-1]+1),hitsBefore=int((prev>0).sum()),hitsAfter=int((check0>0).sum()),translationMm=float(5.*norm(v)),peakAddedPx=float(delta.max()))
def run(work,source='delivery',target='safe',save=True):
 work=Path(work);m=dict(np.load(work/(source+'.npz')));report=json.loads((work/(source+'-between.json')).read_text())
 problems=report['intersections'];start=time.time();prior=m['kps'].copy()
 if not problems:print('NO RESIDUALS',flush=True);return False
 n=len(m['P']);fps=float(m['fps']);steps=8
 touches=[]
 for idx in sorted({p for i,t,p,x in problems if p<56}):
  h=int(pairs0[idx,0]);hot=np.zeros(n,bool)
  for i,t,p,x in problems:
   if p==idx:hot[i:i+1+(t>0)]=True
  r=max(4,round(.135*fps));islands=maximum_filter1d(hot,size=2*r+1,mode='constant')&m['valid'][:,h]
  for a,b in intervals(islands,m['cuts']):
   if not hot[a:b].any() or b-a<2 or b-a>260:continue
   q=repair(m,np.arange(a,b),idx,hot,steps)
   if q:touches.append(q);print('HINGE',q,flush=True)
 # Allow a fresh direction after a verified clean interval even within a long grasp.
 all_cross=np.array(sorted({float(i)+t for i,t,p,x in problems if p>=56}))
 hands=[]
 if len(all_cross):
  ok=m['valid'].all(1)
  series=intervals(ok,m['cuts'])
  for duration in (.110,.078,-.107):
   groups=np.split(all_cross,np.where(np.diff(all_cross)>.91)[0]+1)
   for frame in groups:
    lo=float(frame[0]);hi=float(frame[-1]);gap=max(3,round(abs(duration)*fps))
    left,right=next(((l,r)for l,r in series if l<=lo and hi<r),(-1,-1))
    if left<0:continue
    a=max(left,int(np.floor(lo))-gap-1);b=min(right,int(np.ceil(hi))+gap+2)
    if b-a<3 or b-a>164:continue
    result=slide(m,np.arange(a,b),[lo,hi],gap,steps,prior,duration)
    if result:
     hands.append(result);print('CONSTRAINT',result,flush=True)
 results=dict(hinges=touches,rigid=hands,seconds=time.time()-start)
 if touches or hands:
  m['intersections']=check(m).sum(-1)
  m['surfaceDeltaMm']=norm(m['kps']-np.load(work/'motion.npz')['kps'])*10.
  m['review']=np.maximum.reduce([(m['intersections']>0).astype(float),np.minimum(.96,norm(m['handDelta']).max(1)/1.65),np.minimum(.96,norm(m['digitDelta']).max((1,2))/.185)])
  np.savez(work/(target+'.npz'),**m)
  results.update(frames=int((m['intersections']>0).sum()),peakTotalMm=float(m['surfaceDeltaMm'].max()),peakAddedMm=float(10*norm(m['kps']-prior).max()))
 print('RESIDUAL RESULT',results.get('frames','same'),flush=True)
 (work/(target+'-adjustments.json')).write_text(json.dumps(results,indent=2))
 return bool(touches or hands)
if __name__=='__main__':run(*sys.argv[1:])