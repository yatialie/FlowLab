"""Execute a single named experiment against its precommitted RGB input.
No score table is read until the analysis and output stages have closed.
"""
from reel8 import *
from freeze8 import verify
from record import FLAGS
from screen_check8 import measure_points
from datetime import datetime,timezone
import subprocess as sp
def guard():
 verify();plan=get(R/'Check/campaign-presurvey.json')
 assert sha(R/'Bench/game_audit.json')==plan['audit']
 assert sha(R/'Check/locked8.json')==plan['solver']
 assert sha(R/'Data/Campaign.mp4')==plan['source']
 assert sha(R/'Bench/visible_samples.json')==get(R/'Check/location-plan.json')['labels']
def stage1(k='Campaign'):
 guard()
 baseline=R/'Full'/k/'measured.json'
 assert baseline.is_file()
 prepare(k)
 guard()
 print('COMPLETED CAMERA AND V8 SCANS',k,flush=True)
def build(k='Campaign'):
 guard();output(k);guard()
 src,root,work,dest=setup(k)
 step('benchmarks8',k)
 step('surface_report8',k)
 step('screen_check8')
 stamp=dict(time=datetime.now(timezone.utc).isoformat(),modelLock=sha(R/'Check/locked8.json'),clip=sha(dest/(k+'.ahp')),motion=sha(work/'delivery.npz'),input=sha(src))
 (R/'Check/campaign-end.json').write_text(json.dumps(stamp,indent=1))
 print('READY FOR UE PLAYBACK',k,flush=True)
def movie(k='Campaign'):
 guard();src,root,work,dest=setup(k)
 receiptFile='campaign-release.json'if work.name=='Screened'else 'campaign-end.json'
 assert get(R/'Check'/receiptFile)['clip']==sha(dest/(k+'.ahp'))
 capture(k,False)
 review(list(LABELS));print('REVIEW READY',flush=True)
 receipt(k,True);guard()
 print('DONE',flush=True)
if __name__=='__main__':
 for op in sys.argv[1:]:
  {'check':guard,'observe':stage1,'pose':build,'capture':movie}[op]()