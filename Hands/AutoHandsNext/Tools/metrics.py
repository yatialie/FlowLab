"""Build reproducible analysis tables, preserving the original held-out run and the post-guard run."""
from aggregate import *
from challenge import updated
from publish import OUT
from joints import convert
def case_metric(key):
 root=ROOT/'Runs'/key
 if key=='Cases':
  frozen=json.loads((ROOT/'Check/challenge.json').read_text())
  state=json.loads((root/'unseen.json').read_text())
  assert updated()==frozen['files']
  assert state['lock']==signature(ROOT/'Check/challenge.json')
  assert all(signature(root/k)==v for k,v in state['files'].items())
 report={m:merge([pool(key,m)]) for m in VAR}
 return report
def V2():
 out={};aggregate=[]
 for k in TEST:
  base=ROOT/'Runs'/k;post=ROOT/'Reruns'/k
  name='guarded'
  a=dict(np.load(post/'fusion.npz'))
  np.savez(base/(name+'.npz'),**a)
  np.savez(base/'guarded_aligned.npz',**convert(a,ROOT/'Assets/align.npz'))
  raw=pool(k,name);converted=pool(k,'guarded_aligned');out[k]=dict(native=merge([raw]),device=merge([converted]),removed=int(a['edgeRejected'].sum()))
  aggregate.append([raw,converted])
 out['Total']=dict(native=merge([a[0] for a in aggregate]),device=merge([a[1] for a in aggregate]),removed=sum(out[k]['removed'] for k in TEST))
 (ROOT/'Check/Guarded.json').write_text(json.dumps(out,indent=2))
 print('guarded totals',out['Total']['removed'],out['Total']['native']['tip20'],out['Total']['device']['tip20'])
def sensitivity():
 result={}
 for c in [.25,.5,.75]:
  result[c]={}
  for method in ['base','camera','fusion','aligned']:
   a=merge([pool(k,method,c) for k in TEST]);result[c][method]=dict(eligible=a['validTips'],median=a['tipLocalMm']['median'],tip20=a['tip20'],tip30=a['tip30'])
 (ROOT/'Check/Confidence.json').write_text(json.dumps(result,indent=2))
 print('sensitivity',[(k,q['fusion']) for k,q in result.items()])
def entered():
 # Recovery on a re-entry with reference evidence. Separate metric from camera-visible frame coverage.
 report={}
 for name in TEST:
  a=pool(name,'fusion');n=len(a['wh']);delays=[];missing=[]
  for h in [0,1]:
   for i,j in runs(~a['wh'][:,h]):
    if j-i<5 or j>=n-3 or not a['wh'][j:j+3,h].all():continue
    z=np.where(a['wh'][j:,h]&a['det'][j:,h])[0];delays.append(None if not len(z) else int(z[0]))
   missing.extend([int(j-i) for i,j in runs(a['wh'][:,h]&~a['det'][:,h])])
  report[name]=dict(referenceReentryAfter5Frames=delays,trueMissLengths=missing)
 (ROOT/'Check/Recovery.json').write_text(json.dumps(report,indent=2))
 print(report)
if __name__=='__main__':
 if sys.argv[1]=='new':
  q=case_metric('Cases')
  (ROOT/'Check/ChallengeMetrics.json').write_text(json.dumps(q,indent=2))
  for k,v in q.items():print(k,v['validTips'],v['tip20'],v['tipLocalMm']['median'],v['tipLocalMm']['p95'],v['pinch']['f1'])
 else:V2();sensitivity();entered()