"""Recover intermittent cutoffs of a held gesture.
Require an uninterrupted image-space correspondence in the *current* shot and two compatible anchors.
No retrieval from a different motion, video or clip.
"""
from pathlib import Path
from fusion import runs,intervals,norm,unit
from bridge8 import angle
from joints import basis
import json,numpy as np,cv2,sys,time
def candidates(d):
 x=d['xyz'];u=d['uv'];B=basis(x);v=d['valid'];n=len(v);fps=float(d['fps']);sz=d['size']
 for h in (0,1):
  for a,b in runs(~v[:,h]):
   if a<1 or b>=n or d['cuts'][a:b+1].any():continue
   span=(b-a)/fps
   if span>1.22:continue
   l=a-1;r=b;arms=u[[l,r],h]
   q=arms/sz
   extent=norm(np.ptp(arms,axis=1))
   portion=((q>0)&(q<1.)).all(-1)
   if portion.sum(-1).min()<4 or extent.min()<.046*sz[0]:continue
   if np.min(extent)/np.max(extent)<.48:continue
   dist=norm(arms[0]-arms[1]).mean()
   if dist>min(.245*sz[0],.076*sz[0]+span*.63*sz[0]):continue
   rot=angle(B[l,h],B[r,h]);reach=norm(x[l,h,0]-x[r,h,0])
   if not np.isfinite(rot)or rot>np.deg2rad(min(73.,32+span*230))or reach>min(.29,.037+(span+1./fps)*2.58):continue
   # Reject smooth departures; a clipped palm can still be followed by visible fingers.
   left=v[max(0,l-round(.12*fps)):l+1,h];right=v[r:r+1+round(.12*fps),h]
   if min(len(left),len(right))<2 or (left.mean()+right.mean())<1.0:continue
   yield a,b,h,float(extent.mean())
def rigid(video,folder):
 root=Path(folder);d=dict(np.load(root/'carried.npz'));src=d['uv'];fps=float(d['fps']);sz=d['size']
 w,h=dim=np.rint(sz*min(1.,900/max(sz))).astype(int);scale=dim/sz
 strong=np.zeros_like(d['obs']);quality=[];t=time.time()
 cv2.setNumThreads(2);cv2.setRNGSeed(912234)
 cap=cv2.VideoCapture(str(video),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
 last=-1;images={}
 opts=dict(winSize=(19,19),maxLevel=3,criteria=(cv2.TERM_CRITERIA_COUNT|cv2.TERM_CRITERIA_EPS,20,.04),minEigThreshold=2.e-5)
 gamma=np.uint8((np.arange(256)/255.)**.74*255)
 for a,b,side,scale0 in sorted(candidates(d)):
  l=a-1;r=b
  if l>last+min(75,max(40,round(1.*fps))):
   cap.set(1,l);last=l-1
  images={i:im for i,im in images.items()if i>=l}
  for i in range(last+1,r+1):
   if not cap.grab():raise RuntimeError('Unexpected EOF during tracking verification')
   last=i
   if i<l:continue
   ok,g=cap.retrieve();assert ok
   sub=cv2.cvtColor(cv2.resize(g,(w,h),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
   images[i]=cv2.LUT(sub,gamma)
  arms=src[[l,r],side]*scale;radius=scale0*np.mean(scale)
  if l not in images or r not in images:continue
  mask=np.zeros((h,w),np.uint8)
  cv2.fillConvexPoly(mask,cv2.convexHull(np.rint(arms[0]).astype('i')),255)
  mask=cv2.dilate(mask,None,iterations=int(np.clip(radius*.056,2,10)))
  seed=cv2.goodFeaturesToTrack(images[l],126,.009,3.5,mask=mask,blockSize=5)
  if seed is None or len(seed)<8:continue
  at=seed.reshape(-1,2);first=at.copy()
  keep=min(14,max(6,round(len(at)*.12)));complete=True
  normalized=[];angle_peak=0.;latest=None
  for i in range(a,r+1):
   xy,s,e=cv2.calcOpticalFlowPyrLK(images[i-1],images[i],at,None,**opts)
   back,t0,e0=cv2.calcOpticalFlowPyrLK(images[i],images[i-1],xy,None,**opts)
   good=(s.ravel()>0)&(t0.ravel()>0)&(e.ravel()<24.)&(norm(back-at)<1.26)&((xy>1)&(xy<[w-1,h-1])).all(-1)
   if good.sum()<keep:complete=False;break
   at=xy[good];first=first[good]
   A,inside=cv2.estimateAffinePartial2D(first,at,method=cv2.RANSAC,ransacReprojThreshold=max(2.1,.023*radius),maxIters=200,confidence=.993,refineIters=6)
   if A is None or inside.sum()<keep or inside.mean()<.53:complete=False;break
   values=inside[:,0]>0;fit=first[values]
   coverage=norm(np.ptp(fit,axis=0))/radius
   area=cv2.contourArea(cv2.convexHull(fit))/radius**2
   gain=norm(A[:,0]);ang=abs(np.arctan2(A[1,0],A[0,0]));angle_peak=max(angle_peak,ang)
   if coverage<.21 or area<.004 or gain<.69 or gain>1.42 or ang>1.1:complete=False;break
   pose=arms[0]@A[:,:2].T+A[:,2]
   if ((pose>0)&(pose<dim)).all(-1).sum()<4:complete=False;break
   t1=(i-l)/(r-l);interp=(1.-t1)*arms[0]+t1*arms[1]
   distance=norm(pose-interp).mean()/radius
   if distance>.48:complete=False;break
   normalized.append(distance);latest=(int(values.sum()),float(coverage),float(area),float(inside.mean()))
  if not complete:continue
  residual=normalized[-1];peak=max(normalized)
  plausible=residual<.29 and peak<.35
  if r-l>fps*.27:plausible&=(residual<.197 and peak<.26 and latest[0]>=10 and latest[2]>.014)
  if r-l>fps*.63:plausible&=(residual<.147 and peak<.198 and latest[0]>=18 and latest[2]>.03)
  if plausible:strong[a:b,side]=True
  quality.append([int(a),int(b),side,round(residual,3),round(peak,3),*latest,bool(plausible)])
 cap.release()
 np.save(root/'same_motion.npy',strong)
 (root/'same_motion.json').write_text(json.dumps(quality,indent=1))
 print('HAND-LOCAL CONTINUITY',root.name,'positive',strong.sum(0),'trials',len(quality),'time',round(time.time()-t,1),flush=True)
 return strong
if __name__=='__main__':rigid(*sys.argv[1:])