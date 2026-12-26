"""Dual03 R01 perturbation test: CPU, no UE truth read at fit time. Disjoint output for every run."""
from pathlib import Path
import sys,os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
sys.path.insert(0,str(Path(__file__).resolve().parents[5]/'Hands/LensLab_Dual02/Scripts'))
from recover import *
torch.set_num_threads(1)
assert device=='cpu'
out=D.parent/'Checks'/'Stress'/keyV
out.mkdir(parents=True,exist_ok=True)
calfile=D.parent/'Checks/calibration.json'
def recenter(r,center,rotation):
 # Undo the storage coordinate convention before applying the test extrinsics.
 rs=r.copy()
 rs['center']=np.asarray(center)
 rs['R']=np.asarray(rotation)
 rs['x']=(r['x']-r['center'])@r['R'].T@rs['R']+rs['center']
 rs['rays']=r['rays']@r['R'].T@rs['R']
 u=np.concatenate([(r['uv']-[1920.,1080.])/kf(),np.ones_like(r['uv'][...,:1])],-1)
 assert abs(rs['rays']-unit(u)@rs['R']).max()<1.e-6
 return rs
def remap(r,idx):
 good=(idx>=0)&(idx<len(r['q']))
 z=r.copy()
 for name in ('x','rays','q','obs','weights','uv'):
  z[name]=r[name][idx.clip(0,len(r[name])-1)]
 for name in ('q','obs','weights'): z[name][~good]=0
 return z
def read(k,cam):
 f=J/(k+'-'+cam)
 r=dict(np.load(f/'rays.npz'))
 assert r['rgb']==load(I/(k+'.json'))[cam]
 assert list(r['files'])==[sha(f/(tag+'.npz')) for tag in ['ahead','return']]
 return r
def test(k):
 a=read(k,'A');b=read(k,'B')
 n=len(a['obs']);t=np.arange(n)
 c=load(calfile)['results'][keyV]
 inputs={'A':[a],'nominal':[a,b]}
 for tag in ['knownK','fitK','scale105']:
  inputs[tag]=[a,recenter(b,c[tag]['center'],c[tag]['R'])]
 if V==0:
  for shift in [-4,-2,-1,1,2,4]:
   inputs[f't{shift:+}']=[a,remap(b,t+shift)]
  for deg in [1,3,5,10]:
   inputs['yaw'+str(deg)]=[a,recenter(b,b['center'],Rot.from_euler('y',deg,degrees=True).as_matrix()@b['R'])]
  inputs['dx20']=[a,recenter(b,b['center']+[2.,0.,0.],b['R'])]
  inputs['drift4']=[a,remap(b,t+np.rint(4*t/(n-1)).astype(int))]
  inputs['drop']=[a,remap(b,np.where((t>=n//4)&(t<n//4+12),-1,t))]
  inputs['wrong']=[a,remap(read(next(clip for clip in M if clip!=k),'B'),t)]
  inputs['disconnect']=[a]
  idx=t.copy();idx[::2]=t[1::2];idx[1::2]=t[::2]
  inputs['unordered']=[a,remap(b,idx)]
 for tag,rows in inputs.items():
  fn=out/(k+'-'+tag+'.npz')
  stamp=dict(script=sha(Path(__file__)),solver=sha(S/'recover.py'),source=[str(r['rgb'])for r in rows],rays=[sha(J/(clip+'-'+cam)/'rays.npz')for clip in M for cam in 'AB'],calibration=sha(calfile),version=torch.__version__)
  if fn.exists():
   assert load(fn.with_suffix('.json'))==dict(stamp,output=sha(fn))
   continue
  start=time.monotonic()
  z=fit(rows)
  np.savez_compressed(fn,**z)
  save(fn.with_suffix('.json'),dict(stamp,output=sha(fn)))
  print(k,tag,'elapsed',round(time.monotonic()-start,2),utc(),flush=True)
 if V==0:
  for key in ['valid','xyz','direct']:assert np.array_equal(np.load(out/(k+'-disconnect.npz'))[key],np.load(out/(k+'-A.npz'))[key])
if __name__=='__main__':
 for clip in M:test(clip)

