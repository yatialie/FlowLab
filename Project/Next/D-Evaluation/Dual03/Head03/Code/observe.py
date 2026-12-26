"""Independent, hash-checked FAH measurements. Index VFR phone images by frame number, keep sensor time separately."""
from dual import *
def measure(k,cam,src,fov):
 meta=probe(src);n=int(meta['nb_frames'])
 name=k+'-'+cam;folder=J/name;folder.mkdir(exist_ok=True)
 log=L/'Logs'/(name+'.detect.log')
 inp=src
 fov=round(float(fov),5)
 sig=dict(rgb=sha(src),frames=n,fov=fov,engine=sha(TOOLS/'detect.py'))
 marker=folder/'source.json'
 if marker.exists():assert load(marker)==sig
 else:save(marker,sig)
 if k not in SCENES:
  # Constant-rate, lossless decoded-pixel copy for indexed reverse access. NEVER used as a clock.
  inp=folder/'sequential.mp4'
  if not inp.exists():
   run(['ffmpeg','-v','error','-nostdin','-y','-noautorotate','-i',src,'-map','0:v:0','-filter_threads','3','-vf','settb=expr=1/60,setpts=N','-enc_time_base','1:60','-fps_mode','passthrough','-frames:v',n,'-an','-c:v','libx264','-preset','ultrafast','-crf','0','-g','12','-pix_fmt','yuvj420p','-color_range','pc','-threads','5',inp])
  v=cv2.VideoCapture(str(inp))
  assert round(v.get(7))==n,(v.get(7),n)
  source=cv2.VideoCapture(str(src));source.set(cv2.CAP_PROP_ORIENTATION_AUTO,0)
  peak=0
  for i in range(n):
   x,a=source.read();y,b=v.read();assert x and y and a.shape==b.shape
   peak=max(peak,int(cv2.absdiff(a,b).max()))
  source.release();v.release();print('ordinal copy max abs',peak,flush=True)
  assert peak<3
 for tag in ['ahead','return']:
  if not (folder/(tag+'.npz')).exists():
   print('FAH',name,tag,utc(),flush=True)
   if k not in SCENES and tag=='return':run([sys.executable,'-B','-u',S/'reverse.py',inp,folder,fov],TOOLS.parent,log)
   else:run([sys.executable,'-B','-u',TOOLS/'detect.py',inp,folder,tag,'--model','fah','--fov',fov,'--edge','1920','--enhance']+(['--reverse','--flip']if tag=='return'else []),TOOLS.parent,log)
  obs=np.load(folder/(tag+'.npz'));cfg=json.loads(str(obs['config']))
  assert cfg['sha']==sha(inp) and cfg['fov']==fov and int(obs['n'])==n
  print(name,tag,n,np.bincount(obs['side'],minlength=2),flush=True)
 if not (folder/'cuts.npz').exists():run([sys.executable,'-B',TOOLS/'fusion.py',inp,folder],TOOLS.parent,log)
 print('cuts',np.flatnonzero(np.load(folder/'cuts.npz')['cuts']),utc(),flush=True)
 save(folder/'ready.json',dict(**sig,detectorInput=sha(inp),files={x:sha(folder/(x+'.npz')) for x in ('ahead','return','cuts')}))
if __name__=='__main__':
 for k in sys.argv[1:]:
  if k in SCENES:
   for cam,fov in [('A',74.),('B',86.)]:measure(k,cam,D/'Original'/(k+'-'+cam+'.mp4'),fov)
  else:
   data=L/'Recordings'/k
   value=np.load(data/'timing.npz')
   measure(k,'A',data/load(data/'source.json')['inputFile'],np.degrees(2*np.arctan(int(value['width'])/2/np.median(value['K'][:,0,0]))))

