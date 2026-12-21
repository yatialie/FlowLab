import numpy as np
from pathlib import Path
from scipy.spatial import cKDTree
L=Path("C:/FlowLab/Dance")
a=np.load(L/'RigData.npz')
v=a['verts'];p=a['old'];N=a['groups'].tolist()
w=a['weights']
d,idx=cKDTree(p).query(v,k=4)
s=1/(d+.000035)**2;s/=s.sum(1)[:,None]
W=np.einsum('nki,nk->ni',w[idx],s)
print('mean/max displacement',d[:,0].mean(),d[:,0].max())
x,y,z=v.T;xx=np.abs(x)
def sm(q):
 t=np.clip(q,0,1);return t*t*(3-2*t)
# Keep the central chest attached to the spine while each clavicle is raised.
for side,sign in [('Left',1),('Right',-1)]:
 i=N.index(side+'Shoulder')
 transfer=W[:,i]*(1-sm((sign*x-.065)/.102)*sm((z-1.195)/.114))
 W[:,i]-=transfer;W[:,N.index('Spine')]+=transfer
 i=N.index(side+'UpLeg')
 transfer=W[:,i]*np.maximum(sm((z-.837)/.14),1-sm((sign*x+.01)/.08)) * sm((z-.76)/.07)
 W[:,i]-=transfer;W[:,N.index('Hips')]+=transfer
# Head, face and integrated bun move as one. Soften weight gradients just below the jaw.
mask=sm((z-1.358)/.09)
W*=(1-mask[:,None]);W[:,N.index('Head')]+=mask
d,ii=cKDTree(v).query(v,k=14)
s=np.exp(-.5*(d/.009)**2);s/=s.sum(1)[:,None]
for _ in range(3):
 W=.38*W+.62*np.einsum('nki,nk->ni',W[ii],s)
# Isolate the two legs below the gusset and ease both into the pelvis.
for side,sign in [('Left',1),('Right',-1)]:
 opp='Right' if side=='Left' else 'Left'
 i=N.index(side+'UpLeg');j=N.index(opp+'UpLeg')
 xlocal=sign*(x-.003)
 legal=sm((z-.765)/.068)
 transfer=W[:,j]*(xlocal>0)*(1-legal)
 W[:,j]-=transfer;W[:,i]+=transfer
 arm=N.index(side+'Arm');fore=N.index(side+'ForeArm')
 fac=sm((1.098-z+(xlocal-.256)*.38+.080)/.16)
 span=sm((z-.974)/.045)*sm((1.218-z)/.038)
 total=W[:,fore]+W[:,arm]
 W[:,fore]=(1-span)*W[:,fore]+span*fac*total; W[:,arm]=total-W[:,fore]
span=sm((z-.68)/.078)*sm((.997-z)/.055)
cap=(1-sm((z-.771)/.154))*sm((xx+.004)/.086)
cap=np.maximum(cap,(1-sm((z-.746)/.064))*(1-sm((z-.746)/.064)))
cap=np.maximum(cap,(1-sm((z-.784)/.151))*sm(xx/.093))
ia=N.index('LeftUpLeg');ib=N.index('RightUpLeg');ic=N.index('Hips')
total=W[:,ia]+W[:,ib]+W[:,ic]
mix=sm(((x-.003)/(.014+.045*sm((z-.764)/.073))+1)*.5)
for j,new in [(ia,cap*mix),(ib,cap*(1-mix)),(ic,1-cap)]:
 W[:,j]=W[:,j]*(1-span)+total*span*new
for _ in range(4):
 W=.45*W+.55*np.einsum('nki,nk->ni',W[ii],s)
W[W<.008]=0
W/=np.maximum(W.sum(1,keepdims=True),.000001)
print('weights',W.sum(1).min(),(W>0).sum(1).max())
np.save(L/'bindweights.npy',W.astype('f'))
for side,sign in [('Left',1),('Right',-1)]:
 print(side)
 for zz in (.73,.75,.78,.81,.84,.87,.90):
  pts=v[(W[:,N.index(side+'Hand')]>.5)&(abs(z-zz)<.008)]
  print(zz,len(pts),pts.min(0).round(3),pts.max(0).round(3),pts.mean(0).round(3)) if len(pts) else None

