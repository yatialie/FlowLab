"""Estimate occlusion evidence in video pixels, independently of detector scores.
The same measurements are used regardless of scene type or hand material."""
from pathlib import Path
import numpy as np,cv2,sys,json,time
from fusion import norm,unit,runs,intervals
from record import sha
from scipy.ndimage import median_filter,gaussian_filter1d
def extract(source,folder):
 folder=Path(folder);dst=folder/'patches.npz';p=folder/'observations.npz'
 token=sha(p)
 if dst.is_file() and str(np.load(dst)['observations'])==token:return dict(np.load(dst))
 cv2.setNumThreads(2);t=time.time();d=dict(np.load(p));size=d['size'];n=len(d['obs']);fps=float(d['fps'])
 raw=dict(np.load(folder/'prior.npz'))
 u=np.where(d['valid'][...,None,None],d['uv'],raw['uv'])
 # Subsample the projected hand bones and five palm locations. Keep both arms separate.
 cap=cv2.VideoCapture(str(source),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3])
 w,h=sz=np.rint(size*min(1.,828/max(size))).astype(int);scale=sz/size
 swap=np.r_[0,0,1,2,3,0,5,6,7,0,9,10,11,0,13,14,15,0,17,18,19]
 u=u*scale;anchors=u[:,:,[0,5,9,13,17]].mean(2)
 pts=np.concatenate([u,.5*(u+u[:,:,swap]),(u[:,:,[0,5,9,13,17]]*.57+anchors[:,:,None]*.43)],axis=2)
 span=norm(u.max(2)-u.min(2))
 offsets=np.array([(a,b)for a in (-1,0,1)for b in (-1,0,1)],'f')
 coords=pts[:,:,:,None,:]+np.clip(span*.022,1.75,6.)[:,:,None,None,None]*offsets
 inside=((coords>0)&(coords<[w-2,h-2])).all(-1)
 x=np.rint(np.nan_to_num(coords[...,0],nan=0)).astype(int).clip(0,w-1)
 y=np.rint(np.nan_to_num(coords[...,1],nan=0)).astype(int).clip(0,h-1)
 rgb=np.zeros((*pts.shape[:-1],3),'f');gradient=np.zeros_like(rgb[...,0]);contrast=np.zeros_like(gradient)
 for i in range(n):
  if not cap.grab():raise ValueError('short input')
  if not inside[i].any():continue
  ok,im=cap.retrieve();assert ok
  im=cv2.resize(im,(w,h),interpolation=cv2.INTER_LINEAR);z=im[y[i],x[i]].astype('f')
  col=np.median(z,axis=-2)
  rgb[i]=col;gradient[i]=np.mean(norm(z-col[...,None,:]),axis=-1)
  contrast[i]=np.std(z.mean(-1),-1)
  if i%1800==0:print('RGB patches',i,n,round(time.time()-t,1),flush=True)
 cap.release()
 bank=dict(observations=token,rgb=rgb,gradient=gradient,contrast=contrast,inside=inside.sum(-1)>=5)
 np.savez_compressed(dst,**bank)
 print('CUES',n,'seconds',round(time.time()-t,2),flush=True)
 return bank
def measure(d,patch):
 B=patch['rgb'];inside=patch['inside'];g=patch['gradient'];n=len(B);fps=float(d['fps']);t=d['xyz']
 # Opponent channels are less sensitive to simple luminance changes.
 l=np.mean(B,-1)
 c=(B-l[...,None])/(l[...,None]+48.)
 f=np.concatenate([c*.88,(np.log(40.+l)*.236)[...,None],np.log(g+4.)[...,None]*.078],-1)
 obs=d['obs'];ok=d['valid'];joints=d['confidence'];xy=d['uv'];wh=d['size']
 change=np.zeros((n,2,47));shift=np.zeros((n,2,47));baseline=np.zeros_like(change)
 # Compare two nonadjacent neighbourhoods. Ignore missing samples in reference windows.
 for h in [0,1]:
  for a,b in intervals(ok[:,h],d['cuts']):
   if b-a<4:continue
   sl=np.s_[a:b,h];mask=inside[sl];rows=f[sl]
   dist=np.arange(b-a)
   active=np.flatnonzero(obs[sl]& (mask.sum(-1)>7))
   if not len(active):continue
   # Fill absent colors only to estimate the local reference, never to establish visibility.
   signal=rows.copy()
   for k in range(rows.shape[1]):
    z=active[mask[active,k]]
    if len(z):
     m=np.clip(np.searchsorted(z,dist),0,len(z)-1)
     j=np.maximum(0,m-1);m=np.where(abs(z[m]-dist)<abs(z[j]-dist),m,j)
     signal[:,k]=rows[z[m],k]
   win=max(2,round(.50*fps))
   # Downsample the temporal median to make cost independent of capture frame rate.
   inds=np.clip(dist[:,None]+np.rint(np.linspace(-win,win,19))[None].astype('i'),0,len(dist)-1)
   for lo in range(0,len(dist),256):
    sub=slice(lo,min(lo+256,len(dist)))
    dat=signal[inds[sub]]
    center=np.median(dat,axis=1)
    q=norm(center-rows[sub])
    scatter=np.median(norm(dat-center[:,None]),axis=1)
    change[a+lo:a+min(lo+256,len(dist)),h]=q
    baseline[a+lo:a+min(lo+256,len(dist)),h]=scatter
   shift[sl]=norm(rows-np.roll(rows,1,axis=0))*mask*np.roll(mask,1,axis=0)
   shift[a,h]=0.
 novelty=(change-.030-.72*baseline)/(.067+1.52*baseline)
 novelty=(np.clip(novelty,0.,1.2)*inside)
 count=inside.sum(-1).clip(1.)
 scene=novelty.sum(-1)/count
 pulse=(np.clip(shift/(.12+baseline),0.,1.)*inside).sum(-1)/count
 digit=(novelty[:,:,:21]+novelty[:,:,21:42])*.5
 palm=np.mean(novelty[:,:,42:],axis=-1)
 evidence=inside[:,:,:21].sum(-1)/21.
 return dict(novelty=scene,pulse=pulse,digit=digit,palm=palm,fraction=evidence)
if __name__=='__main__':
 for key in sys.argv[1:]:
  folder=Path('Runs')/key
  snap=extract(Path('Data')/(key+'.mp4'),folder)
  stats=measure(dict(np.load(folder/'observations.npz')),snap)
  np.savez_compressed(folder/'appearance.npz',**stats)
  print(key,np.percentile(stats['novelty'],[50,85,95,98,99,100]),flush=True)