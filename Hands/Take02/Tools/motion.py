import numpy as np,json,math
from scipy.spatial.transform import Rotation as Rot
from scipy.interpolate import PchipInterpolator, CubicSpline
from pathlib import Path
L=Path(__file__).resolve().parents[1];D=L/'Build'
d=np.load(D/'fit.npz')
globals().update(dict(d))
def R(v):return Rot.from_rotvec(np.deg2rad(v)).as_matrix()
def x(t):return R([t,0,0])
def y(t):return R([0,t,0])
def z(t):return R([0,0,t])
def unit(a):return a/np.linalg.norm(a)
def ease(t,a,b):
 f=np.clip((t-a)/(b-a),0,1)
 return f*f*f*(10+f*(6*f-15))
def curve(keys,mono=True):
 a=np.array(keys)
 return (PchipInterpolator if mono else CubicSpline)(a[:,0],a[:,1:])
import thumb
grab=np.load(D/'thumb.npz')
n=grab['n'];B=np.array([*C,float(grab['h'])])+n*1.96
K=curve([
 [0,3.9,3,16.4,0,0,33],
 [1.32,3.9,3,16.4,0,0,33],
 [1.49,4.25,2.35,17.15,1.3,-2.6,34],
 [1.91,7,-2.15,24.85,17,-23,39],
 [2.27,5.48,-4.08,26.8,12.7,-16,39],
 [2.65,4.96,-4.24,26.12,11.6,-18.1,37],
 [2.88,4.9,-4.1,26.5,13.9,-18.8,35.2],
 [2.99,5.21,-3.65,26.21,15.63,-19,35.25],
 [3.13,5.36,-3.48,26.43,16.,-19,36.],
 [3.48,7.3,-1.1,25.1,41,-29,66],
 [3.99,11.,1.46,25.7,77.,-37.,95],
 [4.34,10.7,1.82,25.52,76.,-32.,95.5],
 [4.85,10.2,.93,25.18,80.,-6.,88],
 [5.34,9.7,1.32,24.52,74.4,16.,86.6],
 [5.87,9.44,1.15,24.93,75.6,11.5,87.3],
 [6.24,8.91,.84,25.70,77.3,-7.2,84.],
 [6.68,5.31,-2.38,26.95,47.6,-21.,61.],
 [7.16,1.29,-3.23,25.5,12.,-13.1,25.7],
 [7.45,.2,-3.1,24.94,11.7,-12.7,23],
 [7.67,-.52,-3.,24.51,12.2,-13,22.3],
 [7.83,-1.19,-3.18,24.9,13.92,-13.1,21.4],
 [8.19,-3.39,-2.73,26.67,20.,-8.7,10.3],
 [8.69,-5.92,-1.11,27.,25.21,8.,6],
 [9.06,-6.33,.07,25.83,23.,10.,5.5],
 [9.5,-4.52,2.19,19.97,9.9,5.39,6.7],
 [9.76,-3.6,3.1,16.91,3.1,.9,7.1],
 [9.86,-3.5,3.3,16.4,0.,0.,7],
 [12,-3.5,3.3,16.4,0,0,7]])
# Camera is carried independently. Small head lead at acquisition, then delayed response to the beam.
look=curve([
 [0,-.4,-55,48, .7,4,14.8,61.3,0],
 [.68,1.1,-52,46,2.8,4,15.,61.3,-1.05],
 [1.32,2,-51.8,44.5,3.3,3.2,15.15,61.3,-1.2],
 [1.9,1.34,-52.4,43.,3.82,1.,23.,61.3,-.6],
 [2.52,.4,-51.9,41.2,3.16,0,26.67,61.3,.2],
 [3.21,-.3,-51.7,41.4,2.1,0.,27.,61.3,.14],
 [3.86,-2.2,-52,41.3,-1.63,25.,35.,61.3,.94],
 [4.34,-2.81,-52.2,41.5,-1.82,24.,35.4,61.3,1.1],
 [5.24,.6,-52,41.7,5.05,25.,35.4,61.3,-.4],
 [6.,1.4,-52,41.5,5.35,25.3,35.35,61.3,-.74],
 [6.54,.8,-52,41.,2.,13.4,31.8,61.3,-.16],
 [7.27,.5,-51.88,40,0,0,24,61.3,1.2],
 [7.77,-1,-52,40.,-1.6,1,24.7,61.3,1.45],
 [8.76,-2,-53,40,-3.,0,24.68,61.3,.43],
 [9.83,-2.1,-53.4,45,-2.48,3.6,14.7,61.3,.84],
 [10.52,-1.45,-53.8,46.2,-2.35,3.6,14.8,61.3,.55],
 [12,0,-55,48,-.94,4,14.8,61.3,0]])
def close(t,side,i):
 if side==1:
  return ease(t,[.82,.78,.81,.86,.89][i],[1.19,1.14,1.196,1.24,1.22][i])*(1-ease(t,[7.741,7.73,7.68,7.66,7.85][i],[8.075,8.05,8.01,7.985,8.17][i]))
 return ease(t,[7.12,7.065,7.05,7.08,7.14][i],[7.565,7.515,7.498,7.49,7.55][i])*(1-ease(t,[10.119,10.095,10.04,10.01,10.19][i],[10.485,10.47,10.423,10.393,10.55][i]))
def pose(t,s,T,G):
 m=np.diag([s,1,1])
 hh=G@z(0 if s==1 else -37)
 h0=T+G@[0,0,0 if s==1 else -11.2]
 if s==1:
  far=1-ease(t,.14,1.17)+ease(t,8.04,8.96)
  reach=1-ease(t,.26,1.04)+ease(t,8.03,8.64)
  p=ease(t,2.32,2.84)*(1-ease(t,6.58,7.27))
  act=ease(t,2.83,2.97)*(1-ease(t,3.08,3.265))
 else:
  far=1-ease(t,6.28,7.35)+ease(t,10.25,11.17)
  reach=1-ease(t,6.56,7.23)+ease(t,10.315,10.99)
  p=0.;act=0.
 phase=far**1.30
 home=np.array([s*39,-43.,9.])
 base=h0+hh@m@np.array([-C[0],-C[1],0])
 Wp=base*(1-phase)+home*phase+np.array([s*8.2*reach*(1-phase),2.5*math.sin(np.pi*far),4.2*math.sin(np.pi*far)])
 # clearance for the thumb web until the grip is fully established
 space=1-ease(t,.79,1.19)+ease(t,7.822,8.17) if s==1 else 1-ease(t,6.99,7.495)+ease(t,10.18,10.548)
 Wp+=hh@m@[2.15*space*(1-phase)+4*math.sin(np.pi*far)**2*(1 if s<0 else .25),0,0]
 H=hh@m@z(-12*reach)@y(-47*far)@x(-9*far)@m
 homeq=z(27*s)@y(-49*s)@x(-5)
 se=Rot.from_matrix(homeq@H.T).as_rotvec()
 H=Rot.from_rotvec(se*ease(far,.19,.90)).as_matrix()@H
 outer=unit(np.array([s*(28.+8*phase),-39.,(3.8 if s==1 else 12.)+5*phase+(7.2*ease(t,8.54,9.75)*(1-ease(t,10.35,11.15)) if s==-1 else 0)])-Wp)
 k=.66-.16*ease(t,3.49,4.1)*(1-ease(t,6.13,6.71)) if s==1 else .61
 fromaxis=-H[:,1]
 ax=unit(np.cross(fromaxis,outer))
 theta=np.arccos(np.clip(outer@fromaxis,-1,1))
 angle=np.deg2rad(39)*np.tanh(k*theta/np.deg2rad(39))
 fore=Rot.from_rotvec(ax*angle).as_matrix()@H
 Q=[H,fore];P=[Wp,Wp]
 for i in range(5):
  c=close(t,s,i)
  if i<4:
   half=ease(far,.16,.92)
   a=fingers[i]*c+(1-c)*np.array([-13+1.4*i+13*half,-15.+2*i+24*half,-13+3*i+30*half,2.-i,2.,1.])
   # Delay closing the end segment slightly. Add relaxed distal curl during release.
   a[1:3]-=np.array([3.9,7.4])*np.sin(c*np.pi)
   b=np.arctan2(-dirs[i,:,0],dirs[i,:,1])
   Z=Rot.from_rotvec(np.c_[np.zeros((3,2)),b]).as_matrix()
   mat=Rot.from_euler('xz',np.stack([a[3:6],np.degrees(b)+a[:3]],1),degrees=True).as_matrix()@Z.transpose(0,2,1)
   pts=np.vstack((J[i,0],J[i,0]+np.cumsum((mat@dirs[i,:,:,None])[:,:,0],axis=0)))
  else:
   thumbTouch=grab['touch']*(1-act)+grab['press']*act
   hold=grab['cradle']*(1-p)+thumbTouch*p
   allow=ease(far,.08,.8)
   qopen=np.array([-12.,-6.,37.,57.,-4.,-11.,2.,26.,25.])*(1-allow)+np.array([23,12,34,47,24,4,52,35,32])*allow
   a=hold*c+qopen*(1-c)
   if s==1:
    a[0]-=(6.55*np.sin(np.pi*p)+p*(1.84-1.02*act))*c
   mat,pts=thumb.make(a);pts+=np.r_[C,0]
  P.extend(Wp+pts[:3]@(H@m).T);Q.extend((H@m)@mat@m)
 return np.array(P),np.array(Q)
def kin(t):
 a=K(t)
 # independent arm and head sway during free swing
 w=ease(t,1.5,2.04)*(1-ease(t,9.38,9.83))
 a+=w*np.array([.076*math.sin(5*t+1),.065*math.sin(9*t),.112*math.sin(6.2*t),.26*math.sin(t*7.1),.35*math.sin(4.34*t),.28*math.sin(5.2*t)])
 G=y(a[4])@x(-a[3])@z(a[5])
 T=a[:3]
 click=ease(t,2.83,2.97)*(1-ease(t,3.08,3.265))
 p=[T,T+G@(B-[*C,0]+n*(.29-.125*click))]
 q=[G,G]
 for side in (1,-1):
  A,H=pose(t,side,T,G);p.extend(A);q.extend(H)
 cam=look(t)
 cam[:3]+=[.16*math.sin(2.4*t),.09*math.sin(3.1*t),.13*math.sin(t*2.8)]
 cam[3:6]+=[.12*math.sin(2.4*t),0,.11*math.cos(t*3.5)]
 return np.array(p),np.array(q),cam
P,Q,cams=map(np.array,zip(*[kin(f/60.) for f in range(721)]))
A=np.vstack((np.zeros((2,3)),np.zeros((2,3)),J.reshape(-1,3),np.zeros((2,3)),J.reshape(-1,3)*[-1,1,1]))
def skinner(v,side,f):
 start=2 if side==1 else 19
 q=Q[f,start:start+17];p=P[f,start:start+17];a=A[start:start+17]
 mat=(W@q.reshape(17,9)).reshape(-1,3,3)
 x=(mat@(v*[side,1,1])[:,:,None])[:,:,0]+W@(p-(q@a[:,:,None])[:,:,0])
 local=(x-P[f,0])@Q[f,0]
 return local,mat@np.diag([side,1,1])
# Compress the thenar pad in rest space to the grip diameter.
V0=V.copy()
for sid,frame in [(1,66),(-1,443),(1,102),(1,180),(-1,462),(1,180),(-1,462),(1,160)]:
 u,mat=skinner(V,sid,frame)
 rad=np.linalg.norm(u[:,:2],axis=1)
 delta=np.maximum(1.985-rad,0.)
 corr=(np.swapaxes(mat,1,2)@Q[frame,0]@np.c_[u[:,:2]/rad[:,None]*delta[:,None],np.zeros(len(V))][:,:,None])[:,:,0]
 V+=corr*(.57+.43*(W[:,2:14].sum(1)<.56))[:,None]
print('pad correction',np.linalg.norm(V-V0,axis=1).max())
def audit():
 for side in (1,-1):
  gaps=[]
  for f in range(0,721,3):
   u,mat=skinner(V,side,f)
   r=np.linalg.norm(u[:,:2],axis=1)
   dist=np.maximum(np.maximum(-16.4-u[:,2],u[:,2]-7.2),r-1.96)
   gaps.append(dist.min()*10)
   if dist.min()<-.09 and f%3==0:print(f,'group: ',W[dist.argmin()].argmax(),np.round(dist.min(),2),u[dist.argmin()].round(2))
  print('gap mm',side,np.argmin(gaps)*3,min(gaps))
audit()
np.savez(D/'motion.npz',V=V,W=W,A=A,P=P,Q=Q,cams=cams,J=J,n=n,B=B,C=C,dirs=dirs)
(D/'camera.json').write_text(json.dumps(np.hstack([cams,P[:,0],Q[:,:,0,:][:,0]*0,Q[:,0,:,2]]).tolist()))


(D/'status.json').write_text(json.dumps((P[:,0]+Q[:,0]@np.array([*list(n[:2]*1.976),4.29])).tolist()))
for i in (2,19):
 print('wrist',i,np.degrees(np.arccos((Q[:,i,:,1]*Q[:,i+1,:,1]).sum(-1).clip(-1,1))).max())
 print('bone range mm',np.ptp(np.linalg.norm(np.diff(P[:,i+14:i+17],axis=1),axis=-1)*10,axis=0))

