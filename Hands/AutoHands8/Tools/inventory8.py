import json,numpy as np,csv
from stages import R
from fusion import intervals
from pathlib import Path
def describe(root,check):
 a=dict(np.load(root/'Calibrated/fusion.npz'));z=dict(np.load(root/'observations.npz'))
 t=dict(np.load(root/'raw.npz'))
 wh=a['size']
 sc=np.cumsum(a['cuts'])
 print('shots',np.where(a['cuts'])[0])
 for f,r in check:
  desc=[]
  for h in [0,1]:
   for data in [a,t]:
    ok=np.flatnonzero(data['obs'][:,h]&(sc==sc[f]));desc0=[]
    for s in [-1,1]:
     q=ok[(ok-f)*s>=0]
     if len(q)==0:desc0.append(None);continue
     i=q[0 if s>0 else -1];mid=np.round(100*data['uv'][i,h].mean(0)/wh).astype(int)
     desc0.append(str(i)+'/'+','.join(map(str,mid)))
    desc.append(' '.join(map(str,desc0)))
  print(f,r,'; '.join(desc))
 # Find repeating edge hypotheses using only the estimated locations.
 for d in [z,a,t]:
  x=d['uv'].mean(2)/wh;ok=d['obs']
  for h in [0,1]:
   ids=np.flatnonzero((x[:,h,0]<.20)&(x[:,h,1]>.51)&ok[:,h])
   print(h,len(ids),[(i*60,int(((ids>=i*3600)&(ids<(i+1)*3600)).sum()))for i in range(7)])
with (R/'Check/Campaign-count.csv').open(encoding='utf-8-sig')as f:
 rows=[(int(t['frame']),t['source_count'])for t in csv.DictReader(f)if t['source_count']!='X'and t['source_count']!=t['new']]
describe(R/'Full/Campaign',rows)
