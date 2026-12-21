"""Paired random hand animation and training geometry for fixed-skeleton recovery.
No clips, fitted motions, game labels or test results are inputs. All offsets are in cm."""
from stream import *
from skincheck import run,mtx
from fusion import unit
from record import capture,ROOT,sha
from pathlib import Path
from scipy.ndimage import gaussian_filter1d
import time
D=ROOT/'Tune';R=ROOT
def frame(th,el,roll):
 s=np.sin(th);c=np.cos(th);v=np.sin(el);a=np.cos(el)
 x=np.stack((c,s,s*0),-1);y=np.stack((-s*a,c*a,v),-1);z=np.cross(x,y)
 x=x*np.cos(roll)[...,None]-z*np.sin(roll)[...,None]
 return np.stack((x,y,np.cross(x,y)),-1)
def simulate(seed,n0=720,stride=14,fov=90.):
 rng=np.random.default_rng(seed);n=n0*stride;ph=np.linspace(-1,1,stride)
 def sample(lo,hi,swing,*dims):
  shape=(n0,1,2,*dims);factor=ph.reshape(1,-1,1,*([1]*len(dims)))
  raw=rng.uniform(lo,hi,shape);vel=rng.uniform(-swing,swing,shape);acc=rng.uniform(-swing*.46,swing*.46,shape)
  return (raw+vel*factor+acc*factor**2).reshape(n,2,*dims)
 s=np.array([1,-1])
 curl=sample(-.09,1.10,.29,1)+sample(-.14,.13,.06,4)
 # Index and small finger motion can be independent of the three-finger grasp.
 state=sample(0.,1.,0.)
 curl[:,:,0]=np.where(state<.35,sample(-.04,.36,.29),curl[:,:,0])
 curl[:,:,3]+=sample(-.1,.24,.04)
 curl=np.clip(curl,0.,1.)
 bend=np.clip(.024+1.17*curl+sample(-.23,.21,.12,1)+sample(-.11,.09,.018,4),-.25,1.55)
 prox=np.clip(1.46*curl+sample(-.20,.25,.11,1)+sample(-.19,.19,.05,4),-.04,1.78)
 distal=np.clip(prox*.59+sample(-.24,.13,.11,4),-.10,1.11)
 angles=np.stack([bend,bend+prox,bend+prox+distal],-1)
 spread=(1.-curl*.42)*(sample(.45,1.3,.23,1)*np.array([.135,.02,-.116,-.268]))+sample(-.06,.06,.028,4)
 lateral=np.cos(angles)*spread[...,None]+sample(-.052,.052,.018,4,1)
 t0=sample(.17,1.10,.31,1).clip(.05,1.26)
 t1=t0+sample(-.48,.50,.27,1)
 t2=t1+sample(-.33,.54,.26,1)
 th=np.stack([t0,t1,t2],-1).clip(-.3,1.8)
 e0=.67-.51*t0+sample(-.11,.12,.055,1)
 e1=e0+sample(-.66,.18,.22,1)
 e2=e1+sample(-.97,.21,.32,1)
 theta=np.concatenate([angles,th],2);elev=np.concatenate([lateral,np.stack([e0,e1,e2],-1).clip(-1.,1.1)],2)
 twist=sample(-.14,.14,.04,5,1)+sample(-.064,.064,.013,5,3)
 twist[:,:,4]+=np.clip(.18-.68*t0,-.58,.48)*[.50,.83,1.]
 # random azimuth, pronation and elevations in a first-person half space.
 roll=sample(-.38,2.22,.54)
 lateral=sample(-1.29,.53,.44)*s;tilt=sample(-1.2,.61,.42)
 aim=np.stack([np.sin(lateral)*np.cos(tilt),np.sin(tilt),np.cos(lateral)*np.cos(tilt)],-1)
 v=np.stack([np.cos(lateral)*s,roll*0,-np.sin(lateral)*s],-1)
 perp=np.cross(v,aim)*s[:,None]
 dorsal=unit(v*np.cos(roll)[...,None]+perp*np.sin(roll)[...,None])
 B=np.stack([dorsal,aim,np.cross(dorsal,aim)*s[:,None]],-1)
 z=sample(18.5,65.,8.).clip(16.,76.)
 x=sample(.155,.754,.158)*s
 y=sample(-.01,.611,.22)
 focal=640./np.tan(np.deg2rad(fov)*.5)
 p=np.stack([x*z*640./focal,y*z*360./focal,z],-1)
 shoulder=np.stack([s*sample(16.,33.,2.),sample(12.,34.,2.),sample(-11.,6.,3.)],-1)
 toward=unit(p-shoulder)
 R0=frame(input0['rest'][:,:,0],input0['rest'][:,:,1],np.zeros((5,3)))
 Q=B[:,:,None,None]@frame(theta,elev,twist)@R0.swapaxes(-1,-2)
 start=p[:,:,None]+input0['J'][:,0]@B.swapaxes(-1,-2)
 ray=(Q@input0['E'][...,None])[...,0]
 pts=np.concatenate([start[:,:,:,None],start[:,:,:,None]+ray.cumsum(3)],3)
 dist=(aim*toward).sum(-1)
 out=unit(toward+np.maximum(.33-dist,0.)[...,None]*aim+.064*aim)
 foreX=unit(dorsal-(out+aim)*((dorsal*out).sum(-1)/(1.+(out*aim).sum(-1)).clip(.02))[...,None])
 fore=np.stack([foreX,out,np.cross(foreX,out)*s[:,None]],-1)
 pos=np.concatenate([np.repeat(p[:,:,None],2,axis=2),pts[:,:,:,:3].reshape(n,2,15,3)],2)
 q=np.concatenate([B[:,:,None],fore[:,:,None],Q.reshape(n,2,15,3,3)],2)
 key=np.concatenate([p[:,:,None],pts.reshape(n,2,20,3)],2)
 ok=(key[...,2].min(-1)>10.)
 v=sample(0.,1.,0.)
 ok&=(v>.12)|~(v[:,::-1]>.12)
 cuts=np.arange(n)%stride==0;cuts[0]=False
 return dict(P=pos.astype('f'),Q=(q*xflips[None,:,None,None,:]).astype('f'),kps=key.astype('f'),valid=ok,obs=ok.copy(),risk=np.zeros_like(ok,'f'),cuts=cuts,fps=30.,scale=1.,size=np.array([1280,720]),focal=focal,angles=np.stack([theta,elev,twist],-1))
def build(tag,seed,n0,stride,fov):
 folder=D/tag;folder.mkdir(exist_ok=True)
 m=simulate(seed,n0,stride,fov);n=len(m['valid']);counts=[]
 for i in range(0,n,360):
  a={k:m[k][i:i+360]for k in ('P','Q','valid')}
  p,q,_,_=resolve(a);counts.append(run(mtx(p,q),a['valid'],threads=5)[:,:,0])
 c=np.concatenate(counts)
 q=np.stack([c[:,:28].sum(1),c[:,28:56].sum(1)],-1)
 both=c[:,56:].sum(1)>0
 m['self']=q;m['cross']=both
 # Discard intersecting synthetic hands. This step is independent of recognition.
 m['valid']&=q==0
 mask=both&m['valid'].all(1)
 ix=np.flatnonzero(mask);m['valid'][ix,(ix//stride)%2]=False
 # remove short fragments rather than creating rapid switches
 from fusion import intervals
 for h in (0,1):
  for a,b in intervals(m['valid'][:,h],m['cuts']):
   if b-a<4:m['valid'][a:b,h]=False
 keep=m['valid'].any(1);orig_ids=np.flatnonzero(keep)
 for k,v in m.items():
  if isinstance(v,np.ndarray) and len(v)==n:m[k]=v[keep]
 m['cuts'][1:]|=np.diff(orig_ids)!=1;m['group']=orig_ids//stride;m['obs']=m['valid']
 np.savez(folder/'delivery.npz',**m)
 pack(m,folder/(tag+'.ahp'))
 print('SIM',tag,n,'accepted',int(keep.sum()),'hands',m['valid'].sum(0),'frac',float(keep.mean()),flush=True)
def draw(tag):
 f=D/tag
 capture(f,f/(tag+'.ahp'),D/'Images',tag,'delivery',1280,exe=R/'Player/Windows/NightShift/Binaries/Win64/NightShift.exe')
if __name__=='__main__':
 mode,tag=sys.argv[1:3]
 if mode=='make':build(tag,*map(int,sys.argv[3:]))
 else:draw(tag)