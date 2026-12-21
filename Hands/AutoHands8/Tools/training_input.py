"""Predict unlabelled training videos with the same frozen hand detector.
The only training labels are in separate HDF5 files read by fit_model.py later."""
import os,sys,json,cv2,numpy as np,time
from pathlib import Path
from detect import ROOT,torch,fah,env
T=ROOT/'Train';out=T/'observations';out.mkdir(exist_ok=True)
cv2.setNumThreads(2)
def process(model,path,skip=3):
 src=cv2.VideoCapture(str(path));assert src.isOpened()
 fps=src.get(5);w,h=map(int,(src.get(3),src.get(4)));N=int(src.get(7))
 n=len(range(0,N,skip));model.reset()
 xyz=np.full((n,2,21,3),np.nan,np.float32);uv=xyz[...,:2].copy()
 score=np.zeros((n,2),'f');cf=np.zeros((n,2,6),'f');vis=np.full((n,2,21),.5,'f')
 # Random calibration offsets represent estimation error from a monocular camera.
 seed=int(path.stem[1:])+ord(path.stem[0])*100
 hfov=float(np.random.default_rng(seed).uniform(98.,111.))
 f=w*.5/np.tan(np.radians(hfov*.5))
 K=np.float32([[f,0,w*.5],[0,f,h*.5],[0,0,1]])
 with torch.inference_mode():
  for i in range(N):
   if not src.grab():raise ValueError(f'Short {i}/{N}')
   if i%skip:continue
   k=i//skip;ok,im=src.retrieve();assert ok
   for item in model(im,K=K.copy()):
    hand=int(item['is_right']);s=float(item['score'])
    if s<max(.05,score[k,hand]) or 'contact_fingers' not in item:continue
    X=np.array(item['joints3d']).reshape(21,3)
    U=np.array(item['joints2d']).reshape(21,2)
    if np.isfinite(X).all() and np.isfinite(U).all():
     xyz[k,hand]=X;uv[k,hand]=U;score[k,hand]=s
     cf[k,hand]=np.array(item['contact_fingers'])
     if 'surface_visible' in item:
      vs=np.asarray(item['surface_visible']).reshape(-1)
      Y=np.asarray(item['surface3d_head']).reshape(-1,3)
      if len(Y)==len(vs):
       d=np.sum((X[:,None]-Y[None])**2,-1)
       vis[k,hand]=vs[np.argsort(d,axis=1)[:,:12]].mean(-1)
 src.release()
 p=out/(path.stem+'.npz')
 np.savez(p,xyz=xyz,uv=uv,score=score,fingers=cf,visibility=vis,frames=np.arange(0,N,skip),size=[w,h],focal=f,fps=fps/skip)
 return n,int((score>0).sum())
if __name__=='__main__':
 tag=sys.argv[1];skip=int(sys.argv[2]);count=int(sys.argv[3])
 print('LOAD',tag,skip,time.time())
 base=fah.load('fah',mode='video',device='cuda',fps=30/skip,contact=True,mesh='none',side_track=True,edge_track=True,refiner_fill_guard=True,vd_low=.01,vd_hits=2,vd_relax=.1,vd_weak=.3,vd_low_sep=1.5,vd_min_px=24)
 from efficient import release_duplicate
 release_duplicate(base,torch);torch.cuda.reset_peak_memory_stats()
 if os.getenv('VERIFY_EQ'):
  out=T/'equiv';out.mkdir(exist_ok=True)
 print('MEMORY',round(torch.cuda.memory_allocated()/1048576))
 st=time.time();total=0
 for k in range(count):
  path=T/'input'/(tag+('%03d'%k)+'.mp4')
  if (out/(path.stem+'.npz')).exists():continue
  if not path.with_suffix('.txt').is_file():print('Not available',path.stem);continue
  try:n,m=process(base,path,skip)
  except (ValueError,AssertionError) as ex:print('Skipped',path,repr(ex));continue
  total+=n;print('TRAINDATA',path.stem,n,m,'total',total,'fps',round(total/(time.time()-st),2),'mem',round(torch.cuda.max_memory_allocated()/1048576),flush=True)
 print('FINISHED',tag,total)