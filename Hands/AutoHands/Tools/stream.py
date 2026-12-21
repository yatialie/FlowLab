"""Fixed skeleton offline animation → local transforms for Blender & the independent UE viewer."""
from pathlib import Path
import numpy as np,sys,struct,json
from scipy.spatial.transform import Rotation as Rot
from surface import *
from fusion import norm,project
# Blender looks down +Y. UE axes are obtained by reflecting Y.
C=np.array([[1.,0.,0.],[0.,0.,1.],[0.,-1.,0.]])
Y=np.diag([1.,-1.,1.])
def resolve(m,raw=False):
 b='raw' if raw else ''
 q=m[b+'Q'].astype(float);p=m[b+'P'].astype(float)
 n=len(q);F=q[:,:,pairs];D=q[:,:,children]
 W=Rot.from_matrix((F.swapaxes(-1,-2)@D).reshape(-1,3,3)).as_rotvec()
 arc=F@Rot.from_rotvec(W*.5).as_matrix().reshape(n,2,-1,3,3)
 q=np.concatenate([q,arc],axis=2)
 p=np.concatenate([p,p[:,:,children]],axis=2)
 # Unresolved and absent hands are parked outside every camera. No measured data is fabricated.
 p[~m['valid']]+=np.array([0.,300.,-260.])
 Q=C@q.reshape(n,-1,3,3);P=p.reshape(n,-1,3)@C.T
 idx=np.where(np.array(par)>=0)[0];pa=np.array(par)[idx]
 qt=Q.copy();qt[:,idx]=Q[:,pa].swapaxes(-1,-2)@Q[:,idx]
 pt=P.copy();pt[:,idx]=(Q[:,pa].swapaxes(-1,-2)@(P[:,idx]-P[:,pa])[...,None])[...,0]
 if n:
  # Hierarchical local offsets are invariant by construction. Reuse exact rest translations.
  delta=norm(pt[:,idx]-(rest[idx]-rest[pa]))
  if np.max(delta)>.003:raise ValueError(f'Bone stretch {np.max(delta)}cm')
  pt[:,idx]=rest[idx]-rest[pa]
 return P,Q,pt,qt
def pack(m,file,raw=False,blender=None):
 n=len(m['valid']);fps=float(m['fps']);w,h=map(float,m['size']);f=float(m['focal'])
 fov=np.rad2deg(2*np.arctan2(.5*w,f))
 P,Q,pt,qt=resolve(m,raw)
 if blender is not None:
  quat=Rot.from_matrix(qt.reshape(-1,3,3)).as_quat().reshape(n,-1,4)
  signs=np.where((quat[1:]*quat[:-1]).sum(-1)<0,-1,1)
  quat[1:]*=np.cumprod(signs,axis=0)[...,None]
  loc=pt-rest
  for j,i in enumerate(par):
   if i>=0:loc[:,j]+=rest[i]
  np.savez(blender,loc=loc,quat=quat[:,:,[3,0,1,2]],fps=fps,res=[w,h],fov=fov,valid=m['valid'])
 ue_q=Rot.from_matrix((Y@qt@Y).reshape(-1,3,3)).as_quat().reshape(n,-1,4)
 pose=np.concatenate((pt@Y,ue_q),-1)
 risk=np.max(np.where(m['valid'],m['risk'],.0),axis=1)
 if 'review' in m:risk=np.maximum(m['review'],risk)
 risk[m['cuts']]=1.
 f32=np.column_stack((risk,pose.reshape(n,-1))).astype('<f4')
 if not np.isfinite(f32).all():raise RuntimeError('Invalid transform')
 file=Path(file);file.parent.mkdir(exist_ok=True,parents=True)
 with file.with_suffix('.ahp.part').open('wb') as io:
  io.write(struct.pack('<4siiiffff',b'AHP1',1,n,len(names),fps,fov,w/h,0.))
  for name in names:io.write(struct.pack('32s',name.encode('ascii')))
  io.write(f32.tobytes())
 file.with_suffix('.ahp.part').replace(file)
 print('AHP',file,n,len(names),round(fov,3),'max radius',np.linalg.norm(pt,axis=-1).max().round(3),flush=True)
def validate(m,log,raw=False):
 frames=np.fromfile(log,dtype=np.dtype([('frame','<i4'),('poses','<f4',(len(names),7))]))
 ids=frames['frame'];a=frames['poses'];P,Q,_,_=resolve(m,raw)
 pos=a[:,:,:3]@Y;rot=Y@Rot.from_quat(a[:,:,3:].reshape(-1,4)).as_matrix().reshape(len(a),-1,3,3)@Y
 delta=norm(pos-P[ids])*10;ang=Rot.from_matrix((Q[ids].swapaxes(-1,-2)@rot).reshape(-1,3,3)).magnitude().reshape(len(a),-1)*180/np.pi
 res=dict(frames=len(ids),first=int(ids[0]),last=int(ids[-1]),allFrames=bool(np.array_equal(ids,np.arange(len(P)))),bones=int(len(names)),peakMm=float(delta.max()),peakDeg=float(ang.max()))
 print('EXECUTION',res,'worst',names[delta.max(0).argmax()],names[ang.max(0).argmax()])
 if delta.max()>.1 or ang.max()>.1:print('root',P[ids[0],1],pos[0,1],Q[ids[0],1],rot[0,1])
 return res
if __name__=='__main__':
 d=Path(sys.argv[1]);m=dict(np.load(d/(sys.argv[2]+'.npz')))
 if sys.argv[3]=='verify':validate(m,sys.argv[4])
 else:pack(m,sys.argv[3],False,d/(sys.argv[2]+'-anim.npz'))