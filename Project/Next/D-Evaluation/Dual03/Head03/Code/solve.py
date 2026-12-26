"""Shared sensor-aware reconstruction. No per-scene hand labels or reference transforms."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
from dual import *
sys.path.insert(0,str(L/'Scripts'))
from recover import fit,torch,device
from evidence import extract
from bind import rebind
torch.set_num_threads(1)
METHODS=('A','D','B','Wall','Motion','Full')
def build_input(k):
 if k not in SCENES:
  record=L/'Recordings'/k
  od=np.load(record/'timing.npz')
  version=load(record/'source.json')
  save(I/(k+'.json'),dict(frames=len(od['ids']),estimatedHFOV={'A':version['fov'][1]},optics={'A':np.median(od['K'],0).tolist()}))
 for cam in ('AB' if k in SCENES else 'A'):
  extract(k,cam)
def local(k,cam):
 p=J/(k+'-'+cam);d=dict(np.load(p/'rays.npz'));q=load(p/'ready.json')
 assert list(d['files'])==[sha(p/(tag+'.npz')) for tag in ('ahead','return')]
 assert str(d['rgb'])==q['detectorInput']
 d['center']=np.zeros((len(d['x']),3))
 return d
def transform_b(b,h):
 valid=np.isfinite(h).all((1,2))
 x=h.copy();x[~valid]=np.eye(4)
 R=x[:,:3,:3];t=x[:,:3,3]
 def rotate(z):return np.einsum('n...j,nji->n...i',z,R)
 r=b.copy();r['x']=rotate(b['x']-t[:,None,None,:]);r['center']=rotate(-t);r['rays']=rotate(b['rays'])
 for key in ['obs','q','weights']:
  r[key]=r[key].copy();r[key][~valid]=0
 return r,valid
def depth_observations(a,z,conf,width,height):
 # A depth sample gives the front surface. Reject missing data, uncertain edges, and large foreground discrepancies.
 scale=np.array([z.shape[-1]/width,z.shape[-2]/height])
 uv=np.rint((a['uv']+.5)*scale-.5).astype(int)
 center=uv[...,None,:]
 coords=center+np.array([[0,0],[-1,0],[0,-1],[1,0],[0,1],[-1,-1],[1,1],[-1,1],[1,-1]])
 x,y=coords[...,0],coords[...,1]
 inside=(x>=0)&(x<z.shape[2])&(y>=0)&(y<z.shape[1])
 f=np.arange(len(z))[:,None,None,None]
 idx=(f,y.clip(0,z.shape[1]-1),x.clip(0,z.shape[2]-1))
 d=z[idx].astype(float)/10;c=conf[idx]
 ok=inside&(c>0)&(d>=18)&(d<=175)
 # Use a cross, keep corners for a separate consistency check. All units in the solver are cm.
 import warnings
 with warnings.catch_warnings():
  warnings.simplefilter('ignore',RuntimeWarning)
  cand=np.where(ok[...,:5],d[...,:5],np.nan)
  surf=np.nanmedian(cand,axis=-1)
  dev=np.nanmedian(abs(cand-surf[...,None]),axis=-1)
  held=np.nanmedian(np.where(ok[...,5:],d[...,5:],np.nan),axis=-1)
 radius=np.array([1.65]+[1.05,.84,.64,.51]*5)
 target=surf+radius
 diff=np.abs(target-a['x'][...,2])
 amount=ok[...,:5].sum(-1)
 high=(ok[...,:5]&(c[...,:5]==2)).sum(-1)
 passed=(amount>=3)&(dev<1.8)&a['obs'][...,None]&(a['q'][...,None]>.025)&(diff<np.maximum(12,a['x'][...,2]*.32))
 importance=np.array([1.7]+[.68,.46,.34,.22]*5)
 w=(.3+.7*high/5)*importance/(1+(np.nan_to_num(dev)/.85)**2)
 w*=np.clip(a['q'][...,None]*2.6,.15,1.)
 w*=np.where(passed,1.,0.)
 return dict(weight=w,target=np.nan_to_num(target),surface=surf,held=held+radius,radius=radius,high=high,support=amount)
def save_fit(k,mode,res,inputs,info=None,bind=True):
 name=k+'-'+mode+'-fit';dest=J/name;dest.mkdir(exist_ok=True)
 file=dest/'solution.npz'
 np.savez_compressed(file,xyz=res['xyz'],valid=res['valid'],direct=res['direct'])
 meta=dict(solution=sha(file),observations={c:sha(J/(k+'-'+c)/'rays.npz')for c in inputs},inputs=info or {},device=device)
 save(dest/'receipt.json',meta)
 if bind:meta['track']=sha(rebind(k,mode+'-fit'))
 print(k,mode,res['valid'].sum(0),res['direct'].any(0).sum(0),utc(),flush=True)
 return meta
def fallback(res,single,ok):
 for key in ['xyz','valid']:res[key][~ok]=single[key][~ok]
 res['direct'][0,~ok]=single['direct'][0,~ok];res['direct'][1,~ok]=False
 return res
def solve(k):
 assert device=='cpu'
 build_input(k)
 a=local(k,'A')
 is_sim=k in SCENES
 data=L/'Recordings'/k
 z=dict(np.load(data/'depth.npz'))
 od=np.load(data/('base.npz' if is_sim else 'timing.npz'))
 d=depth_observations(a,z['z'],z['conf'],int(od['width']),int(od['height']))
 np.savez_compressed(J/(k+'-depth.npz'),**d)
 depthhash=sha(J/(k+'-depth.npz'))
 rec={}
 single=fit([a]);rec['A']=save_fit(k,'A',single,'A')
 aided=fit([a],depth=d);rec['D']=save_fit(k,'D',aided,'A',dict(depth=depthhash))
 if is_sim:
  b=local(k,'B')
  f=E/(k+'-base-poses.npz');cal=dict(np.load(f));h=cal['Aligned']
  only=fit([b])
  only['xyz']=transform_b(dict(b,x=only['xyz']),h)[0]['x']
  rec['B']=save_fit(k,'B',only,'B',dict(cal=sha(f)))
  for method,field,use_depth in [('Wall','Wall',False),('Motion','Aligned',False),('Full','Aligned',True)]:
   w,ok=transform_b(b,cal[field])
   out=fallback(fit([a,w],depth=d if use_depth else None),single,ok)
   rec[method]=save_fit(k,method,out,'AB',dict(cal=sha(f),depth=depthhash if use_depth else None))
 save(E/(k+'-fit.json'),dict(results=rec,script=sha(Path(__file__)),derived={name:sha(L/'Scripts'/name)for name in ['evidence.py','recover.py','bind.py']},depth=sha(data/'depth.npz'),model=sha(Q/'neutral.json'),lengths=sha(Q/'lengths.json')))
 print('LOCKED',k,utc(),flush=True)
if __name__=='__main__':
 for k in sys.argv[1:]or SCENES:solve(k)

