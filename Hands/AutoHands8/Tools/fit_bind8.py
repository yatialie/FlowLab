"""Fit only on independently articulated synthetic UE frames. No gaming or real test clip can enter here."""
from bind8 import *
from stages import R
import sys,time,json
sys.path.insert(0,str(R.parents[1]/'FlowHMR/runtime/environments/cu121/site-packages'))
import torch
from torch import nn
from record import sha
torch.set_num_threads(4)
def build(folder,filename):
 src=np.load(folder/filename);rig=np.load(folder/'delivery.npz')
 perm=np.argsort(np.r_[0,5:21,1:5])
 ref=rig['kps'][:,::-1][:,:,perm]/100.
 true2=project(ref,rig['focal'],rig['size']);det=src['xyz'];img=src['uv']
 feat,q,B=features(det,img,src['focal'],src['size'])
 y=(ref-ref[:,:,:1])@B
 diff=norm(y-q).mean(2)
 center=norm(img[:,:,[0,5,9,13,17]].mean(2)-true2[:,:,[0,5,9,13,17]].mean(2))
 length=norm(np.ptp(true2,axis=2))
 reliable=rig['valid'][:,::-1]&src['measured']&(src['score']>.16)&(center<length*.41)&(diff<.072)&np.isfinite(feat).all(-1)
 hold=(rig['group']%8)==3;partition=(np.broadcast_to(hold[:,None],reliable.shape))[reliable]
 w=(.6+.4*np.clip(src['score'],0,1))*(1./(1+(diff/.042)**2))**.5
 return [x[reliable] for x in (feat,q[:,:,1:],y[:,:,1:],w)]+[partition,rig['group']]
def train(name='Generated',sample=3000,count=3,epochs=85):
 t0=time.time();path=R/'Tune'/name;filename=f'inputs{sample}.npz'
 X,q,Y,w,valid,groups=build(path,filename)
 assert valid.sum()>100
 tr=~valid;print('SPLIT',len(X),tr.sum(),valid.sum(),flush=True)
 cx=X[tr].mean(0);sd=X[tr].std(0).clip(.001)
 z=((X-cx)/sd).clip(-3.6,3.6);anchor=np.average(Y[tr]-q[tr],axis=0,weights=w[tr])
 store={'count':int(count),'mean':cx,'sd':sd,'anchor':anchor}
 f=lambda x:torch.as_tensor(np.ascontiguousarray(x),dtype=torch.float32)
 baseline=f((q+anchor)*100.);target=f(Y*100.);weight=f(w);raw=f(z)
 ids=torch.from_numpy(np.flatnonzero(tr));val=torch.from_numpy(np.flatnonzero(valid))
 k=np.array([.62,.89,1.16,1.66]*5)
 def accuracy(x):
  err=norm(x[:,3::4]-Y[valid,3::4])*1000.
  return dict(p20=float(np.mean(err<20.)*100.),p50=float(np.median(err)),p95=float(np.percentile(err,95)))
 details=dict(samples=int(sample),sequences=int(len(set(groups.tolist()))),fit=int(tr.sum()),validation=int(valid.sum()),file=sha(path/filename),trainingRig=sha(path/'delivery.npz'),initial=accuracy(q[valid]),models=[])
 def cost(ids_,pred):
  output=baseline[ids_]+pred.reshape(-1,20,3)
  e=(output-target[ids_]).square().sum(-1)
  loss=f(k)*(torch.sqrt(e+.19)+.032*e)
  # Evaluate the endpoint displacement and the orientation of the articulated digit independently.
  def angle(q):
   y=q.reshape(-1,5,4,3)
   return nn.functional.normalize(y[:,:,3]-y[:,:,0],dim=-1)
  vector=(angle(output)-angle(target[ids_])).square().sum((-1,-2))*.48
  return ((loss.mean(1)+vector)*weight[ids_]).mean()
 allout=[]
 for i in range(count):
  seed=114179+991*i;torch.manual_seed(seed)
  net=nn.Sequential(nn.Linear(X.shape[1],240),nn.SiLU(),nn.Linear(240,152),nn.SiLU(),nn.Linear(152,60))
  optimizer=torch.optim.AdamW(net.parameters(),lr=.0034,weight_decay=.037)
  best=float('inf');deep=None;epoch=0
  for e in range(epochs):
   net.train()
   if e in (int(.53*epochs),int(.76*epochs),int(.90*epochs)):optimizer.param_groups[0]['lr']*=.35
   for ib in ids[torch.randperm(len(ids))].split(384):
    inp=raw[ib]
    fit=net(inp+torch.randn_like(inp)*.034)
    loss=cost(ib,fit)
    optimizer.zero_grad(set_to_none=True);loss.backward();nn.utils.clip_grad_norm_(net.parameters(),1.7);optimizer.step()
   net.eval()
   with torch.no_grad():
    eval0=cost(val,net(raw[val])).item()
    if eval0<best:best=eval0;deep={k:v.detach().clone()for k,v in net.state_dict().items()};epoch=e
  net.load_state_dict(deep)
  with torch.no_grad():
   pred=(baseline[val]+net(raw[val]).reshape(-1,20,3)).numpy()*.01;allout.append(pred)
  for j,l in enumerate((net[0],net[2],net[4])):
   store[f'w{i}_{j}']=l.weight.detach().numpy().T
   store[f'b{i}_{j}']=l.bias.detach().numpy()
  details['models'].append(dict(seed=int(seed),epoch=int(epoch),loss=float(best),held=accuracy(pred)))
  print('fit',i,epoch,best,accuracy(pred),round(time.time()-t0,2),flush=True)
 details['ensemble']=accuracy(np.mean(allout,0))
 targetp=R/'Models'/('bind'+str(sample))
 np.savez_compressed(targetp.with_suffix('.npz'),**store)
 targetp.with_suffix('.json').write_text(json.dumps(details,indent=2))
 print('FINAL',details['initial'],details['ensemble'],flush=True)
if __name__=='__main__':train(sys.argv[1],*map(int,sys.argv[2:]))