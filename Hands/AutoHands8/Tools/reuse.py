from rescue import *
from seal2 import seal
def no_change(key):
 base=R/'Runs'/key;video=R/'Bench/unseen'/(key+'.mp4')
 if not video.exists():video=R/'Data'/(key+'.mp4')
 candidate=ingest(video,base)
 a,b=[np.load(z/'fusion.npz') for z in (base,candidate)]
 if all(np.array_equal(a[k],b[k],equal_nan=True) for k in ('xyz','uv','obs','valid','risk','fingers','touch')):
  for sub in ('Motion','Active'):
   (candidate/sub).mkdir(exist_ok=True)
   old=dict(np.load(base/sub/'fusion.npz'));old['rescue']=b['rescue']
   np.savez(candidate/sub/'fusion.npz',**old)
   shutil.copy2(base/'optics.json',candidate/sub/'optics.json')
  print('Use exact cached prediction, no difference',key)
 else:
  step('reconstruct',candidate);step('continuity',video,candidate)
if __name__=='__main__':
 seal()
 for k in sys.argv[1:]:no_change(k)