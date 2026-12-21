from letter import *
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d as filt,median_filter
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot
from tissue import refine
import cv2
raw=np.load(D/'tracks.npz');F=raw['frames'];N=len(F)
tr=np.load(D/'track.npz')
def ramp(a,b):
 r=((F-a)/(b-a)).clip(0,1)
 return r*r*(3-2*r)
def curve(ar):
 x=np.array(ar);return PchipInterpolator(x[:,0],x[:,1:],axis=0)(F)
def smooth(u,s):
 return filt(median_filter(u,size=(3,)+(1,)*(u.ndim-1),mode='nearest'),s,axis=0,mode='nearest')
def unit(v):return v/np.linalg.norm(v,axis=-1,keepdims=True).clip(1e-8)
def perp(u):return np.stack((u[...,1],-u[...,0]),-1)
dist=168.;foc=dist*28.15;princip=np.array([745.,578.]);C=np.eye(3)
def xy(p):return p[...,:2]*[1,-1]*foc/(dist-p[...,2:])+princip
def pix(u,z):
 u=(u-princip)*[1,-1]/foc
 return np.r_[u*(dist-z),z]
def intersect(u,p,q):
 v=np.r_[(u-princip)*[1,-1]/foc,-1.]
 o=np.array([0.,0.,dist]);point=o+v*((p-o)@q[:,2])/(v@q[:,2])
 return (point-p)@q
s=smooth(tr['shell'],.96);c=smooth(tr['card'],1.08)
# On the desk the bottom-left corner is the pivot. Once picked up, left-side
# grasp and foreshortening constrain tilt. Heights require a single-view prior.
height=curve([[0,.052],[70,.052],[76,.067],[80,.785],[84,2.52],[89,4.27],[96,4.95],[108,4.65],[123,4.74],[144,4.96],[160,5.27],[180,5.92]]).ravel()
slope=curve([[0,0,0],[47,0,0],[60,1.6,1.4],[70,7.,5.2],[78,14.,10.1],[85,24.1,14.9],[91,26.,14.9],[101,26.1,9.8],[111,30.3,12.8],[123,32.8,12.5],[140,37.4,15.3],[160,39.7,16.5],[180,42.3,18.1]])
slit=np.deg2rad(curve([[0,.34],[31,.35],[41,1.73],[53,5.95],[63,8.18],[78,8.74],[98,8.18],[115,8.14],[123,8.6],[136,7.21],[149,4.23],[156,3.7],[166,.92],[180,.53]]).ravel())
corners=np.array([[0,0,0],[W,0,0],[0,H,0]])
fit=[]
for i in range(N):
 a,b,r=s[i];da=b-a
 yaw=np.rad2deg(np.arctan2(-da[1],da[0]))
 pos=pix(a,height[i])
 def err(x):
  roll,pitch,theta=x
  q=rotations(*np.deg2rad([pitch,-roll,theta]))
  proj=xy(corners@q.T+pos)
  return np.r_[(proj[1]-b)*.6,(proj[2]-r)*[.62,.73],(pitch-slope[i,0])*(23 if i<56 else 1.95),(roll-slope[i,1])*(28 if i<56 else 1.8)]
 init=[slope[i,1]+.01,slope[i,0]+.01,yaw]
 sol=least_squares(err,init,bounds=([0,0,-55],[28,49,29]),max_nfev=22).x
 fit.append(sol)
fit=filt(np.array(fit),1.15,axis=0);fit[:,:2]*=ramp(42,63)[:,None]
E=np.array([pix(a[0],z) for a,z in zip(s,height)])
EQ=np.array([rotations(*np.deg2rad([pit,-roll,yaw])) for roll,pit,yaw in fit])
FP=E+TOP*EQ[:,:,2];FQ=EQ@Rot.from_euler('x',slit).as_matrix()
# Project the observed upper edge into sleeve coordinates and solve its insertion
# depth. When the insert is withdrawn, continue fitting it on its own plane.
local=[];sol=[]
for i in range(N):
 p=E[i]+BASE*EQ[i,:,2];q=FQ[i]
 pl,pr=map(lambda z:intersect(z,p,q),c[i])
 ang=float(np.rad2deg(np.arctan2(*(pr-pl)[[1,0]])))
 local.append([*pl[:2],ang])
local=np.array(local)
for i in range(N):
 a,b,t=local[i]
 t=np.clip(t,-1.2,1.6) if i<121 else float(np.interp(i,[121,129,138,145,151,156,180],[1.15,-.65,-2.65,-5.4,-8.45,-8.6,-13.]))
 t=np.radians(t);sn=np.sin(t);cs=np.cos(t)
 # bottom left of the insert, relative to the front pocket.
 v0=b-CH*cs
 if i<=123:v0=np.clip(v0,1.15,1.95)
 if i>123:
  v0=np.interp(i,[124,126,129,134,138,142,146,150,152,154,157,161,180],[1.91,2.24,2.91,4.74,6.48,8.25,10.,11.94,12.98,13.8,15.05,17.,25.])
 u0=a+CH*sn
 up=max(0,min(CH,(H-v0)/cs))
 u0=np.clip(u0,.228+max(0,sn)*up,W-.228-CW*cs+min(0,sn)*min(CH,max(0,(H-v0-CW*sn)/cs)))
 sol.append([u0,v0,t])
sol=filt(np.asarray(sol),1.03,axis=0)
# Calibrated free card. Top and bottom remain separated from the open flap.
free=curve([[0,15.8,10.,6.],[130,15.8,10.,6.],[148,17.6,20.,8.],[155,18.1,20.,10.],[162,19.6,17.,9.],[170,20.3,14.,7.],[180,20.,16.,5.]])
Cp=[];Cq=[]
blend=ramp(152,164)
for i in range(N):
 sx,sy,ang=sol[i]
 pp=E[i]+BASE*EQ[i,:,2]+FQ[i]@[sx,sy,0.]
 qq=FQ[i]@rotations(0,0,ang)
 z,pit,roll=free[i]
 z=np.interp(i,[0,148,152,156,161,166,172,180],[16.,20.2,20.8,21.35,21.88,22.41,22.91,23.62])
 a,b=c[i];dir0=b-a;ray=np.arctan2(-dir0[1],dir0[0])
 q=rotations(*np.deg2rad([pit,-roll]),ray)
 w=blend[i]
 Q=Rot.from_rotvec(w*Rot.from_matrix(q@qq.T).as_rotvec()).as_matrix()@qq
 c3=pp+qq[:,1]*CH
 pt=pix(a,(1.-w)*c3[2]+w*z)
 target=pt-Q[:,1]*CH
 p=pp*(1-w)+target*w
 # Ensure complete withdrawal above the raised pocket rim during transition.
 if i>=152:
  pc=corners@Q.T+p
  # keep the card off the open flap after egress
  normal=(pc-E[i])@EQ[i]
  clearance=max(0.,(.165-np.min(normal[:2,2]))/EQ[i,2,2])
  p[2]+=clearance*(1-ramp(161,174)[i])
 Cp.append(p);Cq.append(Q)
Cp=np.asarray(Cp);Cq=np.asarray(Cq)
# Smooth only in free space after exit. 
Cp+=(filt(Cp,1.45,axis=0)-Cp)*ramp(152,158)[:,None]

# Keep the body and insert exactly parallel in the sleeve; allow an independent
# descent of the open flap behind the removed letter.
objects=np.stack([E,FP,Cp],axis=1)
framesQ=np.stack([EQ,FQ,Cq],axis=1)
# Hand template is kept from Take04. No earlier hand pose or object motion is loaded.
a=np.load(D/'fit.npz');V,W0,J,dirs=[a[k] for k in ('V','W','J','dirs')]
V,W0=refine(D,V,W0)
loc=raw['local'][:,:,1:].reshape(N,2,5,4,3)[:,:,[1,2,3,4,0]]
def angles(v):return np.stack([np.arctan2(-v[...,0],v[...,1]),np.arcsin(unit(v)[...,2].clip(-1,1))],-1)
ang0=angles(np.diff(loc,axis=3));rest=angles(dirs);ang0[...,0]=np.unwrap(ang0[...,0],axis=0)
uv=raw['uv']
depth=curve([[0,3.87,3.43],[18,5.7,3.45],[37,5.4,3.4],[61,6.02,3.55],[74,6.68,3.6],[84,9.45,4.4],[92,10.71,5.62],[105,11.5,5.6],[125,11.23,5.8],[138,12.29,6.06],[151,14.1,6.33],[167,15.5,6.37],[180,16.45,7.]])
T0=np.array([[pix(x,z) for x,z in zip(k[:,0],u)] for k,u in zip(uv,depth)])
np.savez(D/'cal.npz',V=V,W=W0,J=J,E=dirs,angles0=ang0,rest=rest,F=F,C=C,foc=foc,dist=dist,princip=princip,H0=raw['H'],T0=T0,uv=uv,contact=raw['contacts'],S=W,obs=s,observed_card=c,p=E,q=EQ,flex=np.zeros((N,3)),objects=objects,framesQ=framesQ,slot=sol)
print('theta limits',np.round(np.rad2deg(ang0[...,0]).min(),2),np.round(np.rad2deg(ang0[...,0]).max(),2))
for i in [0,41,59,70,78,82,88,94,105,116,124,130,135,140,144,149,153,157,161,165,172,180]:
 pts=np.array([[0,0,0],[CW,0,0],[0,CH,0],[CW,CH,0]])@Cq[i].T+Cp[i]
 a=(pts-FP[i])@FQ[i]
 print(i,'body',np.round(fit[i],1),'slot',sol[i,:2].round(2),'depth',np.round(a[:2,[1,2]],2).tolist(),'res px',np.linalg.norm(xy(pts[2])-c[i,0]).round(1),'card',Cp[i].round(1))
