"""Differentiable retarget of a single 30 Hz performance. Centimetres.
Each hand has an independent palm, 15 phalanges, rest-frame motion and forearm.
This solver has no rigid key or flashlight pose, or previous animation times.
"""
from pathlib import Path
import os,sys,time
sys.path.insert(0,'C:/FlowLab/FlowHMR/runtime/environments/cu121/site-packages')
import numpy as np,torch,math
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation as Rot
from scipy.interpolate import PchipInterpolator
torch.set_num_threads(4)
torch.backends.cuda.matmul.allow_tf32=False
torch.backends.cudnn.allow_tf32=False
device=os.environ.get('PAPER_DEV','cuda' if torch.cuda.is_available() else 'cpu')
print('Solve on',device,flush=True)
L=Path(__file__).resolve().parents[1];D=L/'Build'
a=dict(np.load(D/'cal.npz'))
np.set_printoptions(precision=3,suppress=True)
S=float(a['S']);F=a['F'];N=len(F)
def ease(l,r,t=F):
 k=np.clip((t-l)/(r-l),0,1)
 return k*k*(3-2*k)
def gate(l,r,st,en):return ease(l,r)*(1.-ease(st,en))
def keys(rows):return PchipInterpolator(np.array(rows)[:,0],np.asarray(rows)[:,1:],axis=0)(F)
def to(x):return torch.as_tensor(x,device=device,dtype=torch.float32)
def index(x):return torch.as_tensor(x,device=device,dtype=torch.long)
def npv(x):return x.detach().cpu().numpy()
def length(x):return torch.linalg.vector_norm(x,dim=-1)
def unit(v):return v/length(v).clamp_min(1e-7)[...,None]
def cross(x,y):return torch.cross(x,y,dim=-1)
def frame(theta,elev,twist):
 # x dorsal, y along finger, z across. Twist is measured around the longitudinal axis.
 s,c=torch.sin(theta),torch.cos(theta);sv,cv=torch.sin(elev),torch.cos(elev)
 x=torch.stack([c,s,s*0],-1)
 y=torch.stack([-s*cv,c*cv,sv],-1)
 xp=x*torch.cos(twist)[...,None]+cross(y,x)*torch.sin(twist)[...,None]
 return torch.stack([xp,y,cross(xp,y)],-1)
def shift(q):
 # smooth orthogonalized small rotations via unit quaternion
 v=.5*q;u=1./(1+(v*v).sum(-1,keepdim=True))
 x,y,z=v.unbind(-1)
 m=torch.stack((x*0,-z,y,z,x*0,-x,-y,x,x*0),-1).reshape(*q.shape[:-1],3,3)
 return eye+2*u[...,None]*(m+m@m)
eye=to(np.eye(3))
reflect=to(np.stack((np.eye(3),np.diag([-1.,1.,1.]))))
J=to(a['J']);E=to(a['E'])
angles0=to(a['angles0']);H0=to(a['H0']);T0=to(a['T0'])
rests=to(a['rest'])
B0=frame(rests[...,0],rests[...,1],rests[...,0]*0.)
targets=to(a['uv'])
cc=to(a['C']);p=to(a['p']);q=to(a['q']);fl=to(a['flex'])
pr=to(a['princip']);focal=float(a['foc']);dist=float(a['dist'])
# Lateral twist at the thumb switches from nail up on the mat to finger opposition.
# Positive Y rotation in canonical space. Different approach for each hand.
tw0=np.zeros((N,2,5,3))
tw0[:,0,4,:]=keys([[0,8,15,13],[24,7,9,5],[52,-2,-11,-19],[73,-11,-20,-29],[121,-7,-17,-28],[150,-8,-22,-29],[180,-9,-17,-30]])
tw0[:,1,4,:]=keys([[0,4,4,9],[17,7,11,9],[56,9,11,8],[78,4,-3,-9],[94,-9,-20,-26],[104,-12,-26,-36],[180,-12,-24,-34]])
tw0=to(np.radians(tw0))
# Angular source re-bias. Small departures from the raw FAH hand accommodate the new proportions.
Tscale=to([1.12,1.13,1.65]);Ascale=to([.15,.135]);Rscale=to([.088,.094,.082])
A=to(np.vstack((np.zeros((2,3)),a['J'].reshape(-1,3))))
ones=to([1.,-1.])
def project(x):
 h=x@cc.T
 return h[...,:2]*ones*focal/(dist-h[...,2:])+pr
def forward(u):
 n=u.shape[0];xyz=T0+u[...,:3]*Tscale
 wrist=shift(Rscale*u[...,3:6])@H0
 base=wrist@reflect
 angles=angles0+u[...,6:36].reshape(n,2,5,3,2)*Ascale
 twist=tw0+u[...,36:51].reshape(n,2,5,3)*.155
 local=frame(angles[...,0],angles[...,1],twist)@B0.transpose(-1,-2)
 orient=base[:,:,None,None]@local
 rays=(orient@E[...,None])[...,0]
 start=xyz[:,:,None]+J[:,0]@base.transpose(-1,-2)
 joint=torch.cat((start[:,:,:,None],start[:,:,:,None]+rays.cumsum(-2)),3)
 # The forearm twist follows the captured hand to avoid a seam in the carpal fold.
 # Ensure the cuff clears the desk even when a finger presses the surface.
 elbow=to([[[27.,-35.,10.5],[-24.,-38.,10.5]]])
 aim=unit(xyz-elbow)
 direction=unit(.17*wrist[...,1]+.83*aim)
 cap=unit(torch.stack((direction[...,0],direction[...,1],torch.minimum(direction[...,2],((xyz[...,2]-4.19)/9.4).clamp(-.32,.32))),-1))
 z=unit(cross(wrist[...,0],cap))
 fore=torch.stack([cross(cap,z),cap,z],-1)
 b=torch.cat((xyz[:,:,None].expand(-1,-1,2,-1),joint[:,:,:,:3].reshape(n,2,15,3)),2)
 Q=torch.cat([base[:,:,None],(fore@reflect)[:,:,None],orient.reshape(n,2,15,3,3)],2)
 m=b-(Q@A[...,None])[...,0]
 return xyz,wrist,joint,angles,twist,b,Q,m
def paper(points):
 return (points-p[:,None,None,:])@q[:,None]
def bend(h):
 x=h[...,0]/S;y=h[...,1]/S
 b1,b2,b3=fl[:,None,None,:].unbind(-1)
 return 4*b1*x*(1-x)+4*b2*y*(1-y)+b3*x*y
def relative(points):
 h=paper(points)
 v=h[...,2]-bend(h)
 edge=torch.maximum(-h[...,0],torch.maximum(-h[...,1],(h[...,0]+h[...,1]-S)*.70710678))
 return h,v,edge
def surfaceData():
 src=dict(np.load(D/'fine.npz'));nail=dict(np.load(D/'nails.npz'))
 return np.vstack((src['V'],nail['V'])),np.vstack((src['W'],nail['W'])),len(src['V'])
v,w,nskin=surfaceData()
g=w.argmax(1);hor=(np.arange(len(g))>=nskin)
def projector(ids):
 # Equivalent to linear blend skinning, augmented with a 1 for translations
 x=np.c_[v[ids],np.ones(len(ids))]
 return to((w[ids,:,None]*x[:,None]).reshape(len(ids),-1))
def deform(basis,Q,m):
 mats=torch.cat([Q,m[...,None]],-1).transpose(-1,-2).reshape(N,2,-1,3)
 return basis@mats
# One 3D tracking sequence per anatomical hand. Bone order in FAH is thumb first.
def joints_order(x):
 return torch.cat((x[:,:,0:1],x[:,:,5:21],x[:,:,1:5]),2)
observed=joints_order(targets)
def export(u,name):
 with torch.no_grad():
  xyz,H,joint,ang,twist,b,Q,m=forward(u)
  kps=torch.cat([xyz[:,:,None],joint.reshape(N,2,20,3)],2)
  qj=Q@reflect[:,None]
  assert (torch.linalg.det(qj)-1).abs().max()<.002
  err=length(project(kps)-observed)
  out=dict(u=npv(u),xyz=npv(xyz),H=npv(H),J= npv(joint),kps=npv(kps),ang=npv(ang),twist=npv(twist),P=npv(b),Q=npv(qj),err=npv(err),observed=npv(observed),pixel=npv(project(kps)))
  np.savez(D/(name+'.npz'),**out)
  print(name,'px err',np.round(np.percentile(out['err'],[25,50,90,95,100]),2),'palm',np.round(np.median(out['err'][:,:,0],0),1),flush=True)
def initial():
 return torch.zeros((N,2,51),dtype=torch.float32,device=device)
if __name__=='__main__':
 export(initial(),'direct')
