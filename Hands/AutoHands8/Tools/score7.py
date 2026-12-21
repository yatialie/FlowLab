"""Post-inference reference tests. Report earlier estimates and the actual displayable poses separately."""
import sys,json,numpy as np,csv,hashlib
from pathlib import Path
from stages import R,step
from measures import TEST,DEV,blind,pool,merge,prepare_reference
from occlusion_score import evaluate
from domain import produce
from seal2 import seal
from record import sha
def prep(name):
 root=R/'Runs'/name;src=R/'Data'/(name+'.mp4')
 if not src.exists():src=R/'Bench/unseen'/(name+'.mp4')
 for path in (root/'Selected',root):
  if (path/'Active/fusion.npz').exists():break
 if name in TEST or name=='Blindfold':
  if not (path/'Playback/fusion.npz').exists():produce(src,path)
 elif name not in ('Arcade','Lab'):
  produce(src,path)
 for m in (path/'Tracked',path/'Playback'):
  if (m/'fusion.npz').exists():break
 return path,m
def compute_set(keys,tag):
 seal();groups={};both={};data={};out=R/'Check'
 for k in keys:
  base=R/'Runs'/k
  path,m=prep(k)
  prepare_reference(k)
  from joints import convert
  prev=dict(np.load(base/'fusion.npz'))
  compat=convert(prev,R/'Assets/align.npz')
  np.savez(base/'marker_alignment.npz',**compat)
  methods={'old':'fusion','old_map':'marker_alignment','learned':(path/'Motion/fusion').relative_to(base).as_posix(),'temporal':(path/'Active/fusion').relative_to(base).as_posix(),'display':(m/'fusion').relative_to(base).as_posix()}
  data[k]={n:pool(k,s) for n,s in methods.items()}
  groups[k]={n:merge([v]) for n,v in data[k].items()}
  both[k]={n:evaluate(k,v) for n,v in [('old',base),('temporal',path/'Active'),('display',m)]}
  print(k,[(n,v['tip20']) for n,v in groups[k].items()])
 groups['combined']={n:merge([v[n] for v in data.values()])for n in methods}
 for n,s in groups['combined'].items():
  print('ALL',n,s['validTips'],s['tip20'],s['tipLocalMm']['median'],s['directionDegrees']['median'],s['pinch']['f1'],s['measuredTips'],s['observedPct'])
 (out/(tag+'.json')).write_text(json.dumps(groups,indent=1));(out/(tag+'-coverage.json')).write_text(json.dumps(both,indent=1))
 with (out/(tag+'.csv')).open('w',encoding='utf-8-sig',newline='')as f:
  wr=csv.writer(f)
  wr.writerow('test,stage,frames,reference_hands,reference_fingertips,measured_fingertips,within20,direct_PCK20_pct,direct_PCK30_pct,macro20_pct,median_mm,p95_mm,absolute_median_mm,angle_median_deg,gap_median_mm,pinch_f1_pct,relative_acceleration_error_mm_per_frame2'.split(','))
  for clip,ds in groups.items():
   for n,s in ds.items():
    wr.writerow([clip,n,s['totalFrames'],s['validHands'],s['validTips'],s['measuredTips'],s['tipHits20'],s['tip20'],s['tip30'],s['macro20'],s['tipLocalMm']['median'],s['tipLocalMm']['p95'],s['tipAbsoluteMm']['median'],s['directionDegrees']['median'],s['gapMm']['median'],s['pinch']['f1'],s['velocityChangeMmPerFrameSq']['median']])
 return groups
def mask_audit():
 result={}
 for k in ('Blindfold','Sweep'):
  p,m=prep(k);root=R/'Runs'/k
  result[k]={method:evaluate(k,folder) for method,folder in [('old',root),('learned',p/'Motion'),('temporal',p/'Active'),('display',m)]}
  for n,ds in result[k].items():
   s=ds['occluded']
   print(k,n,s['direct']['eligible'],s['direct']['pck'],s['completed']['pck'],s['completed']['median'],s['inferred']['observations'])
 (R/'Check/covered.json').write_text(json.dumps(result,indent=1))
 with (R/'Check/covered.csv').open('w',newline='',encoding='utf-8-sig')as f:
  wr=csv.writer(f);wr.writerow('fixture,stage,region,available_reference,directly_localized,inferred,within20_direct,within20_any,direct_pct,completed_pct,median_mm,p95_mm'.split(','))
  for k,methods in result.items():
   for name,ds in methods.items():
    for region,group in ds.items():
     if not isinstance(group,dict) or 'direct' not in group:continue
     d,c,i=[group[x]for x in ['direct','completed','inferred']]
     wr.writerow([k,name,region,d['eligible'],d['observations'],i['observations'],d['hits20'],c['hits20'],d['pck'],c['pck'],c['median'],c['p95']])
if __name__=='__main__':
 if 'old' in sys.argv:compute_set(TEST,'Original4')
 if 'mask' in sys.argv:mask_audit()
 if 'new' in sys.argv:compute_set(blind,'Fresh5')
