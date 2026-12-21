"""Associate ambiguous views of a shared image region, independent of motion fitting.
Require profile-level hand identity, not a second label on the same palm. Uses only votes
from the two camera passes, in-frame keypoints and motion on the original time axis."""
from pathlib import Path
from fusion import norm,unit,runs,intervals
from record import ROOT as R,sha
from identity8 import conflict
from scipy.ndimage import maximum_filter1d,minimum_filter1d,uniform_filter1d
import numpy as np,json,sys,time
from joints import basis
def evidence(d,ev):
 ok=d['valid'];obs=d['obs'];both=ok.all(1)
 n=len(ok);size=d['size'];fps=float(d['fps']);w=size[0]
 u=d['uv'];span=norm(np.ptp(u,axis=2)).clip(.045*w,.7*w);centre=u[:,:,1:].mean(2)
 vis=((u>=0)&(u<size)).all(-1)
 arms=u[:,:,[0,5,9,13,17]].mean(2)
 # Confirm matching views in the forward and reversed detector outputs.
 votes=[];scores=[]
 for p in ('ahead','return'):
  xy=ev[p+'_uv'];score=ev[p+'_score']
  error=norm(u-xy).mean(2);valid=(error<np.maximum(span*.265,w*.017))&(score>.12)
  votes.append(valid);scores.append(np.where(valid,score,0.))
 agree=np.asarray(votes).sum(0)
 independent=np.asarray(votes).all(2).sum(0)
 confidence=np.nan_to_num(np.max(scores,axis=0))
 rate=obs*.40+np.minimum(d['score'],1.)*.25+.21*confidence+.22*(agree==2)+.14*(agree>0)+.22*vis.mean(2)
 rate+=np.nan_to_num(d['confidence'].mean(2)).clip(0,1)*.55
 # Avoid a single false track with a fast reversal of palm orientation.
 b=basis(d['xyz'])
 angle=np.arccos(np.clip(((b[1:]*b[:-1]).sum((-1,-2))-1.)*.5,-1.,1.))
 jump=np.nan_to_num(angle)*fps/60>np.deg2rad(55)
 spike=np.zeros_like(ok);spike[1:]|=jump;spike[:-1]|=jump
 rate[spike]*=.5
 overlap=np.zeros_like(ok,float);tips=overlap.copy();scale=overlap.copy()
 ratio=np.zeros(n,float)
 for i in np.flatnonzero(both):
  for h in [0,1]:
   _,overlap[i,h],tips[i,h],scale[i,h]=conflict(u[i,h],u[i,1-h],size)
  ratio[i]=norm(arms[i,0]-arms[i,1])/(.5*span[i].sum())
 return dict(agree=agree,independent=independent,confidence=confidence,overlap=overlap,novel=tips,scale=scale.max(-1),ratio=ratio,rate=np.where(ok,rate,0.),spike=spike)
def groups(d,metrics):
 valid=d['valid'];fps=float(d['fps']);both=valid.all(1)
 for lo,hi in intervals(both,d['cuts']):
  seg=np.s_[lo:hi]
  hits=metrics['overlap'][seg]
  if len(hits)==0:continue
  duration=(hi-lo)/fps
  margin=max(1,round(.36*fps));idx=np.arange(max(0,lo-margin),min(len(both),hi+margin))
  idx=idx[(idx<lo)|(idx>=hi)]
  def rd(x):return np.round(x,3).tolist()
  prior=d['obs'][idx].sum(0)/max(2*margin,1)
  result=dict(start=int(lo),end=int(hi),seconds=round(duration,3),overlap=rd(hits.mean(0)),dominance=rd((hits.max(1)>.64).mean()),close=rd((metrics['scale'][seg]<.38).mean()),base=rd(np.median(metrics['ratio'][seg])),trust=rd(metrics['rate'][seg].mean(0)),independent=rd(np.mean(metrics['independent'][seg]>0)),joint=rd(np.mean(metrics['independent'][seg]>1)),distinct=rd((metrics['novel'][seg]>=2).mean(0)),direct=rd(d['obs'][seg].mean(0)),jumps=rd(metrics['spike'][seg].sum(0)),prior=rd(prior))
  yield result
def cache(root):
 root=Path(root);src=root/('Screened' if(root/'screening-applied.txt').exists()else 'Calibrated')/'fusion.npz';d=dict(np.load(src));ev=dict(np.load(root/'evidence.npz'))
 stats=evidence(d,ev)
 np.savez_compressed(root/'association.npz',**stats,sha256=sha(src))
 rows=list(groups(d,stats))
 (root/'association.json').write_text(json.dumps(rows,indent=1))
 print('PAIR TRACKS',root,len(rows),sum(z['dominance']>=.55 for z in rows),flush=True)
if __name__=='__main__':
 for p in sys.argv[1:]:cache(p)

def judge(d,metrics):
 # A detector may emit the same physical hand from two passes under opposite labels.
 # Well-established paired tracks and anything with sustained independent support are protected.
 ok=d['valid'];cuts=d['cuts'];fps=float(d['fps']);n=len(ok)
 drop=np.zeros_like(ok);review=[]
 for info in groups(d,metrics):
  lo=info['start'];hi=info['end'];sec=(hi-lo)/fps
  support=info['independent'];pair=info['joint'];base=info['base']
  maxhit=max(info['overlap']);minhit=min(info['overlap'])
  nesting=(info['dominance']>=.52 and info['close']>=.42 and (maxhit>=.69 or base<.39))
  if not nesting:continue
  r=max(2,round(.26*fps));t=np.arange(max(0,lo-r),min(hi+r,n))
  t=t[((t<lo)|(t>=hi))&(np.cumsum(cuts)[t]==np.cumsum(cuts)[lo])]
  prior=metrics['rate'][t].sum(0)/max(1.,2.*r)
  local=metrics['rate'][lo:hi].mean(0)
  rapid=metrics['spike'][lo:hi].sum(0)
  # Exclude close contact where two hands have well-supported independent fingers.
  ambiguous=(support<.425 and pair<.185)
  if base<.20 and minhit>.42 and pair<.145 and support<.52:ambiguous=True
  if not ambiguous:continue
  confirmed=((metrics['independent'][lo:hi]==2)&(metrics['overlap'][lo:hi].max(-1)<.45))
  if sec>.18 and any(b-a>=max(2,round(.068*fps)) for a,b in runs(confirmed)):continue
  strength=local+.92*prior-.29*np.clip(rapid,0,1)+.16*np.array(info['distinct'])
  # Continue the established track if otherwise comparable. No shot-specific side preference.
  near=[j for j in [lo-1,hi] if 0<=j<n and not cuts[max(j,lo)if j<lo else j]]
  if near:strength+=ok[near].mean(0)*.32
  winner=int(np.argmax(strength))
  lose=1-winner
  # Avoid a very brief switch from the same side before and after one disagreement.
  if len(near)==2 and ok[near,lose].all()and not ok[near,winner].any()and sec<.23:continue
  if sec<.047 and maxhit<.94:continue
  drop[lo:hi,lose]=True
  info.update(withheld=lose,relativeSupport=np.round(strength,4).tolist())
  review.append(info)
 assert not drop.all(-1).any() and np.array_equal((ok&~drop).any(-1),ok.any(-1))
 return drop,review
