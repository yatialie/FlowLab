"""Offline training ONLY, on an explicit set of training folders. Inference reads only shared matrices."""
import sys,hashlib,json,time
from pathlib import Path
from skeleton import *
from score import target,h5py
sys.path.insert(0,str(R.parents[1]/'FlowHMR/runtime/environments/cu121/site-packages'))
import torch
from torch import nn
torch.set_num_threads(4)
T=R/'Train'
def build():
 X=[];Y=[];C=[];valid=[];meta=[];groups=[];cur=[]
 for data in sorted((T/'observations').glob('*.npz')):
  ref=T/'input'/(data.stem+'.hdf5')
  with h5py.File(ref,'r') as a:
   if 'confidences' not in a:continue
   key=str(a.attrs.get('session_name'))
  session=hashlib.sha256(key.encode()).hexdigest()[:14]
  is_val=int(session,16)%7==0
  p,pr,conf,K=target(ref)
  src=dict(np.load(data));idx=src['frames'];t=src['xyz'];p=p[idx];c=conf[idx]
  uv=src['uv'];f=float(src['focal']);size=src['size']
  x,B,q=ftrs(t,uv,f,size)
  gate=(src['score']>.27)&(c[:,:,0]>.5)&(c.mean(-1)>.21)&(p[:,:,0,2]>.12)&(norm(uv[:,:,0]-pr[idx,:,0])<.14*size[0])
  delta=(p-p[:,:,:1])@B-q
  gate&=np.isfinite(x).all(-1)&np.isfinite(delta).all((-1,-2))
  gate&=(norm(delta[:,:,1:]).mean(2)<.051)
  if not gate.any():continue
  X.append(x[gate]);Y.append(delta[gate][:,1:]);C.append(c[gate][:,1:])
  valid.extend([is_val]*int(gate.sum()));cur.append(q[gate][:,1:])
  meta.append(dict(input=data.stem,source=ref.with_suffix('.txt').read_text(),session=session,partition='validation' if is_val else 'fit',usedHands=int(gate.sum())))
 return np.concatenate(X),np.concatenate(Y),np.concatenate(C),np.asarray(valid),np.concatenate(cur),meta
def fit(tag='estimate',count=3,epochs=88):
 X,Y,C,valid,current,meta=build()
 assert valid.sum()>50 and (~valid).sum()>200
 print('labels',len(Y),'train',int((~valid).sum()),'val',int(valid.sum()),'examples',len(meta),flush=True)
 good=(~valid)
 out=dict(count=count,mean=np.nanmean(X[good],0),std=np.nanstd(X[good],0).clip(.0005))
 shape=np.clip((X-out['mean'])/out['std'],-3.6,3.6)
 # Coarse positions vary with joint definition. The residual follows appearance-derived pose and foreshortening.
 wt=np.clip((C-.055)/.65,0,1)**1.1
 base=np.sum(Y[good]*wt[good,:,None],axis=0)/np.sum(wt[good],0)[:,None].clip(1)
 out['base']=base
 tr=lambda x:torch.from_numpy(np.ascontiguousarray(x,np.float32))
 x=tr(shape);y=tr((Y-base)*100);curl=tr(current*100)+tr(base*100)
 r=wt.copy()
 r[:,3::4]*=1.84;r[:,2::4]*=1.25
 w=tr(r);w=w/w[good].mean();seen=torch.from_numpy(valid)
 ids=torch.from_numpy(np.flatnonzero(good))
 netpred=[];trainstats=[]
 def evaluate(pred):
  err=norm(Y[valid]-(pred*.01+base.reshape(1,20,3)))*1000
  use=C[valid][:,3::4]>=.5
  tip=err[:,3::4][use]
  return (round(float((tip<20).mean()*100),3),round(float(np.median(tip)),3),round(float(np.percentile(tip,95)),3))
 print('Base offset-only val',evaluate(np.zeros_like(Y[valid])),flush=True)
 for k in range(count):
  torch.manual_seed(7204+k*231)
  net=nn.Sequential(nn.Linear(X.shape[-1],128),nn.SiLU(),nn.Dropout(.17),nn.Linear(128,96),nn.SiLU(),nn.Dropout(.09),nn.Linear(96,60))
  opt=torch.optim.AdamW(net.parameters(),lr=.0029,weight_decay=.023)
  best=1e9;bestw=None;bestat=0
  t0=time.perf_counter()
  for ep in range(epochs):
   net.train()
   if ep in (32,55,73):opt.param_groups[0]['lr']*=.43
   for ib in ids[torch.randperm(len(ids))].split(256):
    data=x[ib]
    # Structured noise on pose input. Output is a correction, not a stored trajectory.
    data=data+.025*torch.randn_like(data)
    hat=net(data).reshape(-1,20,3)
    delta=(hat-y[ib])
    loss=(w[ib]*((delta.square().sum(-1)+.32**2).sqrt()-.32)).mean()
    # Relative fingertip gap and index/thumb articulation preserve grasp signals.
    tips=(curl[ib]+hat)[:,3::4];ref=(curl[ib]+y[ib])[:,3::4]
    da=torch.linalg.vector_norm(tips[:,0]-tips[:,1],dim=-1)
    db=torch.linalg.vector_norm(ref[:,0]-ref[:,1],dim=-1)
    loss=loss+.035*(torch.min(w[ib,3],w[ib,7])*torch.nn.functional.smooth_l1_loss(da,db,beta=.5,reduction='none')).mean()+.002*hat.square().mean()
    opt.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),1.5);opt.step()
   if ep%3==0 or ep==epochs-1:
    net.eval()
    with torch.no_grad():
     val=net(x[seen]).reshape(-1,20,3)
     cost=(w[seen]*((val-y[seen]).square().sum(-1)+.08).sqrt()).mean().item()
     if cost<best:
      best=cost;bestat=ep;bestpred=val.numpy().copy()
      bestw={}
      for n,l in zip('ABC',(0,3,6)):
       bestw[n+str(k)]=net[l].weight.detach().numpy().T.copy()
       bestw[n.lower()+str(k)]=net[l].bias.detach().numpy().copy()
  out.update(bestw);netpred.append(bestpred)
  trainstats.append(dict(seed=7204+k*231,ep=bestat,validation_loss=best));print(k,'pick',bestat,'val',evaluate(bestpred),'seconds',round(time.perf_counter()-t0,2))
 pred=np.mean(netpred,0);report=dict(examples=meta,stages=trainstats,validation=evaluate(pred),trainHands=int((~valid).sum()),validationHands=int(valid.sum()),baselinePCK=float((norm(Y[valid][:,3::4])[C[valid][:,3::4]>=.5]<.02).mean()*100))
 outp=R/'Models'/(tag+'.npz');np.savez(outp,**out)
 (R/'Models'/(tag+'.json')).write_text(json.dumps(report,indent=1))
 print('FINAL',report['baselinePCK'],report['validation'],flush=True)
if __name__=='__main__':fit(sys.argv[1],*[int(q) for q in sys.argv[2:]])