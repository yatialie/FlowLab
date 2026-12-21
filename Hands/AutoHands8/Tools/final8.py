"""After the frozen pose solver, apply a conservative duplicate-visibility check.
No frame number, game title, manual observation or reference enters a decision.
All surviving positions, rotations and key timing must match the input exactly.
"""
from pathlib import Path
from record import ROOT,sha
from stages import step
from identity8 import evaluate
import numpy as np,sys,os,json,shutil
import engine8 as basic
from sustain8 import evidence as check_edges,adopt
def load(p):return json.loads(Path(p).read_text(encoding='utf8'))
def resolve_coverage(video,root,work,compute=True):
 root=Path(root);work=Path(work)
 if compute:check_edges(video,root)
 d=dict(np.load(work/'fusion.npz'))
 previous=d['valid'].copy();measured=d['obs'].copy()
 start=sha(work/'fusion.npz')
 d,extra,intervals=adopt(d,root)
 assert np.array_equal(previous|extra,d['valid'])and np.array_equal(measured,d['obs'])
 assert not d['obs'][extra].any()and (d['confidence'][extra]==0).all()
 if extra.any():
  for k in ['xyz','uv','actor_xyz']:
   if k in d:assert np.isfinite(d[k][d['valid']]).all()
  np.savez(work/'fusion.npz',**d)
  (work/'bridged.json').write_text(json.dumps(load(work/'bridged.json')+intervals,indent=1))
  old=np.load(root/'observations.npz')['valid'];report=load(work/'presence.json')
  def sums(x):return x.sum(0).astype(int).tolist()
  report.update(version='8.1',extendedOcclusion=sums(extra),accepted=sums(d['valid']),inferred=sums(d['valid']&~d['obs']),added=sums(d['valid']&~old),lost=sums(old&~d['valid']),border=sums(d['border_fill']),solverInput=sha(work/'fusion.npz'))
  (work/'presence.json').write_text(json.dumps(report,indent=2))
 detail=dict(extra=int(extra.sum()),intervals=intervals,previous=start,input=sha(work/'fusion.npz'),method=sha(ROOT/'Tools/sustain8.py'))
 (root/'coverage_refinement.json').write_text(json.dumps(detail,indent=2))
 print('OCCLUSIONS',int(extra.sum()),'estimated across',len(intervals),'intervals',flush=True)
 return detail
def choose(root,work,filter_on=True):
 root=Path(root);work=Path(work)
 if not filter_on:return work
 d=dict(np.load(work/'fusion.npz'));base=dict(np.load(root/'observations.npz'))
 if str(d.get('profile','game'))!='game':return work
 gone,summary=evaluate(d,base)
 stats=dict(decisionCode=sha(ROOT/'Tools/identity8.py'),observations=sha(root/'observations.npz'),track=sha(work/'fusion.npz'),rejected=int(gone.sum()),episodes=summary)
 (root/'visibility_decisions.json').write_text(json.dumps(stats,indent=1))
 if not gone.any():return work
 dest=root/'Screened';dest.mkdir(exist_ok=True)
 # Withhold under-supported duplicates. The rest of the raw and solved poses are immutable.
 assert not (base['valid']&gone).any()
 assert not (gone.all(1)).any()
 assert (d['valid'].sum(1)[gone.any(1)]==2).all()
 for k in ('valid','obs','interpolated','optical_extension','supplemental','occlusion_rebuilt','borrowed','border_fill','rescue','domain_weak','carried','recovered_gap','extended_occlusion'):
  if k in d:d[k][gone]=False
 for k in ('uv','xyz','fingers','touch','actor_xyz'):
  if k in d:d[k][gone]=np.nan
 d['confidence'][gone]=0;d['risk'][gone]=1.;d['score'][gone]=0;d['source'][gone]=0;d['suppressed'][gone]=True;d['duplicate_guard']=gone
 np.savez_compressed(dest/'fusion.npz',**d)
 m=dict(np.load(work/'delivery.npz'));valid=d['valid'][:,::-1]
 assert np.array_equal(m['valid']&~gone[:,::-1],valid)
 m['obs']=d['obs'][:,::-1];m['valid']=valid
 # Removing an arm cannot introduce a new intersection. Check all existing pairs at each sample.
 from skincheck import pairs0
 qa=load(work/'delivery-between.json');hits=[];num=np.zeros(len(valid),'i')
 for i,t,k,c in qa['intersections']:
  h,j,g,l=pairs0[k];ok=valid[i,h]and valid[i,g]
  if t>0:ok=ok and valid[i+1,h]and valid[i+1,g]
  if ok:
   hits.append([i,t,k,c])
   if t==0:num[i]+=c
 for row in qa['samples']:
  sub=[r for r in hits if r[1]==row['offset']]
  row.update(hitFrames=len({r[0]for r in sub}),peakPairs=max([q[3]for q in sub]+[0]))
 qa['intersections']=hits;m['intersections']=num
 (dest/'delivery-between.json').write_text(json.dumps(qa,indent=1))
 np.savez_compressed(dest/'delivery.npz',**m)
 with np.load(work/'delivery.npz')as orig,np.load(dest/'delivery.npz')as final:
  for k in ('P','Q','kps','angles','digitDelta','handDelta','cuts','size','focal','fps'):
   assert np.array_equal(orig[k],final[k],equal_nan=True),k
 stats.update(transformsUnchanged=True,version='8.1',solverBefore=sha(work/'delivery.npz'),solverAfter=sha(dest/'delivery.npz'))
 (root/'visibility_decisions.json').write_text(json.dumps(stats,indent=1))
 for name in ['optics.json','bridged.json','clear-rigid.json','delivery-rigid.json','dense-rigid.json','releases.json','corrected-adjustments.json']:
  if (work/name).is_file():shutil.copy2(work/name,dest/name)
 report=load(work/'presence.json')
 def sums(a):return np.asarray(a).sum(0).astype(int).tolist()
 report.update(version='8.1',withheldDuplicates=sums(gone),initialSolverInput=report['solverInput'],solverInput=sha(dest/'fusion.npz'),accepted=sums(d['valid']),detected=sums(d['obs']),inferred=sums(d['valid']&~d['obs']),added=sums(d['valid']&~base['valid']),extraScan=sums(d['supplemental']&d['obs']),rigidFlow=sums(d.get('optical_extension',gone*False)&d['valid']))
 if 'extended_occlusion'in d:
  report.update(extendedOcclusion=sums(d['extended_occlusion']),border=sums(d['border_fill']))
 (dest/'presence.json').write_text(json.dumps(report,indent=1))
 print('DISPLAY CHECK',int(gone.sum()),'duplicate hand frames withheld, no pose changes',flush=True)
 return dest
def export(work,folder,label,blend=True,fbx=True):
 root=work.parent
 basic.export_details(work,root,folder,label,blend,fbx)
 for file in ('visibility_decisions.json','coverage_refinement.json','extended_test.json','replacement.json'):
  if(root/file).is_file():shutil.copy2(root/file,Path(folder)/file)
 return work
def complete(video,root,folder,label,quality='full',fov=None,blend=True,fbx=True,baseline=False,profile='game',event=basic.console):
 basic.read_video(video,root,quality,fov,baseline,event)
 basic.evidence(video,root,quality,True,event)
 event(.675,'校准手型与遮挡姿势')
 work=basic.recover(root,profile)
 event(.683,'查找前景遮挡和手腕出画，保留可靠的重现轨迹')
 resolve_coverage(video,root,work)
 event(.69,'拟合腕部和手指，检查关节、指间和双手的交叠')
 basic.solve(video,work);basic.contact_pass(work)
 event(.72,'核查两侧的独立画面证据')
 target=choose(root,work)
 return export(target,folder,label,blend,fbx)
if __name__=='__main__':
 base=Path(sys.argv[1]);target=choose(base,base/'Calibrated')
 if len(sys.argv)>2:export(target,Path(sys.argv[2]),sys.argv[3],len(sys.argv)<5,len(sys.argv)<5)
