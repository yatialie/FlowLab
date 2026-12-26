"""Calibrate two pinhole lenses and recover head poses up to a single scene scale.
Only projected image correspondences and dimensions enter the estimator.
"""
import numpy as np,cv2,sys,json
from pathlib import Path
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
from scipy.sparse import csr_matrix,diags
from scipy.sparse.linalg import spsolve
from features import digest,geom
C=np.array([959.5,539.5])
def norm(x):return np.linalg.norm(x,axis=-1)
def K(f):return np.diag([f,f,1.])
def hom(x):return np.column_stack((x,np.ones(len(x))))
def foc_init(fs):
 fs=np.array(fs)
 def cost(x):
  a,b=np.exp(x)
  ee=K(a)@fs@K(b)
  ee=ee/np.linalg.norm(ee,axis=(1,2))[:,None,None]
  m=ee@ee.transpose(0,2,1)@ee-.5*ee
  return m.ravel()
 opts=[]
 for f in [600,1000,1700]:
  q=least_squares(cost,np.log([f,f]),bounds=(np.log(385),np.log(2800)),loss='soft_l1',f_scale=.002)
  opts.append(q)
 return np.exp(min(opts,key=lambda o:o.cost).x)
def first_map(data):
 a=data['obs']-C;b=data['back']-C
 fs=[];pairs=[]
 for i in range(0,len(a),4):
  ix=np.flatnonzero(np.isfinite(a[i,:,0]))
  if len(ix)<24:continue
  F,on,other=geom(a[i,ix],b[ix])
  ids=ix[on]
  if len(ids)<22 or other<6:continue
  ar=[cv2.contourArea(cv2.convexHull(v[ids].astype('f')))/2073600. for v in (a[i],b)]
  if min(ar)<.045:continue
  fs.append(F)
  pairs.append((np.sqrt(np.prod(ar))*np.sqrt(len(ids))*np.sqrt(other),i,ids))
 if len(pairs)<3:raise ValueError('no_shared_map')
 f,g=foc_init(fs)
 print('SELF-CAL initial focal px',f,g,len(pairs),flush=True)
 if not(390<f<2700 and 390<g<2700):raise ValueError('degenerate_focal')
 candidates=[]
 for F,(score,i,ix)in zip(fs,pairs):
  e=K(f)@F@K(g)
  n,r,t,m=cv2.recoverPose(e,b[ix]/g,a[i,ix]/f,np.eye(3))
  if n<22:continue
  ids=ix[m.ravel()>0]
  p=cv2.triangulatePoints(np.eye(3,4),np.column_stack([r,t]),(b[ids]/g).T,(a[i,ids]/f).T)
  xyz=(p[:3]/p[3:]).T
  valid=(xyz[:,2]>.25)&(xyz[:,2]<30)
  pts=xyz[valid];ids=ids[valid]
  if len(ids)<22:continue
  candidates.append((score*len(ids)/len(ix),i,ids,pts,r,t.ravel()))
 if not candidates:raise ValueError('no_positive_depth')
 _,i,ids,pts,r,t=max(candidates,key=lambda c:c[0])
 print('SEED',i,len(ids),flush=True)
 return a,b,ids,pts,f,g,i
def project(x,f):
 return f*x[...,:2]/np.maximum(x[...,2:],1e-4)
def pnp(x,u,f,threshold=4.0,minimum=10):
 ok=np.isfinite(u[:,0])&np.isfinite(x[:,0])
 v=np.flatnonzero(ok)
 if len(v)<minimum:return None
 x=x[ok];u=u[ok]
 try:
  yes,r,t,ix=cv2.solvePnPRansac(x,u,K(f),None,iterationsCount=250,reprojectionError=threshold,confidence=.999,flags=cv2.SOLVEPNP_EPNP)
  if not yes or ix is None or len(ix)<minimum:return None
  j=ix.ravel()
  for _ in range(2):
   r,t=cv2.solvePnPRefineLM(x[j],u[j],K(f),None,r,t)
   R=cv2.Rodrigues(r)[0]
   y=x@R.T+t.ravel()
   err=norm(project(y,f)-u)
   j=np.where((err<threshold)&(y[:,2]>.05))[0]
   if len(j)<minimum:return None
  area=cv2.contourArea(cv2.convexHull(u[j].astype('f')))/2073600.
  return R,t.ravel(),v[j],float(np.median(err[j])),area
 except cv2.error:return None
def poses(x,a,f,th):
 ps=[]
 for i,u in enumerate(a):
  q=pnp(x,u,f,th)
  if q is not None and q[-1]>.022:ps.append((i,*q))
 return ps
def crossneg(p):
 x,y,z=p.T;o=x*0
 return np.stack([o,z,-y,-z,o,x,y,-x,o],1).reshape(-1,3,3)
def deriv(p,f):
 u=project(p,f);factor=f/p[:,2];o=0*factor
 d=np.stack([factor,o,-u[:,0]/p[:,2],o,factor,-u[:,1]/p[:,2]],1).reshape(-1,2,3)
 return u,d
def optimize(x,a,b,ps,f,g,loss=2.,steps=12):
 # The fixed B is the origin, scale is normalized after every step. Joint robust bundle adjustment.
 pos=np.array([z[0] for z in ps])
 r=np.stack([z[1]for z in ps]);t=np.stack([z[2]for z in ps])
 v,j=np.where(np.isfinite(a[pos,:,0]))
 y=np.einsum('nij,nj->ni',r[v],x[j])+t[v]
 select=(y[:,2]>.05)&(norm(project(y,f)-a[pos[v],j])<max(14,loss*12))
 v=v[select];j=j[select]
 u=a[pos[v],j];n=len(x);m=len(ps);p=3*n;d=p+6*m+2
 # Columns ordered by landmark, frame, two log focal lengths.
 ida=np.column_stack((j[:,None]*3+np.arange(3),p+v[:,None]*6+np.arange(6),np.full(len(v),d-2)))
 idb=np.column_stack((np.arange(n)[:,None]*3+np.arange(3),np.full(n,d-1)))
 idx=np.r_[np.repeat(ida,2,0).ravel(),np.repeat(idb,2,0).ravel()]
 ptr=np.r_[np.arange(2*len(v))*10,2*len(v)*10+np.arange(2*n+1)*4]
 def cost(x,r,t,f,g,grad):
  y=np.einsum('nij,nj->ni',r[v],x[j])+t[v]
  if not grad and (np.min(y[:,2])<.05 or np.min(x[:,2])<.05):return 1e30
  uv,J=deriv(y,f);ub,H=deriv(x,g)
  e=np.vstack((uv-u,ub-b))
  sq=np.sum(e*e,axis=1)/loss**2
  w=np.r_[np.ones(len(v)),np.ones(n)*3]
  val=np.dot(w,np.log1p(sq))
  if not grad:return val
  w=np.sqrt(w/(1+sq))
  A=np.concatenate((J@r[v],J@crossneg(y),J,uv[:,:,None]),2)*w[:len(v),None,None]
  B=np.concatenate((H,ub[:,:,None]),2)*w[len(v):,None,None]
  jac=csr_matrix((np.r_[A.ravel(),B.ravel()],idx,ptr),shape=(2*len(e),d))
  grad=jac.T@(e*w[:,None]).ravel()
  normal=(jac.T@jac).tocsc()
  return val,grad,normal
 mu=.0002
 for _ in range(steps):
  val,grad,H=cost(x,r,t,f,g,True);success=False
  for retry in range(7):
   delta=spsolve(H+diags(mu*np.maximum(H.diagonal(),1e-4)), -grad,permc_spec='NATURAL')
   dx=delta[:p].reshape(-1,3);dq=delta[p:-2].reshape(-1,6)
   dr=Rotation.from_rotvec(dq[:,:3]).as_matrix()
   nr=dr@r;nt=np.einsum('nij,nj->ni',dr,t)+dq[:,3:];nx=x+dx
   nf,ng=[f,g]*np.exp(delta[-2:].clip(-.18,.18))
   val2=cost(nx,nr,nt,nf,ng,False)
   if val2<val and min(nf,ng)>360 and max(nf,ng)<3000:
    x,r,t,f,g=nx,nr,nt,nf,ng
    s=np.median(norm(t));x=x/s;t=t/s
    mu=max(mu*.3,1.e-8);success=True;break
   mu*=6.
  if not success or val-val2<1.e-6*val:break
 return x,f,g,[(i,R,T) for i,R,T in zip(pos,r,t)]
def remap(a,b,ps,f,g):
 # Triangulate tracks against the fixed camera. Each other frame gives a depth vote.
 depths=np.full((len(ps),len(b)),np.nan);vec=hom(b/g)
 for row,(i,r,t,*_)in enumerate(ps):
  U=hom(a[i]/f);rays=vec@r.T
  z=rays[:,:2]-U[:,:2]*rays[:,2:];rhs=U[:,:2]*t[2]-t[:2]
  depth=(z*rhs).sum(1)/np.maximum(1e-6,(z*z).sum(1))
  err=norm(project(depth[:,None]*rays+t,f)-a[i])
  good=(depth>.25)&(depth<40)&(err<5.)
  depths[row,good]=depth[good]
 ids=np.flatnonzero(np.isfinite(depths).sum(0)>=2)
 if len(ids)<22:raise ValueError('not_enough_multiframe_tracks')
 z=np.nanmedian(depths[:,ids],axis=0)
 return ids,vec[ids]*z[:,None]
def solve(data):
 cv2.setRNGSeed(491)
 a,b,ids,x,f,g,seed=first_map(data)
 for it,threshold in enumerate([16.,5.,3.5]):
  ps=poses(x,a[:,ids],f,threshold)
  if len(ps)<7:raise ValueError('map_disconnected')
  ps=ps[::max(1,len(ps)//24)]
  x,f,g,opt=optimize(x,a[:,ids],b[ids],ps,f,g,[4.,1.5,1.][it],[19,14,15][it])
  print('BA',it,len(opt),len(x),round(f,3),round(g,3),flush=True)
  if it<2:ids,x=remap(a,b,opt,f,g)
 if not (390<f<2650 and 390<g<2650):raise ValueError('implausible_lens')
 ps=poses(x,a[:,ids],f,3.)
 h=np.full((len(a),4,4),np.nan);inlier=np.zeros((len(a),len(b)),bool)
 quality=np.zeros((len(a),3))
 for i,r,t,j,err,area in ps:
  quality[i]=[len(j),err,area]
  if len(j)<15 or err>2 or area<.04 or len(j)<.3*np.isfinite(a[i,ids,0]).sum():continue
  h[i]=np.eye(4);h[i,:3,:3]=r.T;h[i,:3,3]=-r.T@t
  inlier[i,ids[j]]=True
 valid=np.isfinite(h[:,0,0])
 if valid.sum()<10:raise ValueError('no_continuous_solution')
 scale=np.median(norm(h[valid,:3,3]))
 h[valid,:3,3]/=scale
 print('ACCEPT',valid.sum(),len(h),'fov',np.rad2deg(2*np.arctan(960/np.array([f,g]))),'inliers',np.median(quality[valid],0))
 return dict(h=h,focal=np.array([f,g]),quality=quality,inlier=inlier,xyz=x/scale,ids=ids,seed=seed)
def run(out):
 out=Path(out);f=out/'tracks.npz'
 assert digest(f)==json.loads((out/'tracks.json').read_text())['sha']
 data=np.load(f)
 try:
  result=solve(data)
  status='ok'
 except ValueError as e:
  status=str(e);print('REJECT',status,flush=True)
  result={'h':np.full((len(data['obs']),4,4),np.nan)}
 np.savez_compressed(out/'blind.npz',**result)
 (out/'blind.json').write_text(json.dumps(dict(input=digest(f),code=digest(Path(__file__)),status=status,output=digest(out/'blind.npz')),indent=2))
if __name__=='__main__':
 for path in sys.argv[1:]:run(path)

