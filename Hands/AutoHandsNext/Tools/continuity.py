"""Second stage for dropout and inconsistent visible evidence.
Regularize uncertain poses toward their neighbours in bone-direction space.
Observe first, then extend through bounded gaps. This layer has no data-label dependencies.
"""
from reconstruct import *
def weighted_fit(p,w,strength):
 n=len(p)
 if n<3:return p
 shape=p.shape;y=p.reshape(n,-1)
 weight=np.broadcast_to(w,p.shape).reshape(n,-1).clip(.0007,1.)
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

from flow import cues
from scipy.ndimage import minimum_filter1d,gaussian_filter1d
def extra_bridges(x,uv,observed,valid,cuts,fps,wh,f):
 n=len(x);filled=np.zeros_like(valid)
 for h in (0,1):
  for b,e in runs(~valid[:,h]):
   span=(e-b)/fps
   if b<4 or e>n-4 or cuts[b:e+1].any() or span>.56:continue
   prior=slice(b-4,b);future=slice(e,e+4)
   if min(observed[prior,h].sum(),observed[future,h].sum())<3:continue
   ia=b-1;ib=e;z=x[[ia,ib],h];u=uv[[ia,ib],h]/wh
   if not np.isfinite(z).all() or not np.isfinite(u).all():continue
   # Only bridge across a missing interior hand. At a border, absence from the
   # camera is more plausible than occlusion by another hand or object.
   if ((u>.025)&(u<.975)).all(-1).mean(-1).min()<.67:continue
   if not ((u[:,0]>.005)&(u[:,0]<.995)).all():continue
   if norm(z[0,0]-z[1,0])>min(.27,.075+span*1.42) or norm(u[0,0]-u[1,0])>.315:continue
   if abs(z[0,0,2]-z[1,0,2])>.192:continue
   B=basis(x[[ia,ib]])[:,h]
   mirror=np.diag([-1. if h==0 else 1.,1.,1.])
   rot=Rotation.from_matrix(B@mirror)
   if (rot[0].inv()*rot[1]).magnitude()>1.51:continue
   a=(z-z[:,:1])@B
   if np.median(norm(a[1,4::4]-a[0,4::4]))>.083:continue
   u0=(x[ia,h,0]-x[ia-3,h,0])*(ib-ia)/3
   u1=(x[ib+3,h,0]-x[ib,h,0])*(ib-ia)/3
   if not np.isfinite([u0,u1]).all():continue
   delta=z[1,0]-z[0,0];cap=1.42*norm(delta)+.022
   t=np.arange(1,ib-ia)/(ib-ia);s=t*t*(3.-2*t)*.32+t*.68
   root=hermite(z[0,0],z[1,0],.52*delta+.48*limit(u0,cap),.52*delta+.48*limit(u1,cap),t)
   A=Slerp([0.,1.],rot)(s).as_matrix()@mirror
   r=bones(a);w=s[:,None,None,None]
   seg=unit((1-w)*unit(r[0])+w*unit(r[1]))*((1-w)*norm(r[0])[...,None]+w*norm(r[1])[...,None])
   pose=rebuild(seg,np.zeros_like(root))@A.transpose(0,2,1)+root[:,None]
   if pose[...,2].min()<=.04:continue
   offset=uv[[ia,ib],h]-project(z,f,wh)
   proj=project(pose,f,wh)+(1.-s[:,None,None])*offset[0]+s[:,None,None]*offset[1]
   if ((proj>=0)&(proj<wh)).all(-1).mean(-1).min()<.68:continue
   x[b:e,h]=pose;uv[b:e,h]=proj;valid[b:e,h]=True;filled[b:e,h]=True
 return filled
def confidence(d,fl):
 w=d['visual_support'];tex=fl['texture'];reliability=fl['reliable']
 ok=d['obs'];confidence=d['score'];visible=d['visibility']
 flow=np.maximum(reliability,np.r_[reliability[1:],reliability[-1:]])
 inside=((d['uv']>0)&(d['uv']<d['size'])).all(-1)
 # A stable patch alone can be an occluder. Keep a texture gate as well as
 # the forward/backward test. The gate operates on the same scale in any video.
 phot=(.19+.81*flow)*(.10+.90*np.minimum(tex/.65,1))**1.5
 q=np.clip(w*(.27+.73*phot),0,1)
 q=np.where(inside,q,np.minimum(q,.03))
 low=(tex<.13)&inside
 q=np.where(low,.006,q)
 q=np.where(ok[...,None],q,0)
 return q,phot
def refine_pose(x,d,q,valid):
 n=len(x);fps=float(d['fps']);cuts=d['cuts'];obs=d['obs'];segments=bones(x)
 tip_idx=[4,8,12,16,20];B=basis(x)
 root=x[:,:,0].copy();direction=unit(segments)@B[:,:,None];length=norm(segments)
 y=x.copy()
 r=np.clip(fps/30.,.45,3.2)
 for h in range(2):
  for i,j in intervals(valid[:,h],cuts):
   if j-i<3:continue
   sl=np.s_[i:j,h];good=obs[sl];w=q[sl].clip(.003,1.)
   mirror=np.diag([-1 if h==0 else 1,1.,1.])
   confidence=w[:,1:].reshape(j-i,5,4)
   visible=confidence.mean((1,2))
   arm=np.stack([w[:,0],w[:,5],w[:,9],w[:,13],w[:,17]],1)
   wrist=arm.mean(1)*.55+visible*.45
   # Robustify isolated, unsupported angular accelerations, including changes
   # of orientation when a silhouette crosses another hand.
   base=B[sl]@mirror
   a=np.linalg.norm(np.diff(base,n=2,axis=0),axis=(1,2))
   wrist[1:-1]/=np.sqrt(1+(a*r/.25)**4)
   trust=(wrist**1.85+.00075).clip(.0006,1)
   matr=weighted_fit(base,trust[:,None,None],.195*r**3)
   u,_,v=np.linalg.svd(matr)
   u[:,:,2]*=np.sign(np.linalg.det(u@v))[:,None];frame=u@v@mirror
   anchor=weighted_fit(root[sl],np.maximum(trust[:,None],.006),.088*r**3)
   rays=direction[sl];joint=confidence.copy();joint[:,:,1:]=.69*confidence[:,:,1:]+.31*confidence[:,:,:-1]
   jerk=norm(np.diff(rays,n=2,axis=0))
   joint[1:-1]/=np.sqrt(1+(jerk*r/.36)**4)
   wt=(joint**1.82+.001).clip(.001,1.)
   new=unit(weighted_fit(rays,wt[...,None],.218*r**3))
   reliable=good&np.isfinite(length[sl]).all((1,2))
   if not reliable.any():continue
   ll=np.median(length[sl][reliable],axis=0)
   move=.22+.78*np.maximum(.0,1.-visible)
   blend=.45+.55*move
   # Longitudinal scaling is never used to compensate for missing landmarks.
   rotDir=unit(new*blend[:,None,None,None]+rays*(1.-blend[:,None,None,None]))
   fk=rebuild(rotDir*ll[...,None],np.zeros((j-i,3)))
   resolved=fk@frame.transpose(0,2,1)+anchor[:,None]
   y[sl]=resolved
 return y
def run(video,base,name='Active'):
 base=Path(base);p=base/'Motion';d=dict(np.load(p/'fusion.npz'))
 fl=cues(video,base);q,phot=confidence(d,fl);x=d['xyz'].copy();uv=d['uv'].copy();valid=d['valid'].copy()
 extra=extra_bridges(x,uv,d['obs'],valid,d['cuts'],float(d['fps']),d['size'],float(d['focal']))
 y=refine_pose(x,d,q,valid)
 y[~valid]=np.nan;uv[~valid]=np.nan
 assert np.isfinite(y[valid]).all() and np.isfinite(uv[valid]).all()
 out=base/name;out.mkdir(exist_ok=True,parents=True)
 outdata=dict(d,xyz=y,uv=uv,valid=valid,additional=extra,confidence=q,flow_confidence=phot,interpolated=valid&~d['obs'])
 np.savez(out/'fusion.npz',**outdata)
 if (base/'optics.json').exists():shutil.copy2(base/'optics.json',out/'optics.json')
 print('MOTION',base.name,len(x),'data',d['obs'].sum(0),'interpolated',outdata['interpolated'].sum(0),'unresolved',(~valid).sum(0),flush=True)
 return outdata
if __name__=='__main__':run(*sys.argv[1:])
