"""Offline rig asset build. Train spatial blend weights on synthetic hand articulation ONLY;
there is no footage, clip name, benchmark data or pose sequence in this optimization."""
from skincheck import *
sys.path.insert(0,str(L.parents[1]/'FlowHMR/runtime/environments/cu121/site-packages'))
from scipy.sparse import csr_matrix
from scipy.spatial.transform import Rotation
from surface import input0,A0,children,pairs
import torch
torch.set_num_threads(4)
def orientations(b,e,t):
 x=np.stack([np.cos(b),np.sin(b),b*0],-1)
 y=np.stack([-np.sin(b)*np.cos(e),np.cos(b)*np.cos(e),np.sin(e)],-1)
 u=x*np.cos(t)[...,None]-np.cross(x,y)*np.sin(t)[...,None]
 return np.stack([u,y,np.cross(u,y)],-1)
def scenarios(n=72):
 rng=np.random.default_rng(13883);dims=(n,4)
 amount=rng.uniform(size=(n,1));degree=np.clip(amount+rng.normal(0,.208,dims),0,1)
 alpha=rng.uniform(-.22,.21,dims)+[.05,0,-.05,-.11]
 flex=np.clip(1.35*degree+rng.normal(0,.232,dims),-.25,1.54)
 pip=np.clip(1.52*degree+rng.normal(.21,.32,dims),-.08,1.83)
 dip=np.clip(.6*pip+rng.normal(-.12,.25,dims),-.14,1.24)
 b=np.stack([flex,flex+pip,flex+pip+dip],-1);e=alpha[...,None]*np.cos(b)
 tw=rng.normal(0,.135,dims+(1,))+rng.normal(0,.045,dims+(3,))
 roll=rng.normal(.04,.21,(n,1,1))
 th=rng.uniform(.12,1.10,(n,1));bend=rng.uniform(-.14,1.34,(n,1))
 theta=np.stack([th,th+rng.uniform(-.59,.48,(n,1)),th+rng.uniform(-.52,.67,(n,1))],-1)
 ab=(1.-th/.99)*.58+rng.uniform(-.20,.21,(n,1))
 el=np.stack([ab,ab+rng.normal(.04,.21,(n,1)),ab-.69*bend],-1).clip(-.71,1.)
 b=np.concatenate([b,theta],1);e=np.concatenate([e,el],1)
 tw=np.concatenate([tw,roll*np.ones((1,1,3))],1)
 rest0=input0['rest'];B=orientations(rest0[...,0],rest0[...,1],rest0[...,0]*0)
 Q=orientations(b,e,tw)@B.swapaxes(-1,-2)
 P=np.concatenate([np.broadcast_to(input0['J'][:,0:1],(n,5,1,3)),(Q[:,:,:2]@input0['E'][:,:2,:,None])[...,0]],2).cumsum(2)
 p=np.zeros((n,2,17,3));q=np.tile(np.eye(3),(n,2,17,1,1))
 p[:,1]=A0*xflips[1];p[:,0,2:]=P.reshape(n,15,3);q[:,0,2:]=Q.reshape(n,15,3,3)
 q[:,0,1]=Rotation.from_rotvec(rng.normal(0,[.43,.25,.45],(n,3))).as_matrix()
 m=dict(P=p,Q=q,valid=np.ones((n,2),bool))
 p,q,_,_=resolve(m)
 return mtx(p,q)[:,:33]
def tensor(x):return torch.from_numpy(np.ascontiguousarray(x,dtype='f'))
def fit():
 mat=scenarios(112);n=len(mat);v=V[:len(Wold)];u=np.c_[v,np.ones(len(v))].astype('f')
 W=np.pad(Wold,((0,0),(0,16)))
 init=csr_matrix((W[:,:,None]*u[:,None]).reshape(len(v),-1).astype('f'))
 ref=(init@mat.transpose(1,3,0,2).reshape(132,-1)).reshape(len(v),n,3)
 # Dominant connected pair. Other skin influences are retained.
 idx=np.arange(len(v));link=np.minimum(W[:,pairs],W[:,children]).argmax(1)
 a,b,c=pairs[link],children[link],17+link
 total=W[idx,a]+W[idx,b];x0=W[idx,b]/np.maximum(total,1.e-6)
 def term(ind):
  # Flatten only after batched matrix-vector multiplication in rest coordinates.
  return np.stack([(m[ind]@u[...,None])[...,0] for m in mat],1)
 oldA=term(a);oldB=term(b);arcs=term(c)
 dx=tensor((oldB-oldA)*total[:,None,None]);dz=tensor((arcs-.5*(oldA+oldB))*total[:,None,None])
 ref=tensor(ref);A=tensor(x0)[:,None,None]
 active=((total>.64)&(x0>.001)&(x0<.999))
 available=tensor(active)[:,None,None]
 amp=available*(.046+.78*torch.minimum(A,1.-A).clamp(0.,.29))
 f=F[F.max(-1)<len(v)];i,j,k=f.T
 edges=np.unique(np.sort(np.r_[np.stack([i,j],1),np.stack([j,k],1),np.stack([k,i],1)],axis=1),axis=0)
 length=norm(v[edges[:,0]]-v[edges[:,1]])
 good=(length>.018)&(length<.42)&active[edges].any(-1)
 lengths=tensor(length[good])[:,None,None]
 i,j=[torch.tensor(k.copy(),dtype=torch.long) for k in edges[good].T]
 rng=np.random.default_rng(513)
 X=torch.zeros_like(A,requires_grad=True);Z=torch.zeros_like(A,requires_grad=True)
 opt=torch.optim.Adam([X,Z],lr=.074)
 for step in range(261):
  if step in (119,181,236):opt.param_groups[0]['lr']*=.47
  opt.zero_grad(set_to_none=True)
  t=torch.from_numpy(rng.choice(n,14,replace=False)).long()
  ratio=(A+amp*torch.tanh(X)).clamp(0.,1.)
  h=2*torch.minimum(ratio,1-ratio)*torch.sigmoid(Z+.82)*available
  off=(ratio-A)*dx[:,t]+h*dz[:,t]
  solved=ref[:,t]+off
  e=solved[i]-solved[j];length=torch.linalg.vector_norm(e/lengths,dim=-1)
  strain=length-1.
  loss=(strain.square()+3.15*torch.relu(strain.abs()-.184).square()).mean()
  loss+=.018*((ratio-A)**2).mean()+.025*off.square().sum(-1).mean()+.0015*((h-1.35*torch.minimum(A,1.-A))**2).mean()
  loss.backward()
  if step%36==0:print('step',step,'cost',round(loss.item(),6),'edge MAE',round(strain.detach().abs().mean().item(),6),flush=True)
  if step!=260:opt.step()
 x=ratio.detach().numpy().ravel();z=h.detach().numpy().ravel()
 W[idx,a]=total*(1.-x-z*.5);W[idx,b]=total*(x-z*.5);W[idx,c]=total*z
 W[W<.002]=0;W/=W.sum(1,keepdims=True)
 assert np.isfinite(W).all() and (W!=0).sum(1).max()<=8
 np.save(D/'elastic.npy',W)
 print('weights saved',W.shape)
if __name__=='__main__':fit()