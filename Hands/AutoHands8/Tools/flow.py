"""Appearance cues in the RGB input. Does not read evaluated frames, mask labels, or a device file."""
from pathlib import Path
import sys,numpy as np,cv2,time
from fusion import norm
def cues(video,folder):
 folder=Path(folder);cache=folder/'flow.npz'
 if cache.is_file():return dict(np.load(cache))
 d=dict(np.load(folder/'fusion.npz'));n=int(d['n']);fps=float(d['fps'])
 mask=d['obs'];sz=d['size'];res=round(768/max(sz)*sz[0]),round(768/max(sz)*sz[1])
 xy=d['uv']*np.array(res)/sz
 # Patch size and flow tolerance scale with the hand, not the room.
 scale=norm(xy.max(2)-xy.min(2))
 scale=np.nan_to_num(scale,nan=0.).clip(28,310)
 points=np.nan_to_num(xy,nan=-128.).astype('f');cv2.setNumThreads(2)
 texture=np.zeros((n,2,21),'f');photo=np.zeros_like(texture);delta=np.zeros_like(texture);rel=np.zeros_like(texture)
 out=np.zeros((n,2,21,2),'f')
 prev=None
 video=cv2.VideoCapture(str(video),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,4])
 start=time.perf_counter()
 # Optical support is calculated on measurements, never on interpolated positions.
 for i in range(n):
  ok,im=video.read()
  if not ok:raise ValueError('Frame read failed')
  im=cv2.resize(im,res,interpolation=cv2.INTER_LINEAR)
  gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
  p=points[i];inside=((p>1.)&(p<np.array(res)-2.)).all(-1)
  if inside.any():
   # Nine points per patch, robust absolute deviation of local luminance.
   distances=np.clip(scale[i]*.035,2.,11.)
   grid=np.array([[a,b]for a in (-1.,0.,1.)for b in (-1.,0.,1.)],'f')
   flat=p[:,:,None]+distances[:,None,None,None]*grid
   values=cv2.remap(gray,flat.reshape(-1,9,2).astype('f'),None,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE).astype('f').reshape(2,21,-1)
   std=np.std(values,axis=2)
   texture[i]=np.minimum(1,np.log1p(std)/np.log(13))*inside
   if prev is not None and not d['cuts'][i]:
    good=inside&((points[i-1]>1)&(points[i-1]<np.array(res)-2.)).all(-1)
    if good.any():
     p0=points[i-1][good].copy();p1=p[good].copy()
     opts=dict(winSize=(17,17),maxLevel=2,criteria=(cv2.TERM_CRITERIA_COUNT|cv2.TERM_CRITERIA_EPS,14,.045),flags=cv2.OPTFLOW_USE_INITIAL_FLOW,minEigThreshold=.00004)
     fwd,fs,ef=cv2.calcOpticalFlowPyrLK(prev,gray,p0,p1.copy(),**opts)
     back,bs,eb=cv2.calcOpticalFlowPyrLK(gray,prev,fwd,p0.copy(),**opts)
     dec=np.broadcast_to(scale[i,:,None],good.shape)[good]
     diff=norm(fwd-p1)/dec;rev=norm(back-p0)/dec
     consistent=(fs.ravel()>0)&(bs.ravel()>0)&np.isfinite(diff)&np.isfinite(rev)
     ef0=np.where(consistent,ef.ravel(),255.).clip(0,255)
     conf=consistent/(1.+(np.clip(rev,0.,10.)/.023)**2+(ef0/26.)**2)
     photo[i][good]=np.nan_to_num(conf)
     delta[i][good]=np.minimum(1.,np.nan_to_num(diff,nan=1))
     rel[i][good]=np.nan_to_num(conf/(1+(diff/.074)**2))
     out[i][good]=np.where(consistent[:,None],np.clip(fwd-p0,-768,768),0.)*sz/np.asarray(res)
  prev=gray
  if i%1200==0:print('Flow',i,n,flush=True)
 video.release()
 data=dict(texture=texture,reliable=rel,flow=out,photo=photo,innovation=delta)
 np.savez(cache,**data)
 print('Flow ready',n,round(time.perf_counter()-start,1),flush=True)
 return data
if __name__=='__main__':cues(sys.argv[1],sys.argv[2])
