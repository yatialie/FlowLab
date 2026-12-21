from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from scipy.ndimage import maximum_filter1d,gaussian_filter1d
L=Path('C:/FlowLab/Dance');R=L/'Review'
d=np.load(L/'RigData.npz');g=d['groups'].tolist();xyz=d['verts']*100
w=np.load(L/'bindweights.npy')
kin=np.load(R/'kin.npz')
M=kin['skin'];A=kin['mat'];N=kin['normals']
def points(mask,step):
 ix=np.flatnonzero(mask)[::step];pts=xyz[ix];weights=w[ix]
 return [(i,np.c_[pts,np.ones(len(pts))]*weights[:,i:i+1]) for i in range(len(g)) if np.max(weights[:,i])>.005]
body=points((xyz[:,2]>35)&(xyz[:,2]<151)&(w[:,[13,14,15,21,22,23]].sum(1)<.19),4)
hands=[points(w[:,i]>.52,24) for i in [15,23]]
def world(skin,t):
 return sum(v@M[t,i,:3,:].T for i,v in skin)
def sample(t):
 pts=world(body,t)
 m=M[t,0,:3,:3]
 forward=m[:,1];forward[2]=0;forward/=np.linalg.norm(forward)
 rot=np.array([[forward[1],-forward[0],0],forward,[0,0,1.]]).T
 surf=pts@rot
 tree=cKDTree(surf[:,[0,2]])
 ret=[]
 for k in [0,1]:
  h=world(hands[k],t)@rot
  # check the depth range at points in the projected silhouette
  near,ix=tree.query(h[:,[0,2]],k=10,distance_upper_bound=1.2)
  depth=surf[np.minimum(ix,len(pts)-1),1];depth[~np.isfinite(near)]=1000
  diff=h[:,1]-depth.min(1)
  f=diff.max()
  ret.append(max(0,f+.9))
 return ret
res=np.array([sample(i) for i in range(len(M))])
for j in range(2):
 ids=np.where(res[:,j]>0)[0]
 for r in np.split(ids,np.flatnonzero(np.diff(ids)>1)+1):
  if len(r):print('L' if not j else 'R',r[0],r[-1],res[r,j].max().round(1))
np.save(R/'clear.npy',res)
