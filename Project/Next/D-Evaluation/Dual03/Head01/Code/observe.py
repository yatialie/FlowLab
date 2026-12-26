"""Re-run the same detector on each raw 4K input video. Independent monocular observations."""
from dual import *
def run_observations(k,cam):
 src=D/'Original'/(k+'-'+cam+'.mp4')
 info=load(I/(k+'.json'));assert sha(src)==info[cam]
 target=J/(k+'-'+cam);target.mkdir(exist_ok=True)
 log=L/'Logs'/(k+'-'+cam+'.detect.log')
 for tag in ['ahead','return']:
  if not (target/(tag+'.npz')).exists():
   print('FAH',k,cam,tag,utc(),flush=True)
   run([sys.executable,'-B','-u',TOOLS/'detect.py',src,target,tag,'--model','fah','--fov','110.0','--edge','1920','--enhance']+(['--reverse','--flip'] if tag=='return' else []),TOOLS.parent,log)
  f=np.load(target/(tag+'.npz'));cfg=json.loads(str(f['config']))
  assert cfg['sha']==info[cam] and cfg['fov']==110 and cfg['model']=='fah' and cfg['edge']==1920 and int(f['n'])==info['frames']
  print(k,cam,tag,np.bincount(f['side'],minlength=2),flush=True)
 if not (target/'cuts.npz').exists():run([sys.executable,'-B',TOOLS/'fusion.py',src,target],TOOLS.parent,log)
 print('cuts',np.flatnonzero(np.load(target/'cuts.npz')['cuts']),utc())
if __name__=='__main__':
 for k in sys.argv[1:]or SCENES[1:]:
  for cam in 'AB':run_observations(k,cam)

