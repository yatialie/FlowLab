# Stabilize the right index's centre of pressure during the free part of the extraction.
# Use only the last two joints and small rotations about their actual origins.
from surface_lib import *
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot
from scipy.ndimage import gaussian_filter1d as gf
import sys
data=dict(np.load(D/'sixth.npz'));P=data['P'];Q=data['Q']
sel=np.flatnonzero((g==4)&(np.arange(len(g))<ns));k=list(sel).index(5913)
marker=np.array([11.045,9.281,-.091])
center=np.array([11.067,9.223])
start=116
deltas=np.zeros((181,6))
for i in range(start,181):
 ep=input0['objects'][i,2];R=input0['framesQ'][i,2]
 x=(skinned(data,i,0)[sel]-ep)@R
 prox,distal=(P[i,0,[3,4]]-ep)@R
 f=w[sel,4:5]
 def transform(q):
  t,z=Rot.from_rotvec(q.reshape(2,3)).as_matrix()
  xx=x+((x-distal)@(z-np.eye(3)).T)*f
  return (xx-prox)@t.T+prox
 def error(q):
  xx=transform(q)
  e=np.maximum(0.,xx[:,1]-9.38)
  d=np.hypot(e,np.maximum(0.,-xx[:,2]-.026))
  wt=np.exp(-((d-d.min())/.039)**2)
  loc=(wt@xx[:,:2])/wt.sum()
  return np.r_[(loc-center)*[1.6,1.25],(xx[k]-marker)*[.65,.65,.96],(d.min()-.050)*1.68,q*[.84,1.2,.73,.58,.6,.74],np.minimum(d-.039,0)*2.6]
 z=least_squares(error,np.zeros(6),bounds=(-.056,.056),ftol=1.e-5,max_nfev=21).x
 t=np.clip((i-start)/7.,0,1)
 deltas[i]=z*t*t*(3.-2.*t)
deltas=gf(deltas,1.26,axis=0)
print('Max correction, degrees',np.rad2deg(abs(deltas).max(0)))
for i in range(start,181):
 R=input0['framesQ'][i,2]
 for idx,q in ((4,deltas[i,3:]),(3,deltas[i,:3])):
  r=R@Rot.from_rotvec(q).as_matrix()@R.T
  anchor=P[i,0,idx].copy()
  P[i,0,idx:5]=anchor+(P[i,0,idx:5]-anchor)@r.T; Q[i,0,idx:5]=r@Q[i,0,idx:5]
  data['J'][i,0,0,idx-2:]=anchor+(data['J'][i,0,0,idx-2:]-anchor)@r.T
 data['kps'][i,0,1:5]=data['J'][i,0,0]
v=data['kps']@input0['C'].T
data['pixel']=v[...,:2]*[1,-1]*input0['foc']/(input0['dist']-v[...,2:])+input0['princip']
data['err']=np.linalg.norm(data['pixel']-data['observed'],axis=-1)
np.savez(D/'final.npz',**data)
print('frame error',np.percentile(data['err'][:180],[50,95,100]))