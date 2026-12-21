import numpy as np,cv2
from pathlib import Path
from scipy.interpolate import PchipInterpolator
L=Path(__file__).resolve().parents[1];D=L/'Build'
sen=np.load(D/'source.npy',mmap_mode='r')
N=len(sen);offset=np.array([280.,180.])
def extract(im):
 x=im.astype('f')
 b,g,r=cv2.split(cv2.GaussianBlur(x,(5,5),1.05))
 mask=(g>94)&(g-b>7.55)&(r-g<4)
 gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
 return gray,np.uint8(mask)*255
gray,mask=map(np.stack,zip(*[extract(k) for k in sen]))
def base(i):
 # Stable parts of the tabletop give a camera correction independent from hands.
 roi=np.zeros_like(gray[i]);roi[:134,:115]=255;roi[:117,602:]=255;roi[187:358,615:]=255;roi[317:505,:90]=255
 p=cv2.goodFeaturesToTrack(gray[i],180,.015,6,mask=roi)
 return p
def pairs(a,b,p,win=21):
 q,ok,err=cv2.calcOpticalFlowPyrLK(gray[a],gray[b],p,None,winSize=(win,win),maxLevel=3,minEigThreshold=.00004,criteria=(cv2.TERM_CRITERIA_COUNT|cv2.TERM_CRITERIA_EPS,16,.01))
 w,ok2,_=cv2.calcOpticalFlowPyrLK(gray[b],gray[a],q,None,winSize=(win,win),maxLevel=3,minEigThreshold=.00004,criteria=(cv2.TERM_CRITERIA_COUNT|cv2.TERM_CRITERIA_EPS,16,.01))
 test=(ok.ravel()==1)&(ok2.ravel()==1)&(np.linalg.norm(p[:,0,:]-w[:,0,:],axis=-1)<.88)&(err[:,0]<14.)
 return p[test,0],q[test,0]
P=base(66)
cameras=[]
for i in range(N):
 p,q=pairs(66,i,P)
 m,_=cv2.estimateAffinePartial2D(p+offset,q+offset,ransacReprojThreshold=2.)
 cameras.append(np.vstack((m,[0,0,1])))
cameras=np.stack(cameras);np.save(D/'cameras.npy',cameras)
# A right angle, B lower corner, C top corner.
ref=np.array([[611.,576.],[833.,606.],[646.,368.]])
def trans(mat,X):
 v=X@mat[:2,:2].T+mat[:2,2]
 return v
def flow(i,j,triangle):
 zone=np.zeros_like(mask[i]);cv2.fillConvexPoly(zone,(triangle-offset).astype('i'),255)
 good=cv2.erode(mask[i]&zone,np.ones((12,12),np.uint8))
 pts=cv2.goodFeaturesToTrack(gray[i],210,.002,5,mask=good,blockSize=4)
 if pts is None: return np.eye(3),0
 a,b=pairs(i,j,pts,13)
 k=cv2.erode(mask[j],np.ones((7,7),np.uint8))
 keep=(b[:,0]>0)&(b[:,1]>0)&(b[:,0]<k.shape[1]-1)&(b[:,1]<k.shape[0]-1)
 keep[keep]&=k[b[keep,1].round().astype(int),b[keep,0].round().astype(int)]>0
 a=a[keep];b=b[keep]
 if len(b)<6:return np.eye(3),0
 m,ok=cv2.estimateAffine2D(a+offset,b+offset,ransacReprojThreshold=1.2)
 if m is None:return np.eye(3),0
 return np.vstack((m,[0,0,1])),ok.sum()
track=np.zeros((N,3,2));track[66]=ref;ns=np.zeros(N)
for step in [-1,1]:
 for i in range(66+step,N if step==1 else -1,step):
  f,n=flow(i-step,i,track[i-step])
  ns[i]=n
  if not n or i<70:f=cameras[i]@np.linalg.inv(cameras[i-step])
  track[i]=trans(f,track[i-step])
np.savez(D/'follow.npz',mask=mask,track=track,ns=ns,cameras=cameras)
for i in [0,28,66,78,85,91,97,103,110,115,120,125,131,135,142,150,155,160,164,168,171,174,177,180]:
 print(i+422,ns[i],(trans(cameras[i],np.array([640,480]))-[640,480]).round(1),track[i].round(1).tolist())
def sheet(arr,maskmode=False,name='guide',numbers=(0,34,66,81,94,104,114,122,132,140,149,155,162,167,172,180)):
 shots=[]
 for num in numbers:
  x=sen[num].copy()
  if maskmode:x[:,:,2][mask[num]>0]=220
  pts=(arr[num]-offset).round().astype('i')
  cv2.polylines(x,[pts],True,(243,233,11),1,cv2.LINE_AA)
  cv2.putText(x,str(num+422),(163,145),0,.65,(30,70,200),2)
  shots.append(cv2.resize(x[89:483,149:618],(344,289),interpolation=cv2.INTER_AREA))
 cv2.imwrite(str(L/'Review'/(name+'.jpg')),np.vstack([np.hstack(shots[i:i+4]) for i in range(0,len(shots),4)]),[1,94])
sheet(track,True)
