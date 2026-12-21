"""One shared focal length per clip inferred from spaced views. Camera-only transformer, no annotations."""
from pathlib import Path
import numpy as np,cv2,sys,json,time,hashlib
from camera import ROOT,F
def multiview(path,dest,res=448,crop=.74):
 sys.path[:0]=[str(F),str(F/'runtime/environments/cu121/site-packages')]
 import torch
 from flowhmr.utils.runtime_vggt_camera import _load_vggt_model,_predict_camera
 from vggt_omega.utils.load_fn import _balanced_target_shape
 d=torch.device('cuda')
 checkpoint=F/'models/vggt-omega/vggt_omega_1b_512.pt'
 start=time.time()
 cv2.setNumThreads(2)
 v=cv2.VideoCapture(str(path));assert v.isOpened()
 n=int(v.get(7));W,H=int(v.get(3)),int(v.get(4))
 w,h=min(W,H*2),min(H,W*2);w,h=round(w*crop),round(h*crop);left,top=(W-w)//2,(H-h)//2
 nh,nw=_balanced_target_shape(h/w,res,16)
 frames=[];ids=np.unique(np.round(np.linspace(0,n-1,min(36,n))).astype(int))
 for k in ids:
  v.set(1,int(k));ok,a=v.read()
  if ok:frames.append(cv2.resize(a[top:top+h,left:left+w],(nw,nh),interpolation=cv2.INTER_AREA)[:,:,::-1])
 v.release()
 if not frames:raise RuntimeError('Cannot read calibration frames')
 images=torch.from_numpy(np.stack(frames)).permute(0,3,1,2).float()/255.
 print('camera samples',len(images),tuple(images.shape),flush=True)
 model=_load_vggt_model(str(checkpoint),d,True)
 groups=np.array_split(np.arange(len(images)).reshape(-1),max(1,int(np.ceil(len(images)/12))))
 estimates=[]
 with torch.inference_mode():
  for index in ([np.arange(0,len(images),3),np.arange(1,len(images),3)] if len(images)>=18 else groups):
   pose=_predict_camera(model,images[index].to(d),d,compact=True).numpy().reshape(-1,9)
   est=np.array([h,w])*.5/np.tan(.5*pose[:,7:9])
   angle=np.degrees(2*np.arctan2(.5*W,est));good=np.isfinite(angle).all(1)&(np.max(abs(angle-angle[:,:1]),1)<15)
   estimates.extend(angle[good].tolist())
   print('camera H/V adjusted:',np.round(np.median(angle,0),2),'valid',good.sum(),flush=True)
 vals=np.mean(np.array(estimates),axis=1)
 if not len(vals):raise RuntimeError('No stable focal length')
 fov=float(np.median(vals));mad=float(np.median(abs(vals-fov)))
 if not (14.<fov<157.):raise RuntimeError('Extreme field of view. Specify fov.')
 answer=dict(fov=fov,crop=crop,mad=mad,samples=estimates,method='VGGT-Omega RGB median',peakMB=round(torch.cuda.max_memory_allocated()/1048576),elapsed=time.time()-start)
 dest=Path(dest);dest.mkdir(exist_ok=True,parents=True)
 (dest/('lens'+str(crop)+'.json')).write_text(json.dumps(answer,indent=1))
 print('LENS',path,round(fov,3),round(mad,2),answer['peakMB'],round(answer['elapsed'],1))
 return answer

def calibrate(path,dest):
 dest=Path(dest);dest.mkdir(parents=True,exist_ok=True)
 t=time.perf_counter()
 # Center views avoid the poorly constrained periphery of wide-angle headsets.
 # The uncropped solution checks loss of context or a crop magnifying an untextured surface.
 a,b,c=[multiview(path,dest,crop=scale) for scale in (1.,.65,.5)]
 spread=np.ptp([a['fov'],b['fov'],c['fov']])
 votes={}
 if min(a['fov'],b['fov'])>83 and spread<10 and abs(b['fov']-c['fov'])<5:
  fov=(b['fov']+c['fov'])/2
  method='wide_two_scales'
 elif spread<=5:
  fov=.5*a['fov']+.35*b['fov']+.15*c['fov'];method='multi_scale'
 else:
  from epipolar import votes as pairs,decide
  stable=float(np.median([a['fov'],b['fov'],c['fov']]))
  votes=decide(pairs(path),stable)
  fov=votes['fov'];method='robust_median_geometry'
 warn=(spread>9. or max(a['mad'],b['mad'],c['mad'])>4.5)
 info=dict(fov=round(float(fov),4),rangeDeg=float(spread),uncertain=bool(warn),method=method,
           samples=[a['fov'],b['fov'],c['fov']],seconds=time.perf_counter()-t,peakMB=max(a['peakMB'],b['peakMB'],c['peakMB']),geometry=votes)
 (dest/'optics.json').write_text(json.dumps(info,indent=1))
 print('CAMERA',path,info['fov'],method,'check lens' if warn else '',flush=True)
 return info
if __name__=='__main__':calibrate(sys.argv[1],sys.argv[2])
