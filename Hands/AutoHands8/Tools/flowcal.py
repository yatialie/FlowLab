"""Robust focal hypotheses from multiple frame pairs on a moving camera.
 K centered. Approximate an essential matrix by the two-equal-singular-values constraint.
 Weight well-spaced, non-planar, non-degenerate frame pairs with independent background support.
"""
import cv2,numpy as np,sys,math,json,time
from pathlib import Path
def votes(path):
 cv2.setNumThreads(3);cv2.setRNGSeed(1234)
 v=cv2.VideoCapture(str(path));n=int(v.get(7));fps=v.get(5)
 w=848;h=int(round(w*v.get(4)/v.get(3)));center=np.array([w,h])*.5
 points=[];matches=[];a0=[];features=[];sift=cv2.SIFT_create(nfeatures=950,contrastThreshold=.018)
 matcher=cv2.BFMatcher()
 grid=np.linspace(33.,141.,217);fs=.5/np.tan(np.deg2rad(grid/2));K=np.tile(np.eye(3),(len(grid),1,1));K[:,0,0]=K[:,1,1]=fs
 frames=np.unique(np.round(np.linspace(0,n-1,min(n,72))).astype(int))
 for i in frames:
  v.set(1,int(i));ok,x=v.read()
  if not ok:continue
  a=cv2.resize(cv2.cvtColor(x,cv2.COLOR_BGR2GRAY),(w,h),interpolation=cv2.INTER_AREA)
  a=cv2.createCLAHE(2,(8,8)).apply(a)
  xy=cv2.goodFeaturesToTrack(a,maxCorners=720,qualityLevel=.0007,minDistance=12,blockSize=4)
  features.append((a,xy))
 v.release()
 for i,(a,p) in enumerate(features):
  if p is None or len(p)<25:continue
  for j in (i+1,i+3,i+7,i+21):
   if j>=len(features):continue
   b=features[j][0]
   opts=dict(winSize=(25,25),maxLevel=4,criteria=(cv2.TERM_CRITERIA_COUNT|cv2.TERM_CRITERIA_EPS,28,.01))
   f,fs1,fe=cv2.calcOpticalFlowPyrLK(a,b,p,None,**opts)
   back,bs,be=cv2.calcOpticalFlowPyrLK(b,a,f,None,**opts)
   ok=(fs1>0)&(bs>0)&(fe<14)&(np.linalg.norm(back-p,axis=2)<.9)
   x=p[ok];y=f[ok]
   if len(x)<25:continue
   F,mask=cv2.findFundamentalMat(x,y,cv2.USAC_MAGSAC,.77,.999,4000)
   if F is None or mask.sum()<29:continue
   x=x[mask.ravel()>0];y=y[mask.ravel()>0]
   shift=np.percentile(np.linalg.norm(x-y,axis=1),70)/w
   if shift<.022:continue
   cov=cv2.contourArea(cv2.convexHull(x))/(w*h)
   if cov<.045:continue
   H,ids=cv2.findHomography(x,y,cv2.USAC_MAGSAC,1.35)
   if H is None:continue
   plane=cv2.perspectiveTransform(x[:,None],H)[:,0]
   residual=np.linalg.norm(plane-y,axis=1)
   off=int((residual>2.0).sum())
   # Force a nondegenerate distribution, including background, not just a moving toy.
   R=np.array([[w,0,center[0]],[0,w,center[1]],[0,0,1]])
   Fc=R.T@F@R
   s=np.linalg.svd(K@Fc@K,compute_uv=False)
   cost=np.log(s[:,0]/np.maximum(1e-15,s[:,1]))
   best=int(np.argmin(cost))
   if best in (0,len(cost)-1) or cost[best]>.08:continue
   slope=np.mean(cost[[min(best+22,len(cost)-1),max(best-22,0)]])-cost[best]
   if slope<.002:continue
   weight=np.clip(off/20,.08,1)*np.clip(slope/.04,.1,1)*np.clip(shift/.09,.1,1)*np.clip(cov/.25,.1,1)*np.clip(.012/(.002+cost[best]),.05,1)
   matches.append([i,j,float(grid[best]),float(weight),len(x),off,round(cov,3),round(shift,4),round(cost[best],5),round(slope,4)])
 return matches
def decide(votes,prior):
 if not votes:return dict(fov=prior,mode='image_only',votes=0)
 m=np.array(votes);w=m[:,3];angle=m[:,2]
 # Robust kernel estimate with a broad learned-camera prior.
 x=np.linspace(24,146,489);k=np.exp(-.5*((angle[:,None]-x)/4.5)**2)
 p=np.exp(-.5*((x-prior)/13.)**2)
 y=(w@k)*p;use=int(np.argmax(y))
 mu=x[use];n_eff=(w*k[:,use]).sum()
 strength=np.clip(n_eff/2.8,0,.9)*np.clip(n_eff/(.24*w.sum()+.1),0,1)
 angle=mu*strength+prior*(1-strength)
 return dict(fov=float(angle),mode='robust_two_view',centre=float(mu),prior=float(prior),votes=len(w),support=float(n_eff),weight=float(strength),allVotes=votes)
def fit(path,dest):
 dest=Path(dest);p=json.loads((dest/'lens.json').read_text())
 t=time.perf_counter();m=votes(path);q=decide(m,p['fov'])
 print(path,{k:v for k,v in q.items() if k!='allVotes'},'sec',round(time.perf_counter()-t,2))
 if m:
  x=np.array(m)
  print('angle / weight',np.histogram(x[:,2],bins=np.linspace(30,150,25),weights=x[:,3])[0].round(2))
 (dest/'angleLK.json').write_text(json.dumps(q))
 return q
if __name__=='__main__':
 for i in range(1,len(sys.argv),2):fit(sys.argv[i],sys.argv[i+1])