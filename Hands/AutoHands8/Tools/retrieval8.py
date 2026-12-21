"""Local hand re-localization from geometric feature support inside the same continuous shot.
No image or trajectory is ever taken from another video. A match remains a rigid pose hypothesis.
"""
import cv2,numpy as np,sys,time,json
from pathlib import Path
from fusion import norm,intervals,runs
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d
from record import sha
def collect(src,root,rate=8):
 root=Path(root);d=dict(np.load(root/'carried.npz'));n=len(d['valid']);fps=float(d['fps']);skip=max(1,round(fps/rate))
 size=d['size'];ratio=min(1.,926/max(size))
 hw=np.rint(size*ratio).astype(int);scale=hw/size
 ids=np.arange(0,n,skip);code=np.cumsum(d['cuts'])
 cv2.setNumThreads(2);cv2.setRNGSeed(51986)
 detect=cv2.SIFT_create(nfeatures=1700,nOctaveLayers=3,contrastThreshold=.014,edgeThreshold=16,sigma=1.35)
 use=cv2.createCLAHE(2.,(10,7))
 v=cv2.VideoCapture(str(src),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3]);t=time.time()
 index=[];points=[];features=[];aff=[];offsets=[];label=[];total=0
 lut=np.uint8(255*(np.arange(256)/255.)**.62)
 for i in range(n):
  if not v.grab():raise RuntimeError(i)
  if i%skip:continue
  ok,im=v.retrieve();assert ok
  x=cv2.cvtColor(cv2.resize(im,tuple(hw),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
  if x.mean()<90:x=cv2.LUT(x,lut)
  x=use.apply(x)
  kp,desc=detect.detectAndCompute(x,None)
  if not len(kp):continue
  pts=np.array([r.pt for r in kp],dtype='f')/scale;extra=np.array([[r.angle,r.size]for r in kp],dtype='f')
  uv=d['uv'][i];tag=np.zeros(len(kp),np.int8)-1
  for s in (0,1):
   if not d['obs'][i,s] or d['abrupt'][i,s] or d['score'][i,s]<.20:continue
   good=d['obs'][max(i-round(.13*fps),0):i+round(.13*fps)+1,s]
   if good.mean()<.65:continue
   y=uv[s]*scale
   width=norm(np.ptp(y,axis=0))
   if width<44:continue
   mask=np.zeros_like(x)
   # Use the glove and skin surface. Screen-fixed HUD and the rest of the arm are deliberately excluded.
   cv2.fillConvexPoly(mask,cv2.convexHull(np.round(y).astype('i')),1)
   brush=max(2,int(min(12,width*.089)))
   mask=cv2.dilate(mask,None,iterations=brush)
   near=np.where(mask[np.minimum((pts[:,1]*scale[1]).astype('i'),hw[1]-1),np.minimum((pts[:,0]*scale[0]).astype('i'),hw[0]-1)]>0)[0]
   tag[near]=s
  idx=np.arange(len(pts))
  points.append(pts.astype('f'));features.append(desc.astype('u1'));aff.append(extra)
  label.append(tag);index.append(i);offsets.append(total);total+=len(kp)
  if len(index)%190==0:print('KEYS',i,n,total,'elapsed',round(time.time()-t,1),flush=True)
 v.release()
 offsets.append(total)
 if not points:return
 np.savez(root/'sift.npz',time=index,offsets=offsets,pts=np.vstack(points),feat=np.vstack(features),sift=np.vstack(aff),label=np.concatenate(label),step=skip)
 print('INDEX',len(index),total,round(time.time()-t,1),flush=True)
def match(root):
 root=Path(root);d=dict(np.load(root/'carried.npz'));s=np.load(root/'sift.npz')
 f=s['feat'];pt=s['pts'];lab=s['label'];off=s['offsets'];tm=s['time'];step=int(s['step'])
 fps=float(d['fps']);cuts=np.cumsum(d['cuts']);w,h=d['size'];n=len(d['obs']);palm=np.array([0,5,9,13,17])
 out=[];start=time.time();cv2.setNumThreads(2);cv2.setRNGSeed(7229)
 def feature(x):
  a=x.astype('f')
  return np.sqrt(a/np.maximum(a.sum(1,keepdims=True),1.))
 for shot in np.unique(cuts):
  use=np.where(cuts[tm]==shot)[0]
  if len(use)<5:continue
  # Index at most ~32 seconds per block with a matching context on either side.
  block=max(20,round(fps*26/step))
  for k in range(0,len(use),block):
   targets=use[k:k+block];context=use[max(0,k-block):k+block*2]
   lookup=[];target=[]
   for i in context:
    l,r=off[i:i+2];ids=np.flatnonzero(lab[l:r]>=0)+l
    if len(ids)<5:continue
    lookup.extend(ids.tolist());target.extend((tm[i]*2+lab[ids].astype('i')).tolist())
   if len(lookup)<30:continue
   src=np.array(lookup);target=np.array(target);db=feature(f[src])
   search=cv2.flann_Index(db,dict(algorithm=1,trees=4))
   for j in targets:
    frame=int(tm[j]);l,r=off[j:j+2]
    if d['valid'][frame].all() or r-l<15:continue
    # Exclude the upper margin unless a hand was previously seen in that region.
    test=np.arange(l,r)
    ind,ds=search.knnSearch(feature(f[test]),6,params={'checks':38})
    pairs=np.nonzero(ds<.16)
    query=test[pairs[0]];ref=src[ind[pairs]];key=target[ind[pairs]]
    if not len(query):continue
    a,cnt=np.unique(key,return_counts=True)
    # Restrict rigid transfers to continuous motion and sufficient geometric support.
    for label in a[cnt>=6][np.argsort(-cnt[cnt>=6])[:13]]:
     idx=int(label//2);side=int(label%2)
     if d['valid'][frame,side] or abs(frame-idx)<step or abs(frame-idx)>fps*10.:continue
     sel=key==label
     qxy=pt[query[sel]];pxy=pt[ref[sel]]
     if np.unique(pxy,axis=0).shape[0]<5:continue
     anchor=d['uv'][idx,side];size=norm(np.ptp(anchor,axis=0))
     A,inlier=cv2.estimateAffinePartial2D(pxy,qxy,method=cv2.RANSAC,ransacReprojThreshold=max(3.,.022*size),maxIters=145,confidence=.99,refineIters=5)
     if A is None:continue
     inlier=inlier.ravel()>0
     if inlier.sum()<5:continue
     left=pxy[inlier];dist=norm(left@A[:,:2].T+A[:,2]-qxy[inlier])
     extent=norm(np.ptp(left,axis=0))/size;area=cv2.contourArea(cv2.convexHull(left))/(size*size)
     unique=len(np.unique(np.rint(left/3.),axis=0))
     if unique<5 or extent<.18 or area<.003:continue
     angle=np.arctan2(A[1,0],A[0,0]);gain=norm(A[:,0])
     if not .64<gain<1.53 or abs(angle)>1.34:continue
     u=anchor@A[:,:2].T+A[:,2]
     if ((u>=0)&(u<d['size'])).all(-1).sum()<6:continue
     if d['valid'][frame,1-side] and norm(u-d['uv'][frame,1-side]).mean()<.38*size:continue
     move=norm(u[palm].mean(0)-anchor[palm].mean(0))
     # Reject matching a screen overlay or an entirely unchanged background patch.
     if move<1.5 and abs(angle)<.02 and abs(gain-1)<.015:continue
     support=min(42,unique)*min(1.,extent/.4)*min(1.,area/.03)*inlier.mean()/(1+np.median(dist)/5.+abs(frame-idx)/fps*.16)
     out.append([frame,side,idx,float(support),unique,float(inlier.mean()),float(extent),float(area),float(gain),float(angle),float(A[0,2]),float(A[1,2])])
   print('matched',len(out),len(targets),round(time.time()-start,1),flush=True)
 (root/'hypotheses.json').write_text(json.dumps(out))
 print('HYPOTHESES',len(out),'frames',len(set((x[0],x[1])for x in out)),'strong',len(set((x[0],x[1])for x in out if x[3]>4)),flush=True)
if __name__=='__main__':
 src=Path(sys.argv[1]);folder=Path(sys.argv[2])
 if not (folder/'sift.npz').exists():collect(src,folder)
 if (folder/'sift.npz').exists():match(folder)