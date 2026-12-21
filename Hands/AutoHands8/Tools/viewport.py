"""Cross-check the visible game image against an independent projection of the skinned pose.
Use only skin silhouette, exclude the forearm behind the cuff. No label file used."""
from skincheck import *
from scipy.sparse import csr_matrix
from scipy.ndimage import maximum_filter1d
import cv2
cv2.setNumThreads(2)
def audit(name,src='play',base=None,imgs=None,output=None):
 d=Path(base) if base else L/'Runs'/name
 path=Path(imgs) if imgs else L/'Check'/name
 m=dict(np.load(d/(src+'.npz')))
 n=len(m['valid']);w,h=m['size'];factor=480./w;wh=(480,int(round(480*h/w)))
 # Forward projection using camera frustum in FOV and the actual vertex weights.
 use=(V[:,1]>-2.56);ids=np.flatnonzero(use);sets=[np.flatnonzero((part[ids]==k)) for k in range(6)]
 g=G[ids]
 split=[np.flatnonzero(g==k) for k in range(2,17)]+[np.where((g<2)&(V[ids,1]<3.55))[0],np.where((g==0)&(V[ids,1]>2.2))[0]]
 template=csr_matrix((weights[ids,:,None]*np.c_[V[ids],np.ones(len(ids),'f')][:,None]).reshape(len(ids),-1))
 P,Q,_,_=resolve(m);mats=mtx(P,Q).reshape(n,2,33,3,4)
 def silhouette(i):
  mask=np.zeros((wh[1],wh[0]),'u1')
  for arm in [0,1]:
   if not m['valid'][i,arm]:continue
   x=(template@mats[i,arm].transpose(0,2,1).copy().reshape(-1,3))@C
   u=(project(x,m['focal'],m['size'])*factor*8.).round().astype('i')
   for seg in split:
    if len(seg)>2:cv2.fillConvexPoly(mask,cv2.convexHull(u[seg]),1,shift=3)
  return mask.astype(bool)
 encoded=path.is_file() and path.suffix.lower()=='.mp4'
 if encoded:movie=cv2.VideoCapture(str(path))
 def photo(i):
  if encoded:
   movie.set(cv2.CAP_PROP_POS_FRAMES,int(i));valid,z=movie.read()
   if not valid:raise RuntimeError('Cannot decode game clip')
   z=cv2.resize(z,None,fx=.25,fy=.25,interpolation=cv2.INTER_AREA)
  else:z=cv2.imdecode(np.fromfile(path/('%06d.jpg'%i),'u1'),cv2.IMREAD_REDUCED_COLOR_4)
  b,g,r=cv2.split(cv2.resize(z,wh,interpolation=cv2.INTER_AREA).astype('f'))
  return (r>g+9)&(r>b+11)&(r>45)
 def iou(x,y):
  if x.sum()<180 or y.sum()<70:return np.nan
  return (x&y).sum()/(x|y).sum()
 uv=project(m['kps'],m['focal'],m['size'])
 velocity=norm(uv[2:]-uv[:-2]).mean(-1)*m['valid'][1:-1]
 speed=np.r_[0,velocity.max(1),0] if n>2 else np.zeros(n)
 speed[~m['valid'].all(1)]=0
 lo=np.arange(n)
 good=(maximum_filter1d(speed,size=17)==speed)&(lo>=2)&(lo<n-2)&(speed>12)
 fast=lo[good][np.argsort(-speed[good])][:42]
 uniform=np.linspace(0,n-1,min(n,36)).round().astype(int)
 score=[]
 for i in np.unique(np.r_[uniform,fast]):
  real=photo(i);result=[iou(real,silhouette(int(np.clip(i+k,0,n-1)))) for k in (-2,-1,0,1,2)]
  score.append([i,int(i in fast),*result])
 arr=np.array(score)
 active=arr[(arr[:,1]==1)&np.isfinite(arr[:,2:]).all(1),2:]
 fixed=arr[:,4];fixed=fixed[np.isfinite(fixed)]
 if encoded:movie.release()
 stats=dict(input='decoded UE MP4' if encoded else 'UE viewport frames',n=len(arr),valid=len(fixed),medianIoU=float(np.median(fixed)) if len(fixed) else None,fast=len(active),
  meanIoU_at_offset_minus2_through_plus2=active.mean(0).tolist() if len(active) else [],baseWins=int((active.argmax(1)==2).sum()) if len(active) else 0)
 print(name,stats,flush=True)
 folder=Path(output) if output else L/'Check'
 (folder/(name+'-viewport.json')).write_text(json.dumps(stats,indent=2))
 np.savetxt(folder/(name+'-viewport.csv'),arr,delimiter=',',fmt='%.6f',comments='',header='frame,fast,iou_minus_2,iou_minus_1,iou_same,iou_plus_1,iou_plus_2')
 return stats
if __name__=='__main__':
 for name in sys.argv[1:]:audit(name,'demo' if name in ('Tiles','Staple') else 'play')
