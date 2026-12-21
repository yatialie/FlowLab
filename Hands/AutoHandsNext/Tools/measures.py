"""Offline evaluation: all comparisons are on the exact same frame and original reference mask."""
from aggregate import pool,merge,TEST,DEV
from occlusion_score import masks,check
from seal2 import seal
from skeleton import *
import csv,json
from pathlib import Path
blind=['Dishes','Cloth','Board','Chopsticks','Blocks']
def prepare_reference(k):
 src=R/'Bench/unseen'/(k+'.hdf5')
 if src.exists() and not (R/'Bench'/(k+'.hdf5')).exists(): (R/'Bench'/(k+'.hdf5')).write_bytes(src.read_bytes())
def score_group(keys,fn,prefix=''):
 seal()
 summary={};datasets=[];pairs=[]
 for key in keys:
  prepare_reference(key)
  base=R/'Runs'/key
  final=base/prefix
  methods={'before':'fusion','new':'Active/fusion','calibrated':'label_only','new_no_flow':'Motion/fusion'}
  from joints import convert
  # Recompute the prior optional device mapping on exactly the same old detections.
  v=convert(dict(np.load(base/'fusion.npz')),R/'Assets/align.npz')
  np.savez(base/'label_only.npz',**v)
  arr={n:pool(key,(prefix+'/' if prefix and n.startswith('new') else '')+m) for n,m in methods.items()}
  summary[key]={n:merge([item]) for n,item in arr.items()};datasets.append(arr)
  tag=prefix+'/Active' if prefix else 'Active'
  check(key,tag) if not prefix else None
 for title in methods:summary.setdefault('combined',{})[title]=merge([a[title] for a in datasets])
 hdr=['clip','method','frames','eligible_hands','eligible_fingertips','direct_fingertips','hits20','PCK20_pct','PCK30_pct','local_median_mm','local_p95_mm','absolute_median_mm','finger_heading_median_deg','pinch_f1_pct','gap_median_error_mm','acceleration_error_mm_per_frame_squared','suspected_handedness_conflicts']
 with (R/'Check'/(fn+'.csv')).open('w',encoding='utf-8-sig',newline='')as out:
  w=csv.writer(out);w.writerow(hdr)
  for k,d in summary.items():
   for name,p in d.items():
    row=[k,name,p['totalFrames'],p['validHands'],p['validTips'],p['measuredTips'],p['tipHits20'],p['tip20'],p['tip30'],p['tipLocalMm']['median'],p['tipLocalMm']['p95'],p['tipAbsoluteMm']['median'],p['directionDegrees']['median'],p['pinch']['f1'],p['gapMm']['median'],p['velocityChangeMmPerFrameSq']['median'],p['switchCandidates']]
    w.writerow(row)
    if k=='combined':print(*row)
 (R/'Check'/(fn+'.json')).write_text(json.dumps(summary,indent=1))
 return summary
def rig_items(key,old):
 base=(R/'Runs'/key)
 d=old/'Reruns'/key
 v=base/'Active';a=dict(np.load(v/'final.npz'));orig=dict(np.load(d/'final.npz'))
 p,u,c,m,_=masks(key);perm=np.argsort(np.r_[0,5:21,1:5])
 # Use the known scale applied by the renderer only. Do not estimate a best fit or rotate the labels.
 def extract(x):return x['kps'][:,::-1][:,:,perm]/(100.*float(x['scale']))
 x=extract(orig);y=extract(a)
 assert x.shape==y.shape==p.shape
 observed=orig['obs'][:,::-1]&a['obs'][:,::-1];both=m['official']&observed[...,None]
 def kpi(t):
  diff=norm((t-t[:,:,:1])-(p-p[:,:,:1]))[:,:,tips]*1000
  A=unit(t[:,:,tips]-t[:,:,tips-3]);B=unit(p[:,:,tips]-p[:,:,tips-3])
  angle=np.degrees(np.arccos((A*B).sum(-1).clip(-1,1)))
  good=both&(c[:,:,tips-3]>=.5)
  width=norm(t[:,:,4]-t[:,:,8]);target=norm(p[:,:,4]-p[:,:,8])
  use=both[:,:,0]&both[:,:,1]
  # Also measure the angle of the vector from thumb to index on separation beyond noise.
  t0=unit(t[:,:,8]-t[:,:,4]);t1=unit(p[:,:,8]-p[:,:,4])
  diffangle=np.degrees(np.arccos((t0*t1).sum(-1).clip(-1,1)))
  return dict(direction=angle[good],tipDistance=diff[both],gap=1000*abs(width-target)[use],pinchAngle=diffangle[use&(target>.025)])
 return [kpi(x),kpi(y)]
def rig(old):
 seq={k:rig_items(k,Path(old)) for k in TEST}
 seq['combined']=[{k:np.concatenate([p[i][k] for p in seq.values()])for k in next(iter(seq.values()))[i]}for i in (0,1)]
 results={}
 for key,items in seq.items():
  x={s:{k:dict(n=len(v),median=float(np.median(v)),p95=float(np.percentile(v,95)),mean=float(np.mean(v)))for k,v in q.items()}for s,q in zip(('before','new'),items)}
  results[key]=x
  print('RIG',key,[(k,round(x['before'][k]['median'],2),round(x['new'][k]['median'],2)) for k in x['before']])
 (R/'Check/rig_comparison.json').write_text(json.dumps(results,indent=2))
if __name__=='__main__':
 if sys.argv[1]=='regression':score_group(TEST,'Original4')
 if sys.argv[1]=='fresh':score_group(blind,'Independent5','Selected')
 if sys.argv[1]=='rig':rig(sys.argv[2])
