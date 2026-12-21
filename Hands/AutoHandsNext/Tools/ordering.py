"""Last resort for contiguous intersections of two closed grasps.
Probe an entire depth-order interval, keep only solutions with no new contact at another instant.
"""
from depth import *
from scipy.ndimage import gaussian_filter1d
def solve(data,start,end,core,substeps):
 ids=np.arange(start,end)
 local={k:(v[start:end].copy() if k in ('P','Q','kps','handDelta','valid','cuts','intersections') else v) for k,v in data.items()}
 n=len(ids);fps=float(data['fps']);valid=local['valid'].all(1)
 z,f,ok=sample_matrices(local,None,substeps)
 current=collisions(z,ok);bad=np.flatnonzero(current>0)
 if not len(bad):return
 pre=np.count_nonzero(current);fr=np.count_nonzero(current[f%1==0])
 best=(pre,fr,int(current.sum()),0.)
 chosen=None
 # A common smooth envelope prevents opposite corrections on subsequent frames.
 centre=np.mean(local['kps'][:,:,[0,4,8,12,16,20]],2)
 axis=unit(centre);common=unit(centre.mean(1))
 original=local['handDelta'];wh=local['size'];focal=local['focal']
 s=unit(centre[:,0]-centre[:,1])
 screen=unit(s-(s*common).sum(-1,keepdims=True)*common)
 sigma=max(1.,.057*fps)
 profile=gaussian_filter1d(maximum_filter1d(core[ids].astype(float),size=int(np.ceil(3.8*sigma)),mode='constant'),sigma,mode='constant')
 profile[~valid]=0;profile[:1]=0;profile[-1:]=0
 if n<5 or profile.max()<.3:return
 previous=local['kps'][:,:,4::4]-original[:,:,None]
 p0=project(previous,focal,wh)
 baseMark=norm(project(previous+original[:,:,None],focal,wh)-p0).max((1,2))
 for direction,sp in ((1.,0.),(-1.,0.),(1.,.26),(-1.,.26),(1.,.55),(-1.,.55)):
  axis1=unit(axis*.82+common[:,None]*.18)
  drive=unit(direction*axis1+sp*screen[:,None])*np.array([1.,-1.])[None,:,None]
  trial=profile[:,None,None]*drive
  for radius in [.09,.235,.44,.7,1.04,1.44,1.86,2.35,2.94,3.52,4.15,4.72,5.48]:
   delta=trial*radius
   desired=delta+original
   bound=np.clip(norm(centre)*.128,2.05,4.35)
   md=norm(desired)
   desired=desired*np.minimum(1.,np.maximum(bound,norm(original))/md.clip(1.e-6))[...,None]
   delta=desired-original
   proj=project(previous+desired[:,:,None],focal,wh)
   if np.max(norm(proj-p0).max((1,2))-np.maximum(baseMark,.041*wh[0]))>.01:continue
   # Do not add impulsive jumps to a visible trajectory.
   dstep=norm(np.diff(delta,axis=0))
   if np.any((dstep>max(.9,67/fps))&(valid[:-1]&valid[1:])[:,None]):continue
   mask=collisions(shiftM(z[bad],f[bad],delta),ok[bad])
   if np.count_nonzero(mask)>best[0]:continue
   actual=collisions(shiftM(z,f,delta),ok)
   if ((actual>0)&(current==0)).any():continue
   cost=float(np.sum(delta**2)+np.sum((proj-p0)**2)*.0006)
   rank=(np.count_nonzero(actual),np.count_nonzero(actual[f%1==0]),int(actual.sum()),cost)
   if rank<best:
    chosen=delta;best=rank
   if best[0]==0:break
  if best[0]==0:break
 if chosen is not None:
  data['P'][ids]+=chosen[:,:,None,:];data['kps'][ids]+=chosen[:,:,None,:];data['handDelta'][ids]+=chosen
  print('ADJUSTED',pre,'->',int(best[0]),'root err mm',round(float(np.max(norm(chosen)))*10,2),flush=True)
def refine_folder(path,initial='depth',target='delivery',steps=4):
 path=Path(path);m=dict(np.load(path/(initial+'.npz')));start=time.perf_counter();n=len(m['P']);fps=float(m['fps'])
 issues=read_json(path/(initial+'-between.json'))['intersections']
 original=m['kps'].copy()
 for gap in (.39,.18):
  active=np.zeros(n,bool)
  for frame,u,p,c in issues:
   if p<56:continue
   active[int(frame)]=True
   if u and frame+1<n:active[int(frame)+1]=True
  if not np.any(active):break
  for l,r in intervals(maximum_filter1d(active,size=max(3,round(gap*fps)))&m['valid'].all(1),m['cuts']):
   if not active[l:r].any():continue
   left=max(0,l-round(.22*fps));right=min(n,r+round(.22*fps))
   if right-left>400:continue
   solve(m,left,right,active,steps)
  if np.max(abs(m['kps']-original))<1.e-6 and gap<.23:break
  # Avoid expensive complete rescans. The transaction checks every frame touched in each window.
 counts=check(m) if len(issues) else np.zeros((n,1))
 m['intersections']=counts.sum(1);m['surfaceDeltaMm']=norm(m['kps']-np.load(path/'motion.npz')['kps'])*10.
 m['review']=np.maximum.reduce([(m['intersections']>0).astype(float),np.minimum(.96,norm(m['handDelta']).max(1)/1.65),np.minimum(.96,norm(m['digitDelta']).max((1,2))/.185)])
 m['orderSec']=time.perf_counter()-start
 np.savez(path/(target+'.npz'),**m)
 print('ORDER done',n,'hits',np.count_nonzero(m['intersections']),'sec',round(time.perf_counter()-start,2),flush=True)
if __name__=='__main__':refine_folder(*sys.argv[1:])