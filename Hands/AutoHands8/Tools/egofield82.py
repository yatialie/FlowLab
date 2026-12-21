"""Single-camera egocentric game tracker extension.
Rescue well supported, short foreground motion that a generic dwell time could erase.
Reject distant detections using both angular size and metric depth. All decisions are
on camera arrays. No action timestamps, objects, names, labels or external poses.
"""
from record import sha,ROOT as R
from fusion import intervals,norm,runs
from joints import basis
from bridge8 import angle
from identity8 import conflict,evaluate
from association8 import evidence,judge
from palm82 import palm_guard
from pathlib import Path
from scipy.ndimage import maximum_filter1d
import numpy as np,sys,json,shutil
from stages import step
def read(p):return json.loads(Path(p).read_text(encoding='utf8'))
def save(p,d):Path(p).write_text(json.dumps(d,indent=1),encoding='utf8')
def disable(d,mask):
 for k in ('valid','obs','interpolated','optical_extension','supplemental','occlusion_rebuilt','borrowed','border_fill','rescue','domain_weak','carried','recovered_gap','extended_occlusion'):
  if k in d:d[k][mask]=False
 for k in ('xyz','uv','actor_xyz','touch','fingers'):d[k][mask]=np.nan
 d['source'][mask]=0;d['score'][mask]=0;d['risk'][mask]=1.;d['suppressed'][mask]=True;d['confidence'][mask]=0.
def radius(d):
 u=d['uv'];r=norm(np.ptp(u,axis=2))/float(d['focal'])
 z=d['xyz'][:,:,[0,5,9,13,17],2].mean(2)
 return z,r
def nearfield(d):
 z,r=radius(d);valid=d['valid'];obs=d['obs'];fps=float(d['fps'])
 # Foreground and background are tested jointly. Preserve a foreshortened fist if it is close.
 ref=z[obs&(d['score']>.4)&(r>.135)&(z>.09)&(z<1.)]
 limit=float(np.clip(2.55*np.median(ref),.87,1.18))if len(ref)>=25 else 1.1
 far=(z>limit)&(r<.205)&valid
 hide=far.copy()
 for h in (0,1):
  for a,b in intervals(valid[:,h],d['cuts']):
   sl=np.s_[a:b,h]
   if np.mean(far[sl])>.52 and np.mean((z[sl]<.72)|(r[sl]>.25))<.08:
    hide[sl]=True
   # A distant point can otherwise be bridged to a foreground object. Estimate the display
   # window from the nearest supported neighbour, never connect the two by depth alone.
   seen=np.flatnonzero(obs[sl])+a
   if not len(seen):continue
   for j in np.flatnonzero(~obs[sl])+a:
    i=seen[np.argmin(np.abs(seen-j))]
    if far[i,h]and (z[j,h]>.68 or r[j,h]<.16):hide[j,h]=True
  for a,b in intervals(valid[:,h]&~hide[:,h],d['cuts']):
   if (b-a<2 and (not d['obs'][a:b,h].any()or d['score'][a:b,h].max()<.75))or not d['obs'][a:b,h].any():hide[a:b,h]=True
 return hide,limit
def unsupported(d,ev):
 # Egocentric run cycles create empty patches at the bottom edge. A moving background or a
 # stationary HUD can attract the optical features. Require local evidence in either direction.
 v=d['valid'];obs=d['obs'];sz=d['size'];fps=float(d['fps']);n=len(v)
 fail=np.zeros_like(v);records=[]
 for h in (0,1):
  for a,b in intervals(v[:,h]&~obs[:,h],d['cuts']):
   if b-a<max(2,.10*fps):continue
   ids=np.arange(a,b);pts=d['uv'][ids,h];mean=pts.mean(1)/sz
   span=norm(np.ptp(pts,axis=1));inview=((pts>=0)&(pts<sz)).all(-1)
   votes=np.zeros(len(ids),bool)
   for side in ('ahead','return'):
    match=norm(pts-ev[side+'_uv'][ids,h]).mean(-1)<np.maximum(.03*sz[0],.39*span)
    votes|=match&(ev[side+'_score'][ids,h]>.12)
   if votes.mean()>.29:continue
   left=a>0 and obs[a-1,h]and not d['cuts'][a]
   right=b<n and obs[b,h]and not d['cuts'][b]
   edge=np.minimum(pts[:,0]/sz,1-pts[:,0]/sz).min(1)
   drifting=norm(np.ptp(mean,axis=0))
   limit=np.median(edge)
   likely_exit=bool(limit<.12 or np.mean(inview)<.67 or drifting>.28)
   flow=d['optical_extension'][ids,h].mean()>.6
   # Interpolation needs at least one plausible visible wrist anchor for long stays at the edge.
   cause=None
   if not(left and right)and likely_exit and flow and votes.sum()==0:cause='unbracketed'
   if likely_exit and (b-a)>.27*fps and votes.mean()<.17:cause='weak boundary'
   if flow and drifting<.008 and (b-a)>.26*fps and not votes.any():cause='fixed patch'
   if b-a>fps*.56 and votes.mean()<.10 and (limit<.17 or not(left and right)):cause='long unverified'
   if cause:
    fail[ids,h]=True;records.append([int(h),int(a),int(b),cause])
 return fail,records
def restore_fast(d,prior,ev,raw,appearance):
 from bind8 import armature
 valid=d['valid'];fps=float(d['fps']);sz=d['size'];n=len(valid);obs=prior['obs']
 z,r=radius(prior);q=prior['score'];u=prior['uv'];x=prior['xyz'];rot=basis(x)
 cover=((u>=0)&(u<sz)).all(-1).sum(-1)
 paired=(prior['source']==3)
 certainty=prior['confidence'].mean(-1)
 # In a close view the arm can traverse large image distances in only a few frames.
 # Protect brief, independently confirmed bursts rather than relaxing all confidence cuts.
 eligible=(prior['valid']&~valid&~d.get('duplicate_guard',np.zeros_like(valid))&(cover>=6)&(z>.076)&(z<.83)&(r>.136)&(r<1.97))
 eligible&=((q>.16)|((q>.108)&paired)|~obs)
 present=np.zeros_like(eligible);trimmed=0
 for h in (0,1):
  for i in np.flatnonzero(eligible[:,h]&valid[:,1-h]):
   touch,ratio,nt,dist=conflict(u[i,h],d['uv'][i,1-h],sz)
   if touch or (ratio>.48 and nt<2 and dist<.4):eligible[i,h]=False
  cuts=d['cuts'].copy()
  moves=norm(np.diff(x[:,h,0],axis=0))*fps
  turns=angle(rot[:-1,h],rot[1:,h])*fps
  shifts=norm(np.diff(u[:,h].mean(1),axis=0))/sz[0]*fps
  bad=(moves>5.3)|(turns>np.deg2rad(1990.))|(shifts>5.6)
  cuts[1:]|=bad
  for a,b in intervals(eligible[:,h],cuts):
   for edge in (0,1):
    start=a if edge==0 else b-1;near=a-1 if edge==0 else b
    if not 0<=near<n or not valid[near,h] or d['cuts'][max(start,near)]:continue
    step=norm(x[start,h,0]-d['xyz'][near,h,0])
    pix=norm(u[start,h].mean(0)-d['uv'][near,h].mean(0))/sz[0]
    if step*fps>4.6 or pix*fps>5. or angle(rot[start,h],basis(d['xyz'][near:near+1])[0,h])*fps>np.deg2rad(1710.):
     if edge==0:a+=1
     else:b-=1
     trimmed+=1
   if b<=a:continue
   ids=np.flatnonzero(obs[a:b,h])+a
   if not len(ids):continue
   # Trim unsupported extrapolation unless the existing solution connects it on that side.
   linkedA=a>0 and valid[a-1,h]and not d['cuts'][a]
   linkedB=b<n and valid[b,h]and not d['cuts'][b]
   if not linkedA:a=int(ids[0])
   if not linkedB:b=int(ids[-1]+1)
   close=linkedA or linkedB
   median=np.median(q[ids,h]);evidence=paired[ids,h]
   if len(ids)<(1 if close else max(2,round(.064*fps))):continue
   if b-a>2.1*len(ids)and not(linkedA and linkedB):continue
   strong=(median>.36 and (evidence.any()or len(ids)>=3))or (evidence.mean()>.61 and median>.215)or(median>.53)
   if not strong and not(close and median>.225 and (evidence.any() or len(ids)>=2)):continue
   if not close and np.median(cover[ids,h])<9:continue
   if np.median(certainty[ids,h])<.025 or np.mean(r[ids,h])<.165:continue
   if len(ids)==1 and median<.47:continue
   if float(z[ids,h].max())>2.5*float(z[ids,h].min()):continue
   present[a:b,h]=True
 both=present.all(1)
 for i in np.flatnonzero(both):
  if conflict(u[i,0],u[i,1],sz)[0]or conflict(u[i,1],u[i,0],sz)[0]:
   present[i,np.argmin(q[i]+.4*certainty[i])]=False
 for h in range(2):
  for a,b in intervals(present[:,h],d['cuts']):
   if b-a<2 and not (a>0 and valid[a-1,h]or b<n and valid[b,h]):present[a:b,h]=False
 if not present.any():return present,trimmed
 c=armature(prior,raw,dict(np.load(R/'Models/bind12239.npz')),1.,appearance,ev)
 # Both the original measurement stream and the fitted actor are restored; no artificial contact.
 for name in ('xyz','uv','obs','valid','fingers','touch','confidence','source','score','interpolated','rescue','flow_confidence'):
  if name in d and name in prior:d[name][present]=prior[name][present]
 for name in ('actor_xyz','model_trust','reverse_weight'):
  if name in d and name in c:d[name][present]=c[name][present]
 for field in ('suppressed','optical_extension','supplemental','occlusion_rebuilt','borrowed','border_fill','carried','recovered_gap'):
  if field in d:d[field][present]=False
 inferred=present&~obs
 d['domain_weak'][present]=True;d['risk'][present]=np.maximum(.78,prior['risk'][present])
 d['interpolated'][inferred]=True;d['confidence'][inferred]=0;d['score'][inferred]=0
 d['source'][inferred]=0;d['fingers'][inferred]=np.nan;d['touch'][inferred]=np.nan
 return present,trimmed
def prepare(base,output='Field'):
 base=Path(base);work=base/'Calibrated';folder=base/output;folder.mkdir(exist_ok=True)
 d=dict(np.load(work/'fusion.npz'));original=dict(np.load(base/'observations.npz'));ev=dict(np.load(base/'evidence.npz'))
 assert str(d['profile'])=='game'and d['valid'].any()
 start=d['valid'].copy()
 # The exposure and domain calibration stages can correctly opt out on a new clip.
 # Every optional flag referenced by the foreground pass then defaults to no evidence.
 for optional in ('domain_weak','optical_extension','supplemental','suppressed','occlusion_rebuilt','border_fill','borrowed','recovered_gap'):
  if optional not in d:d[optional]=np.zeros_like(start)
 masked,summary=evaluate(d,original)
 disable(d,masked);d['duplicate_guard']=masked
 both,groups=judge(d,evidence(d,ev))
 disable(d,both);d['duplicate_guard']|=both
 field,limit=nearfield(d);disable(d,field)
 extra,trim=restore_fast(d,dict(np.load(base/'prior.npz')),ev,dict(np.load(base/'raw.npz')),dict(np.load(base/'appearance.npz')))
 # Drop remaining physically distant or unsupported detections after adding newer candidates.
 leftover,_=nearfield(d);disable(d,leftover)
 extra&=d['valid'];d['fast_confirmed']=extra;d['outside_reach']=(field|leftover)&~d['valid']
 weak,discarded=unsupported(d,ev)
 disable(d,weak)
 extra&=d['valid'];d['fast_confirmed']=extra
 turns=palm_guard(d)
 assert np.all(~d['obs']|d['valid'])and np.isfinite(d['actor_xyz'][d['valid']]).all()
 assert not (d['obs']&~d['valid']).any()
 for nm in ('xyz','uv'):assert np.isfinite(d[nm][d['valid']]).all()
 np.savez(folder/'fusion.npz',**d)
 for file in ('optics.json','bridged.json'):
  shutil.copy2(work/file,folder/file)
 def totals(b):return b.sum(0).astype('i').tolist()
 info=read(work/'presence.json')
 info.update(version='8.2-preview',accepted=totals(d['valid']),detected=totals(d['obs']),inferred=totals(d['valid']&~d['obs']),added=totals(d['valid']&~original['valid']),lost=totals(original['valid']&~d['valid']),initialSolverInput=sha(work/'fusion.npz'),solverInput=sha(folder/'fusion.npz'),withheldDuplicates=totals(d['duplicate_guard']),replacement=totals(d['occlusion_rebuilt']),border=totals(d['border_fill']),extraScan=totals(d['supplemental']&d['obs']),rigidFlow=totals(d['optical_extension']&d['valid']),confirmedShortTracks=totals(extra),farOrUnsupported=totals(d['outside_reach']),reachGateM=limit,unsupportedEstimates=totals(weak))
 if 'extendedOcclusion'in info:
  info['extendedBeforeField']=info.pop('extendedOcclusion')
  info['extendedOcclusion']=totals(d.get('extended_occlusion',np.zeros_like(start))&d['valid'])
 proof=dict(algorithm=sha(Path(__file__)),initialSuppressed=int(masked.sum()),previousValid=int(start.sum()),repeated=int(both.sum()),distant=int(d['outside_reach'].sum()),recovered=int(extra.sum()),recoveredObserved=int((extra&d['obs']).sum()),active=int(d['valid'].sum()),trimmed=trim)
 save(folder/'presence.json',info)
 save(folder/'field-decisions.json',dict(**proof,conflicts=groups,rotationGuard=turns,unsupported=discarded))
 save(folder/'visibility_decisions.json',dict(rejected=int(masked.sum()+both.sum()),episodes=summary,independent=groups))
 print('FIELD',proof,flush=True)
 return folder
def fit(video,folder):
 from articulation import measure,choose,fade
 from engine8 import contact_pass
 step('sleeve',video,folder);step('solve82',folder,'motion');step('separate',folder,'motion','play')
 step('stabilize',folder);measure(folder,'final');choose(folder);fade(folder);contact_pass(folder)
def publish(folder,dest,label):
 import engine8
 from motion_review8 import inspect
 dest=Path(dest);dest.mkdir(exist_ok=True,parents=True)
 engine8.export_details(folder,folder.parent,dest,label,True,True)
 for source in ('field-decisions.json','visibility_decisions.json'):
  shutil.copy2(folder/source,dest/source)
 for source in ('coverage_refinement.json','replacement.json','extended_test.json'):
  if (folder.parent/source).exists():shutil.copy2(folder.parent/source,dest/source)
 inspect(folder,dest)
if __name__=='__main__':
 cmd=sys.argv[1];args=sys.argv[2:]
 if cmd=='prepare':prepare(*args)
 elif cmd=='fit':fit(Path(args[0]).resolve(),Path(args[1]).resolve())
 elif cmd=='export':publish(Path(args[0]).resolve(),*args[1:])
