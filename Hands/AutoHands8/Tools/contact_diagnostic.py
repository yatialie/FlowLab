"""Measure held-out benefit and domain shift. The results do not change the sealed player streams."""
from contact_learning import *
import sys,numpy as np,json
from pathlib import Path
def corrected(ft,initial):
 model=dict(np.load(R/'Trials/optional_contact.npz'))
 z=((ft-model['bias'])/model['sd']).clip(-3.9,3.9)
 views=[]
 for i in range(3):
  h=z
  for j in range(3):
   h=h@model[f'A{i}_{j}']+model[f'a{i}_{j}']
   if j<2:h=h/(1+np.exp(-h.clip(-33,33)))
  views.append(h.reshape(initial.shape))
 residual=np.mean(views,axis=0)
 clip=lambda x:np.clip(x,[-.37,-.04,-.17],[1.56,1.87,1.33])
 return clip(clip(initial)+residual)
def audit(source,truth,model):
 a=dict(np.load(source));inputs,start,_,_,_=measures(a,model);b=dict(np.load(truth))
 final=corrected(inputs,start)
 y=b['kps'][:,::-1][:,:,np.argsort(np.r_[0,5:21,1:5])]/100.
 true,_=parameters((y-y[:,:,:1])@basis(y))
 ok=b['valid'][:,::-1]&a['obs']&np.isfinite(final).all((-1,-2))
 contact=np.nan_to_num(a['fingers'][:,:,2:],nan=0.).mean(-1)
 comparison={}
 for k,p in [('all',ok),('contact',ok&(contact>.64))]:
  if not p.any():continue
  calc=lambda x:float(np.rad2deg(abs(x[p]-true[p])).mean())
  comparison[k]=dict(samples=int(p.sum()),before=calc(start),after=calc(final))
 print('SYNTHETIC',comparison,flush=True)
 return comparison
def trial():
 w=R/'UserRuns/20261220-220710-0e029ea4'
 a=dict(np.load(w/'raw.npz'));model=dict(np.load(R/'Models/bind12239.npz'))
 a['visibility']=np.load(w/'prior.npz')['visibility']
 inp,b,_,_,_=measures(a,model);out=corrected(inp,b)
 score=np.nan_to_num(a['fingers'][:,:,2:],nan=0.).mean(-1)
 ok=a['obs']&(score>.67)&np.isfinite(out).all((-1,-2))
 def agg(h):
  v=h[ok]
  return [round(float(np.mean(np.rad2deg(q))),2) for q in (v[:,:,0],v[:,:,1],v[:,:,2],v.sum(-1))]
 baseline=agg(b);after=agg(out)
 print('CLIP high contact',ok.sum(),baseline,after)
 old=R.parent/'AutoHandsNext';marker=old/'Check/Reprojection7'
 # This is a consistency test on the clear frames. Neither the calibration set nor the scoring rows train here.
 layout=np.load(marker/'panels.npz')['rows']
 joint=np.load(old/'Runs/Arcade/Selected/Rechecked/delivery.npz');idx=layout[:,0]
 hold=idx>=0
 src=dict(np.load(R/'Runs/Repeated/raw.npz'));out0=R/'Trials/heldout-raw.npz'
 src['visibility']=np.load(R/'Runs/Repeated/prior.npz')['visibility']
 np.savez(out0,**{k:(v[hold] if v.ndim>=2 else v) for k,v in src.items()})
 ref=R/'Trials/heldout-gt.npz';np.savez(ref,kps=joint['kps'][idx[hold]],valid=joint['valid'][idx[hold]])
 report=audit(out0,ref,model)
 note=dict(transfer=report,gameSample=dict(hands=int(ok.sum()),meanAnglesBefore=baseline,meanAnglesAfter=after))
 (R/'Trials/transfer.json').write_text(json.dumps(note,indent=2))
if __name__=='__main__':trial()