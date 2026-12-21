"""Bounded bimanual depth projection for the skinned hand rig. No source-specific choices.
A consistent ordering is selected over an entire overlapping interval and validated
at every between-frame pose. Camera rays reduce screen drift. Do not deform fingers.
"""
import time,json,numpy as np
from pathlib import Path
from scipy.ndimage import maximum_filter1d
from stabilize import *
from separate import envelope,subset,translate
from skincheck import run as testSkin
def sample_matrices(m,ids,steps):
 # Dense sample set on the same timeline as the UE local quaternion interpolation.
 p,q,_,_=resolve(m)
 mats=[mtx(p,q)]
 rows=[np.arange(len(p))]
 valid=[m['valid']]
 for k in range(1,steps):
  T,ok=interpolate(m,k/steps)
  mats.append(T);rows.append(np.arange(len(T))+k/steps);valid.append(ok)
 return np.concatenate(mats),np.concatenate(rows),np.concatenate(valid)
def collisions(mtxs,valid):
 out=[]
 for i in range(0,len(mtxs),320):
  ids=np.flatnonzero(valid[i:i+320].all(1))+i
  cur=np.zeros(len(valid[i:i+320]),'i')
  if len(ids):cur[ids-i]=testSkin(np.ascontiguousarray(mtxs[ids]),valid[ids],threads=4)[:,56:,0].sum(-1)
  out.append(cur)
 return np.concatenate(out)
def shiftM(matrices,frames,delta):
 k=frames.astype(int)
 time0=(frames-k)[:,None,None]
 xyz=delta[k]*(1-time0)+delta[np.minimum(k+1,len(delta)-1)]*time0
 obj=matrices.copy()
 obj[:,:,:,3]+=np.repeat(xyz@C.T,per_arm,axis=1)
 return obj
def solve_run(m,steps,extent):
 n=len(m['P']);fps=float(m['fps']);both=m['valid'].all(1)
 if not both.any() or n<2:return 0
 # Group full and intermediate checks so a sub-frame requirement protects both endpoints.
 matrices,frames,valid=sample_matrices(m,None,steps);score=collisions(matrices,valid)
 hits=np.flatnonzero(score>0);unique=np.unique(frames[hits].astype(int))
 if not len(hits):return 0
 mat=matrices[hits];raw=frames[hits];a=raw.astype(int);b=np.ceil(raw).astype(int)
 # Project along the approximate ray to each hand's controlling fingers.
 centre=np.mean(m['kps'][:,:,[0,4,8,12,16,20]],2)
 axis=unit(centre)
 common=unit(centre.mean(1))
 separation=unit(centre[:,0]-centre[:,1])
 along=unit(axis*.75+common[:,None]*.25)
 transverse=unit(separation-(separation*common).sum(1,keepdims=True)*common)
 margin=.035
 limit=np.clip(.14*np.min(centre[:,:,2],1),2.2,4.35)
 # A pose adjustment is bounded by the combined displacement of this stage and
 # the original surface solver. The depth of a hand is never fitted per finger.
 base=m['handDelta'].copy()
 original=m['kps']-base[:,:,None,:]
 wh=m['size'];f=m['focal']
 before=project(original[:,:,4::4],f,wh)
 # Work from the current geometry. Try both depth orders and a small tangential escape.
 trial=[]
 for sign,side in ((1.,0.),(-1.,0.),(1.,.27),(-1.,.27)):
  vec=unit(sign*along+side*transverse[:,None,:])*np.array([1.,-1.])[None,:,None]
  bound=np.zeros(n);fail=np.zeros(n,bool)
  idx=np.arange(len(hits));assigned=np.zeros(len(hits))
  for amount in [.066,.141,.242,.369,.536,.75,1.,1.33,1.75,2.22,2.76,3.40,4.15]:
   if not len(idx):break
   move=vec*(amount+margin)
   # Evaluate only unresolved pairs at each increasing displacement.
   checkmat=shiftM(mat[idx],raw[idx],move)
   result=collisions(checkmat,valid[hits[idx]])
   yes=result==0
   assigned[idx[yes]]=amount+margin;idx=idx[~yes]
  np.maximum.at(bound,a,assigned);np.maximum.at(bound,b,assigned)
  if len(idx):fail[a[idx]]=True;fail[b[idx]]=True
  pulse=envelope(bound,both,m['cuts'],fps*.95)
  delta=vec*pulse[:,None,None]
  # Reject extreme excursions through uncertainty; fail closed to the preceding pass.
  intended=base+delta
  scale=np.minimum(1.,limit/np.maximum(1.e-6,norm(intended).max(1)))
  delta=(intended*scale[:,None,None]-base)
  limitpix=norm(project(original[:,:,4::4]+(delta+base)[:,:,None],f,wh)-before).max((1,2))/wh[0]
  fac=np.clip(.042/np.maximum(1.e-5,limitpix),0,1)
  delta*=fac[:,None,None]
  trial.append(delta)
 # Retain actual changes only where the number of intersecting samples decreases.
 applied=0
 for l,r in intervals(maximum_filter1d(np.isin(np.arange(n),unique),size=max(5,round(.59*fps)),mode='constant')&both,m['cuts']):
  ix=np.arange(l,r);sub=np.flatnonzero((frames>=l-1)&(frames<=r)&valid.all(1))
  affected=score[sub]
  if not affected.any():continue
  best=(np.count_nonzero(affected),np.count_nonzero(affected[frames[sub]%1==0]),int(affected.sum()),0.)
  bestMove=None
  for move in trial:
   delta=np.zeros_like(move)
   delta[ix]=move[ix]
   if not np.isfinite(delta).all():continue
   if np.max(norm(np.diff(delta,axis=0)),initial=0)>max(1.15,60/fps):continue
   test=shiftM(matrices[sub],frames[sub],delta)
   res=collisions(test,valid[sub]);cost=float(np.mean(norm(delta[ix])**2))
   rank=(np.count_nonzero(res),np.count_nonzero(res[frames[sub]%1==0]),int(res.sum()),cost)
   if rank[1]<=best[1] and rank<best:
    best=rank;bestMove=delta[ix]
  if bestMove is not None:
   m['P'][ix]+=bestMove[:,:,None,:];m['kps'][ix]+=bestMove[:,:,None,:];m['handDelta'][ix]+=bestMove;applied+=1
 print('DEPTH affected poses',len(hits),'improved intervals',applied,flush=True)
 return applied
def fix(path,input_key='final',target='depth',steps=4):
 path=Path(path);m=dict(np.load(path/(input_key+'.npz')))
 n=len(m['valid']);t=time.perf_counter();before=int((m['intersections']>0).sum());fps=float(m['fps'])
 # Chunk long sparse tracks. The context overlaps on both sides; only a block's core is retained.
 # Operate only on intervals with known cross-hand contacts or swept contacts.
 qa=path/(input_key+'-between.json')
 if not qa.exists():
  from subcheck import main as checker
  checker(path/(input_key+'.npz'),steps)
 errors=read_json(qa)['intersections']
 active=np.zeros(n,bool)
 for frame,u,p,count in errors:
  if p>=56:active[int(frame)]=True
 groups=maximum_filter1d(active,size=max(4,int(.94*fps)),mode='constant')
 start=m['kps'].copy()
 for b,e in intervals(groups,m['cuts']):
  lo=max(0,b-3);hi=min(n,e+3)
  # Avoid ever forming a dense clip-size surface for an hour-long recording.
  for l in range(lo,hi,720):
   a=max(lo,l-22);z=min(hi,l+720+22)
   take={k:v[a:z].copy() if k in ('P','Q','kps','handDelta','valid','cuts','intersections') else v for k,v in m.items()}
   for it in range(2):
    if not solve_run(take,steps,.08):break
   for name in ('P','kps','handDelta'):m[name][l:min(l+720,hi)]=take[name][l-a:min(l+720,hi)-a]
 m['depthStep']=norm(m['kps']-start)*10.
 m['surfaceDeltaMm']=norm(m['kps']-np.load(path/'motion.npz')['kps'])*10.
 counts=check(m);m['intersections']=counts.sum(1)
 m['review']=np.maximum.reduce([(m['intersections']>0)*1.,np.minimum(.96,norm(m['handDelta']).max(1)/1.65),np.minimum(.96,norm(m['digitDelta']).max((1,2))/.185)])
 m['depthSec']=time.perf_counter()-t
 np.savez(path/(target+'.npz'),**m)
 print('DEPTH done',n,'initial',before,'after',np.count_nonzero(m['intersections']),'max mm',m['depthStep'].max(),'t',round(time.perf_counter()-t,2),flush=True)
def read_json(p):return json.loads(p.read_text())
if __name__=='__main__':fix(*sys.argv[1:])