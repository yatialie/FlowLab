"""Camera-space joint regression and fixed-anatomy reconstruction utilities. Video only."""
from pathlib import Path
import numpy as np,sys
from scipy.ndimage import gaussian_filter1d,median_filter
from scipy.spatial.transform import Rotation
from joints import basis,map_joints
from fusion import norm,unit,project,intervals,runs
from stages import R
tips=np.arange(4,21,4);mcp=tips-3
def bones(x):
 q=x[...,1:,:].reshape(x.shape[:-2]+(5,4,3))
 return np.concatenate([q[...,:1,:]-x[...,None,:1,:],np.diff(q,axis=-2)],axis=-2)
def rebuild(b,root):
 return np.concatenate([root[...,None,:],(np.cumsum(b,axis=-2)+root[...,None,None,:]).reshape((*b.shape[:-3],20,3))],axis=-2)
def ftrs(t,uv,focal,size):
 B=basis(t)
 q=(t-t[:,:,:1])@B;v=bones(q)
 r=unit(v)
 ang=(r[:,:,:,1:]*r[:,:,:,:-1]).sum(-1)
 ray=unit(t[:,:,0]);view=(ray[...,None,:]@B)[:,:,0]
 # No per-clip subject identifiers. All left hands are reflected in their anatomical frame.
 camera=np.concatenate([view,norm(t[:,:,0])[...,None],t[:,:,0,2,None],norm(ray[...,:2])[...,None]],-1)
 rigid=norm(v);width=norm(q[:,:,5]-q[:,:,17])[...,None]
 # A local orthogonal frame is shared between training and inference.
 # Centered, scale-normalized projected residuals can identify uncertain fingers.
 delta=(uv-project(t,focal,size))*t[:,:,:1,2:]/focal
 delta=np.clip(delta,-.025,.025)
 dp=norm(delta)
 ratios=norm(q[:,:,tips]-q[:,:,[4]])[...,1:]
 features=[q[:,:,1:],r,ang,rigid,width,camera,dp,ratios]
 x=np.concatenate([a.reshape(*t.shape[:2],-1) for a in features],-1)
 return x,B,q
def eval_net(x,weights):
 p=weights
 y=np.clip((x-p['mean'])/p['std'],-3.6,3.6)
 pred=[];nmodels=int(p['count'])
 def silu(z):return z/(1.+np.exp(-np.clip(z,-30,30)))
 for k in range(nmodels):
  a=silu(y@p[f'A{k}']+p[f'a{k}']);z=silu(a@p[f'B{k}']+p[f'b{k}'])
  pred.append(z@p[f'C{k}']+p[f'c{k}'])
 estimates=np.stack(pred,axis=0).reshape(nmodels,len(x),2,20,3)
 correction=estimates.mean(0)*.01+p['base']
 scatter=np.mean(norm(estimates-estimates.mean(0)),0)*.01
 correction=correction*np.minimum(1.,.034/norm(correction).clip(1e-7))[...,None]
 return np.concatenate([np.zeros_like(correction[:,:,:1]),correction],axis=2),scatter
def prediction(data,weights):
 t=data['xyz'];uv=data['uv'];f=float(data['focal']);sz=data['size']
 x,B,q=ftrs(t,uv,f,sz);delta,spread=eval_net(x,weights)
 d=delta@B.transpose(0,1,3,2)
 # Minimize the change to all observed distal landmarks, especially the two pinch digits.
 centre=np.average(d[:,:,tips],axis=2,weights=[2.,2.,1.,.8,.72])
 y=t+d-centre[:,:,None]
 return y,spread
def diagnostic(t):
 seg=bones(t);l=norm(seg)
 ang=np.degrees(np.arccos((unit(seg[...,1:,:])*unit(seg[...,:-1,:])).sum(-1).clip(-1,1)))
 return l,ang
def temporal_project(x,valid,cuts,fps,weight=1.,fix=True):
 """Represent one fixed length per bone. Fit directions without stretching under occlusion."""
 b=bones(x);rot=unit(b);lens=norm(b)
 for s in (0,1):
  # Estimate a time-invariant bone length per shot instead of fitting one per frame.
  for l,r in intervals(valid[:,s],cuts):
   lengths=lens[l:r,s];mean=np.median(lengths,axis=0)
   if r-l>=8:mean=np.median(np.clip(lengths,np.quantile(lengths,.12,axis=0),np.quantile(lengths,.88,axis=0)),0)
   adj=np.clip(mean/lengths.clip(1e-6),.7,1.4)
   b[l:r,s]*=(1.+(adj[...,None]-1.)*weight)
 return rebuild(b,x[:,:,0])
