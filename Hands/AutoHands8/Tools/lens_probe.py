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
  for index in [np.arange(0,len(images),3),np.arange(1,len(images),3)]:
   pose=_predict_camera(model,images[index].to(d),d,compact=True).numpy().reshape(-1,9)
   est=np.array([h,w])*.5/np.tan(.5*pose[:,7:9])
   angle=np.degrees(2*np.arctan2(.5*W,est));good=np.isfinite(angle).all(1)&(np.max(abs(angle-angle[:,:1]),1)<15)
   estimates.extend(angle[good].tolist())
   print('camera H/V adjusted:',np.round(np.median(angle,0),2),'valid',good.sum(),flush=True)
 vals=np.mean(np.array(estimates),axis=1)
 if not len(vals):raise RuntimeError('No stable focal length')
 fov=float(np.median(vals));mad=float(np.median(abs(vals-fov)))
 if not (14.<fov<157.):raise RuntimeError('Extreme field of view. Specify fov.')
 answer=dict(fov=fov,mad=mad,samples=estimates,method='VGGT-Omega RGB median',peakMB=round(torch.cuda.max_memory_allocated()/1048576),elapsed=time.time()-start)
 dest=Path(dest);dest.mkdir(exist_ok=True,parents=True)
 (dest/('lens'+str(crop)+'.json')).write_text(json.dumps(answer,indent=1))
 print('LENS',path,round(fov,3),round(mad,2),answer['peakMB'],round(answer['elapsed'],1))
 return answer
if __name__=='__main__':
 for c in [1.,.82,.65,.50]:
  for i in range(1,len(sys.argv),2):multiview(sys.argv[i],sys.argv[i+1],crop=c)