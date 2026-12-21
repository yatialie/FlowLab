"""Recover only the rigid motion of a partly occluded hand with measured optical support.
No new articulation is inferred in this stage. All estimates remain marked for review.
Used in response to a shifted confidence distribution, not the file name.
"""
import cv2,sys,json,numpy as np
from pathlib import Path
from fusion import norm,unit,runs,intervals
from scipy.spatial.transform import Rotation
def trace(frames,start,stop,step,points,scale,maxn):
 ans={};p=points.astype('f')
 im=frames[start];h,w=im.shape
 radius=np.linalg.norm(p.max(0)-p.min(0))
 sel=((p>=1)&(p<[w-1,h-1])).all(1)
 if sel.sum()<5 or radius<37:return ans
 mask=np.zeros((h,w),np.uint8)
 cv2.fillConvexPoly(mask,cv2.convexHull(np.int32(np.rint(p))),255)
 mask=cv2.dilate(mask,None,iterations=int(np.clip(radius*.052,3,12)))
 base=cv2.goodFeaturesToTrack(im,95,.012,4,mask=mask,blockSize=5)
 if base is None or len(base)<9:return ans
 base=base.reshape(-1,2)
 seed=base.copy()
 opt=dict(winSize=(17,17),maxLevel=3,criteria=(cv2.TERM_CRITERIA_COUNT|cv2.TERM_CRITERIA_EPS,20,.04),minEigThreshold=1.e-5)
 lastscale=1.;lastangle=0.;lastxy=p.copy()
 for i in range(start+step,stop,step):
  if i not in frames or abs(i-start)>maxn:break
  nxt=frames[i]
  f,s,er=cv2.calcOpticalFlowPyrLK(im,nxt,seed,None,**opt)
  b,t,_=cv2.calcOpticalFlowPyrLK(nxt,im,f,None,**opt)
  good=(s.ravel()==1)&(t.ravel()==1)&(norm(b-seed)<1.2)&(er.ravel()<21.)&((f>1)&(f<[w-2,h-2])).all(1)
  if good.sum()<7:break
  affine,ids=cv2.estimateAffinePartial2D(base[good],f[good],method=cv2.RANSAC,ransacReprojThreshold=max(1.8,.017*radius),maxIters=140,confidence=.986,refineIters=6)
  if affine is None:break
  kept=ids.ravel()>0
  if kept.sum()<6 or kept.mean()<.60:break
  area=norm(np.ptp(base[good][kept],axis=0))
  if area<.18*radius:break
  shp=p@affine[:,:2].T+affine[:,2]
  gain=norm(affine[:,0]);angle=np.arctan2(affine[1,0],affine[0,0])
  if gain<.76 or gain>1.32 or abs(gain-lastscale)>.135 or abs(angle)>.88 or abs(angle-lastangle)>.245:break
  apparent=norm(shp-lastxy).mean()
  if apparent>.36*radius or norm(shp-p).mean()>1.20*radius:break
  if ((shp>=1)&(shp<[w-1,h-1])).all(-1).sum()<max(4,int(sel.sum()*.52)):break
  # Feature agreement, coverage, and local plausibility all gate each propagated instant.
  ans[i]=(gain,angle,shp/scale,kept.sum(),kept.mean())
  base=base[good];seed=f[good];im=nxt;lastxy=shp;lastscale=gain;lastangle=angle
 return ans
def run(video,folder):
 folder=Path(folder);src=folder/'Playback';out=folder/'Tracked';out.mkdir(exist_ok=True)
 d=dict(np.load(src/'fusion.npz'));params=json.loads((folder/'domain.json').read_text())
 flag=np.zeros_like(d['obs']);eligible=d['valid'].copy()
 t=d['xyz'];uv=d['uv'];fps=float(d['fps']);size=d['size'];f=float(d['focal'])
 if params.get('applied',False) and float(params['shift'])>.25:
  cv2.setRNGSeed(417);cv2.setNumThreads(2)
  v=cv2.VideoCapture(str(video),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3]);scale0=min(.75,832/max(size))
  wh=np.rint(size*scale0).astype(int);scale=wh/size
  maxn=max(2,round(fps*.4))
  for h0 in (0,1):
   for i,j in intervals(eligible[:,h0],d['cuts']):
    if j-i<max(3,.13*fps):continue
    for anchor,step in ((i,-1),(j-1,1)):
     if not d['obs'][anchor,h0] or d['abrupt'][anchor,h0]:continue
     # Only track away from a stable, actually detected patch.
     near=slice(i,min(i+5,j)) if step<0 else slice(max(i,j-5),j)
     if np.max(d['score'][near,h0])<.27:continue
     goal=anchor;end=False
     for k in range(1,2*maxn+2):
      cand=anchor+step*k
      if cand<0 or cand>=len(t) or d['cuts'][max(cand,goal)] or d['abrupt'][cand,h0]:break
      goal=cand
      if eligible[goal,h0]:end=True;break
     if abs(goal-anchor)<2:continue
     reach=min(abs(goal-anchor)-(1 if end else 0),maxn if end else round(fps*.205))
     if reach<1:continue
     if np.any(flag[np.arange(anchor+step,anchor+step*(reach+1),step),h0]):continue
     start=min(anchor,anchor+reach*step);stop=max(anchor,anchor+reach*step)
     images={};v.set(1,int(start))
     for frame in range(start,stop+1):
      ok,im=v.read()
      if not ok:break
      g=cv2.cvtColor(cv2.resize(im,tuple(wh),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
      images[frame]=cv2.LUT(g,(255.*(np.arange(256)/255.)**.68).astype('u1'))
     if anchor not in images:continue
     result=trace(images,anchor,anchor+step*(reach+1),step,uv[anchor,h0]*scale,scale,maxn)
     orig=t[anchor,h0];C=orig[[0,5,9,13,17]].mean(0)
     for frame,(gain,angle,pts,keep,fraction) in result.items():
      if flag[frame,h0]:break
      center=pts[[0,5,9,13,17]].mean(0)
      targetz=C[2]/gain
      ct=np.r_[(center-size/2)*targetz/f,targetz]
      # Residual anchor offset decays with apparent scale.
      expected=(uv[anchor,h0,[0,5,9,13,17]].mean(0)-size/2)*C[2]/f
      ct[:2]+=C[:2]-expected
      new=(orig-C)@Rotation.from_euler('z',angle).as_matrix().T+ct
      if new[:,2].min()<.03:break
      if eligible[frame,1-h0] and (norm(new[0]-t[frame,1-h0,0])<.058 or norm(new-t[frame,1-h0]).mean()<.069):break
      if end and frame+step==goal and norm(new[0]-t[goal,h0,0])>.084:break
      if norm(new[0]-t[frame-step,h0,0])>.065:break
      t[frame,h0]=new;uv[frame,h0]=pts;flag[frame,h0]=True
  v.release()
 # Never fill a long unanchored interval or turn a propagated region into a detection.
 d['optical_extension']=flag
 d['valid']|=flag
 d['interpolated']|=flag
 d['risk'][flag]=1.;d['score'][flag]=0.
 d['source'][flag]=0;d['fingers'][flag]=np.nan;d['touch'][flag]=np.nan
 assert not (d['obs']&flag).any()
 np.savez(out/'fusion.npz',**d)
 for name in ('optics.json','presence.json'):(out/name).write_bytes((src/name).read_bytes())
 print('Evidence-supported extension',flag.sum(0),'individual frames. Total usable',d['valid'].sum(0),flush=True)
if __name__=='__main__':run(*sys.argv[1:])