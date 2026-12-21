"""Read-only accounting after all unmodified and occluded copies are processed."""
from pathlib import Path
from record import ROOT as R,sha
from ellipse8 import get,check,Q,D
from identity8 import evaluate
from association8 import evidence,judge
from sustain8 import adopt
import numpy as np,csv,sys,json
def score(d,ev,prior,assoc=False):
 remove,_=evaluate(d,prior)
 a={'valid':d['valid']&~remove,'obs':d['obs']&~remove}
 if not assoc:return a
 vis={**d,**a};mask,events=judge(vis,evidence(vis,ev))
 return {k:v&~mask for k,v in a.items()}
def read(key):
 if key=='obstacle':
  h=get(Q/'obstacle_events.json')['exposures'];at=np.array([q['frame']for q in h]);t=np.array([q['secondsFullyRaised']for q in h])
  r=get(R/'Bench/game_audit.json')['Campaign'];root=R/'Obstruction/Work'
  assert sha(root/'Calibrated/fusion.npz')==get(Q/'obstacle_end.json')['v8']
 else:
  h=get(Q/'ellipse_events.json')['events']if key=='ellipse' else [{'frame':j,'hold':0.}for j in range(25,2400,50)]
  at=np.array([q['frame']for q in h]);t=np.array([q['hold']for q in h])
  r=get(D/'assessment.json')['visible'];root=D/('Crossing'if key=='ellipse'else'Inference')
  if key=='ellipse':
   check()
   job=get(Q/'ellipse_end.json')
   assert sha(root/'extended-audit.npz')==job['current']and sha(root/'observations.npz')==job['old']and sha(root/'Calibrated/fusion.npz')==job['v8']
   assert sha(D/'assessment.json')==job['annotations']
 expected=np.array([-1 if x=='X'else int(x)for x in r.split()])
 assert len(expected)==len(at)
 return root,expected,at,t
def tabulate(key,use2=False):
 root,expected,at,t=read(key)
 prior=dict(np.load(root/'observations.npz'));d=dict(np.load(root/'Calibrated/fusion.npz'));ev=dict(np.load(root/'evidence.npz'))
 modes={'v7':prior,'v8':{k:d[k].copy()for k in ('valid','obs')},'identity':score(d,ev,prior)}
 d,added,episodes=adopt(d,root)
 result=score(d,ev,prior)
 stored=dict(np.load(root/'extended-audit.npz'))
 assert np.array_equal(added,stored['added'])
 for k in result:assert np.array_equal(result[k],stored[k]&~stored['withheld'])
 modes['resolved']=result
 if use2:modes['reciprocal']=score(d,ev,prior,True)
 metrics={};counts=[at,at/float(d['fps']),t,expected];header=['frame','seconds','plateau','original']
 for name,src in modes.items():
  v=src['valid'][at].sum(1);obs=src['obs'][at].sum(1)
  counts+=[v,obs];header+=[name+'_output',name+'_with_observation']
  scores={}
  for side,sel in [('valid',expected>=0),('positive',expected>0),('twoHands',expected==2),('empty',expected==0)]+[(str(b),(t==b)&(expected>0)) for b in np.unique(t)]:
   op=v[sel];ref=expected[sel]
   scores[side]=dict(n=int(sel.sum()),match=int((op==ref).sum()),low=int((op<ref).sum()),high=int((op>ref).sum()),noOutput=int((op==0).sum()),measuredHandFrames=int(obs[sel].sum()),estimatedHandFrames=int((op-obs[sel]).sum()))
  metrics[name]=scores
  print(key,name,'visible',scores['positive']['match'],'/',scores['positive']['n'],'miss',scores['positive']['low'],'over',scores['positive']['high'],'emptyFP',scores['empty']['high'],'both',scores['twoHands']['match'],'direct',scores['positive']['measuredHandFrames'],flush=True)
 suffix=('-audit82'if use2 else '-audit81')
 (Q/(key+suffix+'.json')).write_text(json.dumps(dict(measurements=metrics,events=episodes,estimateCount=int(added.sum()),originalObservationSha=sha(root/'observations.npz'),script=sha(Path(__file__))),indent=2))
 with (Q/(key+suffix+'.csv')).open('w',encoding='utf-8-sig',newline='')as f:
  w=csv.writer(f);w.writerow(header);w.writerows(zip(*counts))
 return metrics
if __name__=='__main__':
 for k in sys.argv[1:]:
  if k not in ['--next']:tabulate(k,'--next'in sys.argv)
