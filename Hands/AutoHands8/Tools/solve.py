"""Contact-independent, fixed-length hand retargeter. Camera coordinates in cm.
Optimizes only tracking evidence, anatomical limits, motion continuity and skin separation.
"""
import time,os,sys
from pathlib import Path
from fusion import *
from joints import basis
from volumes import pairs as volumes
from surface import input0,parents,children,pairs,A0,xflips
from scipy.spatial.transform import Rotation as Rot
from scipy.ndimage import gaussian_filter1d as gf
sys.path.insert(0,str(R.parents[1]/'FlowHMR/runtime/environments/cu121/site-packages'))
import torch
torch.set_num_threads(4)
dev=os.environ.get('AUTO_DEVICE','cuda' if torch.cuda.is_available() else 'cpu')
torch.backends.cuda.matmul.allow_tf32=False
def ft(a):return torch.as_tensor(np.ascontiguousarray(a),dtype=torch.float32,device=dev)
def ix(a):return torch.as_tensor(np.ascontiguousarray(a),dtype=torch.long,device=dev)
def arr(a):return a.detach().cpu().numpy()
def mag(v):return torch.linalg.vector_norm(v,dim=-1)
def normed(v):return v/mag(v).clamp_min(1.e-7)[...,None]
def cross(a,b):return torch.cross(a,b,dim=-1)
def frame(theta,elev,roll):
 s,c=torch.sin(theta),torch.cos(theta);sh,ch=torch.sin(elev),torch.cos(elev)
 x=torch.stack([c,s,s*0],-1)
 y=torch.stack([-s*ch,c*ch,sh],-1)
 z=cross(x,y);xp=x*torch.cos(roll)[...,None]-z*torch.sin(roll)[...,None]
 return torch.stack((xp,y,cross(xp,y)),-1)
def small(q):
 u=.5*q;x,y,z=u.unbind(-1)
 m=torch.stack((x*0,-z,y,z,x*0,-x,-y,x,x*0),-1).reshape(*q.shape[:-1],3,3)
 return I+2.*(m+m@m)/(1+(u*u).sum(-1,keepdim=True))[...,None]
I=ft(np.eye(3))
reflect=ft(np.stack([np.eye(3),np.diag([-1.,1.,1.])]))
rest=ft(input0['rest']);J=ft(input0['J'][:,0]);E=ft(input0['E'])
B0=frame(rest[...,0],rest[...,1],rest[...,0]*0.)
order=np.r_[0,5:21,1:5]
inverse_order=np.argsort(order)
s_id,centers,radius,digit,rank,ia,ib=volumes()
aa=np.arange(len(s_id))
ha,hb=np.meshgrid(aa,aa,indexing='ij')
# Sphere pairs on separate arms and distinct fingers on the same hand.
x1=ix(np.r_[ia,ia+len(aa),ha.ravel()]);x2=ix(np.r_[ib,ib+len(aa),hb.ravel()+len(aa)])
cids=ix(s_id);cen=ft(centers)
radii=ft(np.tile(radius,2));separation=radii[x1]+radii[x2]+.044
def vol_points(P,Q):
 return P[:,:,cids]+(Q[:,:,cids]@cen[...,None])[...,0]
def candidate(P,Q,ok):
 with torch.no_grad():
  s=vol_points(P,Q);s=torch.where(ok[...,None,None]>.5,s,ft([[-1e4,0,0],[1.e4,0,0]])[None,:,None])
  s=s.flatten(1,2)
  # Same-hand pairs can be optimized even in inert placeholders.
  # Only nearby pairs enter the gradient graph.
  triples=[]
  for i in range(0,len(s),96):
   x=s[i:i+96]
   d=(x[:,x1]-x[:,x2]).square().sum(-1)
   a,b=torch.where((d<(separation+.48).square())&(d>.00001))
   triples.append(torch.stack((a+i,b),-1))
  f,k=torch.cat(triples,0).T
  return f,x1[k],x2[k],separation[k]
def interp_invalid(a,valid,default):
 out=a.copy()
 for j in range(2):
  ok=valid[:,j];good=np.flatnonzero(ok);bad=np.flatnonzero(~ok)
  if not len(good):out[:,j]=default[j];continue
  if len(bad):
   i=good[np.clip(np.searchsorted(good,bad),0,len(good)-1)]
   out[bad,j]=out[i,j]
 return out
def align_rays(src,pix,w,f,wh,cuts,valid,fps):
 # Fit only a 3D translation. Preserve bone lengths and palm orientation when absorbing
 # the mismatch between the 3D head and the independent image-plane keypoints.
 ray=(pix-wh/2.)/f
 residual=src[...,2:]*ray-src[...,:2]
 support=w**1.35*np.array([.78]+[.44,.62,.86,1.7]*5)
 support*=np.where(((pix>0)&(pix<wh)).all(-1),1.,.14)
 support*=valid[...,None]
 shift=np.zeros(src.shape[:2]+(3,))
 for k in range(3):
  delta=shift[:,:,None,:2]-ray*shift[:,:,None,2:]-residual
  weights=support/np.sqrt(1.+(norm(delta)/1.22)**2)
  cent=weights.sum(-1)
  ab=(weights[...,None]*ray).sum(2);m=(weights[...,None]*residual).sum(2)
  z=(weights*(ray*ray).sum(-1)).sum(2)+.28
  c=(weights*(ray*residual).sum(-1)).sum(2)
  sm=cent+.73
  tz=((ab*m).sum(-1)/sm-c)/np.maximum(1.e-5,z-(ab*ab).sum(-1)/sm)
  lim=src[:,:,0,2].clip(9,120.)
  tz=np.clip(tz,-.10*lim,.10*lim)
  shift[...,:2]=(m+ab*tz[...,None])/sm[...,None]
  shift[...,2]=tz
  shift[...,:2]=np.clip(shift[...,:2],-.07*lim[...,None],.07*lim[...,None])
 for h in range(2):
  for i,j in intervals(valid[:,h],cuts):shift[i:j,h]=gf(shift[i:j,h],max(.69,.044*fps),axis=0,mode='nearest')
 return src+.88*shift[:,:,None]

def prep(d,arms):
 valid=d['valid'][:,::-1].copy();fps=float(d['fps']);f=float(d['focal']);wh=d['size']
 # Valid placeholders are never exported as observations.
 dummy=np.concatenate((np.zeros((1,3)),np.concatenate((input0['J'],(input0['J'][:,-1]+input0['E'][:,-1])[:,None]),1).reshape(20,3)),0)[inverse_order]
 Bdummy=np.array([[0,0,1],[0,-1,0],[1,0,0.]])
 placeholders=np.stack([(dummy*xflips[h])@Bdummy.T+[16-32*h,11,35] for h in range(2)])
 raw=interp_invalid(d.get('actor_xyz',d['xyz'])[:,::-1]*100.,valid,placeholders)
 uv=interp_invalid(d['uv'][:,::-1],valid,project(placeholders,f,wh))
 B=basis(raw[:,::-1])[:,::-1]
 # A single scale for the entire performance, shared between the hands.
 ops=raw[:,:,order]
 length=norm(ops[:,:,1::4]-ops[:,:,0:1])
 ratio=norm(input0['J'][:4,0])/length[:,:,:4].clip(3,16)
 scale=float(d['actor_scale']) if 'actor_scale' in d else float(np.clip(np.median(ratio[valid]),.74,1.20)) if valid.any() else 1.
 src=ops*scale;pix=uv[:,:,order]
 rel=(ops-ops[:,:,:1])@B
 ray=unit(np.diff(rel[:,:,1:].reshape(len(src),2,5,4,3),axis=3))
 theta=np.arctan2(-ray[...,0],ray[...,1])
 theta=np.unwrap(theta,axis=-1)
 el=np.arcsin(ray[...,2].clip(-.999,.999))
 for k in range(3):
  theta[:,:,:4,k]=theta[:,:,:4,k].clip(-.44,.5*np.pi+.23+1.40*k)
 theta[:,:,4]=theta[:,:,4].clip(-.7,2.)
 el=el.clip(-.89,.96)
 contact=np.nan_to_num(d['fingers'][:,::-1],nan=0.)
 near=norm(ops[:,:,4]-ops[:,:,20])
 # Thumb opposition rotates the nail towards the radial side. Controlled by the ray, not by the clip.
 opp=np.clip((4.1-rel[:,:,20,2])/5.5,0.,1.)
 twist=np.zeros_like(theta)
 twist[:,:,4]=(.18-.60*opp)[...,None]*np.array([.42,.79,1.])
 for hand in range(2):
  for b,z in intervals(valid[:,hand],d['cuts']):
   for val,sigma in [(theta,.53),(el,.53),(twist,1.2)]:
    val[b:z,hand]=gf(val[b:z,hand],sigma*fps/30,axis=0,mode='nearest')
 # Project in cm with an optical-flow tolerance for the independent 2D head.
 v=interp_invalid(arms['towardElbow'][:,::-1],valid,np.array([[.5,.7,-.5],[-.5,.7,-.5]]))
 support=np.nan_to_num(d.get('confidence',np.ones_like(d['uv'][...,0])*.65)[:,::-1][:,:,order])
 support=np.where(valid[...,None],support,0.)
 src=align_rays(src,pix,support,f,wh,d['cuts'],valid,fps)
 t=src[:,:,0]
 uvT=project(src,f,wh)
 adapt=np.clip(.46+.44*support,.45,.88)[...,None]
 clamp=wh[0]*np.clip(.025+.032*support,.025,.055)[...,None]
 image_t=uvT+adapt*np.clip(pix-uvT,-clamp,clamp)
 return dict(T=t,B=B,theta=theta,el=el,roll=twist,target=src,img=image_t,support=support,valid=valid,risk=d['risk'][:,::-1],elbow=v,
             cuts=d['cuts'],contact=contact,game_factor=np.full_like(d['score'],float('actor_xyz' in d))),scale
def solve(a,f,wh,fps,niter=102):
 n=len(a['T']);to=lambda name:ft(a[name])
 ref=to('target');t=to('T');base=to('B');theta0=to('theta');el0=to('el');roll0=to('roll')
 ok=to('valid');elbow=to('elbow');score=ok*(1.-.58*to('risk'))
 ctr=ft(wh*.5);image=to('img');cut=to('cuts');trust=to('support')
 def decode(u):
  p=t+u[...,:3]*.76;H=small(.11*u[...,3:6])@base
  theta=theta0+u[...,6:21].reshape(n,2,5,3)*.24
  phi=el0+u[...,21:36].reshape(n,2,5,3)*.185
  roll=roll0+u[...,36:51].reshape(n,2,5,3)*.24
  F=frame(theta,phi,roll)
  Q=H[:,:,None,None]@F@B0.transpose(-1,-2)
  rays=(Q@E[...,None])[...,0];start=p[:,:,None]+J@H.transpose(-1,-2)
  joints=torch.cat([start[...,None,:],start[...,None,:]+rays.cumsum(3)],3)
  # Transport the hand's dorsal axis onto the forearm with a minimal swing.
  y=H[...,1];out=-elbow
  bend=(y*out).sum(-1).clamp(-1,1)
  out=normed(out+(.34-bend).clamp_min(0)[...,None]*y+.053*y)
  dorsal=H[...,0]
  up=normed(dorsal-(out+y)*((dorsal*out).sum(-1)/(1.+(out*y).sum(-1)).clamp_min(.01))[...,None])
  fore=torch.stack([up,out,cross(up,out)*ft([1.,-1.])[None,:,None]],-1)
  pos=torch.cat([p[:,:,None].expand(-1,-1,2,-1),joints[:,:,:,:3].reshape(n,2,15,3)],2)
  ori=torch.cat([H[:,:,None],fore[:,:,None],Q.reshape(n,2,15,3,3)],2)
  key=torch.cat([p[:,:,None],joints.reshape(n,2,20,3)],2)
  return pos,ori,key,theta,phi,roll,F
 w=ft([.95]+[.15,.27,.42,1.24]*4+[.32,.45,.69,1.42])
 wrist=ft([.025,.025,.025,.062,.062,.062])
 reliable=ok[1:]*ok[:-1]*(1.-cut[1:,None]);both=reliable[:-1]*reliable[1:]
 game=to('game_factor')
 ref_direction=ref[:,:,1:]-ref[:,:,:1]
 def cost(u,pairs,collision):
  P,Q,key,theta,phi,roll,F=decode(u)
  pix=key[...,:2]*f/key[...,2:].clamp_min(5.)+ctr
  dist=(pix-image)*(t[...,None,2:]/f)
  err=(key-ref).square().sum(-1)
  # Absolute fingertip rays, depth and pinch vector, all measured in centimetres.
  loss=((err*(.49+.33*game[...,None])+dist.square().sum(-1)*(.96+1.62*trust-.64*game[...,None]))*w*score[...,None]).sum()
  # Measured fingertips must fit the fixed wrist as well as the image. Avoid compensation with a wrist translation.
  delta=key[:,:,1:]-key[:,:,:1]-ref_direction
  loss+=(delta.square().sum(-1)*w[1:]*(.92*game*ok)[...,None]).sum()
  gap=key[:,:,4::4]-key[:,:,20:21];prior=ref[:,:,4::4]-ref[:,:,20:21]
  loss+=(((gap-prior).square().sum(-1)*(1.85/(1.+(mag(prior)/3.8)**2)))*score[...,None]).sum()
  loss+=(u[...,:6].square()*wrist).sum()+u[...,6:21].square().sum()*.042+u[...,21:36].square().sum()*.083+u[...,36:].square().sum()*.052
  # PIP and DIP are predominantly hinge joints. Penalise sideways rotation,
  # reversed flexion, out-of-plane splay, distal torsion, and extended spikes.
  change=theta[:,:,:4,1:]-theta[:,:,:4,:-1]
  axis=F[:,:,:4,:-1,:,2];ray=F[:,:,:4,1:,:,1]
  side=(ray*axis).sum(-1)
  loss+=7.2*side.square().sum()+6.9*torch.diff(roll,dim=3).square().sum()
  loss+=.78*(change[...,1]-.55*change[...,0]).square().sum()
  loss+=.62*(change[...,1]-.72*change[...,0]-.18).relu().square().sum()
  def bound(v,lo,hi,k):return ((lo-v).relu().square()+(v-hi).relu().square()).sum()*k
  loss+=bound(theta[:,:,:4,0],-.37,1.60,23.)+bound(change[...,0],-.053,1.86,48.)
  loss+=bound(change[...,1],-.19,1.35,46.)+bound(phi[:,:,:4,0],-.45,.45,15.)
  loss+=bound(phi[:,:,:4,1:],-.62,.62,11.)+bound(roll[:,:,:4],-.45,.45,7.)
  loss+=bound(theta[:,:,4],-.47,1.82,16.)+bound(phi[:,:,4],-.91,1.07,16.)
  loss+=bound(torch.diff(theta[:,:,4],dim=-1),-.72,.92,10.)+bound(torch.diff(phi[:,:,4],dim=-1),-1.48,.42,16.)
  loss+=bound(roll[:,:,4],-.92,.68,11.)
  # The adducted thumb must slide around the thenar web. Some rigs have a long
  # opposable metacarpal. Its second segment can go into the index's proximal
  # cushion even though the tip is correct. Couple the two base angles.
  b0,b1,b2=theta[:,:,4].unbind(-1);a0,a1,a2=phi[:,:,4].unbind(-1)
  t0=F[:,:,4,0,:,1]*mag(E[4,0])
  t1=F[:,:,4,1,:,1]*mag(E[4,1])
  # Distances in the X/Z cross section, excluding the web's interior.
  root=J[4]+t0
  def zone(center,x,z,r):
   ds=((center[...,0]-x)**2+(center[...,2]-z).clamp_min(0)**2+1e-6).sqrt()
   return (r-ds).relu().square().sum()
  loss+=min(collision,105.)*(zone(root,-1.34,2.42,2.45)+zone(root+t1*.56,-1.14,2.70,2.37)+zone(root+t1,-.94,2.80,2.03))
  loss+=min(collision,145.)*((.546-b0-.74*(a0-.13).clamp_min(0.)+.47*(.035-a0).clamp_min(0.)).relu().square().sum()+
             (.452-.70*b0-.30*b1-.74*(.7*a0+.30*a1-.11).clamp_min(0.)).relu().square().sum())
  # Use angular vectors instead of angles for temporal regularisation through wrap-around.
  if n>1:
   centre=(P[:,:,0]-t)
   orient=F.flatten(2)
   temporal=torch.cat([orient*.71,centre,u[:,:,3:6]*.36],-1)
   d1=temporal[1:]-temporal[:-1]
   loss+=.97*(d1.square().sum(-1)*reliable).sum()*(fps/30.)
   if n>2:
    loss+=1.26*((d1[1:]-d1[:-1]).square().sum(-1)*both).sum()*(fps/30.)**2
  if pairs is not None:
   fr,i,j,r=pairs
   sph=vol_points(P,Q).flatten(1,2)
   h=(r-mag(sph[fr,i]-sph[fr,j])).relu()
   loss+=collision*h.square().sum()
  return loss
 u=torch.zeros((n,2,51),device=dev,requires_grad=True)
 opt=torch.optim.Adam([u],lr=.105,foreach=False)
 init=decode(u);first=[arr(v) for v in init[:3]];del init
 active=None
 for k in range(niter):
  if k in [8,19,35,56,76,91,112,134,155]:
   with torch.no_grad():active=candidate(*decode(u)[:2],ok)
  opt.zero_grad(set_to_none=True)
  it=k/max(1,niter)
  opt.param_groups[0]['lr']=.106 if it<.36 else .064 if it<.62 else .032 if it<.8 else .013 if it<.91 else .005
  loss=cost(u,active,min(155.,4.+max(0,k-9)**1.37*.60))
  loss.backward();opt.step()
 with torch.no_grad():
  sol=decode(u)
  assert torch.isfinite(sol[0]).all(),'Invalid joints'
  return dict(P=arr(sol[0]),Q=arr(sol[1]@reflect[:,None]),kps=arr(sol[2]),angles=arr(torch.stack(sol[3:6],-1)),rawP=first[0],rawQ=first[1]*xflips[None,:,None,None],rawK=first[2])

def run(path,name='motion',limit=0,steps=103,block=384):
 path=Path(path);start=time.time()
 d=dict(np.load(path/'fusion.npz'));arms=dict(np.load(path/'forearm.npz'))
 a,scale=prep(d,arms)
 n=min(limit,len(a['T'])) if limit else len(a['T'])
 print('IK',n,'on',dev,'scale',scale,'iters',steps,flush=True)
 seq=[];margin=12
 for i in range(0,n,block):
  lo=max(0,i-margin);hi=min(i+block+margin,n)
  outs=solve({k:v[lo:hi] for k,v in a.items()},float(d['focal']),d['size'],float(d['fps']),steps)
  seq.append({k:v[i-lo:i-lo+min(block,n-i)] for k,v in outs.items()})
  print('block',i,hi,'sec',round(time.time()-start,1),flush=True)
 result={k:np.concatenate([s[k] for s in seq]) for k in seq[0]}
 result.update(scale=scale,size=d['size'],fps=d['fps'],focal=d['focal'],valid=a['valid'][:n],obs=d['obs'][:n,::-1],risk=a['risk'][:n],target=a['target'][:n],image=a['img'][:n],cuts=d['cuts'][:n],elapsed=time.time()-start)
 np.savez(path/(name+'.npz'),**result)
 print('saved',n,'in',round(time.time()-start,2),'peak',torch.cuda.max_memory_allocated()/1048576 if dev=='cuda' else 0)
 for k in ('rawK','kps'):
  e=norm(project(result[k],d['focal'],d['size'])-result['image'])
  if result['valid'].any():print(k,'screen delta',np.percentile(e[:,:,4::4][result['valid']],[50,95,99,100]).round(2))
if __name__=='__main__':run(sys.argv[1],*(sys.argv[2:3]+[int(x) for x in sys.argv[3:]]))