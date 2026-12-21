"""Paired surface tests and local angular checks on exported gameplay poses; no fitting."""
from skin_measure import sample
from stream import *
from stages import R
from scipy.ndimage import maximum_filter1d
import csv
def outliers(root,k,filename):
 source=np.load(root/'delivery.npz');X=source['kps'];n=len(X);fps=float(source['fps'])
 # Relative rotation between *local* digit bones: remove whole-arm motion.
 v=source['valid'];valid=v[1:]&v[:-1]&~source['cuts'][1:,None]
 allQ=source['Q'];local=allQ[:,:,np.array(par[2:17])].swapaxes(-1,-2)@allQ[:,:,2:17]
 m=local[:-1].swapaxes(-1,-2)@local[1:]
 a=Rot.from_matrix(m.reshape(-1,3,3)).magnitude().reshape(n-1,2,15)*180./np.pi
 a*=valid[...,None]
 delta=np.abs(np.linalg.norm(np.diff((X-X[:,:,:1])[:,:,4::4],axis=0),axis=-1))*10
 delta*=valid[...,None]
 val=a[valid].ravel();tips=delta[valid].ravel()
 note=(a.max((1,2))>28*60/fps)|(delta.max((1,2))>36*60/fps)
 score=np.maximum(a.max((1,2))/(28.*60/fps),delta.max((1,2))/(36.*60/fps))
 peaks=(maximum_filter1d(score,size=max(3,round(.32*fps)))==score)&note
 items=[]
 for i in np.flatnonzero(peaks):
  z=int(np.argmax(a[i]));h=z//15;id0=z%15
  items.append(dict(frame=int(i+1),seconds=round((i+1)/fps,4),side=['R','L'][h],phalanx=names[id0+2+h*per_arm],maxLocalDeg=round(float(a[i].max()),3),maxRelativeTipMm=round(float(delta[i].max()),3)))
 with filename.open('w',encoding='utf-8-sig',newline='')as f:
  w=csv.DictWriter(f,fieldnames=['frame','seconds','side','phalanx','maxLocalDeg','maxRelativeTipMm'])
  w.writeheader();w.writerows(items)
 def stats(v):
  if not len(v):return {}
  return dict(count=len(v),median=float(np.median(v)),p95=float(np.percentile(v,95)),p99=float(np.percentile(v,99)),peak=float(v.max()))
 return dict(eligibleSteps=int(valid.any(1).sum()),flagged=int(note.sum()),localDegrees=stats(val),tipStepMm=stats(tips),peaks=items)
def metric(k):
 root=R/'Full'/k; base=root/('Screened' if(root/'screening-applied.txt').is_file() else 'Calibrated');check=R/'Check'
 p=outliers(base,k,check/(k+'-angular.csv'))
 s=sample(base/'delivery.npz')
 (check/(k+'-surface.json')).write_text(json.dumps(dict(motion=p,surface=s),indent=2))
 print(k,'local',p['localDegrees'],'tip',p['tipStepMm'],'alerts',p['flagged'],len(p['peaks']),flush=True)
 print(k,'skin percent',[(q,round(100*(z['collapsedFraction']+z['stretchedFraction']),3))for q,z in s.items()],flush=True)
if __name__=='__main__':
 for name in sys.argv[1:]:metric(name)