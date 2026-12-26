"""Fixed wall reference, in centimetres. Only recorded RGB and poses enter the calibration."""
from dual import *
from scipy.optimize import least_squares
def pose(r,p):
 a=np.eye(4);a[:3,:3]=r;a[:3,3]=np.ravel(p);return a
def pack(a):return np.r_[Rot.from_matrix(a[:3,:3]).as_rotvec(),a[:3,3]]
def unpack(x):return pose(Rot.from_rotvec(x[:3]).as_matrix(),x[3:])
def project(h,xyz,K):
 v=xyz@h[:3,:3].T+h[:3,3]
 z=v@K.T
 return z[:,:2]/z[:,2:]
def boardpoints(idx):
 x,y={31:(-35,-7),32:(-35,7),33:(35,-7),34:(35,7)}[int(idx)]
 return np.array([x,y,0.])+5.5*np.array([[-1,-1,0],[1,-1,0],[1,1,0],[-1,1,0]])
def tags(src,cache):
 if cache.exists():
  obj=load(cache);assert obj['source']==sha(src);return obj['rows']
 det=cv2.aruco.DetectorParameters();det.cornerRefinementMethod=cv2.aruco.CORNER_REFINE_SUBPIX
 detector=cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50),det)
 v=cv2.VideoCapture(str(src),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3]);frames=[]
 while True:
  ok,im=v.read()
  if not ok:break
  c,ids,_=detector.detectMarkers(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY))
  row={}
  if ids is not None:
   for i,p in zip(ids.ravel(),c):
    if i in (31,32,33,34):row[str(i)]=p[0].tolist()
  frames.append(row)
 v.release();assert len(frames)==int(probe(src)['nb_frames'])
 save(cache,dict(source=sha(src),rows=frames))
 return frames
def points(row):return np.concatenate([boardpoints(i)for i in row]),np.concatenate([np.array(c) for c in row.values()])
def pnp(row,K):
 if len(row)<2:return None
 x,y=points(row);ok,r,t=cv2.solvePnP(x,y,K,None,flags=cv2.SOLVEPNP_ITERATIVE)
 if not ok or t[2,0]<10:return None
 h=unpack(np.r_[r.ravel(),t.ravel()])
 if np.sqrt(np.mean(np.sum((project(h,x,K)-y)**2,1)))>2.5:return None
 return h
def fixed(rows,K):
 found={}
 for r in rows:
  for key,pts in r.items():found.setdefault(key,[]).append(pts)
 obs={k:np.median(v,0)for k,v in found.items()if len(v)>=3}
 z=pnp(obs,K)
 if z is None:raise ValueError('Fixed camera cannot see enough known wall targets')
 return z
def register(poses,A,Ks):
 # One transform from the printed wall frame to the arbitrary tracking origin.
 # Jointly fit against observed image corners using noisy ARKit relative motion.
 direct=[];anchors=[];index=[];xyz=[];pix=[]
 for i,(r,m,K) in enumerate(zip(A,poses,Ks)):
  u=pnp(r,K);direct.append(u)
  if u is not None:anchors.append((len(r),m@u))
  if r:
   x,y=points(r);xyz.extend(x);pix.extend(y);index.extend([i]*len(x))
 if not anchors:raise ValueError('No multi-tag observations for registration')
 obs=np.array(pix);pts=np.array(xyz);idx=np.array(index)
 init=max(anchors,key=lambda p:p[0])[1];prior=np.linalg.inv(poses)
 def residual(p):
  h=prior@unpack(p);P=Ks@h[:,:3]
  q=np.einsum('nij,nj->ni',P[idx,:,:3],pts)+P[idx,:,3]
  return (q[:,:2]/np.maximum(q[:,2:],1.)-obs).ravel()
 fit=least_squares(residual,pack(init),loss='soft_l1',f_scale=3.)
 anchor=unpack(fit.x)
 pure=prior@anchor
 wall=np.full_like(pure,np.nan);smooth=pure.copy()
 for i,r in enumerate(A):
  if direct[i] is not None:wall[i]=direct[i]
  if not r:continue
  # Frame update regularized by local ARKit pose. No scene or movement-specific settings.
  x,y=points(r)
  a=pure[i];r0=pack(a)
  def adjust(z):
   p=unpack(z);pen=np.r_[Rot.from_matrix(p[:3,:3]@a[:3,:3].T).as_rotvec()/.006,(np.linalg.inv(p)[:3,3]-np.linalg.inv(a)[:3,3])/.60]
   return np.r_[(project(p,x,Ks[i])-y).ravel(),pen]
  g=least_squares(adjust,r0,loss='soft_l1',f_scale=1.6,max_nfev=18)
  if np.median(np.abs(g.fun[:-6]))<3.:smooth[i]=unpack(g.x)
 return dict(anchor=anchor,AR=pure,Wall=wall,Corrected=smooth)
def process(k):
 a,b=[tags(D/'Original'/(k+'-'+c+'.mp4'),J/(k+'-'+c+'-pixels.json'))for c in 'AB']
 Kb=np.array(load(I/(k+'.json'))['optics']['B'])
 fixedB=fixed(b,Kb)
 print(k,'codes',np.bincount(list(map(len,a))),np.bincount(list(map(len,b))),'B wall pose',pack(fixedB),flush=True)
 for level in ('ideal','base','stress'):
  dat=np.load(L/'Recordings'/k/(level+'.npz'))
  pos=np.stack([pose(r,t)for r,t in zip(dat['R'],dat['center'])])
  state=register(pos,a,dat['K'])
  out={m:fixedB@np.linalg.inv(state[m])for m in ['Wall','AR','Corrected']}
  out.update(nA=np.array(list(map(len,a))),nB=np.array(list(map(len,b))),anchor=state['anchor'],B=fixedB)
  np.savez_compressed(E/(k+'-'+level+'-calib.npz'),**out)
if __name__=='__main__':
 for k in sys.argv[1:]or SCENES:process(k)

