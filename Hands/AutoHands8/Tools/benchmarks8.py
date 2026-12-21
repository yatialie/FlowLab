"""Post-hoc reporting only. All old/new comparisons use the same point indices. Never supplies solver data."""
from pathlib import Path
from record import sha
import numpy as np,sys,json,shutil,csv
from diagnose8 import ground,D as test,score,V7
from audit_real8 import evaluate
from stages import R
from compare_presence8 import profile
Q=R/'Check'
def load(p):return json.loads(Path(p).read_text(encoding='utf8'))
def bench():
 tests=ground();x,u,v,w,c,rows,polys=tests
 methods={'before':test/'Run/Selected/Playback/delivery.npz','current':R/'Runs/Repeated/Calibrated/delivery.npz'}
 truth=load(V7/'Check/reprojection_results.json')['observations']['retarget']
 assert load(V7/'Check/reprojection_input.json')['video']==sha(R/'Data/Repeated.mp4')
 assert sha(test/'Run/Selected/Playback/fusion.npz')==sha(R/'Runs/Repeated/observations.npz')
 assert sha(V7/'Runs/Screen/Selected/Tracked/fusion.npz')==load(V7/'Check/heldout_end.json')['motion']
 assert sha(R/'Data/Screen.mp4')==sha(V7/'Data/Screen.mp4')
 scores={};fingers={};clean=(rows[:,1]==0)[:,None,None];mask=w&c;projected=v&c
 labels=['thumb','index','middle','ring','little'];inv=np.argsort(np.r_[0,5:21,1:5])
 periods={};summary={}
 def diag(m):
  vis=m['valid'][:,::-1]
  y=m['kps'][:,::-1][:,:,inv]/100.
  err=1000.*np.linalg.norm((x-x[:,:,:1])-(y-y[:,:,:1]),axis=-1)[:,:,4::4]
  return vis,err
 for name,file in methods.items():
  assert file.is_file()
  m=dict(np.load(file));vis,err=diag(m)
  metrics=score(file,name);obs=m['obs'][:,::-1]
  for key,select in [('same',mask),('cropped',projected),('wristOnlyExtra',projected&~w)]:
   d=metrics.setdefault(key,{})
   d.update(total=int(select.sum()),tracked=int((vis[...,None]&select).sum()),hits=int(((err<20)&vis[...,None]&select).sum()),direct=int(((err<20)&obs[...,None]&select).sum()),candidates=int((obs[...,None]&select).sum()),frames=int(select.any((1,2)).sum()),groups=len(np.unique(rows[select.any((1,2)),2])))
   d['miss']=d['total']-d['tracked'];d['estimatedHits']=d['hits']-d['direct'];d['pck']=round(100*d['hits']/max(1,d['total']),3)
  scores[name]=metrics
  fingers[name]=[dict(digit=k,count=int(mask[:,:,j].sum()),tracked=int((vis&mask[:,:,j]).sum()),hits=int((vis&mask[:,:,j]&(err[:,:,j]<20)).sum()))for j,k in enumerate(labels)]
  summary[name]=dict(sha=sha(file),absent=int((~vis&v.any(2)).sum()),frames=len(x),geometry=load(file.parent/(file.stem+'-between.json'))['samples'])
  for hand in range(2):
   for digit in range(5):
    for i in np.flatnonzero(projected[:,hand,digit]):
     row=periods.setdefault((int(i),hand,digit),[int(i),int(rows[i,2]),['L','R'][hand],labels[digit],int(mask[i,hand,digit])])
     row.extend([int(vis[i,hand]),int(obs[i,hand]),round(float(err[i,hand,digit]),5)if vis[i,hand]else '',int(vis[i,hand] and err[i,hand,digit]<20.)])
 assert scores['before']['same']['hits']==truth['extraPanel']['panelTest']['hit20']==51
 assert scores['before']['same']['total']==scores['current']['same']['total']==149
 assert scores['before']['cropped']['total']==scores['current']['cropped']['total']==279
 ref=dict(oldRgbSha=sha(R/'Data/Repeated.mp4'),handRig=scores,digits=fingers,proofs=summary)
 path=Q/'paired.json';path.write_text(json.dumps(ref,indent=2))
 with (Q/'paired.csv').open('w',encoding='utf-8-sig',newline='')as f:
  wr=csv.writer(f);wr.writerow('frame group side digit wrist_projected v7_show v7_candidate v7_error_mm v7_hit v8_show v8_candidate v8_error_mm v8_hit'.split())
  wr.writerows(periods[k]for k in sorted(periods))
 print('REPORT',ref['handRig']['current']['same'],ref['handRig']['current']['cropped'],flush=True)
 real=dict(before=evaluate(V7/'Check/StressRig/current/delivery.npz'),current=evaluate(R/'Runs/Screen/Calibrated/delivery.npz'))
 (Q/'real.json').write_text(json.dumps(real,indent=2))
def motion(k):
 root=R/'Full'/k;path=root/('Screened' if(root/'screening-applied.txt').is_file()else 'Calibrated');a=dict(np.load(path/'fusion.npz'));x=dict(np.load(path/'delivery.npz'))
 prior=dict(np.load(root/'observations.npz'));v=a['valid'];original=prior['valid'];mask=v&~original
 curves=[];motors=['P','Q']
 from stream import resolve,par,rest
 P,Q0,z,q=resolve(x);parents=np.array(par);idx=np.where(parents>=0)[0];base=parents[idx]
 rest0=np.linalg.norm(rest[idx]-rest[base],axis=-1)
 changes=abs(np.linalg.norm(P[:,idx]-P[:,base],axis=-1)-rest0[None])*10.
 act=x['valid'];same=act[1:]&act[:-1]&~x['cuts'][1:,None];sw=np.linalg.norm(np.diff(x['P'][:,:,0],axis=0),axis=-1)[same]*10.
 rel=x['Q'][:, :, :17];rn=np.rad2deg(np.arccos(np.clip(((rel[1:]*rel[:-1]).sum((-1,-2))-1)*.5,-1,1)))
 qa=profile(k,path/'fusion.npz',True)
 def stats(y):
  t=np.asarray(y)
  return dict(count=int(t.size),median=float(np.median(t)),p95=float(np.percentile(t,95)),p99=float(np.percentile(t,99)),peak=float(t.max())) if t.size else dict(count=0)
 # The new footage has no game skeleton ground truth. This tests temporal and kinematic integrity only.
 score=dict(transforms=dict(maxBoneLengthDeviationMm=float(changes.max()),wristStepMm=stats(sw),over100mm=int((sw>100.).sum()),fingerRotationStepDegrees=stats(rn[same][:,2:])),restored=dict(handFrames=int(mask.sum()),measured=int((mask&a['obs']).sum()),estimated=int((mask&~a['obs']).sum()),removed=int((original&~v).sum()),changedToInference=int((v&~a['obs']&prior['obs']).sum())),reference=qa,geometry=load(path/'delivery-between.json')['samples'],measuredInput=sha(root/'observations.npz'),startedWithSameVideo=load(root/'measured.json')['sha256']==sha(R/'Data'/(k+'.mp4')),asset=sha(path/'delivery.npz'))
 (R/'Check'/(k+'-rig.json')).write_text(json.dumps(score,indent=2))
 print(k,score['transforms'],score['restored'])
if __name__=='__main__':
 for name in sys.argv[1:]:
  if name=='controls':bench()
  else:motion(name)