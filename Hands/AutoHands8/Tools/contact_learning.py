"""Experimental off-line contact calibration, evaluated only against independent device sessions.
Does not modify the locked recognition pipeline or any exported motion."""
from bind8 import *
from score import h5py,target
from record import sha
from pathlib import Path
import hashlib,sys,json,time
sys.path.insert(0,str(R.parents[1]/'FlowHMR/runtime/environments/cu121/site-packages'))
import torch
from torch import nn
torch.set_num_threads(3)
source=R.parent/'AutoHandsNext/Train'
def parameters(x):
 q=x[...,5:,:].reshape(*x.shape[:-2],4,4,3)
 dirs=unit(np.diff(q,axis=-2))
 theta=np.arctan2(-dirs[...,0],dirs[...,1])
 dt=theta[...,1:]-theta[...,:-1]
 dt=(dt+np.pi)%(2*np.pi)-np.pi
 return np.concatenate([theta[...,:1],dt],-1),dirs
def measures(obs,model):
 t=obs['xyz'];u=obs['uv'];sz=obs['size'];f=obs['focal']
 ft,q,B=features(t,u,f,sz)
 actor,sd=forward(ft,q,model)
 p,_=parameters(actor)
 inside=((u>0)&(u<sz)).all(-1).astype('f')
 contact=np.nan_to_num(obs['fingers'],nan=0.)
 if 'visibility'in obs:v=np.nan_to_num(obs['visibility'],nan=.5)
 else:v=obs['confidence']
 tmp=np.concatenate([ft,contact,inside,v,np.nan_to_num(sd),p.reshape(len(p),2,-1),obs['score'][...,None]],-1)
 return tmp,p,actor,q,B
def inputs():
 model=dict(np.load(R/'Models/bind12239.npz'))
 examples=json.loads((R/'Models/sequence.json').read_text())['examples']
 data=[]
 for r in examples:
  ident=r['input'];fn=source/'input'/(ident+'.hdf5')
  p,uv,c,K=target(fn);obs=dict(np.load(source/'observations'/(ident+'.npz')))
  ids=obs['frames'];p=p[ids];c=c[ids];uv=uv[ids]
  z,base,actor,q,B=measures(obs,model)
  truth=(p-p[:,:,:1])@basis(p)
  vals,dirs=parameters(truth)
  support=(obs['score']>.27)&(c[:,:,0]>=.50)&(p[:,:,0,2]>.12)&(norm(obs['uv'][:,:,0]-uv[:,:,0])<.14*obs['size'][0])
  support&=np.isfinite(z).all(-1)&np.isfinite(truth).all((-1,-2))
  support&=norm((p-p[:,:,:1])@B-q).mean(2)<.052
  if not support.any():continue
  score=c[:,:,5:].reshape(len(p),2,4,4).min(-1)
  direction=norm(dirs).min(-1)>.75
  legal=(vals[...,0]>-.66)&(vals[...,0]<1.81)&(vals[...,1]>-.40)&(vals[...,1]<2.12)&(vals[...,2]>-.47)&(vals[...,2]<1.7)&direction
  score*=legal
  strong=np.mean(obs['fingers'][:,:,2:],axis=-1)
  data.append([k[support]for k in [z,base,vals,score,strong,np.full(support.shape,r['partition']=='validation')]])
 return [np.concatenate(v) for v in zip(*data)]
def fit():
 X,P,Y,score,contact,V=inputs();print('samples',len(X),int(V.sum()),flush=True)
 clip=lambda p:np.clip(p,[-.37,-.04,-.17],[1.56,1.87,1.33])
 def eval0(estimate):
  ans={}
  for label,test in [('all',V),('high_contact',V&(contact>.64)),('low_contact',V&(contact<.25))]:
   mask=(score>=.5)&test[:,None]
   dif=np.rad2deg(np.abs(clip(estimate[mask])-Y[mask]))
   ref=Y[mask];pred=clip(estimate[mask])
   tight=ref[:,0]+ref[:,1]>1.74
   if not len(ref):continue
   ans[label]=dict(n=int(mask.sum()),mean=float(dif.mean()),median=float(np.median(dif)),p90=float(np.percentile(dif,90)),fixedMcp=float(dif[:,0].mean()),pip=float(dif[:,1].mean()),dip=float(dif[:,2].mean()),underCurlRate=float((pred[tight,0]+pred[tight,1]<1.22).mean())if tight.any()else None)
  return ans
 old=eval0(P);print('BEFORE',old,flush=True)
 tf=lambda a:torch.as_tensor(np.ascontiguousarray(a),dtype=torch.float32)
 train=~V
 bias=X[train].mean(0);sd=X[train].std(0).clip(.003);obs=tf(((X-bias)/sd).clip(-3.9,3.9))
 dt=tf(Y-clip(P));wt=tf(np.clip((score-.16)/.57,0.,1.)*(1+.26*contact[:,None]))
 train0=torch.from_numpy(np.flatnonzero(train));val=torch.from_numpy(np.flatnonzero(V))
 artifact=dict(bias=bias,sd=sd);outputs=[];validations=[]
 for i in range(3):
  torch.manual_seed(23804+i*19)
  model=nn.Sequential(nn.Linear(X.shape[1],164),nn.SiLU(),nn.Linear(164,108),nn.SiLU(),nn.Linear(108,12))
  opt=torch.optim.AdamW(model.parameters(),lr=.0026,weight_decay=.026)
  def error(idx,noise=False):
   z=obs[idx]
   if noise:z=z+torch.randn_like(z)*.036
   y=model(z).view(-1,4,3)
   d=y-dt[idx]
   loss=torch.sqrt(d**2+.008).mean(2)+.23*torch.sqrt(d.sum(2)**2+.011)+.044*torch.square(y).mean(2)
   return (loss*wt[idx]).sum()/wt[idx].sum().clamp_min(1)
  best=float('inf')
  for e in range(42):
   if e in [16,30,37]:opt.param_groups[0]['lr']*=.42
   for batch in train0[torch.randperm(len(train0))].split(392):
    loss=error(batch,True)
    opt.zero_grad(set_to_none=True);loss.backward();opt.step()
   with torch.no_grad():
    err=error(val).item()
    if err<best:
     best=err;choice={k:v.detach().clone()for k,v in model.state_dict().items()};epoch=e
  model.load_state_dict(choice)
  with torch.no_grad():outputs.append(model(obs).reshape(-1,4,3).numpy())
  validations.append(dict(loss=best,epoch=epoch));print('model',i,epoch,best,flush=True)
  for j,k in enumerate((0,2,4)):
   artifact[f'A{i}_{j}']=model[k].weight.detach().numpy().T
   artifact[f'a{i}_{j}']=model[k].bias.detach().numpy()
 new=eval0(clip(P)+np.mean(outputs,0))
 np.savez_compressed(R/'Trials/optional_contact.npz',**artifact)
 note=dict(role='development experiment only, not active in the sealed package',before=old,after=new,models=validations)
 (R/'Trials/optional_contact.json').write_text(json.dumps(note,indent=2))
 print('AFTER',new,flush=True)
if __name__=='__main__':fit()