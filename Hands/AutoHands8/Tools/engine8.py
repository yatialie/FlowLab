"""AutoHands 8. Both the desktop program and comparison reel call these same stages, with no time or shot overrides."""
from pathlib import Path
import json,sys,time,os,shutil
import numpy as np
from record import ROOT as R,sha
from stages import step
from appearance8 import extract,measure
from boundary8 import main as boundaries
from reacquire8 import main as recheck
from carry8 import main as follow
from calibrate8 import calibrate
from bridge8 import restore
from articulation import solve,export
from measurement8 import measure as read_video,console
MODEL='bind12239'
def evidence(video,root,quality='full',extra=True,event=console):
 video=Path(video).resolve();root=Path(root).resolve()
 data=dict(np.load(root/'observations.npz'))
 if extra:
  event(.626,'补查出画边缘和遮挡区间')
  step('periphery',video,root)
 event(.65,'跟踪手掌纹理，区分遮挡和离开画面')
 snap=extract(video,root);ev=measure(data,snap)
 np.savez_compressed(root/'appearance.npz',**ev)
 recheck(root)
 follow(video,root)
 boundaries(video,root)
def recover(root,profile='game',subfolder='Calibrated',model=MODEL):
 root=Path(root);dest=root/subfolder;dest.mkdir(exist_ok=True)
 d=dict(np.load(root/'carried.npz'));raw=dict(np.load(root/'expanded.npz'));ev=dict(np.load(root/'appearance.npz'))
 ev['boundary']=np.load(root/'boundary.npy')
 before=d['valid'].copy();observed=d['obs'].copy()
 if profile=='game':
  weights=dict(np.load(R/'Models'/(model+'.npz')))
  out,history=calibrate(d,raw,ev,weights,1.,dict(np.load(root/'evidence.npz')))
  assert np.isfinite(out['actor_xyz'][out['valid']]).all()
 elif profile=='real':
  out,history=restore(d,ev)
 else:raise ValueError('Unsupported source mode')
 assert np.all(~out['obs']|out['valid']) and np.isfinite(out['xyz'][out['valid']]).all()
 out['profile']=profile;out['occlusion_rebuilt']=out['borrowed']&observed
 out['border_fill']=(ev['boundary']>0)&~before&out['valid']
 # Inferred frames never promise finger contact or per-digit measurements.
 hidden=out['valid']&~out['obs']
 out['confidence'][~out['obs']]=0
 out['touch'][hidden]=np.nan;out['fingers'][hidden]=np.nan
 out['source'][~out['obs']]=0
 np.savez(dest/'fusion.npz',**out)
 shutil.copy2(root/'optics.json',dest/'optics.json')
 original=dict(np.load(root/'observations.npz'))
 def sum2(a):return np.asarray(a).sum(0).astype(int).tolist()
 info=dict(version=8,profile=profile,sourceFrames=len(before),accepted=sum2(out['valid']),detected=sum2(out['obs']),inferred=sum2(hidden),prior=sum2(original['valid']),added=sum2(out['valid']&~original['valid']),lost=sum2(original['valid']&~out['valid']),replacement=sum2(out['occlusion_rebuilt']),border=sum2(out['border_fill']),extraScan=sum2(out['supplemental']&out['obs']),rigidFlow=sum2(out.get('optical_extension',np.zeros_like(before))&out['valid']),observationSha=sha(root/'observations.npz'),solverInput=sha(dest/'fusion.npz'),model=sha(R/'Models'/(model+'.npz')) if profile=='game' else None)
 (dest/'presence.json').write_text(json.dumps(info,indent=2))
 (dest/'bridged.json').write_text(json.dumps(history,indent=1))
 print('V8 TRACK',root.name,profile,'replaced',info['replacement'],'newly tracked',info['added'],'valid',info['accepted'],flush=True)
 if not out['valid'].any():raise ValueError('未找到有持续图像支持的手。已保留诊断记录。')
 return dest
def certify_angles(work):
 """Accept a residual pass only after a full sweep at the same or higher temporal resolution."""
 work=Path(work)
 if not (work/'corrected.npz').exists() or not (work/'corrected-between.json').exists():return False
 before=json.loads((work/'delivery-between.json').read_text());after=json.loads((work/'corrected-between.json').read_text())
 old=before['intersections'];new=after['intersections']
 was={(t,s,p)for t,s,p,c in old}
 if len(new)>=len(old) or any((t,s,p) not in was for t,s,p,c in new):return False
 x=np.load(work/'delivery.npz');y=np.load(work/'corrected.npz')
 assert np.array_equal(x['valid'],y['valid']) and np.array_equal(x['obs'],y['obs'])
 assert np.max(np.linalg.norm(y['kps']-x['kps'],axis=-1))<=1.6001
 assert np.max(y['surfaceDeltaMm'])<=max(46.,np.max(x['surfaceDeltaMm'])+1.)
 for suffix in ['.npz','-between.json']:
  shutil.copyfile(work/('delivery'+suffix),work/('precontact'+suffix))
  shutil.copyfile(work/('corrected'+suffix),work/('delivery'+suffix))
 print('Residual check',len(old),'->',len(new),flush=True)
 return True
def contact_pass(work):
 work=Path(work)
 if not json.loads((work/'delivery-between.json').read_text())['intersections']:return
 step('polish8',work,'delivery','corrected')
 if (work/'corrected.npz').exists():
  step('subcheck',8,work/'corrected.npz')
  certify_angles(work)
def export_details(work,root,folder,label,blend=True,fbx=True):
 export(work,folder,label,blend,fbx)
 for key in ('bridged.json','corrected-adjustments.json','recheck.json','carried.json','boundary.json','measured.json','Selected/exposure.json','Selected/domain.json'):
  path=(work if key in ('bridged.json','corrected-adjustments.json') else Path(root))/key
  if path.exists():shutil.copy2(path,Path(folder)/path.name)
 return work
def solve_export(video,root,folder,label='Performance',profile='game',blend=True,fbx=True,event=console):
 event(.675,'根据固定骨架校准手型，恢复遮挡姿势')
 work=recover(root,profile)
 event(.69,'拟合腕部和手指，检查关节形变与双手穿插')
 solve(video,work);contact_pass(work)
 return export_details(work,root,folder,label,blend,fbx)
def complete(video,root,folder,label,quality='full',fov=None,blend=True,fbx=True,baseline=False,profile='game',event=console):
 read_video(video,root,quality,fov,baseline,event)
 evidence(video,root,quality,True,event)
 return solve_export(video,root,folder,label,profile,blend,fbx,event)
if __name__=='__main__':
 cmd=sys.argv[1]
 if cmd=='benchmark':
  for k in sys.argv[2:]:
   root=R/'Runs'/k;video=R/'Data'/(k+'.mp4')
   profile='real'if k=='Screen'else'game'
   solve_export(video,root,root/'Export','Benchmark',profile,False,False)
 elif cmd=='recover':recover(*sys.argv[2:])
 elif cmd=='evidence':evidence(*sys.argv[2:])
 elif cmd=='production':
  k=sys.argv[2];root=R/'Full'/k;src=R/'Data'/(k+'.mp4')
  evidence(src,root)
  solve_export(src,root,root/'Export',k,'game')
 else:raise ValueError(cmd)