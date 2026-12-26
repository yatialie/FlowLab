"""No target, image-space features from the two raw detectors only. Time search never reads skeletons."""
from pathlib import Path
import numpy as np,cv2,json
from scipy.spatial.transform import Rotation
root=Path(__file__).resolve().parents[5]
D=root/'Deliveries/NightShift-Dual02'
J=root/'Hands/LensLab_Dual02/Jobs'
K=np.array([[1344.398473362643,0,1920.],[0,1344.398473362643,1080.],[0,0,1.]])
def load(k,view,tag):return dict(np.load(J/view/(k+'-'+tag)/'rays.npz'))
def pixels(a,b,ids,idx):
 good=(idx>=0)&(idx<len(b['obs']))
 ia,ib=ids[good],idx[good]
 valid=a['obs'][ia]&b['obs'][ib]
 u,v=a['uv'][ia][valid],b['uv'][ib][valid]
 on=(((u>=0)&(v>=0)&(u<[3840,2160])&(v<[3840,2160])).all(-1))
 return u,v,on
def direction(u):
 return np.concatenate([(u-K[:2,2])/K[0,0],np.ones_like(u[...,:1])],-1)
def norm(x):return np.linalg.norm(x,axis=-1)
def time_est(a,b,cal,late):
 # late means a delayed recording of the same duration, padded by missing frames at its start.
 # Scan shifts of B against a fixed interior, discarding invalid observations.
 R=np.array(cal['R']);t=np.array(cal['center'])
 i=np.arange(8,len(a['obs'])-8)
 scores=[]
 for shift in range(-8,9):
  u,v,on=pixels(a,b,i,i+shift-late)
  # distance between viewing lines, in cm. One vote per hand sample.
  n=np.cross(direction(u),direction(v)@R)
  distances=abs(n@t)/norm(n).clip(1e-6)
  valid=on.sum(1)>=5
  votes=np.nanmedian(np.where(on[valid],distances[valid],np.nan),axis=1)
  scores.append(float(np.minimum(votes,3.).mean()*10) if len(votes) else 100.)
 return dict(late=late,pred=int(np.argmin(scores)-8),residual=int(np.argmin(scores)-8-late),curve=scores)
def unmarked(a,b):
 # Matched 2D joints across camera streams. Calibrated intrinsics. No rig scale.
 i=np.arange(len(a['obs']))
 u,v,on=pixels(a,b,i,i)
 x=u[on];y=v[on]
 cv2.setRNGSeed(317)
 E,m=cv2.findEssentialMat(x,y,K,method=cv2.RANSAC,prob=.999,threshold=3.,maxIters=8000)
 if E is None or E.shape!=(3,3):return dict(n=len(x),positive=0)
 count,r,t,m=cv2.recoverPose(E,x,y,K,mask=m)
 return dict(n=len(x),positive=int(count),R=r.tolist(),direction=(-r.T@t[:,0]).tolist())
if __name__=='__main__':
 cal=json.loads((D/'Checks/calibration.json').read_text())['results']
 results={}
 for tag in ('B0','B1','B2'):
  if not (J/tag/'Pistol-B/rays.npz').exists():continue
  c=cal[tag];data={}
  for k,other in [('Rifle','Pistol'),('Pistol','Rifle')]:
   a,b=load(k,tag,'A'),load(k,tag,'B')
   un=unmarked(a,b)
   if un['positive']:
    un['angle']=float(np.degrees(Rotation.from_matrix(np.array(c['rotation']).T@un['R']).magnitude()))
    un['baselineDirectionDeg']=float(np.degrees(np.arccos(np.clip(np.dot(c['truth'],un['direction'])/norm(c['truth']),-1,1))))
   tm=[time_est(a,b,c['knownK'],shift)for shift in (-4,-2,-1,0,1,2,4)]
   wrong=time_est(a,load(other,tag,'B'),c['knownK'],0)
   data[k]=dict(blind=un,time=tm,wrong=wrong)
   print(tag,k,'n/inlier',un['n'],un['positive'],'err',round(un.get('angle',0),2),round(un.get('baselineDirectionDeg',0),2),'time',[x['residual']for x in tm],'paired/wrong',round(min(tm[3]['curve']),2),round(min(wrong['curve']),2))
  results[tag]=data
 (D/'Checks/blind.json').write_text(json.dumps(results,indent=2,allow_nan=False))
