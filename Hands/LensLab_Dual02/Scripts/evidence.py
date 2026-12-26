"""Independent FAH detections to a common optical frame, without access to fixture animation."""
from dual import *
sys.path.insert(0,str(TOOLS))
from fusion import norm,unit,runs,path_indices
from joints import basis
from scipy.ndimage import gaussian_filter1d as gf
DIGITS=('thumb','index','middle','ring','pinky')
G=np.array([[1.,0,0],[0,0,-1],[0,-1,0]])
def static_hand():
 model=load(Q/'neutral.json');names=model['bones'];x=np.array(model['transforms']);end=load(Q/'lengths.json')
 pts=np.zeros((1,2,21,3))
 for h,t in enumerate(['l','r']):
  for d,tag in enumerate(DIGITS):
   cols=[names.index(tag+'_0'+str(i)+'_'+t)for i in (1,2,3)]
   q=pts[0,h,1+d*4:1+(d+1)*4]
   q[:3]=(x[cols,:3]-x[names.index('hand_'+t),:3])@G
   q[3]=q[2]+(Rot.from_quat(x[cols[-1],3:7]).as_matrix()[:,0]@G)*(1-2*h)*end[tag+'_03_'+t][0]*100
 local=pts@basis(pts)
 return local[0,:,1::4],norm(np.diff(local[0,:,1:].reshape(2,5,4,3),axis=2))
def fill(x,ok):
 out=x.copy()
 for h in range(2):
  j=np.flatnonzero(ok[:,h])
  assert len(j),'At least one stable pose per hand needed for this capture'
  ix=np.argmin(abs(np.arange(len(x))[:,None]-j),axis=1)
  out[:,h]=x[j[ix],h]
 return out
def optics(cal,cam):
 origin=np.array(cal['centre'+cam+'cm'],float)
 face=unit(np.array(cal['targetBcm'])-origin) if cam=='B' else np.array([0.,0.,1.])
 right=unit(np.cross([0,1,0],face))
 return origin,np.stack([right,np.cross(face,right),face])
def appearance(file,pixels,valid):
 # Learn a broad colour distribution around likely palm pixels in this video only.
 # Downweight vertices that land on a different material. No manual masks or colours.
 v=cv2.VideoCapture(str(file),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3])
 colors=[];pattern=np.array([[0,0],[1,0],[-1,0],[0,1],[0,-1]],dtype=float)
 for i,uv in enumerate(pixels):
  ok,im=v.read();assert ok
  radius=np.clip(norm(uv[:,9]-uv[:,0])*.052,3,18)
  pos=np.rint(uv[:,:,None,:]+pattern*radius[:,None,None,None]).astype(int)
  bgr=im[pos[...,1].clip(0,im.shape[0]-1),pos[...,0].clip(0,im.shape[1]-1)].astype(float)
  colors.append(np.median(bgr,2))
 v.release()
 rgb=np.stack(colors)
 chroma=(rgb+6)/(rgb.sum(-1,keepdims=True)+18)
 pool=chroma[valid][:,[0,1,5,9,13,17]].reshape(-1,3)
 # Most recurrent chromaticity in the samples; robust to background and highlights.
 bins,edges=np.histogramdd(pool,bins=(13,13,13),range=[(0.,1.)]*3)
 center=(np.array(np.unravel_index(bins.argmax(),bins.shape))+.5)/13
 good=pool[norm(pool-center)<.11]
 med=np.median(good,axis=0) if len(good) else center
 similarity=1/(1+(norm(chroma-med)/.13)**3)
 return similarity
def extract(k,cam):
 folder=J/(k+'-'+cam);file=D/'Original'/(k+'-'+cam+'.mp4');cal=load(I/(k+'.json'))
 n=cal['frames'];assert sha(file)==cal[cam]
 fx=cal['K'][0][0];center=np.array(cal['K'])[:2,2]
 C0,R0=optics(cal,cam)
 cut=np.load(folder/'cuts.npz')['cuts'];assert not cut[1:].any()
 passes=[]
 for tag in ['ahead','return']:
  raw=dict(np.load(folder/(tag+'.npz')));assert json.loads(str(raw['config']))['sha']==cal[cam]
  ids=path_indices(raw,cut);on=ids>=0;ind=ids.clip(min=0)
  x=raw['xyz'][ind].astype(float)*100;pix=raw['uv'][ind].astype(float)
  viz=raw['visibility'][ind];conf=raw['score'][ind]
  inside=np.mean(((pix>=0)&(pix<center*2)).all(-1),axis=2)
  # Local metric to RGB agreement. No clamp on actual speed if locally supported.
  error=np.median(norm((pix-center)/fx*x[...,2:]-x[...,:2]),axis=2)
  stress=np.zeros_like(conf);c=x[:,:,[0,5,9,13,17]].mean(2)
  stress[1:-1]=norm(c[2:]+c[:-2]-2*c[1:-1])*(on[2:]&on[1:-1]&on[:-2])
  w=on*conf**1.5*(.2+.8*inside)/np.sqrt((1+(error/2.)**2)*(1+(stress/5.)**2))
  passes.append((x,pix,viz,w,on))
 a,b=passes;both=a[4]&b[4];obs=a[4]|b[4]
 # Never merge two competing tracks in widely different image regions.
 too_far=both&(norm(a[1]-b[1]).mean(2)>center[0]*.105)
 a[3][too_far&(b[3]>a[3])]=0;b[3][too_far&(a[3]>0)]=0
 beta=b[3]/(a[3]+b[3]).clip(1.e-7)
 def mix(j):
  alpha=beta[(...,)+(None,)*(a[j].ndim-2)]
  return fill(a[j]*(1-alpha)+b[j]*alpha,obs)
 x,pix,viz=map(mix,range(3))
 sim=appearance(file,pix,obs)
 relgap=norm((a[0]-a[0][:,:,:1])-(b[0]-b[0][:,:,:1]))
 bias=np.where(both[...,None],1./np.sqrt(1.+(relgap/3.)**2),.78)
 qc=obs*np.maximum(a[3],b[3])**.75
 qc*=np.where(both,.98,.72)
 qc*=.62+.38*sim.mean(2)
 wt=(.55+.45*viz)*(.28+.72*sim)*bias
 wt*=np.where(((pix>=0)&(pix<center*2)).all(-1),1.,.08)
 wt[:,:,0]=.85
 wt[:,:,5::4]=.34+.55*wt[:,:,5::4]
 wt*=qc[...,None]
 # Scale the absolute monocular prior using one static wrist-to-knuckle proportion per stream.
 roots,lengths=static_hand()
 scale=np.median((norm(roots[:,1:])/norm(x[:,:,5::4]-x[:,:,:1]).clip(4,15))[obs])
 scale=np.clip(scale,.82,1.25)
 rays=unit(np.concatenate([(pix-center)/fx,np.ones_like(pix[:,:,:,:1])],axis=-1))@R0
 out=dict(center=C0,R=R0,uv=pix,x=x*scale@R0+C0,rays=rays,q=qc,weights=wt,obs=obs,scale=scale,visibility=viz,similarity=sim)
 out['files']=np.array([sha(folder/(tag+'.npz')) for tag in ['ahead','return']])
 out['rgb']=cal[cam]
 np.savez_compressed(folder/'rays.npz',**out)
 print('EVIDENCE',k,cam,obs.sum(0),'scale',round(scale,3),'weight',np.round(wt.mean((0,1))[4::4],2),flush=True)
if __name__=='__main__':
 for k in M:
  for cam in 'AB':extract(k,cam)
