import numpy as np, json
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot
from pathlib import Path
L=Path(__file__).resolve().parents[1];D=L/'Build'
d=np.load(D/'slice.npz')
V=d['V'];J=d['J'].reshape(5,3,3);W=d['W'];W=W/W.sum(1)[:,None]
r=1.96
g=W.argmax(1)
tips=np.array([V[g==4+3*i].mean(0) for i in range(5)])
def unit(v):return v/np.linalg.norm(v)
tips=J[:,2]+np.array([unit(t-J[i,2])*k for i,(t,k) in enumerate(zip(tips,[1.83,1.80,1.84,1.54,2.2]))])
bounds=np.concatenate((J,tips[:,None]),axis=1)
dirs=np.diff(bounds,axis=1);lens=np.linalg.norm(dirs,axis=2)
print('tips',tips,'length',lens)
def aa(v):return np.array(v)*np.pi/180
def rel(a):return Rot.from_rotvec(aa(a)).as_matrix()
def zz(t):return rel([0,0,t])
def xx(t):return rel([t,0,0])
def yy(t):return rel([0,t,0])
def calc(i,a):
 if i!=4:
  b=np.arctan2(-dirs[i,:,0],dirs[i,:,1])
  Z=Rot.from_rotvec(np.c_[np.zeros((3,2)),b]).as_matrix()
  R=Rot.from_euler('xz',np.stack([a[3:6],np.degrees(b)+a[:3]],1),degrees=True).as_matrix()@Z.transpose(0,2,1)
 else:R=Rot.from_rotvec(aa(a.reshape(-1,3))).as_matrix()
 P=np.vstack((J[i,0],J[i,0]+np.cumsum((R@dirs[i,:,:,None])[:,:,0],axis=0)))
 return P,R
def deform(i,subset,a):
 P,R=calc(i,a)
 v=V[subset];wt=W[subset,2+3*i:5+3*i]
 U=v.copy()
 for j in range(3):
  U+=wt[:,j,None]*((v-J[i,j])@R[j].T+P[j]-v)
 return U,P
palm=V[(g==0)&(W[:,0]>.55)&(V[:,1]>2.5)]
def cost(c):
 d=np.linalg.norm(palm[:,:2]-c,axis=1)-r
 return np.r_[(c-[-3.8,6.05])*.4,np.minimum(d+.02,0)*2,d.min()*4]
C=np.array([-3.77,5.8])
print('center',C)
data=[];pairs=[]
for i in range(4):
 mask=(g>=2+i*3)&(g<5+i*3);vec=g[mask]
 q=np.array([[41,90,129,-2,-3,-3],[40,80,120,0,1,4],[43,77,108,7,10,14],[37,70,92,16,20,18]][i],float)
 def objective(a,trace=False):
  v,P=deform(i,mask,a)
  d=np.linalg.norm(v[:,:2]-C,axis=1)-r
  sep=[np.min(d[vec==k]) for k in range(2+3*i,5+3*i)]
  if trace:print(i,'joints',np.round(P-[*C,0],2),'proximity',np.round(sep,3),'angles',a.round(2))
  return np.r_[(a-q)*[.017,.013,.015,.021,.018,.016],np.minimum(np.diff(a[:3])-[12,8],0)*.085,np.maximum(np.diff(a[:3])-[66,60],0)*.065,np.minimum(d-.015,0)*1.2,np.array(sep)*[.7,1.8,6],(P[1:,2]-[2.98,.98,-1.03,-2.8][i])*[1.4,1.1,1.25]]
 a=least_squares(objective,q,max_nfev=135).x
 objective(a,True)
 data.append(a);pairs.append(deform(i,mask,a)[0])
mask=g>=14
# Thumb closes on the sprung rubber switch, located on the camera side.
alpha=np.deg2rad(-127)
normal=np.array([np.cos(alpha),np.sin(alpha),0])
B=np.array([*C,5.65])+normal*r
q0=np.array([22.,-8.,22.,32.,-20.,45.,27.,-37.,38.])
def thumb(q0,h):
 def obj(a,trace=False):
  v,P=deform(4,mask,a);pad=v[g[mask]==16]
  d=np.linalg.norm(v[:,:2]-C,axis=1)-r
  z=(pad-B)@normal;rr=np.linalg.norm(pad-B-z[:,None]*normal,axis=1)
  gap=z+np.maximum(0,rr-.53)
  tgt=B+normal*(h+.685)
  if trace:print('thumb',P-[*C,0],'pad',pad.mean(0)-[*C,0],'dist',d.min(),gap.min(),a)
  return np.r_[(P[1]-[*C,0]-[.75,-2.95,5.75])*.45,(P[2]-[*C,0]-[-1.35,-2.75,5.9])*.2,(a-q0)*.027, np.minimum(d-.02,0)*.86,(pad.mean(0)-tgt)*[1.2,1.6,1.9],(gap.min()-h)*3.,np.minimum(gap-h,0),np.diff(a.reshape(3,3),axis=0).ravel()*.014]
 a=least_squares(obj,q0,max_nfev=110).x;obj(a,True);return a
press=thumb(q0,.17);rest=thumb(press,.68)
fingers=np.array(data)
np.savez(D/'fit.npz',C=C,r=r,rest=rest,press=press,fingers=fingers,J=J,V=V,W=W,n=normal,B=B,dirs=dirs)

