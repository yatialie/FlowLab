from pathlib import Path
import numpy as np,cv2,json
from scipy.spatial.transform import Rotation as Rot
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d as smooth
from scipy.optimize import least_squares
from tissue import refine
L=Path(__file__).resolve().parents[1];D=L/'Build'
V,W,J,E=[np.load(D/'fit.npz')[k] for k in ('V','W','J','dirs')]
V,W=refine(D,V,W)
d=dict(np.load(D/'tracks.npz'));F=d['frames'];u=d['uv'];cal=np.load(D/'follow.npz');obs=cal['track'];correct=cal['cameras']
def ramp(x,a,b):
 r=np.clip((x-a)/(b-a),0,1)
 return r*r*(3-2*r)
def curve(a):return PchipInterpolator(np.array(a)[:,0],np.array(a)[:,1:],extrapolate=False)(F)
def unit(x):return x/np.linalg.norm(x,axis=-1,keepdims=True).clip(1e-6)
def matrix(x):return Rot.from_euler('x',x,degrees=True).as_matrix()
def realign(pts):
 v=pts.reshape((len(pts),-1,2))
 inv=np.linalg.inv(correct)
 vv=(v@inv[:,:2,:2].transpose(0,2,1))+inv[:,None,:2,2]
 return vv.reshape(pts.shape)
S=14.0
foc=1395.9;dist=90.;tilt=16.;principal=np.array([640.,466.])
C=matrix(-tilt)
obs=realign(obs)
# The right corner is occluded for most of the lift. The upper and lower
# limits below correct affine extrapolation against visible paper edges.
obs+=curve([[422,0,0,0,0,0,0],[501,0,0,0,0,0,0],[512,-1,2,0,6,3,8],[519,16,5,-3,0,12,11],[541,17,4,-3,0,8,9],[557,4,1,-3,0,0,1],[579,-1,2,-5,4,-1,-1],[591,0,4,-6,5,3,-8],[602,3,8,-15,4,9,-10]]).reshape(-1,3,2)
obs[:79]=[611.,576.],[833.,606.],[646.,368.]
obs=smooth(obs,1.05,axis=0)
def image(p): 
 q=p@C.T
 return q[...,:2]*foc*np.array([1,-1])/(dist-q[...,2:])+principal
def back(uv,z):
 x,y=((uv-principal)*[1,-1]/foc).T
 d=(dist*C[2,2]-z)/(C[2,2]-C[1,2]*y)
 return np.stack([x*d,y*d,dist-d],axis=-1)@C
# z is estimated in centimetres, not measured. Keep the low corner down on the
# mat while the outer lip becomes accessible to curled fingertips.
z=curve([[422,.062,.062,.062],[502,.062,.062,.062],[507,.062,.14,.064],[512,.062,1.08,.10],[518,.062,2.7,.21],[532,.062,3.21,.29],[538,.068,3.47,.32],[544,.55,3.72,.88],[552,2.96,4.22,3.29],[562,3.61,4.81,4.34],[574,3.77,4.65,4.35],[584,4.39,4.42,5.85],[590,5.22,4.05,6.77],[596,6.64,3.28,7.85],[602,8.24,3.09,8.88]])
def basis(a):
 x,y,w,z0,z1,z2=a
 u=(z1-z0)/S;v=(z2-z0)/S
 l=np.sqrt(1-u*u);ss=-u*v/l;m=np.sqrt(1-v*v-ss*ss)
 p=np.array([[l,ss,0.],[0.,m,0.],[u,v,1.]])
 p[:,2]=np.cross(p[:,0],p[:,1])
 H=Rot.from_euler('z',w).as_matrix()@p
 return np.array([x,y,z0]),H
ref=np.array([[0.,0.,0.],[S,0,0],[0,S,0]])
sol=[]
for i in range(len(F)):
 def loss(x):
  t,H=basis(x)
  pos=ref@H.T+t
  return np.r_[((image(pos)-obs[i])*np.array([[1,1],[.33,.3] if 505<=F[i]<590 else [.80,.80],[1,1]])).ravel(),(x[3:]-z[i])*(np.array([1500.,3.5,9.]) if 505<F[i]<540 else np.array([4.,3.5,3.5]) if F[i]>=540 else np.array([400.,400.,400.]))]
 init=np.r_[back(obs[[i],0],z[i,0])[0,:2],-.17,z[i]]
 a=least_squares(loss,init,max_nfev=25,bounds=([-8,-12,-2,.062,.062,.062],[3,1,.5,13,12,13])).x
 sol.append(a)
sol=smooth(np.array(sol),1.25,axis=0)
# Curl responds to compression between the lower edge and the opposing fingers.
flex=curve([[422,.025,.035,-.08],[495,.025,.035,-.08],[506,.12,.02,-.08],[513,.40,.12,-.66],[521,.54,.16,-1.28],[534,.57,.22,-1.46],[544,.56,.31,-1.24],[557,.42,.27,-.88],[572,.39,.26,-.83],[586,.36,.32,-1.14],[596,.23,.21,-.83],[602,.21,.18,-.65]])
p,q=map(np.array,zip(*[basis(v) for v in sol]))
p[:,2]+=.017
# Camera target is unwarped using background motion, not the source hand locations.
uv=realign(u)
hs=matrix(tilt)@d['H']
for j in (0,1):

 # compensate yaw drift separately
 phi=np.arctan2(correct[:,1,0],correct[:,0,0])
 hs[:,j]=matrix(tilt)@Rot.from_euler('z',phi).as_matrix()@d['H'][:,j]
loc=d['local'][:,:,1:].reshape(len(F),2,5,4,3)[:,:,[1,2,3,4,0]]
def angles(v):
 return np.stack([np.arctan2(-v[...,0],v[...,1]),np.arcsin(unit(v)[...,2].clip(-1,1))],-1)
angles0=angles(np.diff(loc,axis=3));rest=angles(E)
angles0[...,0]=np.unwrap(angles0[...,0],axis=0)
print('spread',np.degrees(angles0[...,0].min()),np.degrees(angles0[...,0].max()))
# radial side of thumb, nail twist is independent of flexion
z0=curve([[422,3.6,3.3],[482,3.8,3.32],[496,4.55,3.4],[509,4.87,3.26],[524,5.42,3.3],[536,5.67,3.75],[546,5.8,4.63],[557,6.2,4.41],[573,6.42,4.45],[587,6.37,4.96],[602,6.4,5.4]])
W0=np.stack([back(uv[:,j,0],z0[:,j]) for j in [0,1]],1)
print('fit',np.sqrt(np.mean((image(ref@q.transpose(0,2,1)+p[:,None])-obs)**2)))
for i in [10,32,68,91,96,111,120,130,140,150,164,175,180]:
 print(F[i],np.round(sol[i],2).tolist(), W0[i].round(2).tolist(), (image(ref@q[i].T+p[i])-obs[i]).round().tolist())
 rot=[np.eye(3),np.diag([-1,1,1])]
 for j in [0,1]:
  point=W0[i,j]+(loc[i,j,:,-1]@rot[j]@hs[i,j].T)
  aim=(point-p[i])@q[i];print('RL'[j],aim.round(1).tolist())
np.savez(D/'cal.npz',V=V,W=W,J=J,E=E,angles0=angles0,rest=rest,F=F,C=C,foc=foc,dist=dist,princip=principal,H0=hs,T0=W0,uv=uv,contact=d['contacts'],S=S,obs=obs,p=p,q=q,flex=flex,sol=sol)
