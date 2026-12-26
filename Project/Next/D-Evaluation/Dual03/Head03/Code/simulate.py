"""Sensor proxy generation only. The outputs follow the optical camera convention of Stray Scanner.
Raw UE player camera and scene depth are not passed on to reconstruction or its quality filters.
"""
from dual import *
from scipy.ndimage import gaussian_filter1d as smooth
def lens(w,h,fov):
 f=.5*w/np.tan(np.radians(.5*fov));return np.array([[f,0,w/2-.5],[0,f,h/2-.5],[0,0,1.]])
def poses(R,p,scale,mm,deg,driftmm,driftdeg,seed):
 n=len(p);rng=np.random.default_rng(seed)
 # Simulate an unknown gravity-aligned origin, small random tracking error and end-to-end drift.
 offset=np.array([43,-12,32]);W=Rot.from_euler('y',-28,degrees=True).as_matrix()@np.diag([1,-1,-1])
 def unitnoise():
  a=smooth(rng.standard_normal((n,3)),1.7,axis=0)
  return a/np.sqrt(np.mean((a*a).sum(1)))
 u=np.linspace(0,1,n)[:,None]
 def walk(jit,end):
  axis=rng.standard_normal(3);axis/=np.linalg.norm(axis)
  return jit*unitnoise()+end*axis*u
 o=W@R@Rot.from_rotvec(np.deg2rad(walk(deg,driftdeg))).as_matrix()
 c=offset+((p-p[0])*scale+walk(mm,driftmm)/10)@W.T
 return o,c
def degrade(zsrc,seed,sigma=6,bias=3,drop=.04,lag=0):
 rng=np.random.default_rng(seed);depth=[];confidence=[]
 for i in range(len(zsrc)):
  zz=zsrc[max(i-lag,0)].astype('f')
  z=cv2.resize(zz,(256,192),interpolation=cv2.INTER_AREA)
  kernel=np.ones((3,3),'uint8')
  spread=cv2.dilate(z,kernel)-cv2.erode(z,kernel)
  soft=cv2.GaussianBlur(z,(5,5),.8)
  z=z*.68+soft*.32
  # Larger noise or missing returns at discontinuities and near range.
  noise=cv2.GaussianBlur(rng.standard_normal(z.shape),(5,5),.85)*2.7
  z=z+bias+noise*sigma*(.8+.25*z/1000)
  conf=np.where(spread>65,0,np.where((spread>24)|(z<245),1,2)).astype(np.uint8)
  fail=(z<200)|(z>4500)|(rng.random(z.shape)<drop)
  conf[fail]=0;z[fail]=0
  depth.append(np.rint(z).astype('uint16'));confidence.append(conf)
 return np.stack(depth),np.stack(confidence)
def generate(k):
 src=B/(k+'-A');r=load(src/'verified.json')
 assert sha(src/'views.bin')==r['views']
 ref=load(Q/(k+'-raw-z.json'));R,p=readcam(src/'views.bin')
 raw=[]
 for i,d in enumerate(ref):
  f=src/('%06d.z16'%i);assert sha(f)==d
  raw.append(np.fromfile(f,'<u2').reshape(384,512))
 raw=np.stack(raw);n=len(raw);assert n==len(p)
 # Edge overlap diagnostic, including temporal +/-1 offsets at constant labels.
 edges=[];boundary=[]
 for i,row in enumerate(raw):
  bgr=cv2.imread(str(src/('%06d.jpg'%i)))
  edges.append(cv2.dilate(cv2.Canny(cv2.resize(bgr,(512,384),interpolation=cv2.INTER_AREA),34,88),np.ones((3,3),'uint8'))>0)
  m=(row>160)&(row<850);boundary.append(cv2.morphologyEx(m.astype('uint8'),cv2.MORPH_GRADIENT,np.ones((3,3),'uint8'))>0)
 edge={str(t):float(np.mean([edges[i+t][boundary[i]].mean() for i in range(1,n-1) if boundary[i].any()]))for t in (-1,0,1)}
 K=lens(1920,1440,74);t=np.arange(n)/60
 print(k,'edge RGB matches -1,0,+1',edge)
 dest=L/'Recordings'/k;dest.mkdir(exist_ok=True)
 regimes={'ideal':[1,0,0,0,0],'base':[1.005,2,.15,8,.6],'stress':[1.02,7,.5,35,2.5]}
 for name,pars in regimes.items():
  rot,cen=poses(R,p,*pars,80139+n)
  np.savez_compressed(dest/(name+'.npz'),R=rot,center=cen,K=np.tile(K,(n,1,1)),time=t,width=1920,height=1440)
 for name,pars in [('depth',(6,3,.04,0)),('rough',(18,12,.18,2))]:
  z,conf=degrade(raw,3317+n,*pars)
  np.savez_compressed(dest/(name+'.npz'),z=z,conf=conf)
  print(name,z.shape,'valid',np.mean(z>0),'confidence',np.bincount(conf.ravel())/conf.size)
 save(E/(k+'-sensor.json'),dict(series=regimes,edgeOverlap=edge,code=sha(Path(__file__)),files={f.name:sha(f)for f in dest.glob('*.npz')}))
if __name__=='__main__':
 for k in sys.argv[1:]or SCENES:generate(k)

