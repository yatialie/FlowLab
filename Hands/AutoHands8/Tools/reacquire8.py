"""Corroborate weak or lost hands across independent crops and neighbouring observations.
Every candidate must agree with anatomy, image geometry and temporal identity.
"""
from pathlib import Path
import numpy as np,sys,os,json,shutil
from stages import R
from fusion import norm,unit,project,intervals,runs
from bridge8 import fill,angle
from joints import basis
from skeleton import prediction
from scipy.ndimage import maximum_filter1d,gaussian_filter1d
def spots(q,cut,source):
 n=len(cut)
 if q is None:return
 for i in range(len(q['frame'])):
  a=int(q['frame'][i]);h=int(q['side'][i]);score=float(q['score'][i])
  yield a,h,score,q['xyz'][i],q['uv'][i],source
def span(u):return norm(np.ptp(u,axis=-2))
def distance(a,b):return np.mean(norm(a-b),axis=-1)
def same(a,b,wh):return distance(a,b)<np.maximum(.016*wh[0],np.minimum(span(a),span(b))*.33)
def gather(raw,prior,d,extra):
 fps=float(d['fps']);w,h=wh=d['size'];n=len(d['obs']);f=float(d['focal'])
 vacant=np.zeros((n,2),bool)
 t=np.full((n,2,21,3),np.nan);u=t[...,:2].copy();scores=np.zeros_like(d['score'])
 votes=np.zeros_like(scores);hits=np.zeros_like(scores,dtype=int);from_pass=np.zeros_like(hits)
 # Reconcile the visual re-check against the original forward/reverse observations.
 for number,sweep in enumerate(extra,1):
  for i,s,sc,x,y,src in spots(sweep,d['cuts'],number):
   if sc<.036 or not np.isfinite(x).all() or not np.isfinite(y).all():continue
   inside=((y>1.)&(y<wh-2)).all(-1)
   if inside.sum()<5 or x[:,2].min()<.044 or x[0,2]>1.56 or np.max(norm(x-x[:1]))>.315:continue
   width=span(y)
   if width<.048*w or width>w*.98:continue
   # Scene objects can be mistaken for a distant hand.
   if not inside[0] and inside.sum()<8 and sc<.4:continue
   center=y[[0,5,9,13,17]].mean(0)
   if not (np.all(center>=-.18*wh) and np.all(center<=1.18*wh)):continue
   if center[1]<.16*h and sc<.55:continue
   if d['valid'][i,1-s] and same(y,d['uv'][i,1-s],wh):continue
   if d['obs'][i,s] and not same(y,d['uv'][i,s],wh):continue
   if vacant[i,s] and same(y,u[i,s],wh) and from_pass[i,s]!=number:
    hits[i,s]+=1
   if sc<=scores[i,s]:continue
   t[i,s]=x;u[i,s]=y;scores[i,s]=sc;vacant[i,s]=True;from_pass[i,s]=number
 witnesses=raw['obs']&vacant&same(raw['uv'],u,wh)
 direct=d['obs']&vacant&same(d['uv'],u,wh)
 two=(hits>0)
 # Accept only coherent trajectories over the re-check samples. A single image is insufficient.
 accept=np.zeros_like(vacant);logs=[]
 for s in (0,1):
  idx=np.flatnonzero(vacant[:,s]);p=u[idx,s];z=t[idx,s]
  if not len(idx):continue
  dt=np.diff(idx);move=distance(p[1:],p[:-1]);width=span(p)
  ratio=np.abs(np.diff(np.log(width+1.e-5)))
  conflict=(dt>max(.165*fps,2.))|(move>.11*w+.50*np.minimum(width[1:],width[:-1]))|(ratio>.61)
  conflict|=np.diff(np.cumsum(d['cuts'])[idx])>0
  groups=np.split(idx,np.flatnonzero(conflict)+1)
  for ids in groups:
   if len(ids)<2:continue
   sv=span(u[ids,s]);sample=scores[ids,s];agreement=witnesses[ids,s];existing=direct[ids,s]
   seconds=(ids[-1]-ids[0]+1)/fps
   solo=(agreement|two[ids,s]).sum()
   medscore=np.median(sample)
   if len(ids)<3 and not (existing.any()and agreement.all()):continue
   if seconds<.10 and len(ids)<3:continue
   if not existing.any():
    if solo<2 and (seconds<.30 or medscore<.31):continue
    if solo<1 and (medscore<.49 or seconds<.33):continue
    if sample.max()<.14 or medscore<.105:continue
   sizeOK=np.median(sv)>.068*w
   if not sizeOK and medscore<.51:continue
   strength=np.clip(sample/.37,.0,1.)+.36*agreement+.33*two[ids,s]
   supports=(strength>.455)|existing
   if supports.sum()<min(3,len(ids)):continue
   # Do not let static HUD ornaments persist as mobile hands.
   if len(ids)>=5 and not existing.any():
    du=norm(np.ptp(u[ids,s].mean(1),axis=0))
    if du<.026*np.median(sv) and np.mean(sample)<.67:continue
   selected=ids[supports&~d['valid'][ids,s]]
   if not len(selected):continue
   for i in selected:
    L=max(0,i-round(fps*.10));H=min(n,i+round(fps*.10)+1)
    near=np.flatnonzero(d['obs'][L:H,s])+L
    if len(near):
     j=near[np.argmin(abs(near-i))]
     if distance(d['uv'][j,s],u[i,s])>w*.106+.17*span(u[i,s]):continue
    accept[i,s]=True
   logs.append([int(s),int(ids[0]),int(ids[-1]),int(solo),int(existing.sum()),round(float(medscore),4),int(accept[ids,s].sum())])
 return dict(available=vacant,accepted=accept,t=t,u=u,s=scores,passIndex=from_pass,witness=witnesses,existing=direct,twice=two),logs
def enrich(d,raw,prior,extra):
 n=len(d['obs']);sz=d['size'];fps=float(d['fps']);external=np.zeros_like(d['obs'])
 info,log=gather(raw,prior,d,extra)
 ok=info['accepted'];agree=info['witness'];x=info['t'];u=info['u']
 for key,measure in [('xyz',x),('uv',u)]:
  # Blend only strongly matching independent projections, preserving the original crop where possible.
  raw[key][ok&~agree]=measure[ok&~agree]
 raw['obs'][ok]=True;raw['valid'][ok]=True
 corrected,_=prediction(raw,dict(np.load(R/'Models/sequence.npz')))
 reliable=ok&prior['obs']&agree
 d['xyz'][ok]=corrected[ok]
 d['uv'][ok]=raw['uv'][ok]
 d['xyz'][reliable]=prior['xyz'][reliable];d['uv'][reliable]=prior['uv'][reliable]
 d['valid'][ok]=True;d['obs'][ok]=True;d['risk'][ok]=.91
 d['score'][ok]=info['s'][ok];d['source'][ok]=1
 d['fingers'][ok]=np.nan;d['touch'][ok]=np.nan;d['confidence'][ok]=.135
 d['confidence'][reliable]=prior['confidence'][reliable]
 d['interpolated'][ok]=False
 for key in ['optical_extension','suppressed','rescue','domain_weak']:
  if key in d:d[key][ok]=False
 d['supplemental']=ok
 cues=d['confidence'].mean(-1);records=[];d['borrowed']=np.zeros_like(ok);d['temporal_refit']=np.zeros_like(d['score'])
 for s in (0,1):
  for l,r in runs(~d['obs'][:,s]):
   if l==0 or r==n or (r-l)>max(.16*fps,2.) or not(ok[l-1,s] or ok[r,s]):continue
   if d['cuts'][l:r+1].any():continue
   fill(d,s,l,r,1.,'between-candidates',records,cues)
 # Remove uncorroborated single-frame spikes. Keep the raw hypotheses for audit.
 remove=np.zeros_like(ok)
 for h in (0,1):
  for a,b in intervals(d['valid'][:,h],d['cuts']):
   if b-a<max(2,.055*fps) and ok[a:b,h].any():remove[a:b,h]=True
 d['valid'][remove]=False;d['obs'][remove]=False;d['supplemental'][remove]=False
 for key in ('xyz','uv','touch','fingers'):d[key][remove]=np.nan
 d['recovered_gap']=d['borrowed'].copy()
 d['score'][remove]=0.;d['source'][remove]=0;d['risk'][remove]=1.
 return d,raw,dict(searched=info['available'].sum(0).tolist(),addedDetections=d['supplemental'].sum(0).tolist(),addedSubsamples=d['recovered_gap'].sum(0).tolist(),passHits=log)
def main(folder):
 folder=Path(folder)
 d=dict(np.load(folder/'observations.npz'));raw=dict(np.load(folder/'raw.npz'));prior=dict(np.load(folder/'prior.npz'))
 extra=[dict(np.load(folder/k))for k in ('supplemental.npz','rotated.npz')if(folder/k).exists()]
 before={k:v.copy()for k,v in d.items()}
 d,raw,log=enrich(d,raw,prior,extra)
 from splice8 import translate
 d,raw,log=translate(d,raw,before,log)
 np.savez(folder/'joined.npz',**d);np.savez(folder/'expanded.npz',**raw)
 (folder/'recheck.json').write_text(json.dumps(log,indent=2))
 print('REACQUIRE',folder,log['searched'],log['addedDetections'],log['addedSubsamples'],flush=True)
if __name__=='__main__':
 for x in sys.argv[1:]:main(x)