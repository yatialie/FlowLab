"""Map marker conventions to the fixed character without observing any target pose.
The empirical hand and fixed character have different wrist and MCP anchors."""
from skeleton import *
from pathlib import Path
from scipy.ndimage import gaussian_filter1d as gf
from scipy.spatial.transform import Rotation as Rot
import json
def features(t,uv,fx,size):
 # Use only detector geometry. No time, subject, camera settings or labels encoded as IDs.
 K=np.asarray(fx)
 if not K.ndim:K=np.full(len(t),K)
 B=basis(t);q=(t-t[:,:,:1])@B;v=bones(q);r=unit(v)
 ang=(r[:,:,:,1:]*r[:,:,:,:-1]).sum(-1)
 ray=unit(t[:,:,0]);view=(ray[...,None,:]@B)[:,:,0]
 # Dimensionless projective discrepancy.
 u=(uv-size*.5)/K[:,None,None,None]
 vp=(u-t[...,:2]/t[...,2:].clip(.03))*t[:,:,:1,2:]
 residual=np.concatenate([vp,np.zeros_like(vp[:,:,:,:1])],-1)@B
 radii=norm(q[:,:,4::4]-q[:,:,[4]])[...,1:]
 spread=norm(q[:,:,1::4]-np.roll(q[:,:,1::4],1,axis=2))
 slopes=norm(q[:,:,4::4]-q[:,:,1::4])
 x=np.concatenate([x.reshape(*t.shape[:2],-1) for x in (q[:,:,1:],r,ang,norm(v),view,radii,spread,slopes,residual.clip(-.035,.035),norm(vp).clip(0,.05))],-1)
 return x,q,B
def forward(feat,q,model):
 a=model
 z=((feat-a['mean'])/a['sd']).clip(-3.6,3.6)
 outputs=[]
 def swish(x):return x/(1.+np.exp(-x.clip(-26,26)))
 for i in range(int(a['count'])):
  v=z
  for j in range(3):
   v=v@a[f'w{i}_{j}']+a[f'b{i}_{j}']
   if j<2:v=swish(v)
  outputs.append(v)
 data=np.stack(outputs).reshape(len(outputs),*feat.shape[:2],20,3)
 disp=np.mean(data,0)*.01+a['anchor']
 unc=np.mean(norm((data-data.mean(0))*.01),axis=0)
 disp*=np.minimum(1.,.054/norm(disp).clip(1.e-7))[...,None]
 return np.concatenate([np.zeros_like(q[:,:,:1]),q[:,:,1:]+disp],2),unc
def reciprocal(d,raw,model,ev,passes,current,scatter):
 # Bidirectional information in the frame of the actual character. At the edges of
 # an occlusion favour the time direction with the longer reliable history.
 fx=d['focal'];sz=d['size'];fps=float(d['fps'])
 novelty=ev['novelty']if ev is not None else np.zeros_like(d['score'])
 values=[]
 for direction,key in [(1,'ahead'),(-1,'return')]:
  x=passes[key+'_xyz'];uv=passes[key+'_uv'];conf=np.nan_to_num(passes[key+'_score'])
  feat,q,B=features(x,uv,fx,sz)
  coords,std=forward(feat,q,model)
  pred=coords@B.swapaxes(-1,-2)
  residual=norm(pred-current).mean(-1);screen=norm(uv-raw['uv']).mean(-1)
  dist=norm(x.mean(2)-raw['xyz'].mean(2))
  agree=np.isfinite(pred).all((-1,-2))&np.isfinite(residual)&(residual<.055)&(screen<.062*sz[0])&(dist<.16)&d['obs']
  match=conf*np.clip(1.35-std.mean(-1)*60.,.18,1.)
  quality=np.where(agree,match,0.);history=np.zeros_like(quality)
  memory=np.exp(-1./(.105*fps))
  s0=np.zeros(2)
  for i in (range(len(x)) if direction==1 else range(len(x)-1,-1,-1)):
   if (direction==1 and d['cuts'][i])or(direction<0 and i+1<len(x) and d['cuts'][i+1]):s0[:]=0
   history[i]=s0
   s0=s0*memory+(1.-memory)*quality[i]*np.clip(1.-1.35*novelty[i],0.,1.)
  merit=quality**1.45*(.18+history)**1.48
  values.append((np.nan_to_num(pred),np.nan_to_num(uv),merit))
 a,b=values
 denom=(a[2]+b[2]).clip(.0001)
 alpha=np.where((a[2]>.0)&(b[2]>.0),b[2]/denom,0.)
 dx=norm(a[0]-b[0]).mean(-1)
 alpha*=np.clip(1.25-dx*7.,.48,1.)
 choose=.085+.915*np.clip((a[2]+b[2])*7.,0,1.)
 active=(alpha*choose)[...,None,None]
 stable=current+active*(b[0]-current)
 # Blend only valid hypotheses. Never rotate a missing hand into the opposite side.
 return stable,scatter,alpha
def armature(d,raw,model,strength=.95,ev=None,passes=None):
 d=dict(d)
 t=raw['xyz'];uv=raw['uv'];fv=d['focal'];sz=d['size']
 X,Q,B=features(t,uv,fv,sz);out,spread=forward(X,Q,model)
 pred=out@B.swapaxes(-1,-2)
 if passes is not None and 'ahead_xyz' in passes:
  pred,spread,alpha=reciprocal(d,raw,model,ev,passes,pred,spread)
  d['reverse_weight']=alpha
 # Correct the calibrated target relative to its palm center. Keep the source measurement for evaluation.
 y=d['xyz'].copy();valid=d['valid'];obs=d['obs'];idx=np.array([5,9,13,17]);fps=float(d['fps'])
 base=y-y[:,:,:1]
 ratio=np.linalg.norm(base[:,:,idx],axis=-1)
 expected=norm(np.load(R/'Assets/template.npz')['J'][:4,0])*.01
 scale=np.clip(np.nanmedian(expected/ratio[valid].clip(.025,.15)),.74,1.20) if valid.any() else 1.
 f=obs&raw['obs']&np.isfinite(pred).all((-1,-2))
 f&=norm(np.nanmean(np.where(np.isfinite(t),t,0.),2)-np.nanmean(np.where(np.isfinite(y),y,0.),2))<.144
 weight=strength*np.clip(1.22-spread.mean(-1)*40.,.26,1.)
 weight*=.72+.28*np.clip(d['score']/.72,0,1)
 weight=np.where(f,weight,0.)
 # Relative wrist coordinates for IK. Use temporal derivatives rather than fitting palm directions independently.
 candidate=np.where(f[...,None,None],pred,base*scale)
 baseline=base*scale;clean=baseline.copy()
 basis0=basis(y)
 novelty=np.maximum(ev['novelty']*.85,ev['palm']*.65) if ev is not None else np.zeros_like(obs,float)
 from continuity import weighted_fit
 from scipy.ndimage import median_filter
 for h in [0,1]:
  for a,b in intervals(valid[:,h],d['cuts']):
   index=np.s_[a:b,h];support=weight[index].copy()
   if support.sum()<.10:continue
   delta=(candidate[index]-baseline[index])@basis0[index]
   # Network innovations apply with a short, stable support window.
   if b-a>=3:
    q=np.clip(d['confidence'][index].mean(-1),.09,.8)
    alpha=support*q*np.clip(1.-1.45*novelty[index],.03,1.)
    second=norm(np.diff(delta,n=2,axis=0)).mean(-1)
    alpha[1:-1]*=np.maximum(.035,1/(1+(second/.013)**3))
    delta=weighted_fit(delta,alpha[:,None,None].clip(.002),.12*(fps/30.)**3)
    sigma=max(.57,.041*fps)
    confidence=gf(alpha,sigma,mode='nearest')
    average=gf(support*alpha,sigma,mode='nearest')/confidence.clip(1.e-6)
    support=np.maximum(support,average*np.clip(confidence/.025,0.,1.))
    delta*=np.minimum(1.,.050/norm(delta).clip(1.e-8))[...,None]
   delta=delta@basis0[index].swapaxes(-1,-2)
   clean[index]=baseline[index]+delta*support[:,None,None]
 # The reference wrist can change with marker conventions, so keep the same projected hand centre.
 bias=(clean-baseline)[:,:,[5,9,13,17,4,8,12,16,20]].mean(2)
 actor=y[:,:,:1]+(clean-bias[:,:,None])/scale
 actor[~valid]=np.nan
 d['actor_xyz']=actor;d['model_trust']=weight;d['actor_scale']=scale
 return d