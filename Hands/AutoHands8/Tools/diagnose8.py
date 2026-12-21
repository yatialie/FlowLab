"""Offline benchmark diagnostics. No imports of this file from the production tracker."""
from pathlib import Path
import sys,numpy as np,json,cv2
from fusion import norm,project,unit
import scipy.spatial.transform as ts
from joints import basis
from stages import R
V7=R.parent/'AutoHandsNext';D=V7/'Check/Reprojection7'
def ground():
 src=V7/'Runs/Arcade/Selected/Rechecked/delivery.npz'
 m=dict(np.load(src))
 u=np.load(D/'panels.npz');r=u['rows'];p=u['polys']
 idx=np.where((r[:,0]>=0)&(r[:,1]==1))[0]
 inv=np.argsort(np.r_[0,5:21,1:5])
 x=m['kps'][r[:,0],::-1][:,:,inv]/100
 xy=project(x,m['focal'],m['size'])
 inside=(((xy>=0)&(xy<m['size'])).all(-1)&(x[...,2]>.05))&m['valid'][r[:,0],::-1,None]
 valid=inside[:,:,4::4]&(inside.sum(-1)>=8)[...,None]&(r[:,0,None,None]>=0)
 mask=np.zeros_like(valid)
 for i in idx:
  if (p[i]==-1).all():continue
  for h in (0,1):
   mask[i,h]=[cv2.pointPolygonTest(p[i].astype('f'),tuple(k.astype('f')),True)>4. for k in xy[i,h,4::4]]
 return x,xy,valid,inside[:,:,:1]&valid,mask,r,p
def score(file,label='test',hasRig=True,details=False):
 t,u,v,w,c,rows,p=ground()
 m=dict(np.load(file))
 inv=np.argsort(np.r_[0,5:21,1:5])
 if hasRig:y=m['kps'][:,::-1][:,:,inv]/100.;active=m['valid'][:,::-1];obs=m['obs'][:,::-1]
 else:y=m['xyz'];active=m['valid'];obs=m['obs']
 ref=(t-t[:,:,:1]);pred=y-y[:,:,:1]
 delta=norm((pred-ref)[:,:,4::4])*1000.
 upper=rows[:,1]==0;self0=rows[:,1]==1
 mask={}
 extra=np.zeros_like(c);ii=np.flatnonzero((rows[:,0]>=0)&upper)
 extra[ii]=c[np.flatnonzero((rows[:,0]>=0)&self0)]
 for key,select in [('same',w&c),('clean_match',w&extra),('cropped',v&c),('all',w&self0[:,None,None]),('clear',w&upper[:,None,None]),('incl_crop',v&self0[:,None,None])]:
  hit=select&active[...,None]&(delta<20)
  values=delta[select&active[...,None]]
  mask[key]=dict(total=int(select.sum()),hits=int(hit.sum()),direct=int((obs[...,None]&hit).sum()),tracked=len(values),pck=round(100*float(hit.sum())/max(select.sum(),1),3),median=float(np.median(values)) if len(values) else None)
 print(label,[(k,a['hits'],a['pck'],round(a['median'] or 0,2))for k,a in mask.items()],flush=True)
 if details:
  d=dict(np.load(D/'Run/Selected/Playback/fusion.npz'));z=dict(np.load(D/'Run/fusion.npz'))
  refbasis=basis(t);predbasis=basis(y)
  angle=np.degrees(np.arccos(np.clip(((refbasis*predbasis).sum((-1,-2))-1)*.5,-1,1)))
  b0=ref@refbasis;b1=pred@predbasis
  rel=norm(b0[:,:,4::4]-b1[:,:,4::4])*1000
  from fusion import runs
  for h in (0,1):
   def desc(a):
    b=np.asarray(a);return round(float(np.nanmedian(b)),2)
   for a,b in runs((w&c)[:,h].any(1)):
    sl=np.s_[a:b,h];use=(w&c)[sl]
    src=(delta[sl][use]<20.)
    stats=[z['score'][sl],d['score'][sl],d['confidence'][sl].mean(-1),angle[sl],delta[sl][use],rel[sl][use]]
    print('region',h,a,b,b-a,len(src),int(src.sum()),'obs',int(d['obs'][sl].sum()),'confidence / angle / tip / local',*map(desc,stats))
 return mask
if __name__=='__main__':
 if len(sys.argv)==1:score(D/'Run/Selected/Playback/delivery.npz','V7',details=True)
 else:
  for f in sys.argv[1:]:score(Path(f),f,details=False)