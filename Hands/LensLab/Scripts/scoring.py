"""Independent, per-side, same-frame scoring of the original UE pose and recovered UE playback.
No use of output ratings or annotation files by the estimator. Centimetres -> millimetres.
"""
from lab import *
from runtime_pose8 import fk
from fusion import runs,unit
from joints import basis
import csv
def ratio(a,n):return round(100.*int(a)/int(n),3) if n else None
def lens(k,f,final=True,other=None,variant=""):
 key=variant+k+str(f);dest=D/'Cases'/key
 ref=np.load(Q/(k+'-truth.npz'))['cm']
 obstruction=np.load(Q/(k+'-items.npz'))['blocked']
 native=project(ref,f)
 frame=(native>=0).all(-1)&(native<[3840,2160]).all(-1)&(ref[:,:,:,2]>1.5)
 hint=frame[:,:,0]&(frame.sum(-1)>=11);full=frame.all(-1)
 active=np.arange(len(ref))
 o=dict(np.load(dest/'Hands.npz'));on=o['valid'];obs=o['obs'];fps=float(o['fps'])
 assert 60.==fps and len(on)==len(ref) and (o['size']==[3840,2160]).all()and abs(np.rad2deg(2*np.arctan2(o['size'][0]/2,o['focal']))-f)<.01
 tgt=np.load(dest/'RigTargets.npz')['cm']
 if final:
  pred=fk(dest/'UE-pose.bin')
  assert mag(pred[on]-tgt[on]).max(initial=0)*10<.01
 else:pred=tgt
 if other is not None:pred=other
 pred=pred.copy();pred[~on]=np.nan
 xyz=pred-pred[:,:,:1];original=ref-ref[:,:,:1]
 err=10*mag(original-xyz);absolute=10*mag(pred-ref);tip=err[:,:,4::4];joint=err[:,:,[j for j in range(1,21)if j%4]]
 wt=absolute[:,:,0];pin=absolute[:,:,4::4]
 # Geometrically normalize the intermediate and distal hinge angles, independently of wrist orientation.
 def bend(x):
  q=x[:,:,1:].reshape(len(x),2,5,4,3);dirs=unit(np.diff(q,axis=3))
  return np.degrees(np.arccos((dirs[:,:,:,:2]*dirs[:,:,:,1:]).sum(-1).clip(-1,1)))
 angular=np.abs(bend(ref)-bend(pred))
 palm=np.degrees(np.arccos((((basis(ref)*basis(pred)).sum((-1,-2))-1)*.5).clip(-1.,1.)))
 # True centres only: wrist + 3 native joints per digit. Do not count virtual tips here.
 true_indices=[j for j in range(21)if not j or j%4!=0]
 cent=absolute[:,:,true_indices];projection=project(pred,f)
 screen=mag(projection[:,:,true_indices]-native[:,:,true_indices])
 span=mag(np.ptp(native,axis=2))
 pck=(tip<20)&on[...,None];miss=~on&hint
 loc=(mag(projection[:,:,0]-native[:,:,0])<.06*np.hypot(3840,2160))&on
 hard=(obstruction[:,:,4::4].sum(2)>=3)&full
 return dict(ref=ref,pred=pred,mask=frame,full=full,hint=hint,blocked=obstruction,valid=on,obs=obs,wrist=wt,hinge=angular,palm=palm,tip=tip,bones=joint,tipAbs=pin,centres=cent,projected=screen,span=span,pck=pck,miss=miss,close=loc,heavy=hard,nativeUV=native,outputUV=projection)
def stat(x):
 x=np.asarray(x);x=x[np.isfinite(x)].ravel()
 if len(x)==0:return dict(count=0,median=None,p90=None,mean=None,peak=None)
 return dict(count=len(x),median=round(float(np.median(x)),3),p90=round(float(np.percentile(x,90)),3),mean=round(float(np.mean(x)),3),peak=round(float(x.max()),3))
def tipstats(a,choose):
 mask=np.broadcast_to(choose,a['tip'].shape);sup=a['valid'][...,None]&mask
 hits=mask&a['pck'];n=int(mask.sum());measured=int((hits&a['obs'][...,None]).sum())
 return dict(hits=int(hits.sum()),n=n,hitPct=ratio(hits.sum(),n),on=int(sup.sum()),missing=int(n-sup.sum()),estimatedHits=int(hits.sum()-measured),measuredHits=measured,error=stat(a['tip'][sup]))
def score(a,common=None):
 on=a['valid'];observed=a['obs'];full=a['full'];hint=a['hint'];miss=a['miss'];m=a['mask']
 scenes=m.all((1,2));n=len(on)
 h=a['heavy'];b=a['blocked'][:,:,4::4];t=m[:,:,4::4];either=on.any(1)
 result=dict(frames=n,handFrames=int(on.size),allInside=int(scenes.sum()),allInsidePct=ratio(scenes.sum(),n),bothTracked=int(on.all(-1).sum()),noOutput=int((~either).sum()),anyHand=int(either.sum()),inside=int(hint.sum()),insideHandsL_R=hint.sum(0).tolist(),fullyInsideHands=int(full.sum()),inFramePoints=int(m.sum()),points=int(m.size),wristPresentInSource=int(m[:,:,0].sum()),tracked=int(on.sum()),trackedL_R=on.sum(0).tolist(),direct=int(observed.sum()),inferred=int((on&~observed).sum()),outsideTracked=int((on&~hint).sum()),miss=int(miss.sum()),missPct=ratio(miss.sum(),hint.sum()),coveragePct=ratio((on&hint).sum(),hint.sum()),missL_R=miss.sum(0).tolist(),withinScreenRadius=int((a['close']&hint).sum()),observedMiss=int((~observed&hint).sum()),noTraceLongestL_R=[max([int(j-i) for i,j in runs(miss[:,k])]+[0])for k in [0,1]],wristMm=stat(a['wrist'][on]),wristInFrameMm=stat(a['wrist'][hint&on]),palmDeg=stat(a['palm'][on]),hingeDeg=stat(a['hinge'][on]),tipWorldMm=stat(a['tipAbs'][on]),jointLocalMm=stat(a['bones'][on]),jointWorldMm=stat(a['centres'][on]),reprojectionPx=stat(a['projected'][on]),imageSpan=stat(a['span'][full]),allTips=tipstats(a,np.ones_like(t)),inFrameTips=tipstats(a,t),outsideTips=tipstats(a,~t),fullyFramedTips=tipstats(a,full[...,None]),itemCovered=tipstats(a,b&t),itemClear=tipstats(a,~b&t),heavilyBlocked=tipstats(a,h[...,None]),heavyNT=int(h.sum()),heavyMiss=int((h&~on).sum()),leftTips=tipstats(a,np.array([True,False])[None,:,None]),rightTips=tipstats(a,np.array([False,True])[None,:,None]))
 if common is not None:
  same=common&on
  result.update(sharedTips=tipstats(a,same[...,None]),sharedHinge=stat(a['hinge'][same]),sharedWrist=stat(a['wrist'][same]),sharedPalm=stat(a['palm'][same]),sharedSpan=stat(a['span'][same]),sharedHands=int(same.sum()))
 return result
def trial(k,f,actual=True):
 a=lens(k,f,actual);key=k+str(f);s=score(a)
 print(key,'pck',s['allTips']['hits'],s['allTips']['n'],s['allTips']['hitPct'],'miss',s['miss'],s['inside'],'wrist',s['wristMm']['median'],'hinge',s['hingeDeg']['mean'],flush=True)
 return a
def finish():
 index={};groups={};byaction={}
 for k in MOVES:
  views={f:trial(k,f)for f in FOVS};commons=np.logical_and.reduce([u['full']&u['valid']for u in views.values()])
  for f,u in views.items():
   key=k+str(f);index[key]=u;byaction[key]=score(u,commons)
   np.savez_compressed(E/(key+'-metrics.npz'),**u)
   store(E/(key+'-result.json'),byaction[key])
  if k==MOVES[0]:common=commons
  else:common=np.concatenate([common,commons])
 for f in FOVS:
  both={name:np.concatenate([index[k+str(f)][name]for k in MOVES])for name in u}
  groups[str(f)]=score(both,common)
  print('POOLED',f,groups[str(f)]['allTips']['hitPct'],groups[str(f)]['sharedTips']['hitPct'],flush=True)
 with (E/'per-hand.csv').open('w',encoding='utf-8-sig',newline='')as fd:
  w=csv.writer(fd);w.writerow('action hfov frame seconds hand reference_points_in_frame wrist_in_frame eligible_hand tips_occluded_by_prop tracked image_candidate wrist_err_mm wrist_rotation_err_deg hinge_mae_deg all5_hits20mm thumb_mm index_mm middle_mm ring_mm pinky_mm'.split())
  def fmt(v):return round(float(v),5)if np.isfinite(v)else ''
  for k in MOVES:
   for f in FOVS:
    a=index[k+str(f)]
    for i in range(len(a['valid'])):
     for h in [0,1]:
      m=a['mask'][i,h];w.writerow([k,f,i,round(i/60,5),'LR'[h],int(m.sum()),int(m[0]),int(a['hint'][i,h]),int(a['blocked'][i,h,4::4].sum()),int(a['valid'][i,h]),int(a['obs'][i,h]),fmt(a['wrist'][i,h]),fmt(a['palm'][i,h]),fmt(a['hinge'][i,h].mean()),int(a['pck'][i,h].sum()),*map(fmt,a['tip'][i,h])])
 store(E/'Results.json',dict(time=now(),views=groups,shots=byaction,units='millimetres, degrees and pixels of source 4K',policy='Fixed camera centres. Only hand poses from matching frame and anatomical side counted. Missing or parked hand scores 0/5. Shared = same hand fully in frame and tracked in all three views. Tip score threshold 20mm relative to wrist, no rotation, translation registration beyond wrist subtraction or scale fit.'))
if __name__=='__main__':
 if len(sys.argv)>1:
  for key in sys.argv[1:]:
   f=next(z for z in FOVS if key.endswith(str(z)));trial(key[:-len(str(f))],f,(D/'Cases'/key/'UE-pose.bin').is_file())
 else:finish()
