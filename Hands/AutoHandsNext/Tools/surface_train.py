"""Rest-pose skinning, with a nonnegative sparse weight simplex per vertex.
Use synthetic joint angles only. Evaluation compares against the v6 skin weights
on disjoint real animations and on the final game footage.
"""
from enhance_skin import *
from scipy.sparse import coo_matrix,diags
from scipy.spatial import cKDTree
def fit(steps=360,nposes=164):
 rng=np.random.default_rng(348733)
 torch.set_num_threads(4)
 mats=scenarios(nposes)
 v=V[:len(Wold)].copy();n=len(v)
 origin=np.load(D/'elastic.npy').astype(np.float32);orig=tensor(origin)
 u=np.c_[v,np.ones(n)].astype('f')
 t=F[F.max(1)<n];x,y,z=t.T
 edges=np.unique(np.sort(np.r_[np.stack([x,y],1),np.stack([y,z],1),np.stack([z,x],1)],axis=1),axis=0)
 a,b=edges.T
 lengths=norm(v[a]-v[b])
 graph=coo_matrix((np.r_[1./lengths.clip(.04),1./lengths.clip(.04)],(np.r_[a,b],np.r_[b,a])),shape=(n,n)).tocsr()
 graph=diags(1./np.maximum(1.e-8,graph.sum(axis=1).A.ravel()))@graph
 field=origin.copy()
 for _ in range(6):field=field*.42+.58*(graph@field)
 near=field+.55*origin
 # A local rotation can also draw from the corresponding half-rotation.
 for j,(i,k) in enumerate(zip(children,pairs)):
  near[:,17+j]+=.47*np.sqrt(field[:,i]*field[:,k])
 ids=np.argsort(-(near+3.*(origin>0)),axis=1)[:,:7]
 ii=np.arange(n)[:,None]
 eligible=near[ii,ids]>.00009
 old=origin[ii,ids]
 assert np.allclose(old.sum(1),1.,atol=.001)
 xy=field[ii,ids]
 msk=eligible&(old<.9999)
 # Fixed nail beds must not be pulled through the skin.
 nails=cKDTree(nail['V']).query(v,k=1)[0];anchor=np.clip((nails-.06)/.39,0,1)
 active=(eligible.sum(1)>1)&(anchor>.001)
 retention=np.clip(np.minimum(old,1-old)*.85+.9*np.minimum(xy,1.-xy)+.014,.0,.24)
 retention*=eligible*anchor[:,None]
 retention*=np.clip(.7+3.3*xy,0,1)
 spacing=(lengths>.015)&(lengths<.50)&(active[a]|active[b])
 i,j=[torch.as_tensor(np.ascontiguousarray(a[spacing]),dtype=torch.long),torch.as_tensor(np.ascontiguousarray(b[spacing]),dtype=torch.long)]
 edgeLen=tensor(lengths[spacing])[None]
 W0=tensor(old);allowed=tensor(retention)
 restEff=csr_matrix((origin[:,:,None]*u[:,None]).reshape(n,-1))
 ref=(restEff@mats.transpose(1,3,0,2).reshape(132,-1)).reshape(n,nposes,3).transpose(1,0,2)
 features=np.empty((nposes,n,7,3),'f')
 for k,m in enumerate(mats):
  transformed=(m[ids]@u[:,None,:,None])[...,0]
  features[k]=transformed-ref[k,:,None]
 reference=tensor(ref);F0=tensor(features)
 # Per-vertex optimizer variables with residual clipping prevent nonlocal attraction.
 params=torch.zeros((n,7),dtype=torch.float32,requires_grad=True)
 opt=torch.optim.Adam([params],lr=.045)
 for step in range(steps+1):
  if step in (int(.35*steps),int(.62*steps),int(.82*steps),int(.94*steps)):opt.param_groups[0]['lr']*=.46
  tx=torch.as_tensor(rng.choice(nposes,9,False),dtype=torch.long)
  opt.zero_grad(set_to_none=True)
  q=(W0+allowed*torch.tanh(params)).clamp(min=0)
  # The gradient of clamping is zero for a missing neighbour. The seed is activated once per pass.
  weights=q/q.sum(-1,keepdim=True).clamp_min(.2)
  disp=torch.sum(F0[tx]*weights[None,:,:,None],dim=2)
  shape=reference[tx]+disp
  e=shape[:,i]-shape[:,j]
  rl=torch.linalg.vector_norm(e,dim=-1)/edgeLen
  stretch=rl-1.
  loss=(stretch.square()+2.85*torch.relu(stretch.abs()-.16).square()+1.25*torch.relu(-stretch-.25).square()).mean()
  loss+=.046*disp.square().sum(-1).mean()+.012*(weights-W0).square().sum(-1).mean()
  loss+=.006*(((disp[:,i]-disp[:,j])/edgeLen[...,None])**2).sum(-1).mean()
  loss.backward()
  if step%45==0:print('iter',step,'loss',round(loss.item(),6),'mean strain',round(float(stretch.detach().abs().mean()),6),flush=True)
  if step!=steps:opt.step()
 candidate=np.zeros_like(origin)
 candidate[ii,ids]=weights.detach().numpy()
 candidate[candidate<.0018]=0.
 candidate/=candidate.sum(1,keepdims=True)
 assert (candidate>=0).all() and np.isfinite(candidate).all() and (candidate>0).sum(1).max()<=7
 np.save(D/'anatomic.npy',candidate)
 print('FINAL',candidate.shape,flush=True)
if __name__=='__main__':fit()
