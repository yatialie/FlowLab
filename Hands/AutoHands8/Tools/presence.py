"""Decide when a track is supported enough to display on a moving first-person camera.
Geometry signals are camera-normalized. Thresholds and dwell times are shared by all inputs.
No frame lists, game labels, motion scripts, action IDs, or reference markers are read.
"""
from pathlib import Path
import sys,json,numpy as np,shutil
from fusion import intervals,unit,norm,runs
from scipy.ndimage import maximum_filter1d
from joints import basis
from scipy.spatial.transform import Rotation
from stages import R
def clip(x):return np.clip(x,0.,1.)
def decide(d):
 obs=d['obs'].copy();valid=d['valid'].copy();n=len(valid);fps=float(d['fps'])
 t=d['xyz'];u=d['uv'];sz=d['size'];score=d['score'];confidence=d['confidence']
 inside=((u>0)&(u<sz)).all(-1);fraction=inside.mean(2)
 # q01 / q02 are training-only hand detector confidence quantiles.
 model=np.load(R/'Models/trust.npz')
 low,secure=map(float,model['quantiles'][:2])
 quality=clip((score-low)/(secure-low+.055))
 fit=clip(confidence.mean(2)/.28)
 paired=(d['source']==3).astype(float)
 wrist=inside[:,:,0];present=np.zeros_like(obs);rejected=np.zeros_like(valid)
 danger=np.zeros_like(valid);edge=np.zeros_like(valid)
 # A discontinuity is not a very fast interpolated gesture. Use normalized
 # screen displacements as a second test for uncertain depth-only jumps.
 wrist_step=norm(np.diff(t[:,:,0],axis=0));image_step=norm(np.diff(u[:,:,0],axis=0))/sz[0]
 centre=np.mean(t[:,:,[0,5,9,13,17]],axis=2)
 change=norm(np.diff(centre,axis=0))
 reliable=valid[1:]&valid[:-1]
 jump=(wrist_step>max(.074,3.9/fps+.019))&(change>max(.055,2.2/fps+.02))
 jump|=(image_step>max(.071,2.55/fps+.02))
 jump&=reliable
 # Preserve a coherent two-hand motion caused by turning the head.
 angular=np.diff(u[:,:,0],axis=0)/sz
 shared=(np.sum(unit(angular[:,0])*unit(angular[:,1]),axis=1)>.88)&(norm(angular[:,0]-angular[:,1])<.07)&(np.min(score[1:],axis=1)>secure)
 jump&=~shared[:,None]
 danger[1:]|=jump;danger[:-1]|=jump
 bridge=valid&~obs
 reliability=.66*quality+.18*fit+.08*paired+.08*clip(fraction/.65)
 reliability*=np.where((fraction<.18)&~wrist,.4,1.)
 # Dynamic programming: unsupported islands must pay two transition costs,
 # and a short low-confidence region can be supported by both neighbours.
 odds=(reliability-.47)*2.
 odds=np.where(bridge,.12,odds)
 odds-=danger*.65
 odds-=(~wrist&obs&(score<secure))*.21
 onset=np.zeros_like(valid)
 for h in (0,1):
  breakpoints=d['cuts'].copy();breakpoints[1:]|=jump[:,h]
  for i,j in intervals(valid[:,h],breakpoints):
   if not obs[i:j,h].any():continue
   if not np.any((score[i:j,h]>secure)&(fit[i:j,h]>.16)):
    if np.percentile(reliability[i:j,h],70)<.525:continue
   # Tie the penalty to elapsed time, not the input frame count.
   cost=np.array([0.,max(.55,.023*fps)])
   parent=np.zeros((j-i,2),int)
   for r in range(i,j):
    penalty=max(.95,.038*fps)
    scores=np.array([[cost[0],cost[0]+penalty],[cost[1]+penalty,cost[1]]])
    parent[r-i]=np.argmin(scores,0)
    cost=np.min(scores,0)-[0.,odds[r,h]]
   state=int((cost+[0.,max(.55,.023*fps)]).argmin())
   for r in range(j-1,i-1,-1):
    present[r,h]=bool(state);state=int(parent[r-i,state])
  for i,j in intervals(present[:,h],d['cuts']):
   ids=np.where(obs[i:j,h])[0]
   if not len(ids):present[i:j,h]=False;continue
   present[i:i+ids[0],h]=False;present[i+ids[-1]+1:j,h]=False
   if len(ids)<max(2,round(.054*fps)) and np.mean(reliability[i:j,h])<.82:present[i:j,h]=False
  # If two well-defined tracks disagree across a hard jump, do not blend
  # their endpoints across a single game tick.
  for i in np.flatnonzero(jump[:,h]):
   if present[i,h] and present[i+1,h]:
    miss=i+int(reliability[i+1,h]<reliability[i,h])
    present[miss,h]=False
  # Preserve short edge interruptions only if both the predicted wrist and the
  # hand centre remain close to the adjacent accepted trajectory.
  for i,j in runs(valid[:,h]&~present[:,h]):
   if not (i>0 and j<n and j-i<=max(1,round(fps*.065))):continue
   if not (present[i-1,h] and present[j,h]) or d['cuts'][i:j+1].any() or danger[i-1:j+1,h].any():continue
   if norm(t[j,h,0]-t[i-1,h,0])<.065:present[i:j,h]=True
  for i,j in runs(present[:,h]):
   if j-i<max(2,round(.035*fps)):present[i:j,h]=False
 # Do not suppress a solved, short interior occlusion just because the detector
 # has lost its evidence. Require two supported endpoints, motion continuity
 # and a view away from the edge. Never expand the upstream valid set.
 for h in (0,1):
  for i,j in runs(valid[:,h]&~present[:,h]):
   if i<2 or j>=n-1 or j-i>round(.56*fps):continue
   if not (present[i-1,h] and present[j,h]):continue
   if d['cuts'][i:j+1].any() or danger[i-1:j+1,h].any():continue
   if min(fraction[i-1,h],fraction[j,h])<.67:continue
   anchors=u[[i-1,j],h,0]/sz
   if not np.all((anchors>.02)&(anchors<.98)):continue
   if norm(anchors[0]-anchors[1])>.245:continue
   pose=t[i-1:j+1,h]
   if norm(pose[0,0]-pose[-1,0])>min(.21,.052+1.4*(j-i+1)/fps):continue
   if np.max(norm(np.diff(pose[:,0],axis=0)))>max(.034,1.7/fps):continue
   if np.quantile(norm((pose[0,4::4]-pose[0,0])-(pose[-1,4::4]-pose[-1,0])),.65)>.108:continue
   present[i:j,h]=True
 accepted=present&valid;rejected=valid&~accepted
 return accepted,rejected,danger,reliability
def main(folder,dest='Playback'):
 base=Path(folder);p=base/'Active';to=base/dest;to.mkdir(exist_ok=True,parents=True)
 data=dict(np.load(p/'fusion.npz'));ok,rejected,jump,q=decide(data)
 original=data['obs'].copy()
 def metrics(usable):
  dx=norm(np.diff(data['xyz'][:,:,0],axis=0))
  return dict(available=usable.sum(0).tolist(),shortIslands=[int(sum(j-i<.14*float(data['fps']) for i,j in runs(usable[:,h]))) for h in (0,1)],bigSteps=int(((dx>.10)&usable[1:]&usable[:-1]).sum()),framesWithoutOutput=int((~usable.any(1)).sum()))
 result=dict(before=metrics(data['valid']),after=metrics(ok),weakDiscarded=rejected.sum(0).tolist(),discontinuities=jump.sum(0).tolist())
 print('EVIDENCE',base.name,result,flush=True)
 (to/'presence.json').write_text(json.dumps(result,indent=2))
 # Keep all source hypotheses at Active/fusion.npz; the published skeleton
 # contains only accepted poses, with refusal cases made explicit in the output data.
 data.update(valid=ok,obs=original&ok,suppressed=rejected,abrupt=jump,display_trust=q)
 for k in ('xyz','uv','touch','fingers'):data[k][~ok]=np.nan
 data['source'][~ok]=0;data['score'][~ok]=0
 data['risk'][jump]=1.;data['risk'][~ok]=1.
 data['interpolated']=ok&~original
 np.savez(to/'fusion.npz',**data)
 shutil.copy2(p/'optics.json',to/'optics.json')
 return data
if __name__=='__main__':
 for d in sys.argv[1:]:main(d)