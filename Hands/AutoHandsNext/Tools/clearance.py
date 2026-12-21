"""Whole-grasp clearance using relative translation. Uses only the skinned rig and the image
measurements that generated the pose. Never changes articulation, timing or visibility."""
from depth import sample_matrices,collisions,shiftM,read_json
from skincheck import V,weights,tris,ct,L,resolve,mtx
from fusion import project,norm,unit,intervals
from scipy.ndimage import maximum_filter1d
from pathlib import Path
import numpy as np,sys,json,time
Dll=ct.CDLL(str(L/'Build/clearance.dll'))
_query=Dll.search_offsets
_query.argtypes=[ct.c_int]*5+[ct.c_void_p]*7
_query.restype=None
def query(matrices,offsets,envelope,threads=5):
 from stream import C
 z=np.ascontiguousarray(matrices,'f');d=np.ascontiguousarray(offsets@C.T,'f');y=np.ascontiguousarray(envelope,'f')
 assert z.shape==(len(y),66,3,4) and d.shape[1:]==(3,) and y.ndim==1
 opt=np.zeros((len(z),len(d)),np.uint8)
 if len(z) and len(d):
  _query(len(z),len(tris),len(V),len(d),threads,*[x.ctypes.data for x in (V,weights,tris,z,d,y,opt)])
 return opt
def directions(centre,n=192):
 # Fibonacci sphere and denser caps about both camera rays. One sample set for all windows.
 k=np.arange(n,dtype=float);theta=k*np.pi*(3.-np.sqrt(5.))
 z=1.-(1.+2.*k)/n;r=np.sqrt(1.-z*z)
 common=unit(centre.mean((0,1)))
 side=unit(np.cross(common,np.array([0.,1.,0.])))
 up=np.cross(common,side)
 az=(np.arange(16)/16.)*np.pi*2.
 eq=np.cos(az)[:,None]*side+np.sin(az)[:,None]*up
 extra=unit(np.r_[common[None],np.concatenate([common+t*eq for t in (.075,.19,.35,.59)])])
 return np.vstack([np.stack([r*np.cos(theta),r*np.sin(theta),z],1),extra,-extra,eq])
def windows(m,hits):
 n=len(m['P']);core=np.zeros(n,bool);fps=float(m['fps']);valid=m['valid'].all(1)
 for i,part,pair,_ in hits:
  if pair<56:continue
  core[i]=True
  if part and i+1<n:core[i+1]=True
 for start,stop in intervals(valid,m['cuts']):
  bands=maximum_filter1d(core[start:stop],size=max(3,round(.16*fps)),mode='constant')
  for lo,hi in intervals(bands,np.zeros(len(bands),bool)):
   ids=np.flatnonzero(core[start+lo:start+hi])+start+lo
   if not len(ids):continue
   radius=max(4,round(.15*fps))
   a=max(start,int(ids.min())-radius);b=min(stop,int(ids.max())+radius+1)
   if b-a>210 or b-a<4:continue
   linear=np.arange(a,b)
   gap=np.maximum(0,np.maximum(ids.min()-linear,linear-ids.max()))
   y=.5+.5*np.cos(np.pi*np.clip(gap/radius,0.,1.))
   # Evaluate the entire crossfade including an unchanged pose at both ends.
   if a>start:y[0]=0.
   if b<stop:y[-1]=0.
   yield a,b,y
def localize(m,a,b):
 return {k:m[k][a:b].copy() for k in ('P','Q','kps','handDelta','valid','cuts','image')}
def study(folder,tag='delivery',steps=4):
 folder=Path(folder);m=dict(np.load(folder/(tag+'.npz')));t=time.time()
 issues=read_json(folder/(tag+'-between.json'))['intersections']
 for a,b,envelope in windows(m,issues):
  local=localize(m,a,b);z,f,ok=sample_matrices(local,None,steps)
  base=collisions(z,ok);idx=np.flatnonzero(base>0)
  if not len(idx):continue
  centre=local['kps'][:,:,::4].mean(2);dirs=directions(centre);axis=unit(centre.mean((0,1)))
  amounts=np.array([.06,.125,.21,.31,.44,.60,.79,.99,1.22,1.5,1.80,2.2,2.65,3.1,3.7,4.45,5.4,6.5])
  offsets=np.vstack([np.zeros(3),(dirs[None]*amounts[:,None,None]).reshape(-1,3)])
  y=np.interp(f,np.arange(b-a),envelope)
  rep=idx[np.argsort(base[idx])[::-1][:min(5,len(idx))]]
  check=query(z[rep],offsets,y[rep]);assert (check[:,0]>0).all()
  candidates=offsets[~check.any(0)]
  print('region',a,b,'hits',len(idx),'survivors',len(candidates),flush=True)
  selected=candidates
  for ids in [idx,np.arange(len(f))]:
   if not len(selected):break
   q=query(z[ids],selected,y[ids])
   selected=selected[q.sum(0)==0]
   if len(selected):
    size=norm(selected);lateral=norm(np.cross(selected,axis))
    i=np.argmin(lateral+.23*size)
    print('feasible',len(selected),'best',selected[i].round(3),'relative / lateral mm',round(float(10*size[i]),2),round(float(10*lateral[i]),2),flush=True)
   else:print('NO SOLUTION',q.sum(0).min(),flush=True)
  print('elapsed',round(time.time()-t,1),flush=True)
if __name__=='__main__':study(*sys.argv[1:])