"""R2: robust palm translation only, optical -> world export, and conservative near-hand continuity guard."""
from dual import *
from scipy.ndimage import median_filter
import csv,warnings
palms=[0,5,9,13,17]
def unit(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-6)
def norm(x):return np.linalg.norm(x,axis=-1)
def world(p,od):return np.einsum('n...j,nij->n...i',p,od['R'])+od['center'].reshape(len(p),*([1]*(p.ndim-2)),3)
def palm(k,base='A',level='depth',save_results=True):
 sim=k in SCENES
 rec=L/'Recordings'/k
 od=np.load(rec/('base.npz'if sim else 'timing.npz'));d=np.load(rec/(level+'.npz'))
 a=np.load(J/(k+'-A')/'rays.npz')
 solution=np.load(J/(k+'-'+base+'-fit')/'solution.npz')
 p=solution['xyz'].astype(float);n=len(p);ok=solution['valid'];t=od['time']
 uv=a['uv'];w=float(od['width']);h=float(od['height'])
 center=uv[:,:,palms].mean(2);shape=p[:,:,palms].mean(2)
 # Sample inside the projected palm so that surfaces of the held item and tips do not attract every joint.
 q2=uv[:,:,5::4]*.63+uv[:,:,:1]*.37
 q3=p[:,:,5::4]*.63+p[:,:,:1]*.37
 q2=np.concatenate((q2,center[:,:,None]),2);q3=np.concatenate((q3,shape[:,:,None]),2)
 ix=((q2+.5)*[256/w,192/h]).astype(int)
 x,y=(ix[...,None,:]+np.array([[0,0],[-1,0],[1,0],[0,-1],[0,1]])).transpose(4,0,1,2,3)
 on=(x>=0)&(x<256)&(y>=0)&(y<192)
 key=np.arange(n)[:,None,None,None],y.clip(0,191),x.clip(0,255)
 z=d['z'][key]/10;confidence=d['conf'][key]
 keep=(confidence>0)&(z>18)&(z<125)&on
 with warnings.catch_warnings():
  warnings.simplefilter('ignore',RuntimeWarning)
  rms=np.nanmedian(np.where(keep,z,np.nan),axis=-1)
  dev=np.nanmedian(np.where(keep,abs(z-rms[...,None]),np.nan),axis=-1)
  # A centimeter-scale surface-to-center allowance, fixed in advance for all recordings.
  delta=rms+1.2-q3[...,2]
  good=(keep.sum(3)>=3)&(dev<1.1)&(abs(delta)<np.maximum(14,q3[...,2]*.30))
  shift=np.nanmedian(np.where(good,delta,np.nan),axis=2)
  spread=np.nanmedian(np.where(good,abs(delta-shift[...,None]),np.nan),axis=2)
 count=good.sum(2)
 use=(count>=3)&(spread<1.25)&a['obs']&(a['q']>.20)&ok
 if base=='Motion':
  # Keep a good binocular solution untouched. Only a missing B observation may use an axial correction.
  use&=~solution['direct'][1]
 raw=np.where(use,shift,0.)
 smooth=np.zeros_like(raw)
 for side in (0,1):
  for i in np.flatnonzero(use[:,side]):
   j=np.where((abs(t-t[i])<=.065)&use[:,side])[0]
   j=j[abs(raw[j,side]-raw[i,side])<3.5]
   smooth[i,side]=np.average(raw[j,side],weights=np.exp(-.5*((t[j]-t[i])/.032)**2))
 # Guard against sub-noise changes, limit medium confidence adjustments.
 weight=np.clip((count-1)/3,.4,1.)/(1+(np.nan_to_num(spread)/1.45)**2)
 dz=smooth*weight
 corrected=p+(shape/np.maximum(shape[...,2:],1.))[:,:,None,:]*dz[...,None,None]
 assert np.max(abs((corrected-corrected[:,:,:1])-(p-p[:,:,:1])))<1.e-7
 if save_results:
  out=J/(k+'-'+base+'-palm.npz')
  np.savez_compressed(out,xyz=corrected,world=world(corrected,od),valid=ok,direct=solution['direct'],use=use,dz=dz,support=count,spread=spread,uv=center)
 print(k,base,level,'use',use.sum(0),'median abs dz mm',np.round(np.median(abs(dz[use]))*10,2)if use.any()else None)
 return corrected,use
def summary(z):
 a=z[np.isfinite(z)]
 return dict(n=len(a),median=float(np.median(a)),p90=float(np.percentile(a,90)),max=float(np.max(a))) if len(a)else None
def spans(z):return np.flatnonzero(np.diff(np.r_[0,z.astype(int),0])).reshape(-1,2)
def phone(k):
 rec=L/'Recordings'/k;od=np.load(rec/'timing.npz');t=od['time']
 a=np.load(J/(k+'-A')/'rays.npz')
 original=np.load(J/(k+'-A-fit')/'solution.npz');p=original['xyz'].astype(float)
 corrected=np.load(J/(k+'-A-palm.npz'))
 pts=corrected['xyz']
 shape=p[:,:,palms].mean(2);c=world(shape,od)
 center=a['uv'][:,:,palms].mean(2);w=int(od['width']);h=int(od['height'])
 eligible=(a['q']>.32)&(a['obs'])&(shape[...,2]>13)&(shape[...,2]<95)&(center>[.02*w,.02*h]).all(-1)&(center<[.98*w,.98*h]).all(-1)
 # Choose the dominant near hand from the opening observation. Never attach a later person to that take.
 opening=(t<=min(1.5,t[-1]))
 confidence=(eligible[opening]*a['q'][opening]/np.maximum(10,shape[opening,:,2])).sum(0)
 if not confidence.max()>0:raise ValueError('No clear near hand at clip start')
 side=int(np.argmax(confidence));ids=np.flatnonzero(eligible[:,side])
 start=int(ids[0]);end=len(p);reason='end'
 for j,i in zip(ids[:-1],ids[1:]):
  dt=t[i]-t[j]
  if dt>.55 or (norm(c[i,side]-c[j,side])>min(20.,max(11.,200*dt))):
   end=int(j+1);reason='new_subject_or_discontinuity';break
 primary=np.zeros_like(eligible)
 primary[start:end,side]=eligible[start:end,side]
 # Rejected frames do not contain a pose in the exported track, including at identity boundaries.
 valid=primary.copy();worldPts=corrected['world'].copy();worldPts[~valid]=np.nan
 out=D/'Cases'/k;out.mkdir(exist_ok=True,parents=True)
 local=pts.copy();local[~valid]=np.nan
 np.savez_compressed(out/'hand.npz',time=t,ids=od['ids'],world_cm=worldPts,optical_cm=local,valid=valid,depth=corrected['use']&valid,uv=a['uv'],camera_R=od['R'],camera_cm=od['center'],K=od['K'])
 with (out/'joints.csv').open('w',newline='',encoding='utf-8-sig') as f:
  wr=csv.writer(f);wr.writerow('frame,time_s,side,landmark,source,world_x_m,world_y_m,world_z_m,camera_x_m,camera_y_m,camera_z_m'.split(','))
  for i,sec in enumerate(t):
   for j in range(21):
    pos=[*worldPts[i,side,j],*local[i,side,j]]
    wr.writerow([int(od['ids'][i]),round(sec,7),'LR'[side],j,('RGB+D'if corrected['use'][i,side]else 'RGB')if valid[i,side]else 'missing',*[round(float(x)/100,6)if np.isfinite(x)else '' for x in pos]])
 result=dict(frames=len(p),primary='LR'[side],start=start,endExclusive=end,lastSec=float(t[end-1]),reason=reason,raw=a['obs'].sum(0).tolist(),eligible=eligible.sum(0).tolist(),valid=int(valid.sum()),corrected=int((valid&corrected['use']).sum()),ends=[list(map(int,pair))for pair in spans(valid[:,side])],dz=summary(10*abs(corrected['dz'][valid&corrected['use']])),file=sha(out/'hand.npz'))
 save(out/'status.json',result);print('subject',str(result)[:380])
 return result
if __name__=='__main__':
 for name in sys.argv[1:]:
  palm(name)
  if name in SCENES:palm(name,'Motion')
  else:phone(name)

