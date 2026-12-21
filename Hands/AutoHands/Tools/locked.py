"""Local research test driver. Record the inference digest before each job, never open reference labels."""
from stages import *
import hashlib,json,datetime,time
def signature(path):
 checksum=hashlib.sha256()
 with path.open('rb') as f:
  for part in iter(lambda:f.read(1048576),b''):checksum.update(part)
 return checksum.hexdigest()
def lockedpaths():
 return [R/'Tools'/(k+'.py') for k in ('detect','passes','stages','camera','lens','epipolar','fusion','joints')]+[R/'Assets/align.npz']
def version():
 return {str(k.relative_to(R)):signature(k) for k in lockedpaths()}
stamp=lambda:datetime.datetime.now(datetime.timezone.utc).isoformat()
if __name__=='__main__':
 state=R/'Check'/'locked.json'
 if not state.exists():
  state.write_text(json.dumps(dict(lockTime=stamp(),files=version(),development=['Tiles','Staple'],held=sys.argv[1:]),indent=2))
 locked=json.loads(state.read_text())['files']
 for case in sys.argv[1:]:
  src=R/'Data'/(case+'.mp4');dst=R/'Runs'/case
  dst.mkdir(exist_ok=True,parents=True)
  assert version()==locked
  print('START',case,stamp())
  meta=dict(start=stamp(),input=signature(src),locked=signature(state))
  begin=time.perf_counter()
  with (R/'Logs'/('sealed_'+case+'.log')).open('w',encoding='utf8') as f:
   for cmd in (['passes',src,dst,'--baseline'],['fusion',src,dst],['joints',dst]):
    sp.run([sys.executable,'-u',str(R/'Tools'/(cmd[0]+'.py')),*map(str,cmd[1:])],stdout=f,stderr=sp.STDOUT,check=True,cwd=R)
    print('STAGE',case,cmd[0],round(time.perf_counter()-begin,2))
  assert version()==locked
  meta.update(finished=stamp(),output={p.name:signature(p) for p in dst.glob('*.npz')})
  (dst/'sealed.json').write_text(json.dumps(meta,indent=2))
  print('SEALED',case,stamp())