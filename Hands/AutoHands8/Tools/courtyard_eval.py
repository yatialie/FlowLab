"""Post-export audit with pre-existing source-only counts, separate positions and occlusion checks."""
from courtyard_delivery import *
from fusion import runs,intervals,norm
from skin_measure import sample
def labels():
 ref=read(Q/'Courtyard-marks.json');location=read(Q/'Courtyard-spot-lock.json')
 assert sha(src)==ref['source']and sha(base/'Courtyard-ids.json')==ref['grid']
 assert sha(base/'Courtyard-marks.txt')==ref['marks']and sha(base/'Courtyard-spots.json')==location['points']
 assert sha(Q/'Courtyard-scenes.json')==location['events']
 ids=np.array(read(base/'Courtyard-ids.json'));res=np.array([int(x)if x!='X'else -1 for x in (base/'Courtyard-marks.txt').read_text().split()])
 assert np.array_equal(np.arange(15,6300,30),ids)and len(res)==len(ids)
 return ids,res
def count(v):
 ids,truth=labels()
 visible=truth>0;empty=truth==0;known=truth>=0;d=truth==2
 obs=v['obs'];valid=v['valid'];raw=valid[ids].sum(1);det=obs[ids].sum(1)
 return dict(atLeast=int((raw[visible]>0).sum()),matched=int((raw[visible]==truth[visible]).sum()),visible=int(visible.sum()),both=int(d.sum()),correctBoth=int((raw[d]==2).sum()),moreVisible=int((raw[visible]>truth[visible]).sum()),lessVisible=int((raw[visible]<truth[visible]).sum()),empty=int(empty.sum()),falseOnEmpty=int((raw[empty]>0).sum()),excluded=int((~known).sum()),detectedHandFrames=int(det[visible].sum()),estimatedHandFrames=int((raw-det)[visible].sum()),validFrames=int(valid.any(1).sum()),n=int(len(valid)),bothFrames=int(valid.all(1).sum()),obs=obs.sum(0).tolist(),estimated=(valid&~obs).sum(0).tolist())
def area(data,locations):
 ids,truth=labels()
 ref=read(base/'Courtyard-spots.json');wh=data['size']
 scales=np.array(ref['size']);diag=norm(wh)
 results={};rows=[]
 for r in (.05,.08,.12):
  hit=total=lenFrames=will=0;inferred=0;missing=0
  for no,values in ref['points'].items():
   k=int(no)-1;f=ids[k];assert len(values)==2*truth[k]
   targets=np.reshape(values,(-1,2))/scales*wh
   hands=locations[f]
   valid=(hands>0).all(-1)&(hands<wh).all(-1)&data['valid'][f,:,None]
   distances=np.linalg.norm(hands[None]-targets[:,None,None],axis=-1)/diag
   distances=np.where(valid[None],distances,100.)
   third=np.sort(distances,axis=-1)[:,:,2]
   a,b=linear_sum_assignment(np.where(third<r,third,10.+np.minimum(third,1.)))
   found=np.zeros(len(targets),bool)
   for i,h in zip(a,b):
    found[i]=bool(third[i,h]<r)
    took=bool(found[i] and not data['obs'][f,h])
    inferred+=int(took)
    if r==.08:rows.append([k+1,int(f),round(f/30,2),i+1,'LR'[h]if found[i]else '-',int(found[i]),int(took),round(float(third[i,h]),4)if third[i,h]<2 else '-'])
   hit+=int(found.sum());total+=len(targets);will+=int(found.all()and data['valid'][f].sum()==len(targets));lenFrames+=1
   missing+=int(not found.any())
  results[str(r)]=dict(hits=hit,points=total,inferred=inferred,framesBothCriteria=will,sourcePositives=lenFrames,noneMatched=missing)
 return results,rows
def analyze():
 w=work();prior=dict(np.load(root/'observations.npz'));d=dict(np.load(T/'Hands.npz'));rig=dict(np.load(T/'RigTargets.npz'))
 res=dict(before=count(prior),current=count(d))
 res['screen'],rows=area(d,rig['pixels'])
 table(E/'positions.csv','sample frame seconds index side pass estimated distance_diag',rows)
 res['beforeScreenImage'],_=area(prior,prior['uv'])
 res['screenImage'],_=area(d,d['uv'])
 ids,labels0=labels()
 active=np.nonzero(d['valid'].any(1))[0]
 audit=[];detail=[]
 for k,(i,truth) in enumerate(zip(ids,labels0)):
  v=int(d['valid'][i].sum());n=int(prior['valid'][i].sum());obs=int(d['obs'][i].sum())
  audit.append([int(i),int(truth),n,v,obs])
  detail.append([k+1,i,i/30,'X'if truth<0 else truth,n,v,obs,v-obs,int(d['valid'][i,0]),int(d['valid'][i,1])])
 table(E/'counts.csv','sample frame seconds source_count prior current direct estimated left right',detail)
 store(E/'audit.json',audit)
 scenes=[];notes=read(E/'scenes.json')['scenes']
 for rec in notes:
  ii=slice(rec['a'],rec['b']);show=d['valid'][ii]
  scenes.append(dict(**rec,frames=len(show),any=int(show.any(1).sum()),both=int(show.all(1).sum()),direct=int(d['obs'][ii].any(1).sum()),longestGap=max([int(b-a)for a,b in runs(~show.any(1))]+[0])))
 store(E/'scenes-tracking.json',scenes)
 assert res['current']['n']==6300
 res['checks']=validate_tables(T,None,6300)
 mov=read(T/'automatic_review.json')['angular']
 res['kinematic']=dict(flagged=mov['flagged'],eligible=mov['eligibleSteps'],degrees=mov['localDegrees'],tipMm=mov['tipStepMm'])
 m=dict(np.load(w/'delivery.npz'));x=m['kps']
 lengths=norm(np.diff(x[:,:,1:].reshape(len(x),2,5,4,3),axis=3))
 spread=[]
 for h in range(2):
  sub=lengths[m['valid'][:,h],h]
  if len(sub):spread.append(float(np.ptp(sub,axis=0).max()*10))
 res['peakPhalanxSpanMm']=max(spread,default=None)
 checks=read(T/'delivery-between.json');res['jointOverlap']=[a for a in checks['samples']]
 res['locations']=dict(pointsSha=sha(E/'Courtyard-spots.json'),when=read(E/'spot-lock.json')['time'])
 res['observationsSha']=sha(root/'observations.npz')
 res['motionSha']=sha(T/'Courtyard.ahp');res['gradeTime']=stamp()
 store(E/'Assessment.json',res)
 print('AUDIT',res['current'],res['screen']['0.08'],flush=True)
 print('KINEMATICS',res['kinematic'],res['peakPhalanxSpanMm'],res['jointOverlap'],flush=True)
 print('CHAPTERS',[(item['title'],item['any'],item['both'])for item in scenes],flush=True)
 if d['valid'].sum()>0:
  surface=sample(w/'delivery.npz');store(E/'surface.json',surface)
if __name__=='__main__':analyze()
