from pathlib import Path
import numpy as np,math,json
L=Path(__file__).resolve().parents[1];D=L/'Assets'
input0=dict(np.load(D/'template.npz'))
nail=dict(np.load(D/'nails.npz'));skin=dict(np.load(D/'fine.npz'))
# Below the cuff's inner return the hidden forearm cap follows the inner
# sleeve radius. Preserve the wrist silhouette and all exposed skin.
a0=skin['V'].copy()
k=np.clip((-a0[:,1]-2.64)/1.9,0,1)
shrink=1.-.315*k*k*(3.-2.*k)
a0[:,0]*=shrink
a0[:,2]=-.70+(a0[:,2]+.70)*shrink
skin['V']=a0

xflips=np.array([[1.,1.,1.],[-1.,1.,1.]])
def unit(v):return v/np.linalg.norm(v,axis=-1,keepdims=True).clip(1.e-7)
A0=np.vstack((np.zeros((2,3)),input0['J'].reshape(-1,3)))
bone_names=['wrist','forearm']+[f+'0'+str(k) for f in ['Index','Middle','Ring','Little','Thumb'] for k in (1,2,3)]
parents=[1,-1]
for j in range(5):parents.extend([0,2+3*j,3+3*j])
children=np.r_[0,2:17];pairs=np.array(parents)[children]
A=np.vstack([A0,A0[children]])
per_arm=len(A)
bone_names+=['arc_'+bone_names[j] for j in children]
names=[x+'_'+side for side in ['R','L'] for x in bone_names]
par=[-1 if j<0 else int(j+delta) for delta in (0,per_arm) for j in parents+list(pairs)]
rest=np.vstack([A,A*xflips[1]])
def weights(W):
 # Replace most of the direct two-bone mix with an intermediate
 # rotation around the true joint pivot. Rigid nails/cuff are unchanged.
 q=np.pad(W.copy(),((0,0),(0,len(children))))
 for i,(a,b) in enumerate(zip(children,pairs)):
  share=np.minimum(q[:,a],q[:,b])*(.78 if a!=14 else .64)
  q[:,a]-=share;q[:,b]-=share;q[:,17+i]+=share*2
 q[q<.002]=0;q/=q.sum(-1,keepdims=True)
 return q
Wold=skin['W'].copy()
skin['W']=np.load(D/'anatomic.npy') if (D/'anatomic.npy').is_file() else np.load(D/'elastic.npy')
nail['W']=weights(nail['W'])
