"""Monocular sleeve tangent likelihoods and a freely moving elbow prior. No per-shot points."""
from fusion import *
from joints import basis
def sample(im,pts):
 xy=pts.astype('f')
 return cv2.remap(im,xy,None,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
def evidence(im,p,rad,dirs):
 # A good silhouette has two continuous side edges and a coherent interior.
 # Integrate over widths as both sleeves and bare arms are possible.
 r=np.linspace(1.18,6.8,14)[None,:,None]*rad
 step=np.arange(-12,13)[:,None,None,None]*.175*rad
 normal=dirs[:,::-1]*[-1,1]
 pts=p+dirs[:,None]*r+normal[:,None]*step
 n,a,b,_=pts.shape
 v=sample(im,pts.reshape(-1,b,2)).reshape(n,a,b,3).astype('f')
 inside=((pts[...,0]>0)&(pts[...,0]<im.shape[1]-1)&(pts[...,1]>0)&(pts[...,1]<im.shape[0]-1))
 # Transition strongest when either of two scale differences agrees.
 diff=norm(v[2:]-v[:-2]);d2=norm(v[4:]-v[:-4])
 valid=inside[4:]&inside[:-4]
 delta=(np.minimum(diff[1:-1]*.55+d2*.45,116)/82.)*valid
 baseline=delta[8:13].mean(0)
 score=np.zeros((a,b),'f')
 for i in range(4,9):
  right=delta[10+i-1:10+i+2].max(0)
  left=delta[10-i-1:10-i+2].max(0)
  weight=1.-.05*abs(i-6)
  score=np.maximum(score,(left+right+.45*np.minimum(left,right)-.68*baseline)*weight)
 # Score consistent boundaries through multiple near-field radii.
 return np.mean(score*np.linspace(1.35,.65,b),1)
def prior(t,basis0,h,dirs):
 # OpenCV coordinates. A viewing plane through wrist and elbow determines projected azimuth.
 src=t[:,:,0];rays=unit(src[:,h])
 armBase=np.array([-.27 if h==0 else .27,.29,.185])
 shoulder=np.array([-.185 if h==0 else .185,.252,-.066])
 n=len(src);count=len(dirs)
 a=np.r_[np.linspace(-4.,-1.,6),np.linspace(-.94,.3,14)]
 score=np.empty((n,count));vectors=np.empty((n,count,3))
 palm=-basis0[:,h,:,1]
 for i in range(0,n,240):
  span=slice(i,i+240)
  ray=rays[span,None,None]
  transverse=np.pad(dirs,((0,0),(0,1)))[None,:,None]
  v=unit(transverse+a[None,None,:,None]*ray)
  elbow=src[span,h,None,None]+v*.26
  bend=(v*palm[span,None,None]).sum(-1)
  value=-np.sum(((elbow-armBase)/[.18,.13,.17])**2,-1)*.37-((norm(shoulder-elbow)-.30)/.115)**2*.33
  value-=np.maximum(0,.83-bend)**2*2.55
  value-=np.maximum(elbow[...,2]-.32,0.)*3.
  value-=np.maximum(.06-elbow[...,1],0.)*3.
  value-=np.maximum(.43-bend,0.)**2*4.25
  j=np.argmax(value,2)
  vectors[span]=np.take_along_axis(v,j[...,None,None],axis=2)[:,:,0]
  score[span]=value.max(2)
 return score,vectors
def find_ray(t,valid,labels,video,focal,W,H,step=2):
 n=len(t);values=np.zeros((n,2,len(labels)))
 cap=cv2.VideoCapture(str(video));cv2.setNumThreads(2)
 factor=min(1,480/W)
 levels=np.rint([W*factor,H*factor]).astype(int)
 # Evaluate rays in full-resolution time, edges only at stride for efficiency.
 for i in range(n):
  if not cap.grab():raise RuntimeError('short input')
  if i%step:continue
  ok,img=cap.retrieve()
  if not ok:continue
  low=cv2.resize(img,tuple(levels),interpolation=cv2.INTER_AREA)
  for h in [0,1]:
   if not valid[i,h]:continue
   wrist=t[i,h,0];p=(wrist[:2]*focal/max(.05,wrist[2])+np.array([W,H])*.5)*factor
   if ((p<-35)|(p>levels+35)).any():continue
   rad=np.clip(.035*focal/max(.05,wrist[2])*factor,5,42)
   values[i,h]=evidence(low,p,rad,labels)
 cap.release()
 for i in range(1,n,step):
  if step==2:values[i]=(values[i-1]+values[min(i+1,n-1)])*.5
 return values
def compute(video,dest):
 dest=Path(dest);a=dict(np.load(dest/'fusion.npz'));t=a['xyz'].copy();valid=a['valid'];fps=float(a['fps']);n=len(t);cuts=a['cuts']
 invalid=np.array([[[-.15,.23,.3]],[[.15,.23,.3]]])
 t=np.where(valid[...,None,None],t,invalid);b=basis(t)
 az=np.linspace(0,2*np.pi,56,endpoint=False)
 dirs=np.stack([np.sin(az),np.cos(az)],1)
 cache=dest/'edges.npz'
 import hashlib
 state=hashlib.sha256(json.loads(str(a['config']))['sha'].encode())
 for arr in (a['valid'],a['xyz'],a['uv']):state.update(np.ascontiguousarray(arr).tobytes())
 key=state.hexdigest()
 if cache.exists() and str(np.load(cache)['id'])==key:
  ev=np.load(cache)['ev']
 else:
  ev=find_ray(t,valid,dirs,video,float(a['focal']),*a['size'])
  np.savez(cache,ev=ev,id=key)
 refined=np.zeros((n,2,3));direct=refined.copy();strength=np.zeros((n,2))
 for h in (0,1):
  scores,vecs=prior(t,b,h,dirs)
  q=ev[:,h];q-=np.median(q,1)[:,None]
  j=np.argmax(scores,1);direct[:,h]=vecs[np.arange(n),j]
  for i,z in intervals(valid[:,h],cuts):
   online=scores[i:z]+gaussian_filter1d(q[i:z],max(fps*.022,.45),axis=0)*2.1
   # Penalize changing the elbow direction abruptly, not changing the camera azimuth.
   picks=np.empty((z-i,56),np.int16)
   cost=-online[0];prev=vecs[i]
   for k in range(i+1,z):
    change=np.maximum(0.,1.-vecs[k]@prev.T)
    smooth=cost[None]+np.minimum(8.,(fps/30.)**2*change*17)
    picks[k-i]=np.argmin(smooth,axis=1);cost=smooth.min(1)-online[k-i]
    prev=vecs[k]
   best=int(cost.argmin())
   for k in range(z-1,i-1,-1):
    refined[k,h]=vecs[k,best];strength[k,h]=q[k,best]
    if k>i:best=int(picks[k-i,best])
   agreement=np.sum(direct[i:z,h]*refined[i:z,h],-1)
   backup=np.clip(.08+.78*(1.-agreement),.08,.62)[:,None]
   observed=unit(refined[i:z,h]*(1.-backup)+direct[i:z,h]*backup)
   refined[i:z,h]=unit(gaussian_filter1d(observed,max(.5,fps*.048),axis=0,mode='nearest'))
 np.savez(dest/'forearm.npz',towardElbow=refined,priority=direct,evidence=strength)
 print('SLEEVES',len(t),'strength',np.percentile(strength[valid],[5,50,95]) if valid.any() else 'no hands')
if __name__=='__main__':compute(sys.argv[1],sys.argv[2])