"""Estimate a fixed pinhole lens from many original RGB frames (no benchmark intrinsics)."""
from pathlib import Path
import numpy as np,cv2,sys,json,hashlib,time
ROOT=Path(__file__).resolve().parents[1];F=ROOT.parents[1]/'FlowHMR'
def frames(file):
 v=cv2.VideoCapture(str(file));assert v.isOpened(),file
 W,H,N,fps=(v.get(k) for k in (3,4,7,5))
 for idx in np.unique(np.linspace(0,N-1,min(36,max(6,round(N/fps*.72)))).round().astype(int)):
  v.set(1,int(idx));ok,image=v.read()
  if ok:
   size=960/max(W,H)
   yield int(idx),cv2.resize(image,(int(round(W*size)),int(round(H*size))),interpolation=cv2.INTER_AREA)
 v.release()
def geocalib(file):
 sys.path[:0]=[str(F/'runtime/environments/cu121/site-packages'),str(F/'third_party/geocalib_inference')]
 import torch
 from geocalib.extractor import GeoCalib
 ck=F/'models/geocalib/pinhole.tar'
 if hashlib.sha256(ck.read_bytes()).hexdigest()!='86d6aeacd8bbd974c59ce39f61854e00d36911c732ad89be471476fd708722ac':raise RuntimeError('GeoCalib unverified')
 device='cuda' if torch.cuda.is_available() else 'cpu'
 solver=GeoCalib(weights=str(ck)).to(device)
 result=[]
 cv2.setNumThreads(2)
 for i,x in frames(file):
  a=torch.from_numpy(x[:,:,::-1].copy()).to(device).permute(2,0,1).float()/255.
  try:
   out=solver.calibrate(a)
   fx=float(out['camera'].f[0,0].item());err=float(out['focal_uncertainty'].item())
   angle=float(np.rad2deg(2*np.arctan2(.5*x.shape[1],fx)))
   if np.isfinite([fx,err,angle]).all() and 15<angle<156:result.append((i,angle,fx,err))
  except RuntimeError as e:print('No camera fit',i,str(e)[:100])
 if not result:raise RuntimeError('No camera evidence. Specify the field of view.')
 val=np.asarray(result)
 angles=val[:,1];mu=np.median(angles);mad=np.median(abs(angles-mu))
 good=(abs(angles-mu)<max(3.,2.8*mad))
 weights=1./np.maximum(val[:,3]/val[:,2],.018)
 angle=np.average(angles[good],weights=weights[good])
 print('GeoCalib',file,round(angle,3),'percentiles',np.percentile(angles,[0,10,50,90,100]).round(2),'accepted',int(good.sum()),'of',len(result),flush=True)
 return dict(fov=float(angle),mad=float(mad),inliers=int(good.sum()),samples=result,method='GeoCalib-pinhole / robust mean')
def estimate(file,dest):
 dest=Path(dest);dest.mkdir(parents=True,exist_ok=True)
 model=geocalib(file)
 (dest/'camera.json').write_text(json.dumps(model,indent=1))
 return model
if __name__=='__main__':estimate(sys.argv[1],sys.argv[2])