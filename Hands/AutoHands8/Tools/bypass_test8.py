"""Evaluate the corrected endpoint sampler with no single-shot data in scope."""
from pathlib import Path
import numpy as np,json,sys
from stages import R
from identity8 import evaluate
from bridge8 import restore
from audit_real8 import evaluate as score
def run(root):
 d=dict(np.load(root/'carried.npz'));ev=dict(np.load(root/'appearance.npz'))
 ev['boundary']=np.load(root/'extended_test.npy')
 d,log=restore(d,ev)
 z=np.load(root/'Calibrated/fusion.npz')
 print(root.name,len(log),'extra',int((d['valid']&~z['valid']).sum()),'lost',int((~d['valid']&z['valid']).sum()))
 if root.name=='Screen':
  np.savez(root/'extra.npz',**d)
  score(root/'extra.npz')
 if root.name=='Work':
  prior=np.load(root/'observations.npz')
  rm,meta=evaluate(d,prior)
  ref=np.array([int(x)if x!='X'else -1 for x in json.load(open('Bench/game_audit.json'))['Campaign'].split()])
  tests=json.load(open('Check/obstacle_events.json'))['exposures'];at=np.asarray([r['frame']for r in tests]);dur=np.array([r['secondsFullyRaised'] for r in tests])
  y=(d['valid']&~rm)[at].sum(1)
  print([(u,int((y==ref)[(ref>0)&(dur==u)].sum()))for u in np.unique(dur)],int(((y==ref)&(ref>0)).sum()),int(((y>0)&(ref==0)).sum()))
if __name__=='__main__':
 for k in sys.argv[1:]:run(Path(k))