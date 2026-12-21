"""World wrist turns and fine joint velocities must be assessed separately.
Time-local projected rotations in SO(3). Preserve root, rest lengths, visibility, scale,
active spans, cuts and timing. Never make a new mesh contact at a checked subframe.
"""
from pathlib import Path
import numpy as np,sys,json,time
from record import ROOT as R,sha
from fusion import runs,intervals,norm,project
from contact8 import allhits
from scipy.spatial.transform import Rotation as Rot
from surface import par,rest,per_arm,xflips,input0
from scipy.ndimage import maximum_filter1d
from separate import subset
parents=np.array(par[2:17])
def transpose(q):return q.swapaxes(-1,-2)
def logm(q):return Rot.from_matrix(q.reshape(-1,3,3)).as_rotvec().reshape(q.shape[:-2]+(3,))
def expm(x):return Rot.from_rotvec(x.reshape(-1,3)).as_matrix().reshape(x.shape[:-1]+(3,3))
def unwrap(q):
 r=q.astype(float).copy()
 r[...,2:,:,:]=transpose(q[...,parents,:,:].astype(float))@q[...,2:,:,:]
 return r
def compose(m,h,z):
 # Wrist and forearm are expressed in camera coordinates, digit joints are relative to their parents.
 globalQ=z.copy();base=rest[h*per_arm:h*per_arm+17]
 p=m['P'][:,h].copy().astype(float);t=m['kps'][:,h].copy().astype(float)
 for j in range(2,17):
  pa=parents[j-2];pre=globalQ[:,pa]
  p[:,j]=p[:,pa]+pre@(base[j]-base[pa])
  globalQ[:,j]=pre@z[:,j]
 t=t[:,1:].reshape(len(p),5,4,3)
 t[:,:,:3]=p[:,2:].reshape(len(p),5,3,3)
 t[:,:,3]=t[:,:,2]+((globalQ[:,4::3]*xflips[h])@input0['E'][:,2,:,None])[...,0]
 return globalQ,p,t.reshape(len(p),20,3)
def relax(q,fps,stay,trust,ratio=1.):
 # Convex pair corrections along the shortest path. A rare discrete jump is distributed
 # only to adjacent samples, with fixed boundaries and no mixing through a tracking gap.
 goal=np.deg2rad(np.r_[18.,24.,np.full(15,20.)])*60./fps
 v=1.-np.asarray(stay,float)
 v*=1.-.42*trust
 out=q.copy()
 for it in range(28):
  d=logm(transpose(out[:-1])@out[1:])
  mag=norm(d)
  kick=np.maximum(0.,1.-goal[None,:]/(mag+1.e-12))*.78
  if float(kick.max(initial=0))<.0001:break
  total=(v[:-1]+v[1:]).clip(.0001)
  a=d*kick[...,None]/total[:,None,None]
  move=np.zeros_like(out[...,0])
  move[:-1]+=a*v[:-1,None,None];move[1:]-=a*v[1:,None,None]
  out=out@expm(move)
 return logm(transpose(q)@out)*ratio
def energy(z,tips,fps):
 a=np.degrees(norm(logm(transpose(z[:-1])@z[1:])))*fps/60
 b=norm(np.diff(tips,axis=0))*10*fps/60.
 return np.maximum.reduce((a[:,2:].max(1)/28,a[:,0]/27,a[:,1]/34,b.max(1)/36))
def score(m,h,fps):
 z=unwrap(m['Q'][:,h]);tips=m['kps'][:,h,4::4]-m['kps'][:,h,0:1]
 return energy(z,tips,fps)
def calc(m,h,a,b,lo,hi,steps):
 ids=np.arange(a,b);fps=float(m['fps'])
 base=subset(m,ids);base['cuts']=m['cuts'][ids]
 z=unwrap(base['Q'][:,h])
 stay=(ids==a)&(a>lo)|(ids==b-1)&(b<hi)
 correction=relax(z,fps,stay,m['obs'][ids,h])
 amp=norm(correction)
 if amp.max()<.0008:return None
 prior=score(base,h,fps)
 origin=base['kps'][:,h]
 original=project(origin[:,4::4],m['focal'],m['size'])
 status=None;choice=None
 price=float((np.maximum(0.,prior-.8)**2).sum())
 high=prior.max()
 for subsetmask in (3,1,2):
  adjust=correction.copy()
  if subsetmask==1:adjust[:,:2]=0
  if subsetmask==2:adjust[:,2:]=0
  if norm(adjust).max()<.0008:continue
  for weight in (1.,.74,.52,.32,.18):
   candidate=z@expm(weight*adjust)
   Q,P,K=compose(base,h,candidate)
   altered=norm(adjust).max(1)>.00005
   dif=10*norm(K-origin[:,1:])
   distance=dif.max()
   impact=norm(project(K[:,3::4],m['focal'],m['size'])-original)
   if distance>40. or impact.max()>.061*m['size'][0] or np.percentile(impact,90)>.023*m['size'][0]:continue
   next0=energy(candidate,K[:,3::4]-P[:,0:1],fps)
   future=float((np.maximum(0.,next0-.8)**2).sum())
   if future>price*.97 or next0.max()>high+.001 or ((next0>1.)&(prior<.98)).any():continue
   if np.mean(impact**2)**.5>.012*m['size'][0]:continue
   if status is None:status,times=allhits(base,steps)
   trial=subset(m,ids);trial['cuts']=base['cuts']
   trial['Q'][altered,h]=Q[altered];trial['P'][altered,h]=P[altered];trial['kps'][altered,h,1:]=K[altered]
   check,t2=allhits(trial,steps)
   if ((check>0)&(status==0)).any() or (check>0).sum()>(status>0).sum() or check.sum()>status.sum():continue
   price=future
   choice=trial,dict(hand=int(h),begin=int(a),end=int(b),before=round(float(high),4),after=round(float(next0.max()),4),turn=round(float(np.rad2deg(amp.max())*weight),3),maxMm=round(float(distance),4),peakPixels=round(float(impact.max()),4),meanPixels=round(float(impact.mean()),4),scope=int(subsetmask))
   break
  if choice is not None and (price<.015 or subsetmask==3 and choice[1]['after']<.995):break
 if choice is None:return None
 data,record=choice
 for k in ('P','Q','kps'):m[k][ids,h]=data[k][:,h]
 return record
def run(directory,dest,source='delivery',steps=8):
 directory=Path(directory);dest=Path(dest);dest.mkdir(exist_ok=True,parents=True)
 start=time.time()
 file=directory/(source+'.npz');m=dict(np.load(file));fps=float(m['fps'])
 orig=m['kps'].copy();Q=m['Q'].copy()
 log=[];num=0
 for h in (0,1):
  for a,b in intervals(m['valid'][:,h],m['cuts']):
   if b-a<3:continue
   d=subset(m,np.arange(a,b));s=score(d,h,fps)
   hot=s>1.
   if not hot.any():continue
   mask=np.r_[hot,False]|np.r_[False,hot]
   radius=max(3,int(np.ceil(.105*fps)))
   groups=maximum_filter1d(mask,size=2*radius+1,mode='constant')
   for lo,hi in runs(groups):
    num+=1
    if num%15==0:print('ROTATION',num,len(log),round(time.time()-start,1),flush=True)
    if hi-lo<3 or hi-lo>245:continue
    accepted=calc(m,h,lo+a,hi+a,a,b,steps)
    if accepted:log.append(accepted)
 delta=10*norm(m['kps']-orig)
 difference=np.any(m['Q']!=Q,axis=(2,3,4))
 assert not np.any(difference&~m['valid'])
 assert np.array_equal(orig[:,:,0],m['kps'][:,:,0])
 if log:
  m['jointSlewMm']=delta
  m['review']=np.maximum(m['review'],np.minimum(.99,delta.max((1,2))/31))
 result=dict(algorithm=sha(Path(__file__)),source=sha(file),detected=num,accepted=len(log),steps=int(steps),affectedHandFrames=int(difference.sum()),peakChangeMm=float(delta.max()),changes=log,seconds=time.time()-start)
 np.savez(dest/'stable.npz',**m)
 (dest/'slew.json').write_text(json.dumps(result,indent=1))
 print('ACCEPTED',directory,num,len(log),difference.sum(),delta.max(),round(time.time()-start,1),flush=True)
 return result
if __name__=='__main__':run(*sys.argv[1:])
