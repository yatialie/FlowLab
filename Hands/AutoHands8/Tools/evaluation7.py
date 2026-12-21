"""Build an audit pack from the independent frame index and the two unedited solver outputs."""
from games import *
from badges import states
from fusion import norm,project,runs
from score import h5py
import csv
def audit_presence(key):
 base=R/'Runs'/key;ref=json.loads((R/'Bench/game_audit.json').read_text())
 point=json.loads((R/'Bench'/(key+'-ids.json')).read_text())
 expected=ref[key].split()
 assert len(point)==len(expected)
 src,rt,store,dest,p,folder=paths(key)
 final=dict(np.load(store/'Hands.npz'))
 archives={'initial':base/'fusion.npz','reconstructed':base/'Selected/Active/fusion.npz','output':store/'Hands.npz'}
 if key=='Lab':archives['strict']=base/'Strict/fusion.npz'
 count={n:np.load(f)['valid'].sum(1) for n,f in archives.items()}
 vote=np.array([int(q) if q!='X' else -1 for q in expected])
 with (QA/(key+'-presence.csv')).open('w',encoding='utf-8-sig',newline='') as to:
  wr=csv.writer(to);wr.writerow(['frame','seconds','visual_hand_count','earlier_workflow','before_display_gate','final_tracks','left_state','right_state'])
  b=states(final)
  for i,n in zip(point,expected):
   wr.writerow([i,i/60,n,count['initial'][i],count['reconstructed'][i],count['output'][i],*b[i]])
 marked=vote>=0;number=vote[marked]
 results={}
 for name,y in count.items():
  pred=y[np.array(point)[marked]]
  results[name]=dict(n=int(marked.sum()),match=int((number==pred).sum()),under=int((number>pred).sum()),over=int((number<pred).sum()),trueNeg=int(((number==0)&(pred==0)).sum()),anyHand=int((y>0).sum()),both=int((y==2).sum()))
 active=np.load(p/'delivery.npz');s=active['valid'];a=active['kps']
 movement=norm(np.diff(a[:,:,0],axis=0))[s[:-1]&s[1:]]*10
 dx=norm(project(a,active['focal'],active['size'])-active['image'])[:,:,4::4][s]
 motion=dict(p50StepMm=float(np.median(movement)),p99StepMm=float(np.quantile(movement,.99)),maxStepMm=float(np.max(movement)),largeSteps=int((movement>100.).sum()),median_screen_px=float(np.median(dx)),p95_screen_px=float(np.quantile(dx,.95)))
 for stage in ['motion','play','final','clear','depth','ordered','delivery']:
  file=p/(stage+'-between.json')
  if file.exists():motion[stage]=json.loads(file.read_text())['samples']
 report=dict(source=ref['design'],manual='Only source images before pose inference. No annotations as inputs.',mirrored=False,allSampled=len(expected),excluded=expected.count('X'),count=results,visibleMotion=motion)
 (QA/(key+'-presence.json')).write_text(json.dumps(report,indent=1))
 print(key,results,flush=True)
 return report
def training_manifest():
 model=json.loads((R/'Models/sequence.json').read_text())
 train=set(a['session'] for a in model['examples'])
 samples={}
 for case in ['Zip','Desk','Braid','Domino','Board','Cloth','Chopsticks','Dishes','Blocks','Rake','Brush','Four']:
  f=R/'Bench/unseen'/(case+'.hdf5')
  if not f.is_file():f=R/'Bench'/(case+'.hdf5')
  with h5py.File(f,'r') as h:
   key=hashlib.sha256(str(h.attrs['session_name']).encode()).hexdigest()[:14]
   samples[case]=dict(session=key,seen=key in train)
 print('sessions',len(train),'overlap',[k for k,v in samples.items()if v['seen']])
 return dict(files=len(model['examples']),sessions=len(train),fit=model['trainHands'],val=model['validationHands'],test=samples)
if __name__=='__main__':
 m=training_manifest()
 (QA/'session_audit.json').write_text(json.dumps(m,indent=1))
 for name in titles:audit_presence(name)
