from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d,maximum_filter1d
D=Path(__file__).resolve().parents[1]/'Build'
dat=dict(np.load(D/'base.npz'));globals().update(dat)
a=np.load(D/'fine.npz')
def ease(t,a,b):
 k=np.clip((t-a)/(b-a),0,1);return k*k*(3-2*k)
t=np.arange(len(P))/60
poseoff=B-[*C,0]
def skinned(k,ids,shift,V0,W0,rest):
 m=Q[k,ids];v=P[k,ids]
 u=((W0@m.reshape(len(m),9)).reshape(-1,3,3)@V0[:,:,None])[:,:,0]+W0@(v-(m@rest[:,:,None])[:,:,0])
 return (u-P[k,0])@Q[k,0]
def sd(x,fr,trace=False):
 r=np.linalg.norm(x[:,:2],axis=1)
 z=x[:,2];d=np.maximum.reduce([r-1.963,-16.40-z,z-7.45])
 for l,h,rad in [(-16.4,-14.38,2.015),(7.44,8.25,2.095),(8.25,13.47,3.4),(-7.,-6.19,1.99),(3.52,3.9,1.99)]:
  d=np.minimum(d,np.maximum.reduce([r-rad,l-z,z-h]))
 ax=(x-poseoff)@n;rad=np.linalg.norm(x-poseoff-ax[:,None]*n,axis=1)
 height=((P[fr,1]-P[fr,0])@Q[fr,0]-poseoff)@n
 for radius,h in [(.982,.08),(.864,.145),(.69,height+.05)]:
  d=np.minimum(d,np.maximum.reduce([rad-radius,-.31-ax,ax-h]))
 return d
def rotation(axis,angle):return Rotation.from_rotvec(axis*angle).as_matrix()
def move(i,base,group,rot):
 c=P[i,base].copy();P[i,group]=c+(P[i,group]-c)@rot.T;Q[i,group]=rot@Q[i,group]
for side,start,lo,hi,carry,end in [(1,2,41,505,1.22,7.76),(-1,19,411,651,7.56,10.03)]:
 V0=a['v']*[side,1,1];W0=a['w'];dom=W0.argmax(1);rest=A[start:start+17]
 # Fine variations in load from first contact through transfer, with progressive proximal-to-distal release.
 for j in range(5):
  base=start+2+j*3;group=slice(base,base+3)
  subset=(dom>=2+j*3)&(dom<5+j*3)
  ww=W0[subset]; vv=V0[subset]
  for i in range(lo,hi+1):
   c=t[i]
   f=ease(c,carry-.25,carry+.12)*(1-ease(c,end-.15,end+.12))
   pulse=(.4*np.sin(3.1*c+1.14*j)+.36*np.sin(5.6*c-.4*j)+.6*np.exp(-((c-2.97)/.16)**2)-.46*np.exp(-((c-7.72)/.14)**2))*f
   if j<4:
    move(i,base,group,rotation(Q[i,start,:,1],.012*pulse*side))
    move(i,base+1,slice(base+1,base+3),rotation(Q[i,start,:,2],.013*(pulse-.38)*side))
  off=np.zeros(len(P));axes=np.zeros((len(P),3));minpre=[]
  for i in range(lo,hi+1):
   def calc():
    return skinned(i,slice(start,start+17),None,vv,ww,rest)
   x=calc();d=sd(x,i)
   ix=np.argmin(d);minpre.append(d[ix])
   direction=(n if j==4 and side==1 else np.r_[x[ix,:2],0])
   direction=Q[i,0]@direction;direction/=np.linalg.norm(direction)
   a1=np.cross(P[i,0]+Q[i,0]@x[ix]-P[i,base],direction)
   axes[i]=a1/np.linalg.norm(a1)
   target=.016 if j!=4 else .023
   if d[ix]<target:
    p=P[i,group].copy();r=Q[i,group].copy();ang=0
    for _ in range(13):
     ang+=min(.026,(target-d.min())/4.15)
     P[i,group]=p;Q[i,group]=r
     move(i,base,group,rotation(axes[i],ang))
     d=sd(calc(),i)
     if d.min()>target-.0005:break
    P[i,group]=p;Q[i,group]=r
    off[i]=min(.135,ang)
  raw=axes*off[:,None];q=gaussian_filter1d(raw,1.22,axis=0)
  # A second projection retains clearance during rapid release.
  after=[]
  for i in range(lo,hi+1):
   tmp=P[i,group].copy();r=Q[i,group].copy()
   move(i,base,group,Rotation.from_rotvec(q[i]).as_matrix())
   d=sd(skinned(i,slice(start,start+17),None,vv,ww,rest),i)
   if d.min()<.008 and off[i]>0:
    P[i,group]=tmp;Q[i,group]=r
    move(i,base,group,Rotation.from_rotvec(raw[i]).as_matrix())
    d=sd(skinned(i,slice(start,start+17),None,vv,ww,rest),i)
   after.append(d.min())
  print(side,j,'pre/post mm',round(min(minpre)*10,3),round(min(after)*10,3),'max deg',np.rad2deg(max(off)).round(3))
# Local pressure relief where the thenar surface meets the decorative barrel rings.
for i in [85,163,474,451]:
 start=2
 u=skinned(i,slice(start,start+17),None,V,W,A[start:start+17])
 region=np.exp(-((u[:,0]-1.96)/.72)**2-((u[:,1]+.25)/.96)**2-((u[:,2]-3.72)/.86)**2)
 V[:,0]+=.027*region*W[:,0]
for frame in [155,415]:
 u=skinned(frame,slice(2,19),None,V,W,A[2:19])
 region=np.exp(-((u[:,0]-1.81)/.88)**2-((u[:,1]+.83)/.94)**2-((u[:,2]-2.46)/1.05)**2)
 V[:,0]+=.072*region*np.sqrt(W[:,0])
np.savez(D/'motion.npz',**dat)

