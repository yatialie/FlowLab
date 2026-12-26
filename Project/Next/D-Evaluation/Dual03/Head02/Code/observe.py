"""Raw per-video hand detections. Focal lengths from blind visual reconstruction only."""
from dual import *
def observe(k):
 folder=J/k
 cfg=load(folder/'blind.json');track=load(folder/'tracks.json')
 assert cfg['output']==sha(folder/'blind.npz')
 if cfg['status']!='ok':
  print('no accepted pose, omit 3D fusion',k);return
 data=np.load(folder/'blind.npz')
 cal=dict(frames=len(data['h']),optics={},estimatedHFOV={},source=cfg['output'])
 for i,cam in enumerate('AB'):
  src=D/'Original'/(k+'-'+cam+'.mp4')
  assert sha(src)==track['cfg'][cam]
  cal[cam]=sha(src)
  f=float(2*data['focal'][i]);hfov=round(float(np.degrees(2*np.arctan(1920/f))),5)
  cal['optics'][cam]=[[f,0.,1920.],[0.,f,1080.],[0.,0.,1.]]
  cal['estimatedHFOV'][cam]=hfov
  target=J/(k+'-'+cam);target.mkdir(exist_ok=True)
  log=L/'Logs'/(k+'-'+cam+'.detect.log')
  for tag in ['ahead','return']:
   if not (target/(tag+'.npz')).exists():
    print('FAH',k,cam,hfov,tag,utc(),flush=True)
    run([sys.executable,'-B','-u',TOOLS/'detect.py',src,target,tag,'--model','fah','--fov',hfov,'--edge','1920','--enhance']+(['--reverse','--flip'] if tag=='return' else []),TOOLS.parent,log)
   obs=np.load(target/(tag+'.npz'));spec=json.loads(str(obs['config']))
   assert spec['sha']==cal[cam] and abs(spec['fov']-hfov)<.002 and spec['model']=='fah' and spec['edge']==1920 and int(obs['n'])==cal['frames'],(spec,hfov)
   print(k,cam,tag,np.bincount(obs['side'],minlength=2),flush=True)
  if not (target/'cuts.npz').exists():run([sys.executable,'-B',TOOLS/'fusion.py',src,target],TOOLS.parent,log)
  print('cuts',np.flatnonzero(np.load(target/'cuts.npz')['cuts']),utc())
 save(I/(k+'.json'),cal)
if __name__=='__main__':
 for k in sys.argv[1:]:observe(k)

