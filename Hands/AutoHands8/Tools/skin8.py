"""Constrained skinning learned only from randomly articulated fingers. The bind mesh is unchanged."""
from surface_train import *
from pathlib import Path
import time,shutil
def train(steps=1560,np0=278):
 t0=time.time();dev='cuda' if torch.cuda.is_available() else 'cpu'
 tt=lambda x:torch.tensor(np.ascontiguousarray(x),device=dev,dtype=torch.float)
 idx=lambda x:torch.tensor(np.ascontiguousarray(x),device=dev,dtype=torch.long)
 rng=np.random.default_rng(990071);torch.manual_seed(9823)
 mats=scenarios(np0);verts=V[:len(Wold)].astype('f');n=len(verts)
 u=np.c_[verts,np.ones(n)].astype('f')
 origin=np.load(D/'anatomic.npy').astype('f')
 face=F[F.max(1)<n];i,j,k=face.T
 edges=np.unique(np.sort(np.r_[np.stack([i,j],1),np.stack([i,k],1),np.stack([j,k],1)],axis=1),axis=0)
 a,b=edges.T;length=norm(verts[a]-verts[b])
 val=1./length.clip(.025)
 g=coo_matrix((np.r_[val,val],(np.r_[a,b],np.r_[b,a])),shape=(n,n)).tocsr()
 g=diags(1./np.maximum(1.e-8,g.sum(axis=1).A.ravel()))@g
 field=origin.copy()
 for _ in range(10):field=.37*field+.63*(g@field)
 options=field+.62*origin
 for j,(i,k) in enumerate(zip(children,pairs)):options[:,17+j]+=.45*np.sqrt(field[:,i]*field[:,k])
 ids=np.argsort(-(options+4*(origin>0)),1)[:,:8];ii=np.arange(n)[:,None]
 old=origin[ii,ids];heat=options[ii,ids]
 assert np.allclose(old.sum(1),1.,atol=.0001)
 bed=cKDTree(nail['V']).query(verts,k=1)[0]
 active=np.clip((bed-.046)/.24,0,1)
 allowance=(.056+np.minimum(heat,1.0)*.54).clip(0,.29)*active[:,None]*(heat>3.e-5)
 group=(Wold.argmax(1)>=2)
 zone=(np.minimum(1.,(origin[:,17:].sum(1)+field[:,17:].sum(1))*1.8))*group
 use=(length>.014)&(length<.55)&((allowance[a].max(-1)>0)|(allowance[b].max(-1)>0))
 ia,ib=idx(a[use]),idx(b[use])
 importance=tt(.54+1.3*np.minimum(zone[a],zone[b])[use])[None]
 len0=tt(length[use])[None]
 base=csr_matrix((origin[:,:,None]*u[:,None]).reshape(n,132))
 ref=(base@mats.transpose(1,3,0,2).reshape(132,-1)).reshape(n,np0,3).transpose(1,0,2)
 offsets=np.empty((np0,n,8,3),'f')
 for i,m in enumerate(mats):offsets[i]=(m[ids]@u[:,None,:,None])[...,0]-ref[i,:,None]
 delta=tt(offsets);xref=tt(ref);wref=tt(old);high=tt(allowance)
 variables=torch.zeros_like(high,requires_grad=True);opt=torch.optim.Adam([variables],lr=.036)
 print('training',dev,delta.shape,len(ia),flush=True)
 # A smooth surplus above several distortion thresholds avoids fitting to a single test threshold.
 for i in range(steps+1):
  if i in (int(.45*steps),int(.73*steps),int(.88*steps),int(.96*steps)):opt.param_groups[0]['lr']*=.37
  opt.zero_grad(set_to_none=True)
  pick=idx(rng.choice(np0,14,False))
  rad=wref+high*torch.tanh(variables)
  w=rad.clamp_min(0);w=w/w.sum(-1,keepdim=True).clamp_min(.2)
  diff=(delta[pick]*w[None,:,:,None]).sum(2)
  v=xref[pick]+diff
  d=torch.linalg.vector_norm(v[:,ia]-v[:,ib],dim=-1)/len0
  dabs=(d-1).abs()
  loss=((.48*dabs.square()+5.8*(dabs-.145).relu().square()+8.6*(dabs-.224).relu().square()+1.45*(.73-d).relu().square())*importance).mean()
  loss+=.030*diff.square().sum(-1).mean()+.007*(w-wref).square().sum(-1).mean()+.004*(((diff[:,ia]-diff[:,ib])/len0[...,None])**2).sum(-1).mean()
  loss.backward()
  if i%120==0:print(i,loss.item(),dabs.mean().item(),time.time()-t0,flush=True)
  if i<steps:opt.step()
  if i in (steps//3,steps*2//3,steps):
   candidate=np.zeros_like(origin);candidate[ii,ids]=w.detach().cpu().numpy()
   candidate[candidate<.0015]=0.
   candidate/=candidate.sum(-1,keepdims=True)
   assert np.isfinite(candidate).all() and (candidate>=0).all()
   np.save(L/'Tune'/('skin'+str(i)+'.npy'),candidate)
 print('TRAINED',time.time()-t0,flush=True)
if __name__=='__main__':train()