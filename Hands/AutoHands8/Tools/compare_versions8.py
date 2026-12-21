"""Publish an opt-in revision of the playback trust rule alongside the initial, locked experiment.
The old takes stay executable; only evidence classification can differ, never a single retained joint.
"""
from reel8 import *
from freeze8 import verify
from final8 import choose,export
from identity8 import evaluate
from datetime import datetime,timezone
def backup():
 verify();k='Campaign';root=R/'Full'/k;initial=root/'Calibrated';dest=T/k
 target=Q/'Initial';target.mkdir(exist_ok=True)
 if (target/'receipt.json').exists():
  assert sha(target/'FirstPass.ahp')==get(target/'receipt.json')['clip']
  return
 stamp=get(R/'Check/campaign-end.json');assert stamp['motion']==sha(initial/'delivery.npz')and stamp['clip']==sha(dest/(k+'.ahp'))
 copy(dest/(k+'.ahp'),target/'FirstPass.ahp')
 for name in ['summary.json','delivery-between.json','presence.json','Hands.npz','RigTargets.npz','tracking.csv','finger_evidence.csv','automatic_review.json','joint_changes.csv','track_spans.csv','review.csv']:
  copy(dest/name,target/name)
 for name in ('Campaign-count.csv','Campaign-count.json','Campaign-rig.json','Campaign-surface.json','screen_coverage.csv','screen_coverage.json'):
  copy(R/'Check'/name,target/name)
 (target/'Play.cmd').write_bytes(b'@echo off\r\nstart "" "%~dp0..\\..\\Windows\\NightShift.exe" -Take="%~dp0FirstPass.ahp" -Info -LoopReel -windowed -ResX=1920 -ResY=1080 -NoSplash -NoScreenMessages\r\n')
 (target/'receipt.json').write_text(json.dumps(stamp,indent=2))
def apply():
 backup()
 assert sha(R/'Tools/identity8.py')==get(R/'Check/identity_lock.json')['algorithm']
 root=R/'Full/Campaign';work=choose(root,root/'Calibrated')
 assert work.name=='Screened'
 src=dict(np.load(work/'fusion.npz'))
 with np.load(root/'Candidate/decision.npz') as prior:
  assert np.array_equal(src['valid'],prior['valid'])and np.array_equal(src['obs'],prior['obs'])
 (root/'screening-applied.txt').write_text(sha(work/'fusion.npz'))
 print('SCREENED. Re-check all meshes.',flush=True)
 # An independent rescan of all time samples also checks that hidden hands never influence displayed pairs.
 estimated=get(work/'delivery-between.json')
 steps=len(estimated['samples'])
 copy(work/'delivery-between.json',work/'visibility-filtered_prediction.json')
 step('subcheck',steps,work/'delivery.npz')
 observed=get(work/'delivery-between.json')
 assert observed['intersections']==estimated['intersections'], 'unexpected change in surviving mesh contacts'
 print('FULL VISIBILITY VALIDATION',len(observed['intersections']),flush=True)
def finish():
 verify();k='Campaign';src,root,work,dest=setup(k);assert work.name=='Screened'
 assert get(work/'delivery-between.json')['intersections']==get(work/'visibility-filtered_prediction.json')['intersections']
 export(work,dest,k,True,True)
 publish(k)
 step('benchmarks8',k);step('surface_report8',k);step('screen_check8')
 stamp=dict(time=datetime.now(timezone.utc).isoformat(),modelLock=sha(R/'Check/locked8.json'),clip=sha(dest/(k+'.ahp')),motion=sha(work/'delivery.npz'),input=sha(src),postRule=sha(R/'Tools/identity8.py'),initial=sha(Q/'Initial/FirstPass.ahp'))
 (R/'Check/campaign-release.json').write_text(json.dumps(stamp,indent=1))
 print('VISIBILITY RELEASE',stamp,flush=True)
def stress():
 # The same visibility rule evaluated on the additional 84-event synthetic cover stress input.
 verify();root=R/'Obstruction/Work';base=dict(np.load(root/'observations.npz'));data=dict(np.load(root/'Calibrated/fusion.npz'))
 assert sha(root/'Calibrated/fusion.npz')==get(R/'Check/obstacle_end.json')['v8']
 mask,events=evaluate(data,base)
 ref=np.array([-1 if v=='X'else int(v)for v in get(R/'Bench/game_audit.json')['Campaign'].split()])
 at=np.array([x['frame']for x in get(R/'Check/obstacle_events.json')['exposures']])
 n=(data['valid']&~mask)[at].sum(1);visible=ref>0
 result=dict(rejected=int(mask.sum()),n=int(visible.sum()),matches=int((n[visible]==ref[visible]).sum()),over=int((n[visible]>ref[visible]).sum()),under=int((n[visible]<ref[visible]).sum()),emptyFalse=int((n[ref==0]>0).sum()))
 (R/'Check/obstacle_after.json').write_text(json.dumps(result,indent=1));print('OCCLUSION VISIBILITY',result)
if __name__=='__main__':
 for op in sys.argv[1:]:dict(backup=backup,apply=apply,finish=finish,stress=stress)[op]()