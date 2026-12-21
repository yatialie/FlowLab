"""Fade out the last avoidance translation when only one of two hands stays tracked.
The observed gesture, camera, motion flags and every pose rotation remain unchanged."""
from pathlib import Path
import json,sys,numpy as np
from fusion import intervals,norm,unit,project
def energy(m):
 flags=m['valid'];same=flags[:-1]&flags[1:]&~m['cuts'][1:,None]
 both=same[1:]&same[:-1]
 delta=m['handDelta'];pos=m['P'][:,:,0];kp=m['kps'][:,:,4::4]
 def stats(q):
  if q.size==0:return dict(peak=None,rms=None)
  return dict(peak=float(np.max(q)),rms=float(np.sqrt(np.mean(q.astype(float)**2))))
 e=norm(project(kp,m['focal'],m['size'])-m['image'][:,:,4::4])[flags]
 return dict(avoidanceStepMm=stats(10*norm(np.diff(delta,axis=0))[same]),wristStepMm=stats(10*norm(np.diff(pos,axis=0))[same]),wristSecondDifferenceMm=stats(10*norm(np.diff(pos,n=2,axis=0))[both]),tipToInputPx=stats(e[np.isfinite(e)]))
def project_energy(pa,f,wh,shift):
 return norm(project(pa+shift[:,None,:],f,wh)-project(pa,f,wh))
def handoff(m,h,begin,end):
 v=m['valid'];fps=float(m['fps']);x=m['kps'][:,h,4::4];f=m['focal'];wh=m['size']
 time=np.arange(begin,end);n=len(time)
 off=m['handDelta'][:,h]
 smooth=np.zeros((n,3));envelope=np.zeros(n)
 for anchor in (begin-1,end):
  if anchor<0 or anchor>=len(v) or not v[anchor].all() or m['cuts'][max(anchor,begin if anchor<begin else end)]:continue
  source=off[anchor];width=float(norm(source))
  if width<.12:continue
  # The relaxation time scales with the velocity cost of returning to zero.
  period=max(3,round(fps*np.clip(1.7*width/42.+.031,.065,.235)))
  step=np.abs(time-anchor)
  strength=.5+.5*np.cos(np.pi*np.clip(step/period,0,1))
  if not strength.any():continue
  # Offset is carried in the local viewing direction to avoid perspective drift.
  c=x[anchor].mean(0);axis=unit(c)
  attitude=unit(x[time].mean(1))
  recovery=source+(attitude-axis)*np.dot(axis,source)
  recovery=unit(recovery)*width
  envelope+=strength;smooth+=strength[:,None]*recovery
 smooth/=np.maximum(1.,envelope)[:,None]
 if not envelope.any():return
 raw=x[time].astype(float);diff=smooth-off[time]
 pixels=project_energy(raw,f,wh,diff).max(1)
 # A release can never justify a large new error in the image.
 smooth=off[time]+diff*np.minimum(1.,.022*wh[0]/pixels.clip(.001))[:,None]
 l=max(0,begin-2);r=min(len(v),end+2)
 mask=v[l:r,h];active=mask[1:]&mask[:-1]&~m['cuts'][l+1:r];acc=active[1:]&active[:-1]
 if not active.any():return
 def costs(offset):
  x0=off[l:r].copy();x0[begin-l:end-l]=offset
  vel=norm(np.diff(x0,axis=0))[active]
  a=norm(np.diff(x0,n=2,axis=0))[acc]
  obs=m['P'][l:r,h,0]+x0-off[l:r];sw=norm(np.diff(obs,n=2,axis=0))[acc]
  return float(np.sum(vel**2)+.75*np.sum(a**2)+.40*np.sum(sw**2)),float(vel.max()),float(sw.max(initial=0.))
 current=costs(off[time]);best=current;winner=None
 for amount in (1.,.83,.65,.47):
  cand=off[time]+(smooth-off[time])*amount
  score=costs(cand)
  if score[0]<best[0] and score[1]<current[1] and score[2]<max(.25,current[2]*1.04):
   best=score;winner=cand
 if winner is None:return
 diff=winner-off[time];delta=norm(diff);changed=delta>.00001
 if not changed.any():return
 info=dict(hand=['R','L'][h],first=int(time[changed][0]),last=int(time[changed][-1]),affected=int(changed.sum()),beforeStepMm=10*current[1],afterStepMm=10*best[1],peakTipChangePx=float(project_energy(raw,f,wh,diff).max()))
 m['kps'][time,h]+=diff[:,None];m['P'][time,h]+=diff[:,None];m['handDelta'][time,h]=winner
 return info
def smooth(work,tag='delivery',dest='continuous'):
 work=Path(work);m=dict(np.load(work/(tag+'.npz')));valid=m['valid'];pre=energy(m);data=[]
 for h in (0,1):
  for i,j in intervals(valid[:,h]&~valid[:,1-h],m['cuts']):
   item=handoff(m,h,i,j)
   if item:data.append(item)
 m['surfaceDeltaMm']=norm(m['kps']-np.load(work/'motion.npz')['kps'])*10
 m['review']=np.maximum.reduce([(m['intersections']>0).astype(float),np.minimum(.96,norm(m['handDelta']).max(1)/1.65),np.minimum(.96,norm(m['digitDelta']).max((1,2))/.185)])
 post=energy(m)
 info=dict(algorithm='single-hand rigid release',before=pre,after=post,changes=data)
 (work/'releases.json').write_text(json.dumps(info,indent=2))
 print('RELEASE',len(data),'intervals /',sum(d['affected'] for d in data),'hand frames',pre,post,flush=True)
 np.savez(work/(dest+'.npz'),**m)
 return info
if __name__=='__main__':smooth(*sys.argv[1:])