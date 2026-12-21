"""Standalone diagnostics on arbitrary RGB inputs. No reference pose and no object inference."""
from fusion import *
from scipy.ndimage import maximum_filter1d,median_filter
from scipy.spatial.transform import Rotation as Rot
from stream import pack
import csv
def finitevalues(x):
 a=np.asarray(x);a=a[np.isfinite(a)]
 if not a.size:return dict(n=0,median=None,p95=None,max=None)
 return dict(n=int(a.size),median=float(np.median(a)),p95=float(np.percentile(a,95)),max=float(a.max()))
def streaks(binary,fps,cuts,minlen=.10):
 stable=np.zeros(len(binary),bool)
 for b,e in intervals(binary,cuts):
  if e-b>=max(2,round(minlen*fps)):stable[b:e]=True
 return stable
def events(d,out):
 folder=Path(out);n=len(d['uv']);fps=float(d['fps']);cuts=d['cuts']
 points=d['xyz'];uv=d['uv'];obs=d['obs'];valid=d['valid'];source=d['source']
 pinch=norm(points[:,:,4]-points[:,:,8])*1000.
 touch=d['touch'];p=points[:,:,0];speed=np.full((n,2),np.nan)
 if n>1:
  speed[1:]=norm(p[1:]-p[:-1])*fps
  speed[cuts]=np.nan
 events=[];tags=np.zeros((n,2),np.uint8)
 for h,side in enumerate('LR'):
  means=[('TipGap30mm',(pinch[:,h]<=30)&obs[:,h]),('TouchLikely',(touch[:,h]>=.5)&obs[:,h]),('FastWrist',(speed[:,h]>.70)&obs[:,h])]
  for j,(name,B) in enumerate(means):
   mask=streaks(B,fps,cuts)
   tags[:,h]+=mask.astype('B')*(2**j)
   for b,e in intervals(mask,cuts):events.append((b,e,side,name))
  for cat,B in [('ReverseOnly',(source[:,h]==2)&obs[:,h]),('Interpolated',valid[:,h]&~obs[:,h]),('AbsentOrUnresolved',~valid[:,h])]:
   for b,e in intervals(B,cuts):events.append((b,e,side,cat))
 def cell(x,prec=4):return round(float(x),prec) if np.isfinite(x) else ''
 with (folder/'events.csv').open('w',newline='',encoding='utf-8-sig') as f:
  writer=csv.writer(f);writer.writerow(['start_frame','end_exclusive','start_s','end_s','side','estimate'])
  for b,e,h,name in sorted(events):writer.writerow([b,e,cell(b/fps),cell(e/fps),h,name])
 with (folder/'tracking.csv').open('w',newline='',encoding='utf-8-sig') as f:
  wr=csv.writer(f);wr.writerow('frame time_s side observed usable evidence risk index_thumb_gap_mm contact_probability palm thumb index middle ring little wrist_speed_mps uv_wrist_x uv_wrist_y'.split())
  for i in range(n):
   for h in (0,1):
    src=(['none','forward','reverse','both'][source[i,h]] if obs[i,h] else 'short_gap' if valid[i,h] else 'none')
    wr.writerow([i,cell(i/fps,6),'LR'[h],int(obs[i,h]),int(valid[i,h]),src,cell(d['risk'][i,h]),cell(pinch[i,h],2),cell(touch[i,h]),*[cell(v) for v in d['fingers'][i,h]],cell(speed[i,h]),cell(uv[i,h,0,0],2),cell(uv[i,h,0,1],2)])
 return tags,pinch,speed
def review(dest,src='play',title='Performance',output=None):
 dest=Path(dest);folder=Path(output) if output else dest/'Export';folder.mkdir(parents=True,exist_ok=True)
 d=dict(np.load(dest/'fusion.npz'));m=dict(np.load(dest/(src+'.npz')));n=len(d['uv']);fps=float(d['fps'])
 oc=d['obs'];ok=d['valid'];risk=d['risk'];mask=ok[:,::-1]
 joints=m['kps'];cuts=d['cuts']
 tag,pinch,speed=events(d,folder)
 uv=project(joints,m['focal'],m['size']);aim=m['image']
 tips=norm(uv[:,:,4::4]-aim[:,:,4::4]);screen=norm(uv[:,:,4::4]-d['uv'][:,::-1][:,:,[8,12,16,20,4]])
 orient=m['Q'][:,:,0];wrist=np.zeros_like(mask,float)
 wrist[1:]=np.degrees(Rot.from_matrix((orient[:-1]@orient[1:].swapaxes(-1,-2)).reshape(-1,3,3)).magnitude()).reshape(-1,2)
 wrist[1:]*=mask[1:]&mask[:-1]&~cuts[1:,None]
 between=dest/(src+'-between.json')
 qa=json.loads(between.read_text()) if between.exists() else {}
 missed=np.zeros(n,bool)
 for event in qa.get('intersections',[]):missed[event[0]]=True
 true_gap=np.any((~ok)&np.r_[np.zeros((1,2),bool),ok[:-1]],1)|np.any((~ok)&np.r_[ok[1:],np.zeros((1,2),bool)],1)
 source=d['source']
 issues={
  'views_disagree':np.max(np.where(oc,risk,0),1),
  'interpolated':np.any(ok&~oc,1)*1.,
  'loss_boundary':true_gap*.9,
  'cut':cuts*.9,
  'fast_rotation':np.clip(wrist.max(1)*30./fps/33.,0,.96),
  'mesh_offset':np.clip(norm(m['handDelta']).max(1)/1.8,0,.95),
  'finger_offset':np.clip(norm(m['digitDelta']).max((1,2))/.19,0,.92),
  'remaining_overlap':(m['intersections']>0)*1.,
  'between_frames':missed*1.,
  'screen_delta':np.clip(np.max(np.where(mask[:,:,None],tips,0),axis=(1,2))/m['size'][0]*44.,0,.95)}
 weights=np.stack(list(issues.values()));u=np.max(weights,axis=0)
 m['review']=u
 # At least one bookmark per problematic neighborhood. Always retain the underlying scores.
 peaks=[]
 for i in np.flatnonzero(u>=.5):
  if not peaks or i-peaks[-1]>.50*fps:peaks.append(i)
  elif u[i]>u[peaks[-1]]:peaks[-1]=i
 with (folder/'review.csv').open('w',newline='',encoding='utf-8-sig') as f:
  w=csv.writer(f);w.writerow(['frame','time_s','priority','reason'])
  for i in peaks:w.writerow([i,round(i/fps,5),round(float(u[i]),4),'|'.join(k for k,v in issues.items() if v[i]>=.5)])
 summary=dict(frames=n,duration=n/fps,fps=fps,width=int(d['size'][0]),height=int(d['size'][1]),method=json.loads(str(d['config']))['model'],camera=json.loads((dest/'optics.json').read_text()) if (dest/'optics.json').is_file() else {},observed=oc.sum(0).tolist(),shortFill=(ok&~oc).sum(0).tolist(),unresolved=(~ok).sum(0).tolist(),bothFrames=int(oc.all(1).sum()),atLeastOne=int(oc.any(1).sum()),reverseOnly=((source==2)&oc).sum(0).tolist(),forwardOnly=((source==1)&oc).sum(0).tolist(),cuts=int(cuts.sum()),review=len(peaks),warningFrames=int((u>=.5).sum()),intersectionsBeforeProjection=int((m['priorIntersections']>0).sum()),intersections=int((m['intersections']>0).sum()),between=qa.get('samples',[]),maxCorrectionMm=float(m['surfaceDeltaMm'].max()),fingerScreenTargetPx=finitevalues(tips[mask]),fingerToImageHeadPx=finitevalues(screen[mask]),wristAngleStep=finitevalues(wrist[mask]),solverSeconds=float(m['elapsed']),meshSeconds=float(m['meshSec']))
 summary['camera'].pop('geometry',None)
 (folder/'summary.json').write_text(json.dumps(summary,indent=2))
 pack(m,folder/(title+'.ahp'),False,dest/'animation.npz')
 np.savez_compressed(folder/'Hands.npz',**{k:d[k] for k in ['xyz','uv','valid','obs','source','score','risk','fingers','touch','fps','size','focal','cuts']},review=u,pinch_mm=pinch,events=tag,wrist_speed=speed)
 np.savez(dest/'timeline.npz',risk=u,marks=peaks,events=tag,velocity=speed,gap=pinch)
 print('REVIEW',title,'observed',summary['observed'],'short fill',summary['shortFill'],'absent or missing',summary['unresolved'],'marks',len(peaks),'cross',summary['intersections'],'vs raw UV',summary['fingerToImageHeadPx'],flush=True)
 return summary
if __name__=='__main__':review(*sys.argv[1:])