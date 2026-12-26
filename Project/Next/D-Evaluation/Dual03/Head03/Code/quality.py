"""Measured camera consistency and actual hand stability. No ground-truth claims for phone inputs."""
from palm import *
from hand_score import reference
def angular(od):
 t=od['time'];imu=od['imu'];timu=imu[:,0]-od['epoch'];rot=od['R']
 rate=Rot.from_matrix(rot[1:]@rot[:-1].transpose(0,2,1)).magnitude()/np.diff(t)
 mid=(t[1:]+t[:-1])*.5;overlap=(mid>=timu[0])&(mid<=timu[-1])
 omega=np.interp(mid[overlap],timu,norm(imu[:,4:7]))
 return dict(samples=int(overlap.sum()),correlation=float(np.corrcoef(rate[overlap],omega)[0,1]),medianAbsDegS=float(np.degrees(abs(rate[overlap]-omega)).mean()))
def eval_phone(k):
 rec=L/'Recordings'/k;od=np.load(rec/'timing.npz');t=od['time']
 file=D/'Cases'/k
 output=np.load(file/'hand.npz')
 meta=load(file/'status.json');source=load(rec/'source.json')
 primary='LR'.index(meta['primary']);valid=output['valid'][:,primary];enabled=output['depth'][:,primary]
 series={};P={};C0={}
 for label,tag in [('rgb','A-fit/solution'),('joint','D-fit/solution'),('palm','A-palm')]:
  x=np.load(J/(k+'-'+tag+'.npz'))['xyz'][:,primary]
  mid=x[:,palms].mean(1);w=world(mid,od);P[label]=w;C0[label]=mid
  series[label]=dict(position=summary(10*norm(w[valid]-np.median(w[valid],axis=0))),step=summary(10*norm(np.diff(w,axis=0))[valid[1:]&valid[:-1]]))
  if label=='palm':
   assert np.allclose(output['world_cm'][valid,primary][:,palms].mean(1),w[valid],atol=.0001)
  print(k,label,series[label])
 result=dict(metadata={s:source[s]for s in ['frames','elapsed','medianHz','effectiveHz','longGaps','maxGapMs','highPercent','imu','imuRate','imuOutOfOrder','ptsMinusClockMs','decodableByDefault','maxRotation','maxDisplacementCm','fov','imuStartRel','imuEndRel']},hand=meta,world=series,gyro=angular(od))
 result['windows']=[]
 with (file/'palm.csv').open('w',encoding='utf-8-sig',newline='')as f:
  wr=csv.writer(f);wr.writerow('frame,seconds,status,camZ_RGBmm,camZ_palmMm,worldXmm,worldYmm,worldZmm,correctionMm'.split(','))
  for i in range(len(t)):
   pos=[10*C0['rgb'][i,2],10*C0['palm'][i,2],*list(10*P['palm'][i]),10*(C0['palm'][i,2]-C0['rgb'][i,2])]
   wr.writerow([i,round(t[i],6),'depth'if enabled[i]else 'rgb'if valid[i]else 'missing',*[round(float(g),5)if valid[i]else ''for g in pos]])
 # Explicit review-only windows. These intervals never enter the detector, calibration, or identity filter.
 if k=='Cup':
  for a,b in [(0,400),(0,120),(120,360),(420,540)]:
   sample=(np.arange(len(t))>=a)&(np.arange(len(t))<b)&valid
   trial=dict(first=a,last=b-1,start=float(t[a]),end=float(t[b-1]),count=int(sample.sum()),corrected=int((sample&enabled).sum()),phoneMaxMm=float(10*norm(od['center'][sample]-od['center'][a]).max()))
   for key,g in dict(camera=C0['rgb'],**P).items():
    q=g[sample];trial[key]=summary(10*norm(q-np.median(q,axis=0)))
   result['windows'].append(trial)
  print(result['windows'][0])
 np.savez_compressed(J/(k+'-quality.npz'),valid=valid,corrected=enabled,t=t,worldRGB=P['rgb'],worldPalm=P['palm'],cameraRGB=C0['rgb'],cameraPalm=C0['palm'])
 save(E/(k+'-quality.json'),result)
 print('gyro',result['gyro'])
def eval_ue():
 allrows={}
 for clip in SCENES:
  truth=reference(clip)[0]
  rows={}
  for base in ['A','Motion']:
   p=np.load(J/(clip+'-'+base+'-fit/solution.npz'))
   actual=p['xyz'];v=p['valid']
   raw=10*norm(truth[:,:,0]-actual[:,:,0])
   for level in ['depth','rough']:
    x,use=palm(clip,base,level,False)
    tipDelta=(x-x[:,:,:1])-(actual.astype(float)-actual.astype(float)[:,:,:1])
    assert np.abs(tipDelta).max()<1.e-6
    delta=10*norm(truth[:,:,0]-x[:,:,0])
    rows[base+'-'+level]=dict(before=summary(raw[v]),after=summary(delta[v]),used=int(use.sum()),n=int(v.sum()),usedBefore=summary(raw[use]),usedAfter=summary(delta[use]),improved=int(((raw>delta)&use).sum()),worse=int(((raw<delta)&use).sum()))
    print(clip,base,level,raw[v].shape,float(np.median(raw[v])),float(np.median(delta[v])))
  allrows[clip]=rows
 save(E/'palm-UE.json',allrows)
if __name__=='__main__':
 for k in sys.argv[1:]or ['Phone','Cup']:eval_phone(k)
 eval_ue()

