"""Offline two-way estimator. OpenPose order, L then R. Does not use training or reference tracks."""
from pathlib import Path
import numpy as np,sys,math,json,cv2
from scipy.ndimage import gaussian_filter1d,median_filter,maximum_filter1d
from scipy.interpolate import PchipInterpolator
from scipy.sparse import diags
from scipy.sparse.linalg import spsolve
from stages import R
norm=lambda x:np.linalg.norm(x,axis=-1)
def unit(x):return x/norm(x).clip(1.e-8)[...,None]
def runs(a):
 p=np.diff(np.r_[0,np.int32(a),0])
 return list(zip(np.where(p==1)[0],np.where(p==-1)[0]))
def intervals(valid,cuts):
 out=[]
 for b,e in runs(valid):
  edges=[b,*list(np.flatnonzero(cuts[b+1:e])+b+1),e]
  out.extend(zip(edges,edges[1:]))
 return out
def boundaries(video,n):
 # Real hard cuts reset motion and interpolation. Large appearance change plus histogram evidence.
 v=cv2.VideoCapture(str(video));cuts=np.zeros(n,bool);prev=None;cv2.setNumThreads(2)
 for i in range(n):
  ok,im=v.read()
  if not ok:raise RuntimeError('Decode stopped before detector')
  a=cv2.resize(im,(80,48),interpolation=cv2.INTER_AREA)
  hsv=cv2.cvtColor(a,cv2.COLOR_BGR2HSV)
  h=cv2.calcHist([hsv],[0,1,2],None,[12,4,5],[0,180,0,256,0,256])
  if prev is not None:
   delta=float(cv2.absdiff(a,prev).mean())
   cuts[i]=delta>35 and (cv2.compareHist(h,old,cv2.HISTCMP_BHATTACHARYYA)>.63 or delta>87)
  prev,old=a,h
 v.release();return cuts
def path_indices(d,cuts):
 # Directed path for each anatomical side. Competing duplicate tracks never averaged together.
 n=int(d['n']);fps=float(d['fps']);w=float(d['size'][0]);result=np.full((n,2),-1,int)
 for side in range(2):
  rows=[[] for _ in range(n)]
  for k in np.flatnonzero((d['side']==side)&(d['measured']>0)&(d['score']>.042)&(d['xyz'][:,0,2]>.04)):
   rows[int(d['frame'][k])].append(int(k))
  exists=np.asarray([bool(x) for x in rows])
  for b,e in intervals(exists,cuts):
   if all(len(x)==1 for x in rows[b:e]):
    result[b:e,side]=[q[0] for q in rows[b:e]];continue
   costs=None;trace=[]
   for i in range(b,e):
    idx=rows[i];q=d['uv'][idx];score=-np.log(np.maximum(.01,d['score'][idx]))
    u=np.mean(q[:,[0,5,9,13,17]],1)/w
    if costs is not None:
     speed=norm(u[:,None]-prev[None])*fps
     transition=np.minimum(5.,speed*.52)+.15*(d['track'][idx,None]!=last[None])
     full=costs[None]+transition
     score+=full.min(1)
     trace.append(full.argmin(1))
    prev=u;last=d['track'][idx];costs=score
   k=int(np.argmin(costs))
   for i in range(e-1,b-1,-1):
    result[i,side]=rows[i][k]
    if i>b:k=int(trace[i-b-1][k])
 return result
def observation(d,cuts):
 ix=path_indices(d,cuts);ok=ix>=0
 def take(k):
  a=d[k];out=np.zeros((*ok.shape,*a.shape[1:]))
  out[ok]=a[ix[ok]]
  return out
 t=take('xyz');u=take('uv')
 center=t[:,:,[0,5,9,13,17]].mean(2)
 stress=norm(center[2:]+center[:-2]-2*center[1:-1])
 stress*=ok[2:]&ok[:-2]&ok[1:-1]&~(cuts[1:-1]|cuts[2:])[:,None]
 scores=take('score').clip(.025,1)**2*ok
 scores[1:-1]/=(1.+(stress/.044)**2)
 return t,u,scores,take('fingers'),take('touch'),ok
def smooth(x,w,scale):
 # Curvature penalty anchored at uncut, real observations.
 n=len(x)
 if n<3:return x
 a=x.reshape(n,-1)
 dd=diags([np.ones(n-2),-2*np.ones(n-2),np.ones(n-2)],[0,1,2],shape=(n-2,n),format='csr')
 cost=scale*(dd.T@dd)
 y=a
 for j in range(2):
  trust=w
  if j:
   r=np.sqrt(np.mean((y-a)**2,axis=-1));trust=w/np.sqrt(1+(r/(np.median(r)*4+1.e-5))**2)
  y=spsolve((diags(trust+.0002)+cost).tocsc(),(trust[:,None]+.0002)*a)
 return np.asarray(y).reshape(x.shape)
def project(x,f,sz):return x[...,:2]/x[...,2:].clip(1.e-6)*f+sz/2
def fuse(video,dest,mode='both'):
 dest=Path(dest)
 A=dict(np.load(dest/'ahead.npz'));B=dict(np.load(dest/'return.npz'))
 assert json.loads(str(A['config']))['sha']==json.loads(str(B['config']))['sha']
 assert A['n']==B['n'] and np.all(A['size']==B['size']) and abs(A['focal']-B['focal'])<.1
 n=int(A['n']);fps=float(A['fps']);W,H=A['size'];sz=A['size'];focal=float(A['focal'])
 cutpath=dest/'cuts.npz';key=json.loads(str(A['config']))['sha']
 if cutpath.exists() and str(np.load(cutpath)['key'])==key:cuts=np.load(cutpath)['cuts']
 else:
  cuts=boundaries(video,n);np.savez(cutpath,cuts=cuts,key=key)
 T,U,S,F,C,M=observation(A,cuts)
 V,Y,K,G,D,N=observation(B,cuts)
 both=M&N
 dw=norm(T[:,:,0]-V[:,:,0]);ds=norm((T-T[:,:,:1])-(V-V[:,:,:1]))
 du=norm(Y-U).mean(2)/W
 worst=ds[:,:,4::4].max(-1)
 # Independent image coordinate and 3D checks. A low-score duplicate should not pull a hand across the screen.
 reject=(du>.085)|(dw>.14)
 # Reverse is a witness for occlusion recovery, not a second vote of equal strength.
 # Camera-space temporal refiner has a directional training prior.
 highstress=(S<.4)&(K>S*1.8)
 reverseBackup=np.where(highstress,.64,.025)
 Kblend=np.where(M,reverseBackup*K,K)
 decision=S>=Kblend
 S[both&reject&~decision]=0;Kblend[both&reject&decision]=0
 tot=(S+Kblend).clip(1.e-8);u=S/tot;v=Kblend/tot
 def blend(a,b):
  x=(...,)+(None,)*(a.ndim-2);return a*u[x]+b*v[x]
 t=blend(T,V);uv=blend(U,Y);finger=blend(F,G);touch=blend(C,D)
 obs=M|N
 score=np.sqrt(S*u+K*v)
 uncertainty=(.40*np.clip(worst/.037,0,1)+.36*np.clip(dw/.07,0,1)+.24*np.clip(du/.028,0,1))*both
 uncertainty[~both&obs]=.63
 uncertainty[~obs]=1.
 risk=np.maximum(uncertainty,np.clip((.82-score)*1.7,0,1))
 # Reject duplicate anatomy from two contradictory left/right detections, retain plausible crossed palms.
 duplicate=(norm(t[:,0]-t[:,1]).mean(1)<.024)&obs.all(1)
 for i in np.where(duplicate)[0]:
  s=int(np.argmin(score[i]));obs[i,s]=False;risk[i,s]=1.
 valid=obs.copy()
 for h in range(2):
  for i,j in runs(~obs[:,h]):
   if i==0 or j>=n or j-i>max(1,round(.19*fps)) or cuts[i:j+1].any():continue
   dist=norm(t[i-1,h,0]-t[j,h,0]);delta=norm(uv[i-1,h,0]-uv[j,h,0])/W
   if dist>.045+2.5*(j-i+1)/fps or delta>.035+1.2*(j-i+1)/fps:continue
   valid[i:j,h]=True
   # Interpolate in the same hand only. Neither this nor a refiner gap counts as a detection.
   alpha=np.linspace(0,1,j-i+2)[1:-1]
   for a in (t,uv):
    a[i:j,h]=a[i-1,h]+alpha[:,None,None]*(a[j,h]-a[i-1,h])
   score[i:j,h]=.1
  for b,e in intervals(valid[:,h],cuts):
   sub=np.s_[b:e,h];x=t[sub];p=x[:,0];local=x-p[:,None]
   w=(1.-risk[sub]*.62)*np.clip(score[sub]*1.2,.06,1.)
   strength=np.clip((fps/30.)**4,.045,40)
   t[sub]=smooth(local,w,.25*strength)+smooth(p,w,.26*strength)[:,None]
   uv[sub]=smooth(uv[sub],w,.20*strength)
   if e-b>2:
    touch[sub]=gaussian_filter1d(touch[sub],.7*fps/30,axis=0,mode='nearest')
    finger[sub]=gaussian_filter1d(finger[sub],.7*fps/30,axis=0,mode='nearest')
 t[~valid]=np.nan;uv[~valid]=np.nan;finger[~obs]=np.nan;touch[~obs]=np.nan
 flags=M.astype(int)+2*N.astype(int)
 out=dict(xyz=t,uv=uv,obs=obs,valid=valid,score=score,fingers=finger,touch=touch,
          risk=risk,source=flags,cuts=cuts,disagreement=worst*both,depthDisagree=dw*both,
          **{k:A[k] for k in ('fps','n','size','focal','config')})
 np.savez(dest/'fusion.npz',**out)
 print('FUSION',n,'observed',obs.sum(0),'filled',(valid&~obs).sum(0),'unresolved',(~valid).sum(0),'cuts',cuts.sum(),'flagged',((risk>=.5)&obs).sum(0))
 return out
if __name__=='__main__':fuse(sys.argv[1],sys.argv[2])