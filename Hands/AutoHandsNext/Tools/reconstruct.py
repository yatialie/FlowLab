"""Offline hand reconstruction. No reference labels, input-specific contacts or per-frame keys.
- confidence on each joint from cross-pass agreement, image visibility, and the crop
- kinematic interpolation through bounded occlusion, no cross-cut or long-gap hallucination
- fixed bone lengths per hand and shot with robust pose smoothing in a palm-local frame
"""
from skeleton import *
from fusion import smooth
from scipy.sparse import diags
from scipy.sparse.linalg import spsolve
from scipy.ndimage import gaussian_filter1d as gauss
from scipy.spatial.transform import Slerp
from pathlib import Path
import os,json,time,shutil,warnings
def vote_info(d,raw):
 n=len(d['xyz']);both=d['source']==3
 x=d['xyz'];u=d['uv'];ok=d['obs'];sz=d['size'];f=float(d['focal'])
 inside=((u>0)&(u<sz)).all(-1)
 size2=np.nan_to_num(norm(u.max(2)-u.min(2)),nan=0)
 distance=np.nan_to_num(norm(u-project(x,f,sz)),nan=1.e3)/(size2[...,None].clip(38.))
 views=np.where(both[...,None],1.,.79)
 visible=.68*np.ones((n,2,21))
 gap=np.zeros_like(visible);dif=np.zeros_like(visible)
 if 'ahead_xyz' in raw:
  a=raw['ahead_xyz'];b=raw['return_xyz']
  gap=np.nan_to_num(norm((a-a[:,:,:1])-(b-b[:,:,:1])),nan=0.)
  dif=np.nan_to_num(norm(raw['ahead_uv']-raw['return_uv']),nan=0.)/(size2[...,None].clip(45))
  if 'ahead_visibility' in raw:
   va=raw['ahead_visibility'];vb=raw['return_visibility']
   bothv=np.isfinite(va)&np.isfinite(vb)
   visible=np.where(bothv,(va+vb)*.5,np.where(np.isfinite(va),va,np.where(np.isfinite(vb),vb,.48)))
 else:
  gap=np.broadcast_to(d['disagreement'][...,None]*.54,visible.shape)
 detector=np.sqrt(np.clip(d['score']/ .9,0.,1.))[...,None]
 support=(.44+.56*visible)*views*detector*(.2+.8*inside)
 support/=np.sqrt(1.+(gap/.025)**2+(dif/.087)**2+(distance/.17)**2)
 support*=ok[...,None]
 return support.clip(0,1),visible,inside,gap,distance
def uncertainty_cut(d,inside,weights):
 o=d['obs'];f=float(d['fps']);n=len(o)
 active=o.copy()
 # A clump of partially visible digits can be mistaken for a whole extra hand.
 # At the edge an uncertain wrist plus disagreement cannot reliably establish the side.
 visible_fraction=inside.mean(-1)
 suspect=(~inside[...,0])&((d['score']<.26)|((d['source']!=3)&(d['score']<.43))|(visible_fraction<.08))
 suspect|=(d['score']<.115)&(d['source']!=3)
 active&=~suspect
 for h in (0,1):
  for b,e in intervals(active[:,h],d['cuts']):
   if e-b<max(2,round(.067*f)) and (np.mean(d['score'][b:e,h])<.72 or visible_fraction[b:e,h].mean()<.50):
    active[b:e,h]=False
 return active
def hermite(t0,t1,m0,m1,t):
 a=t.reshape((-1,)+(1,)*np.ndim(t0))
 return ((2*a**3-3*a**2+1)*t0+(-2*a**3+3*a**2)*t1+(a**3-2*a**2+a)*m0+(a**3-a**2)*m1)
def limit(v,d):
 return v*np.minimum(1.,d/np.maximum(1.e-9,norm(v)))[...,None]
def bridge(x,uv,valid,obs,cuts,fps,wh,focal,risk):
 # Scene visibility is unknown in the interior. No contact events are generated here.
 result=obs.copy();n=len(x);filled=np.zeros_like(obs)
 flips=np.array([np.diag([-1.,1.,1.]),np.eye(3)])
 for h in range(2):
  anchors=obs[:,h]
  for b,e in runs(~anchors):
   if b==0 or e==n or (e-b)/fps>.425 or cuts[b:e+1].any():continue
   i=b-1;j=e
   z0=x[i,h];z1=x[j,h];v0=uv[i,h];v1=uv[j,h]
   if not np.isfinite([z0,z1]).all():continue
   # Leaving frame and occlusion are different visibility states.
   edge0=np.minimum(v0/wh,1.-v0/wh).min(-1)
   edge1=np.minimum(v1/wh,1.-v1/wh).min(-1)
   inside=max((edge0>=0).mean(),(edge1>=0).mean())
   if inside<.36:continue
   duration=(e-b+1)/fps
   if e-b>round(.12*fps) and (min((edge0>.01).mean(),(edge1>.01).mean())<.53 or min(edge0[0],edge1[0])<-.044):continue
   dist=norm(z1[0]-z0[0]);px=norm(v1[0]-v0[0])/wh[0]
   if dist>min(.32,.037+1.9*duration) or px>min(.35,.024+1.14*duration):continue
   # Reject implausible rotations and transitions across a hand-ID change.
   bb=basis(np.stack((x[i],x[j]),0))[:,h]
   rot=Rotation.from_matrix(bb@flips[h])
   if (rot[0].inv()*rot[1]).magnitude()>np.deg2rad(min(110,37.+550*duration)):continue
   f=np.arange(1,e-b+1,dtype=float)/(j-i)
   q0=(z0-z0[0])@bb[0];q1=(z1-z1[0])@bb[1]
   # Interpolate unit bone directions separately from lengths and recompose parent to child.
   ray0=bones(q0);ray1=bones(q1)
   a=f[:,None,None,None];bone=unit(ray0)*(1-a)+unit(ray1)*a
   pose=unit(bone)*((1-a)*norm(ray0)[...,None]+a*norm(ray1)[...,None])
   orientation=Slerp([0.,1.],rot)(f).as_matrix()@flips[h]
   first=i;last=j
   while first>0 and i-first<3 and anchors[first-1] and not cuts[first]:first-=1
   while last<n-1 and last-j<3 and anchors[last+1] and not cuts[last+1]:last+=1
   delta=z1[0]-z0[0]
   d0=(z0[0]-x[first,h,0])*(j-i)/max(1,i-first) if first<i else delta
   d1=(x[last,h,0]-z1[0])*(j-i)/max(1,last-j) if last>j else delta
   beta=np.clip(1.-duration*.9,.43,.82)
   vprev=limit(d0,dist*1.68+.018)*beta+delta*(1.-beta)
   vnext=limit(d1,dist*1.68+.018)*beta+delta*(1.-beta)
   root=hermite(z0[0],z1[0],vprev,vnext,f)
   pts=rebuild(pose,np.zeros((len(f),3)))@orientation.transpose(0,2,1)+root[:,None,:]
   if pts[...,2].min()<.032:continue
   res0=v0-project(z0,focal,wh);res1=v1-project(z1,focal,wh)
   sub=project(pts,focal,wh)+(1.-f[:,None,None])*res0+f[:,None,None]*res1
   if not np.all(((sub>=-.25*wh)&(sub<1.25*wh)).all(-1).mean(-1)>.56):continue
   x[b:e,h]=pts;uv[b:e,h]=sub;risk[b:e,h]=1.;result[b:e,h]=True;filled[b:e,h]=True
 return result,filled
def weighted_fit(p,w,strength):
 n=len(p)
 if n<3:return p
 shape=p.shape;y=p.reshape(n,-1)
 weight=np.broadcast_to(w,p.shape).reshape(n,-1).clip(.02,1.)
 # Sparse independent trajectories, vectorized across channels via banded Cholesky.
 from scipy.linalg import solve_banded
 d2=np.r_[np.ones(n-2)*strength]
 d0=np.r_[d2,0.,0.]+np.r_[0.,4*d2,0.]+np.r_[0.,0.,d2]
 d1=-2*(np.r_[d2,0.]+np.r_[0.,d2])
 # Pentadiagonal LDL^T. Solve all marker channels at once via LAPACK.
 ans=np.empty_like(y)
 bb=np.zeros((5,n))
 bb[0,2:]=d2;bb[1,1:]=d1;bb[3,:-1]=d1;bb[4,:-2]=d2
 for j in range(y.shape[1]):
  bb[2]=weight[:,j]+d0
  ans[:,j]=solve_banded((2,2),bb,y[:,j]*weight[:,j],check_finite=False)
 return ans.reshape(shape)

def solid(x,support,obs,valid,cut,fps):
 # One robust estimate of the dimensions of each hand per continuous view.
 # Preserve plausible metacarpal breadth when camera-relative depth is ambiguous.
 B=basis(x);q=(x-x[:,:,:1])@B;seg=bones(q);ln=norm(seg);directions=unit(seg)
 output=x.copy();joint_lengths=np.zeros_like(ln)
 r=np.clip(fps/30,.4,3.2)
 for h in (0,1):
  for b,e in intervals(np.ones(len(x),bool),cut):
   ids=np.where(obs[b:e,h])[0]+b
   if not len(ids):continue
   stable=ids[support[ids,h,1:].mean(-1)>.32]
   if len(stable)<15:stable=ids
   length=np.median(ln[stable,h],axis=0)
   joint_lengths[b:e,h]=length
  for b,e in intervals(valid[:,h],cut):
   s=np.s_[b:e,h];n=e-b
   w=support[s].clip(.035,1.)
   trust=w[:,1:].reshape(n,5,4)
   direction=directions[s]
   if n>=3:
    # A low-visibility phalanx follows its own temporal neighbourhood. The palm
    # and high-confidence neighbouring fingers remain independently articulated.
    residual=norm(direction[1:-1]*2.-direction[2:]-direction[:-2])
    trust=trust.copy()
    trust[1:-1]/=np.sqrt(1.+(residual/.38)**4)
    trust=np.clip(trust,.025,1.)
    direction=unit(weighted_fit(direction,trust[...,None],.085*r**3))
    # Filter orientation on SO(3) without a quaternion-sign discontinuity.
    flip=np.diag([-1 if h==0 else 1,1,1])
    B0=B[s]@flip
    Wb=w[:,[0,5,9,13,17]].mean(1).clip(.055)
    base=weighted_fit(B0,Wb[:,None,None],.109*r**3)
    uu,_,vv=np.linalg.svd(base)
    uu[:,:,2]*=np.sign(np.linalg.det(uu@vv))[:,None]
    axis=(uu@vv)@flip
    anchor=weighted_fit(x[s][:,0],Wb[:,None],.075*r**3)
   else:axis=B[s];anchor=x[s][:,0]
   unit_seg=direction*joint_lengths[s][...,None]
   fk=rebuild(unit_seg,np.zeros((n,3)))
   output[s]=fk@axis.transpose(0,2,1)+anchor[:,None,:]
 return output,joint_lengths
def refine(root,variant='sequence',sub='Motion'):
 root=Path(root);folder=root/sub;folder.mkdir(parents=True,exist_ok=True)
 weights=dict(np.load(R/'Models'/(variant+'.npz')))
 from guard import deduplicate
 d=deduplicate(dict(np.load(root/'fusion.npz')))
 raw=dict(np.load(root/'evidence.npz')) if (root/'evidence.npz').exists() else {}
 support,visible,inside,gap,dist=vote_info(d,raw)
 first=d['obs'].copy()
 obs=uncertainty_cut(d,inside,support)
 f=float(d['focal']);sz=d['size'];fps=float(d['fps']);cuts=d['cuts']
 x,spread=prediction(d,weights)
 risk=d['risk'].copy()
 high=np.nan_to_num(spread.max(-1),nan=.02)
 risk=np.maximum(risk,np.minimum(.98,high/.022))
 risk=np.maximum(risk,np.where(inside[:,:,0],.0,.50*np.maximum(0.,1.-support.mean(-1))))
 uv=d['uv'].copy()
 mask=obs&((norm(x[:,:,5]-x[:,:,17])>.025)&(norm(x[:,:,0]-x[:,:,9])>.035))
 obs=mask&(x[...,2].min(-1)>.025)
 x[~obs]=np.nan;uv[~obs]=np.nan
 valid,inter=bridge(x,uv,d['valid'],obs,cuts,fps,sz,f,risk)
 w=support.copy();w[inter]=.055
 raw3=x.copy()
 x,lengths=solid(x,w,obs,valid,cuts,fps)
 x[~valid]=np.nan
 # Keep the independent image-plane detections, not a reprojected substitute.
 # The IK stage uses both measurements with explicit weights.
 source=d['source'].copy();source[~obs]=0
 touch=d['touch'].copy();fingers=d['fingers'].copy()
 touch[~obs]=np.nan;fingers[~obs]=np.nan
 score=d['score'].copy();score[~obs]=0.
 risk[~valid]=1.
 out=dict(d,xyz=x,uv=uv,obs=obs,valid=valid,risk=risk,score=score,fingers=fingers,touch=touch,source=source,
          visual_support=support,visibility=visible,model_spread=spread,interpolated=inter,pre_screened=first,
          lengths=lengths,recovered_pose=raw3,network=variant)
 assert np.isfinite(x[valid]).all()
 np.savez(folder/'fusion.npz',**out)
 if (root/'optics.json').exists():shutil.copy2(root/'optics.json',folder/'optics.json')
 print('HAND RECONSTRUCTION',root.name,len(x),'direct',obs.sum(0),'short',inter.sum(0),'absent',(~valid).sum(0),'suppressed',(first&~obs).sum(0),flush=True)
 return out
if __name__=='__main__': 
 for d in sys.argv[1:]:refine(d)
