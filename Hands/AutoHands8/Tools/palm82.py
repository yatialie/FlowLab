"""Suppress extreme angular outliers before fitting to the character mesh.
Use only tracker confidence and temporal proximity. Keep the original measurements."""
from fusion import intervals,norm,project
from joints import basis
from bridge8 import angle
from damping8 import logm,expm,transpose
import json,numpy as np,sys
def project_rotation(q,weight,limit):
 # Project velocities on the tangent space of the two measured wrist rotations.
 z=q.copy()
 if len(z)<2:return z
 for k in range(84):
  step=logm(transpose(z[:-1])@z[1:])
  length=norm(step)
  if length.max(initial=0)<limit+.0005:break
  excess=step*np.clip(1.-limit/length.clip(1.e-6),0.,1.)[:,None]
  mass=(weight[:-1]+weight[1:]).clip(.0001)
  drift=np.zeros((len(q),3),float)
  drift[:-1]+=excess*(weight[:-1]/mass)[:,None]
  drift[1:]-=excess*(weight[1:]/mass)[:,None]
  z=z@expm(.79*drift)
 return z
def palm_guard(d):
 n=len(d['valid']);fps=float(d['fps'])
 if 'actor_xyz' not in d:return []
 y=d['actor_xyz'];b=basis(y);note=[]
 gate=np.deg2rad(min(84.,20.*60./fps))
 err=np.zeros((n,2),'f')
 for h in range(2):
  for i,j in intervals(d['valid'][:,h],d['cuts']):
   if j-i<2:continue
   q=b[i:j,h]*np.array([-1.,1.,1.]if h==0 else [1.,1.,1.])
   before=angle(q[:-1],q[1:])
   if before.max()<gate*1.14:continue
   trust=np.where(d['obs'][i:j,h],d['score'][i:j,h].clip(0,1),0.)
   correction=project_rotation(q,.87-.60*trust,gate)
   dev=angle(q,correction)
   use=(dev>1.e-4)&np.isfinite(dev)
   if not use.any():continue
   ids=np.arange(i,j)[use]
   prev=y[ids,h];rot=(correction[use]@transpose(q[use]))
   proposed=(prev-prev[:,:1])@transpose(rot)+prev[:,:1]
   if not np.isfinite(proposed).all()or proposed[...,2].min()<=.033:continue
   y[ids,h]=proposed
   err[ids,h]=np.degrees(dev[use])
   d['risk'][ids,h]=np.maximum(d['risk'][ids,h],np.clip(err[ids,h]/28.,.0,1.))
   note.append(dict(side=int(h),first=int(ids[0]),end=int(ids[-1]+1),n=int(len(ids)),peakBefore=float(np.degrees(before.max())),peakAfter=float(np.degrees(angle(correction[1:],correction[:-1]).max())),maxTurn=float(err[ids,h].max())))
 d['estimatedWristRotation']=err
 return note
