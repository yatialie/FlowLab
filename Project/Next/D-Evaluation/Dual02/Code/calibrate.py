"""Estimate B←A using only independently detected marker corners and printed board dimensions.
No animation or UE pose provided to estimate(). Units cm, X right, Y down, Z away from front.
"""
from pathlib import Path
import numpy as np, cv2, json, hashlib, time, re
from scipy.spatial.transform import Rotation as R
from scipy.optimize import least_squares
root=Path(__file__).resolve().parents[5]
render=root/'Hands/LensLab_Dual02/Render'
D=root/'Deliveries/NightShift-Dual02'
width=3840
f=.5*width/np.tan(np.radians(55))
K0=np.array([[f,0,1919.5],[0,f,1079.5],[0,0,1.]])
cv2.setNumThreads(3)
dictionary=cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
param=cv2.aruco.DetectorParameters()
param.cornerRefinementMethod=cv2.aruco.CORNER_REFINE_SUBPIX
param.minMarkerPerimeterRate=.012
det=cv2.aruco.ArucoDetector(dictionary,param)
def detect(path):
 gray=cv2.imread(str(path),0)
 assert gray.shape==(2160,3840)
 corners,ids,_=det.detectMarkers(gray)
 obj=[];im=[];seen=set()
 if ids is not None:
  for idx,q in zip(ids.ravel(),corners):
   if idx>=24 or idx in seen:continue
   seen.add(idx)
   sign=1 if idx<12 else -1
   for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]:
    obj.append([sign*((idx%4-1.5)*6+x*2.25),((idx%12)//4-1)*6+y*2.25,-sign*.2])
   im.extend(q[0])
 return np.array(obj,float),np.array(im,float)
def intrinsic(ds):
 # Pinhole, square pixels and zero distortion. Estimate focal length and principal point only.
 obj=[(x-[0,0,x[0,2]]).astype('f')for x,u in ds]
 pts=[u.astype('f')for x,u in ds]
 return cv2.calibrateCamera(obj,pts,(3840,2160),None,None,flags=cv2.CALIB_FIX_ASPECT_RATIO|cv2.CALIB_ZERO_TANGENT_DIST|cv2.CALIB_FIX_K1|cv2.CALIB_FIX_K2|cv2.CALIB_FIX_K3)[1]
def pnp(pts,K):
 ok,r,t=cv2.solvePnP(*pts,K,None)
 assert ok and t[2,0]>0
 return np.r_[r.ravel(),t.ravel()]
def mat(p):return R.from_rotvec(p[:3]).as_matrix()
def apply(x,p):return x@mat(p).T+p[3:]
def err(X,uv,K):
 z=X@K.T
 return (z[:,:2]/z[:,2:]-uv).ravel()
def estimate(pairs,ka,kb):
 aa=[pnp(a,ka) for a,b in pairs]
 bb=[pnp(b,kb) for a,b in pairs]
 rr=np.stack([mat(b)@mat(a).T for a,b in zip(aa,bb)])
 t=np.median([b[3:]-r@a[3:] for a,b,r in zip(aa,bb,rr)],axis=0)
 init=np.r_[R.from_matrix(rr).mean().as_rotvec(),t,np.array(aa).ravel()]
 def residual(p):
  out=[]
  for m,((x,u),(y,v)) in zip(p[6:].reshape(-1,6),pairs):
   out.extend((err(apply(x,m),u,ka),err(apply(apply(y,m),p[:6]),v,kb)))
  return np.concatenate(out)
 sol=least_squares(residual,init,method='lm',ftol=1e-9,max_nfev=2500)
 assert sol.success
 return sol.x[:6],float(np.mean(np.square(sol.fun.reshape(-1,2)).sum(1))**.5)
def check(p,pairs,ka,kb):
 # Test each unseen board using pose from the A image alone and predict all visible back corners.
 return np.linalg.norm(np.concatenate([err(apply(apply(x,pnp(a,ka)),p),u,kb) for a,(x,u) in pairs]).reshape(-1,2),axis=1)
def stats(x):
 return dict(n=len(x),median=float(np.median(x)),p90=float(np.percentile(x,90)),peak=float(np.max(x)),rms=float(np.sqrt(np.mean(x**2))))
def eval_only(log,fit,hfov=110):
 # UE player view in world coordinates, only read after all fits finish.
 vals=list(map(float,re.findall(r'-?\d+(?:\.\d+)?',log.split('XYZ=')[1])))
 X,Y,Z,p,y,r,h=vals
 assert h==hfov
 center=np.array([X,-Z,-Y])
 p,y,r=np.radians([p,y,r])
 G=np.array([[1,0,0],[0,0,-1],[0,-1,0]])
 F=np.array([np.cos(p)*np.cos(y),np.cos(p)*np.sin(y),np.sin(p)])
 right=np.array([-np.sin(y),np.cos(y),0])
 down=np.cross(right,F)
 real=R.from_rotvec([0,0,-r]).as_matrix()@np.stack([right,down,F])@G
 for tag,z in fit.items():
  z['mm']=float(np.linalg.norm(np.array(z['center'])-center)*10)
  z['deg']=float(np.degrees(R.from_matrix(real.T@z['R']).magnitude()))
 return dict(truth=center.tolist(),rotation=real.tolist(),axisDeg=float(np.degrees(np.arccos(real[-1,-1]))),**fit)
if __name__=='__main__':
 start=time.monotonic()
 ds={};logs={};files={}
 for mode in [0,4,5,6,7]:
  folder=render/('Plate'+str(mode))
  meta=json.loads((folder/'proof.json').read_text())
  logs[mode]=meta['facts'][-1];files[mode]=meta['images']
  views=[]
  for i,digest in enumerate(files[mode]):
   file=folder/('%06d.jpg'%i)
   assert hashlib.sha256(file.read_bytes()).hexdigest()==digest
   views.append(detect(file))
  ds[mode]=views
  print(mode,[len(x)//4 for x,u in views],flush=True)
 count={mode:[len(x)//4 for x,u in views] for mode,views in ds.items()}
 results={}
 for mode in [4,5,6,7]:
  pairs=list(zip(ds[0],ds[mode]))
  train=[(a,b)for a,b in pairs[:12] if min(len(a[0]),len(b[0]))>=12]
  test=[(a,b)for a,b in pairs[12:] if min(len(a[0]),len(b[0]))>=12]
  assert len(train)>=4 and len(test)>=2
  outcomes={}
  for tag in ('knownK','one','fitK','scale105','ignoreThickness'):
   data=train[:1] if tag=='one' else train
   ka=kb=K0
   if tag=='fitK':
    ka,kb=[intrinsic(q) for q in zip(*train)]
   if tag=='scale105':
    data=[((x*1.05,u),(y*1.05,v))for (x,u),(y,v)in data]
   if tag=='ignoreThickness':
    data=[((x*[1,1,0],u),(y*[1,1,0],v))for (x,u),(y,v)in data]
   p,rms=estimate(data,ka,kb)
   testset=test
   if tag=='scale105':testset=[((x*1.05,u),(y*1.05,v))for (x,u),(y,v) in test]
   if tag=='ignoreThickness':testset=[((x*[1,1,0],u),(y*[1,1,0],v))for (x,u),(y,v) in test]
   e=check(p,testset,ka,kb)
   outcomes[tag]=dict(center=(-mat(p).T@p[3:]).tolist(),R=mat(p).tolist(),T=p[3:].tolist(),ka=ka.tolist(),kb=kb.tolist(),train=len(data),holdout=len(test),fitRMS=rms,predictPx=stats(e))
  results['B'+str(mode-4)]=outcomes
 for key,fit in results.items():
  results[key]=eval_only(logs[int(key[1])+4],fit)
  for name,z in fit.items():print(key,name,'mm deg rms med p90 max',np.round([z['mm'],z['deg'],z['fitRMS'],*[z['predictPx'][t]for t in ('median','p90','peak')]],4),flush=True)
 (D/'Checks/calibration.json').write_text(json.dumps(dict(seconds=time.monotonic()-start,files=files,counts=count,results=results),indent=2,allow_nan=False))


