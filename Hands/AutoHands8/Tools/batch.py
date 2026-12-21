"""Freeze geometry too, before any holdout scoring. Only consume sealed detection products."""
from locked import *
from post import retarget
def model():
 paths=[R/'Tools'/(k+'.py')for k in 'sleeve solve separate surface stream volumes skincheck subcheck quality blender post'.split()]
 paths+=[R/'Assets'/k for k in ['fine.npz','template.npz','nails.npz','elastic.npy','surface.json','Elastic.blend']]
 paths+=[R/'Build/skincheck.dll',R/'Tools/skincheck.cpp']
 return {str(p.relative_to(R)):signature(p) for p in paths}
def check_seal(case):
 d=R/'Runs'/case
 state=R/'Check'/'locked.json';a=json.loads(state.read_text())
 assert a['files']==version()
 if case not in a['held']:raise ValueError(case)
 rec=json.loads((d/'sealed.json').read_text())
 assert rec['locked']==signature(state) and rec['input']==signature(R/'Data'/(case+'.mp4'))
 for k,v in rec['output'].items():assert signature(d/k)==v,k
def process(cases):
 frozen=R/'Check/geometry.json'
 if not frozen.exists():frozen.write_text(json.dumps(dict(locked=stamp(),files=model()),indent=2))
 hashes=json.loads(frozen.read_text())['files']
 for name in cases:
  check_seal(name)
  assert hashes==model()
  d=R/'Runs'/name;video=R/'Data'/(name+'.mp4')
  t=time.perf_counter()
  print('POST',name,stamp(),flush=True)
  step('post',video,d,d/'Export',name,'--fbx')
  assert hashes==model()
  outputs={a.name:signature(a) for a in (d/'Export').glob('*') if a.is_file()}
  (d/'render_state.json').write_text(json.dumps(dict(software=signature(frozen),finished=stamp(),seconds=time.perf_counter()-t,outputs=outputs),indent=1))
  print('READY',name,stamp(),flush=True)
if __name__=='__main__':process(sys.argv[1:])