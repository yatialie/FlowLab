import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot, Slerp
from pathlib import Path
D=Path(__file__).resolve().parents[1]/'Build'
d=np.load(D/'fit.npz')
J=d['J'];W=d['W'];V=d['V'];U=d['dirs'][-1]
center=np.r_[d['C'],0]
orig=J[4]-center;length=np.linalg.norm(U,axis=1)
sel=W[:,14:].sum(1)>.33;pts=V[sel];weights=W[sel,14:]
def unit(v):return v/np.linalg.norm(v,axis=-1,keepdims=True)
def basis(a,s):
 z=unit(np.cross(a,s))
 return np.stack([a,np.cross(z,a),z],axis=2)
rd=unit(U);rest=basis(rd,np.broadcast_to([0.,0.,1.],rd.shape))
def make(q):
 p,t,tw=np.deg2rad(q.reshape(3,3))
 a=np.stack([-np.cos(p)*np.cos(t),np.sin(p)*np.cos(t),np.sin(t)],axis=1)
 s=np.stack([-np.sin(p),-np.cos(p),np.zeros(3)],axis=1)
 side=np.cos(tw[:,None])*s+np.sin(tw[:,None])*np.cross(a,s)
 R=basis(a,side)@rest.transpose(0,2,1)
 return R,np.vstack([orig[0],orig[0]+np.cumsum(a*length[:,None],axis=0)])
def deform(q):
 R,P=make(q)
 v=pts-center
 for j in range(3):v+=weights[:,j,None]*((pts-J[4,j])@R[j].T+P[j]-pts+center)
 return P,v
def normal(angle):
 a=np.deg2rad(angle);return np.array([np.cos(a),np.sin(a),0.])
def solve(alpha,h,base,rgoal=.0,bevel=0,hold=False,display=True):
 n=normal(alpha);u=np.array([-n[1],n[0],0])
 tar=n*(1.96+rgoal)+[0,0,h]
 init=np.array(base,float)
 def obj(q,pr=False):
  P,v=deform(q)
  pad=v[weights[:,2]>.53]
  dist=np.linalg.norm(v[:,:2],axis=1)-1.96
  d=(pad-tar)@n;py=(pad-tar)@u;pz=pad[:,2]-h
  rad=np.hypot(py,pz)
  cap=np.max(np.array([d,rad-.515]),axis=0)
  excess=np.maximum(rad-.6,0)
  tipmus=pad.mean(0);origin=P[2]+.59*(P[3]-P[2])
  want=tar+.74*n
  if pr:print('Q',q.round(2),'\nchain',P.round(2),'tip',tipmus.round(2),'target',want.round(2),'clearance',round(dist.min(),3),round(cap.min(),3),'error',np.round(tipmus-want,2))
  ringgap=np.linalg.norm((pad-[-2.53,.22,2.96]),axis=1)-.82
  D=unit(np.diff(P,axis=0))
  ang=np.degrees(np.arccos((D[:-1]*D[1:]).sum(-1).clip(-1,1)))
  return np.r_[(q-init)*np.array([.015,.018,.018,.018,.02,.022,.067,.027,.017]),np.maximum(ang-[64,50],0)*.063,np.minimum(ang-[8,3],0)*.024,np.minimum(dist-.023,0)*1.8,np.minimum(ringgap,0)*1.5,cap.min()*4,(tipmus-want)*[1.76,1.76,2.3],(origin-want)*.46, np.minimum((d+excess),0)*.85,(P[1]-[-.58,-3.52,5.29])*[.37,.39,.34]]
 a=least_squares(obj,init,max_nfev=150).x
 if display:obj(a,True)
 return a
if __name__=='__main__':
 alpha=-159.;height=6.18
 press=solve(alpha,height,[13,25,67,47,15,-5,16,25,29],.213)
 touch=solve(alpha,height,press,.373)
 cradle=solve(-155,4.67,[13,25,64,44,-2,-17,15,26,38],.0)
 hover=solve(-157,5.25,cradle,.52)
 approach=np.array([-7,-7,16,37,11,5,50,27,23])
 print('open')
 P,v=deform(approach);print(P.round(2))
 np.savez(D/'thumb.npz',n=normal(alpha),h=height,press=press,touch=touch,cradle=cradle,hover=hover,open=approach)
