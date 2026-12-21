"""8.2 contact solver. Fit only the existing camera objectives and add a physical rate penalty
relative to each joint's parent. This leaves a fast arm move free of any extra finger penalty.
The original solver setup, camera alignment and rest matrices remain shared.
"""
from solve import *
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
   # Independent of angle wrapping. Chordal distance squared on SO(3) is 4(1-cos(angle)).
   # Re-express the intermediate and distal joints relative to the proximal one.
   relative=F[:,:,:,:-1].transpose(-1,-2)@F[:,:,:,1:]
   hinges=torch.cat((F[:,:,:,:1],relative),dim=3)
   sq=torch.diff(hinges,dim=0).square().sum((-1,-2))
   maximum=4.*(1.-np.cos(min(1.67,np.deg2rad(15.)*60./fps)))
   over=(sq-maximum).relu()
   loss+=(over.square().sum((-1,-2))*reliable).sum()*17.*min(1.,(fps/42.)**2)
   # Avoid collapsing finger pads into the palm to meet an inconsistent single-frame ray.
   excess=(over/(maximum+.02)).clamp(0.,1.)
   loss+=.10*(sq*excess*reliable[...,None,None]).sum()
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