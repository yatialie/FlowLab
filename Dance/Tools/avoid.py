from pathlib import Path
import numpy as np
from scipy.ndimage import maximum_filter1d,gaussian_filter1d
from scipy.spatial.transform import Rotation
R=Path('C:/FlowLab/Dance/Review')
src=np.load(R/'orig.npz');M=src['skin'];A=src['mat'];N=len(M)
t=np.arange(N)
def peak(fr,wd):return np.exp(-.5*((t-fr)/wd)**2)
base=np.load(R/'initial.npy')
base[373,0]=0
pad=gaussian_filter1d(maximum_filter1d(base,5,axis=0),1.8,axis=0)*1.24
pad[:,0]+=3.4*peak(337,2.8)+4.5*peak(357,3.8)
pad[:,1]+=1.1*peak(13,15)+1.35*peak(110,1.9)
Q=np.tile(np.eye(3),(N,2,1,1))
for i,(ua,h) in enumerate([(13,15),(21,23)]):
 for f in range(N):
  vec=A[f,h,:3,3]-A[f,ua,:3,3]
  fw=-M[f,0,:3,1].copy();fw[2]=0;fw/=np.linalg.norm(fw)
  offset=fw*pad[f,i]
  if i==0:offset[0]+=3.5*peak(373,3.1)[f]
  u=vec/np.linalg.norm(vec);v=vec+offset;v/=np.linalg.norm(v)
  axis=np.cross(u,v);b=np.linalg.norm(axis)
  if b>1e-6:Q[f,i]=Rotation.from_rotvec(axis/b*np.arctan2(b,u@v)).as_matrix()
np.save(R/'shoulders.npy',Q)

