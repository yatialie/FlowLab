"""Optional joint convention adapter. Weights contain only shared coefficients for the two hands.
No device transforms or dense per-clip parameters are ever used at prediction time."""
from pathlib import Path
import numpy as np,sys
from fusion import norm,unit,project,R
def basis(t):
 q=t-t[:,:,:1]
 y=unit(q[:,:,9]+q[:,:,13]);x=unit(np.cross(y,q[:,:,5]-q[:,:,17]));z=np.cross(x,y)
 # Points are L, R in a right handed camera coordinate system.
 x[:,0]*=-1.
 return np.stack([x,y,z],-1)
def features(t):
 # Own finger only. Unit-length directions and a shared bias, no frame index or name.
 B=basis(t);q=(t-t[:,:,:1])@B
 q=q[:,:,1:].reshape(*q.shape[:2],5,4,3)
 ray=unit(np.diff(q,axis=3))
 return np.concatenate([np.ones(q.shape[:3]+(1,)),ray.reshape(*ray.shape[:3],9)],axis=-1),B
def map_joints(t,w):
 x,B=features(t)
 adj=np.einsum('nhfk,fkjc->nhfjc',x,w)
 # Preserve center of measured fingertip cloud in 3D, only change articulation conventions.
 # Clamp unexpected extrapolations to limit the influence of out-of-distribution poses.
 adj=adj*np.minimum(1,.022/norm(adj).clip(1.e-7))[...,None]
 shift=np.mean(adj[:,:,:,-1],2)
 d=np.concatenate((np.zeros_like(shift[:,:,None]),adj.reshape(len(t),2,20,3)),axis=2)
 return t+(d-shift[:,:,None])@B.transpose(0,1,3,2)
def convert(d,weights):
 w=np.load(weights)['weights']
 t=map_joints(d['xyz'],w)
 # 2D coordinates follow the same joint displacement with the calibrated perspective.
 diff=project(t,float(d['focal']),d['size'])-project(d['xyz'],float(d['focal']),d['size'])
 return dict(d,xyz=t,uv=d['uv']+diff)
if __name__=='__main__':
 d=Path(sys.argv[1])
 a=convert(dict(np.load(d/'fusion.npz')),R/'Assets/align.npz')
 np.savez(d/'aligned.npz',**a)