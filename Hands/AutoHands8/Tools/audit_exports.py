"""Regression for diagnostic tables. Compare all AHP bytes and all landmarks before publishing diagnostics."""
from games import *
from quality import review as metadata
from pipeline import report
import csv,numpy as np
def refresh(k,work,targets):
 dest=R/'Check/ReviewData'/k
 dest.mkdir(exist_ok=True,parents=True)
 metadata(work,'delivery',k,dest)
 with (dest/'finger_evidence.csv').open(encoding='utf-8-sig') as f:
  rows=csv.reader(f);header=next(rows);size=len(header)
  assert size==17
  assert all(len(row)==size for row in rows)
 for location in targets:
  track=k+'.ahp'
  assert sha(dest/track)==sha(location/track)
  assert sha(dest/'review.csv')==sha(location/'review.csv')
  with np.load(dest/'Hands.npz') as now,np.load(location/'Hands.npz') as prev:
   assert set(now.files)==set(prev.files)
   for field in now.files:assert np.array_equal(now[field],prev[field],equal_nan=True),field
  for table in ('events.csv','tracking.csv','finger_evidence.csv','summary.json'):
   copy2(dest/table,location/table)
  print('UNCHANGED',k,sha(location/track),location,flush=True)
if __name__=='__main__':
 for key in titles:
  src,rt,store,dest,path,cache=paths(key);refresh(key,path,[store,dest])
 tr=R/'UserRuns/20261220-185232-174e10ff'
 if tr.exists():
  refresh('Performance',tr/'Selected/Playback',[tr/'Export'])
  q=json.loads((tr/'input.json').read_text())
  report(tr,tr/'Export','Performance',Path(q['source']),q,250,True)
 print('SAME POSES / ALL REPORTS OK',flush=True)