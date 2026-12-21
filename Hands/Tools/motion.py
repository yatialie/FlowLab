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
lamp=curve([
 [0,  2,3,16.4,0,0,22],
 [1.65,2,3,16.4,0,0,22],
 [1.92,2.7,2.1,18,1,-3,24],
 [2.65,6,-4.5,26.3,22,-23,24],
 [3.08,5.3,-5.8,26,17,-23,24],
 [3.48,4.9,-5.4,25.5,20,-22,23],
 [3.64,5.2,-5.3,25.1,22,-19,22],
 [4.36,9,0,24.6,63,-21,81],
 [4.96,10,2,24.3,76,-6,91],
 [5.62,8,.6,25.4,71,9,87],
 [6.30,4.4,-3,26.2,43,-12,54],
 [6.98,1,-4,26.7,16,-15,16],
 [7.52,.2,-3,26.3,13,-13,16],
 [7.86,-.35,-2.9,25.6,11,-15,18],
 [8.46,-3,-3.4,26.9,18,5,-10],
 [8.93,-5,-1.8,26,26,10,-16],
 [9.54,-4,1.2,18.1,10,4,-12],
 [9.88,-3,2,16.4,0,0,-11],
 [12,-3,2,16.4,0,0,-11]])
# lens position, viewing direction target, FOV and roll
look=curve([
 [0,-1,-51,48, 1,4,14.3,60,0],
 [.8,0,-50,46,2,4,14.2,60,-1],
 [1.8,2,-49,44,2.9,3,15.7,60,-1.1],
 [2.85,1,-49,39,2.8,-2,26.7,58,-1.8],
 [3.65,0,-48,38,3,-2,27.1,58,-1.3],
 [4.63,-1,-49,40,0,27,34.,66,1.5],
 [5.6,.5,-49,39,7,28,34,64,1],
 [6.8,1,-49,40,1,0,25,64,0],
 [7.62,1,-49,40,0,-1,24.9,64,.4],
 [8.7,0,-50,40,-3,0,24.3,62,1.2],
 [9.98,-2,-51,44,-3,2,15.4,61,.65],
 [12,-2,-52,47,-2,4,14.2,58,0]],False)
def close(t,side,i):
 if side==1:
  return ease(t,.99+.058*i,1.51+.045*i)*(1-ease(t,7.72-.045*i,8.24-.03*i))
 return ease(t,6.85+.046*i,7.32+.045*i)*(1-ease(t,10.09-.028*i,10.56-.039*i))
def pose(t,s,T,G):
 m=np.diag([s,1,1])
 hh=G@z(0 if s==1 else -35)
 h0=T+G@[0,0,0 if s==1 else -10.73]
 if s==1:
  far=1-ease(t,.10,1.39)+ease(t,7.89,9.17)
  reach=1-ease(t,.36,1.28)+ease(t,7.89,8.76)
  p=ease(t,2.91,3.57)*(1-ease(t,3.67,3.94))
  act=ease(t,3.38,3.58)*(1-ease(t,3.69,3.83))
 else:
  far=1-ease(t,5.71,7.21)+ease(t,10.16,11.62)
  reach=1-ease(t,6.12,7.16)+ease(t,10.23,11.15)
  p=.86;act=0.
 phase=far**1.35
 # keep detached wrists out of frame while actor is inactive
 home=np.array([s*34,-40.,10.])
 base=h0+hh@m@np.array([-C[0],-C[1],0])
 Wp=base*(1-phase)+home*phase+np.array([s*9*reach*(1-phase),(1.3 if s==1 and t>7 else 4.3)*math.sin(np.pi*far),6.8*math.sin(np.pi*far)])
 H=hh@m@z(-16*reach)@y(-31*far)@x(-12*far)@m
 # Orient wrist entry with a curved elbow trajectory
 outer=unit(np.array([s*(32.+4*phase),-41.,8.+6*phase+(9.5*ease(t,8.54,9.75)*(1-ease(t,10.35,11.15)) if s==-1 else 0)])-Wp)
 k=.55-.11*ease(t,3.93,4.6)*(1-ease(t,5.50,6.35)) if s==1 else .65
 arm=unit(k*outer+(1-k)*(-H[:,1]))
 fromaxis=-H[:,1];ax=np.cross(fromaxis,arm)
 fore=Rot.from_rotvec(unit(ax)*np.arccos(np.clip(arm@fromaxis,-1,1))).as_matrix()@H
 Q=[H,fore];P=[Wp,Wp]
 for i in range(5):
  c=close(t,s,i)
  if i<4:
   a=fingers[i]*c+(1-c)*np.array([-9.+6*i+16*far,-10.+6*i+25*far,-8+6*i+38*far,5.-2*i,2.,1.])
   b=np.arctan2(-dirs[i,:,0],dirs[i,:,1])
   Z=Rot.from_rotvec(np.c_[np.zeros((3,2)),b]).as_matrix()
   mat=Rot.from_euler('xz',np.stack([a[3:6],np.degrees(b)+a[:3]],1),degrees=True).as_matrix()@Z.transpose(0,2,1)
  else:
   openq=np.array([66.,16.,-14.,31.,-22.,32.,18.,-29.,25.])*(1-.72*far**3)
   a=(rest*(1-p)+press*p)*c+openq*(1-c)
   mat=Rot.from_rotvec(np.deg2rad(a.reshape(-1,3))).as_matrix()
  pts=np.vstack((J[i,0],J[i,0]+np.cumsum((mat@dirs[i,:,:,None])[:,:,0],axis=0)))
  if i==4:
   def frame(a,b):
    d=unit(a);e=unit(np.cross(b,d));return np.array([d,e,np.cross(d,e)]).T
   tween=1-c
   height=(.29-.125*act if s==1 else .035)+.76
   ext=.95*(1-p)*(1-.91*ease(t,3.56,3.81)*(1-ease(t,5.89,6.74))) if s==1 else 0.
   h=5.65 if s==1 else 4.66
   r=1.96+height+ext
   end=n*r+[0,0,h]+np.array([1.33,-2.54,.68])*tween+np.array([.49,-.12,-1.43])*ext
   pip=np.array([-.90+.42*ext,-r-.05,h+.06-1.01*ext])+[.41,-1.48,.69]*np.array(tween)
   base=np.array([1.14,-3.17-.38*ext,h-1.12-.58*ext])+[.25,-1.15,.19]*np.array(tween)
   if s==-1:base[2]+=.82
   pts[1]=base+[*C,0]
   pts[2]=pip+[*C,0]
   pts[3]=pts[2]+unit((end-pip)*(1-tween)+np.array([-.97,.19,.26])*tween)*2.22
   opening=ease(far,.04,.68)
   spread=np.array([J[i,0],[-2.95,2.74,5.41],[-4.49,4.04,6.39],[-6.13,5.43,6.86]])
   pts=pts*(1-opening)+spread*opening
   for j in range(3):
    face=([.3,-.81,.45] if j==0 else ([-.32,-.86,.47] if j==1 else [-.46,-.76,.42]))
    mat[j]=frame(pts[j+1]-pts[j],face)@frame(dirs[i,j],[0,0,1]).T
  P.extend(Wp+pts[:3]@(H@m).T);Q.extend((H@m)@mat@m)
 return np.array(P),np.array(Q)
def kin(t):
 a=lamp(t)
 G=y(a[4])@x(-a[3])@z(a[5])
 T=a[:3]
 click=ease(t,3.38,3.56)*(1-ease(t,3.66,3.84))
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
for sid,frame in [(1,160),(1,214),(-1,456),(1,214),(-1,456),(1,77),(-1,426),(-1,456),(1,155),(1,282)]:
 u,mat=skinner(V,sid,frame)
 rad=np.linalg.norm(u[:,:2],axis=1)
 delta=np.maximum(1.985-rad,0.)
 corr=(np.swapaxes(mat,1,2)@Q[frame,0]@np.c_[u[:,:2]/rad[:,None]*delta[:,None],np.zeros(len(V))][:,:,None])[:,:,0]
 V+=corr
print('pad correction',np.linalg.norm(V-V0,axis=1).max())
def audit():
 for side in (1,-1):
  gaps=[]
  for f in range(0,721,3):
   u,mat=skinner(V,side,f)
   r=np.linalg.norm(u[:,:2],axis=1)
   dist=np.maximum(np.maximum(-16.4-u[:,2],u[:,2]-7.2),r-1.96)
   gaps.append(dist.min()*10)
   if dist.min()<-.11 and f%6==0:print(f,'group: ',W[dist.argmin()].argmax(),np.round(dist.min(),2),u[dist.argmin()].round(2))
  print('gap mm',side,np.argmax(np.array(gaps)<-.11),min(gaps))
audit()
np.savez(D/'motion.npz',V=V,W=W,A=A,P=P,Q=Q,cams=cams,J=J,n=n,B=B,C=C,dirs=dirs)
(D/'camera.json').write_text(json.dumps(np.hstack([cams,P[:,0],Q[:,:,0,:][:,0]*0,Q[:,0,:,2]]).tolist()))

