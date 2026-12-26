"""Image-only background correspondences. No engine or camera metadata imports."""
from pathlib import Path
import cv2,numpy as np,time,hashlib,json,sys
cv2.setNumThreads(3)
def digest(p):
 h=hashlib.sha256()
 with Path(p).open('rb')as f:
  for b in iter(lambda:f.read(1024**2),b''):h.update(b)
 return h.hexdigest()
def read(path,width=1920,step=1):
 cap=cv2.VideoCapture(str(path),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3])
 n=int(cap.get(7));fps=cap.get(5)
 assert cap.isOpened() and n>8 and abs(fps-60)<.0001
 result=[]
 for i in range(n):
  if i%step:assert cap.grab();continue
  ok,image=cap.read();assert ok
  y=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
  result.append(cv2.resize(y,(width,width*9//16),interpolation=cv2.INTER_AREA))
 cap.release()
 return result
def stationary(frames):
 z=np.array(frames,dtype=np.uint8)
 med=np.median(z,axis=0).astype(np.uint8)
 stable=((np.abs(z.astype(np.int16)-med)<9).mean(0)>=.8).astype(np.uint8)*255
 stable=cv2.erode(stable,np.ones((11,11),np.uint8))
 return med,stable
def points(im,mask=None):
 sift=cv2.SIFT_create(nfeatures=5200,contrastThreshold=.011,edgeThreshold=14,sigma=1.32)
 kp,des=sift.detectAndCompute(im,mask)
 if not len(kp):return np.empty((0,2)),np.empty((0,128),np.float32)
 uv=np.array([p.pt for p in kp]);des=np.sqrt(des/np.maximum(des.sum(1,keepdims=True),1e-5))
 return uv,des
def match(A,B):
 a,x=A;b,y=B
 if min(len(x),len(y))<6:return np.empty((0,2),int)
 fl=cv2.FlannBasedMatcher(dict(algorithm=1,trees=5),dict(checks=64))
 ab=fl.knnMatch(x,y,k=2)
 ba=fl.knnMatch(y,x,k=2)
 pair=[]
 for m,n in ab:
  if m.distance>.82*n.distance:continue
  u,v=ba[m.trainIdx]
  if u.trainIdx==m.queryIdx and u.distance<.86*v.distance:pair.append((m.queryIdx,m.trainIdx))
 if not pair:return np.empty((0,2),int)
 q=np.array(pair);_,ids=np.unique(np.rint(a[q[:,0]]/3),axis=0,return_index=True)
 return q[ids]
def geom(a,b):
 if len(a)<12:return None,np.zeros(len(a),bool),0
 F,inlier=cv2.findFundamentalMat(b,a,cv2.USAC_MAGSAC,1.65,.999,7000)
 if F is None:return None,np.zeros(len(a),bool),0
 valid=inlier.ravel()>0
 H,m=cv2.findHomography(b[valid],a[valid],cv2.USAC_MAGSAC,3.0,maxIters=1000)if valid.sum()>=6 else (None,None)
 other=int(valid.sum()-m.sum())if m is not None else 0
 return F,valid,other
def scan(aframes,bframes,step=8):
 cv2.setRNGSeed(412)
 im,stable=stationary(bframes)
 back=points(im,stable)
 print('B stable',len(back[0]),round(stable.mean()/255.,2),flush=True)
 samples=[]
 for i in range(0,len(aframes),step):
  pt=points(aframes[i]);q=match(pt,back)
  a=pt[0][q[:,0]];b=back[0][q[:,1]]
  F,ok,other=geom(a,b)
  hull=cv2.contourArea(cv2.convexHull(a[ok].astype('f')))/im.size if ok.sum()>3 else 0
  print(i,len(pt[0]),len(q),ok.sum(),other,round(hull,3),flush=True)
  samples.append(dict(index=i,F=F,uv=a[ok],ids=q[ok,1],other=other,hull=hull,raw=len(q)))
 return back[0],samples
if __name__=='__main__':
 a=read(sys.argv[1]);b=read(sys.argv[2],step=7)
 scan(a,b)

