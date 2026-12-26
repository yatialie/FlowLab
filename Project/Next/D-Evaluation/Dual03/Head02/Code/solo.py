"""Additional isolated A-only control with a nominal 90 degree pinhole, solely for sensitivity to the shared focal estimate."""
from dual import *
sys.path.insert(0,str(L/'Scripts'))
from evidence import extract
def solo(k):
 src=D/'Original'/(k+'-A.mp4');name=k+'Solo'
 dest=D/'Original'/(name+'-A.mp4')
 if not dest.exists():shutil.copyfile(src,dest)
 assert sha(src)==sha(dest)
 n=int(probe(src)['nb_frames']);target=J/(name+'-A');target.mkdir(exist_ok=True)
 save(I/(name+'.json'),dict(A=sha(src),frames=n,optics={'A':[[1920.,0,1920],[0.,1920.,1080],[0.,0.,1.]]}))
 log=L/'Logs'/(name+'-A.detect.log')
 for tag in ['ahead','return']:
  if not (target/(tag+'.npz')).exists():
   print('FAH',name,tag,utc(),flush=True)
   run([sys.executable,'-B','-u',TOOLS/'detect.py',src,target,tag,'--model','fah','--fov','90','--edge','1920','--enhance']+(['--reverse','--flip'] if tag=='return' else []),TOOLS.parent,log)
  f=np.load(target/(tag+'.npz'));spec=json.loads(str(f['config']))
  assert spec['sha']==sha(src) and spec['fov']==90 and int(f['n'])==n
 if not (target/'cuts.npz').exists():run([sys.executable,'-B',TOOLS/'fusion.py',src,target],TOOLS.parent,log)
 extract(name,'A')
if __name__=='__main__':
 for k in sys.argv[1:]:solo(k)

