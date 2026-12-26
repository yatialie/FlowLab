"""Fit the four hand controls. The only camera relation passed to fusion is the image fit."""
import os,sys
os.environ['CUDA_VISIBLE_DEVICES']='-1'
from dual import *
sys.path.insert(0,str(L/'Scripts'))
from recover import fit,torch,device
from evidence import extract
from bind import rebind
torch.set_num_threads(1)
MODES=('A','B','Static','Dynamic')
def local(k,cam):
 folder=J/(k+'-'+cam)
 extract(k,cam)
 f=folder/'rays.npz'
 r=dict(np.load(f))
 assert str(r['rgb'])==load(I/(k+'.json'))[cam]
 assert list(r['files'])==[sha(folder/(tag+'.npz'))for tag in ['ahead','return']]
 assert np.array_equal(r['center'],np.zeros(3))and np.array_equal(r['R'],np.eye(3))
 r['center']=np.zeros((len(r['x']),3))
 return r
def transform_b(b,h):
 # Column convention: B = R*A + t. Convert B points, B origin and B rays to A's moving frame.
 ok=np.isfinite(h).all((1,2))
 good=h.copy();good[~ok]=np.eye(4)
 r=good[:,:3,:3];t=good[:,:3,3]
 def rotate(x):return np.einsum('n...j,nji->n...i',x,r)
 z=b.copy()
 z['center']=rotate(-t)
 z['x']=rotate(b['x']-t[:,None,None,:])
 z['rays']=rotate(b['rays'])
 for name in ['q','obs','weights']:
  z[name]=z[name].copy();z[name][~ok]=0
 return z,ok
def output(k,mode,solution,inputs,camfile):
 folder=J/(k+'-'+mode+'-fit');folder.mkdir(exist_ok=True)
 # rebind indexes the method field, no path overlap with input A or B.
 p=folder/'solution.npz'
 np.savez_compressed(p,xyz=solution['xyz'],direct=solution['direct'],valid=solution['valid'])
 spec=dict(solution=sha(p),observations={tag:sha(J/(k+'-'+tag)/'rays.npz')for tag in inputs},
           transforms=sha(camfile)if camfile else None,device=device)
 save(folder/'receipt.json',spec)
 track=rebind(k,mode+'-fit')
 spec['track']=sha(track)
 return spec
def solve(k):
 a=local(k,'A')
 single=fit([a])
 records={'A':output(k,'A',single,'A',None)}
 b=local(k,'B');only=fit([b])
 # Separately retain B in its own camera frame before any coordinate conversion.
 np.savez_compressed(J/(k+'-B-native.npz'),xyz=only['xyz'],valid=only['valid'],direct=only['direct'])
 f=E/f'{k}-3840-calibration.npz'
 assert sha(f)==load(f.with_suffix('.json'))['output']
 cam=dict(np.load(f))
 dyn,good=transform_b(b,cam['hybrid'])
 r=only.copy()
 r['xyz']=transform_b(dict(b,x=only['xyz']),cam['hybrid'])[0]['x']
 r['valid']=only['valid']&good[:,None]
 r['direct']=only['direct']&good[None,:,None]
 records['B']=output(k,'B',r,'B',f)
 for mode,tag in [('Static','static'),('Dynamic','hybrid')]:
  print('FUSION',k,mode,device,utc(),flush=True)
  z,ok=transform_b(b,cam[tag])
  both=fit([a,z])
  # Suppress B on missing extrinsics; replace the entire rejected frame with the locked A estimate.
  for key in ['valid','xyz']:both[key][~ok]=single[key][~ok]
  both['direct'][0,~ok]=single['direct'][0,~ok];both['direct'][1,~ok]=False
  assert np.array_equal(both['xyz'][~ok],single['xyz'][~ok])
  records[mode]=output(k,mode,both,'AB',f)
 save(E/(k+'-fit.json'),dict(results=records,script=sha(Path(__file__)),derived={name:sha(L/'Scripts'/name)for name in ('evidence.py','recover.py','bind.py')},weights=sha(TOOLS.parent.parent/'weights/fah/model.pt'),model=sha(Q/'neutral.json'),length=sha(Q/'lengths.json')))
 print('FIT LOCK',k,utc(),flush=True)
if __name__=='__main__':
 assert device=='cpu'
 for k in sys.argv[1:]or SCENES[1:]:solve(k)

