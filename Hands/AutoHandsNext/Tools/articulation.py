"""AutoHands 7 post-recognition stage. General rigid contact solver for both game and real footage."""
from pathlib import Path
import numpy as np,json,shutil,sys
from production import step,select,export as export_base,copy_stage
def between(work,key):
 return json.loads((Path(work)/(key+'-between.json')).read_text())
def crossed(work,key):
 return any(pair>=56 for i,t,pair,c in between(work,key)['intersections'])
def measure(work,key):step('subcheck',4,Path(work)/(key+'.npz'))
def choose(work,key='final'):
 work=Path(work)
 if crossed(work,key):
  step('rigid',work,key,'clear')
  measure(work,'clear');key='clear'
 return finish(work,key)
def finish(work,key):
 work=Path(work)
 if crossed(work,key):
  step('depth',work,key,'depth')
  measure(work,'depth')
 else:copy_stage(work,key,'depth')
 if crossed(work,'depth'):
  step('ordering',work,'depth','ordered')
  measure(work,'ordered');key='ordered'
 else:key='depth'
 if crossed(work,key):
  step('rigid',work,key,'delivery')
  measure(work,'delivery')
 else:copy_stage(work,key,'delivery')
 return work
def adopt(work):
 work=Path(work)
 # Only wholly rigid offsets are legal. Cuts, finger angles, validity and image inputs stay the same.
 with np.load(work/'continuous.npz') as after, np.load(work/'delivery.npz') as before:
  for field in ('angles','Q','image','target','valid','obs','digitDelta','cuts'):
   if not np.array_equal(before[field],after[field],equal_nan=True):raise ValueError(field)
  diff=after['kps']-before['kps']
  assert np.max(abs(diff-diff[:,:,:1]))<.0001
  assert np.max(abs(diff[before['valid'].all(1)]),initial=0)<.0001
 copy_stage(work,'delivery','prerelease')
 new=between(work,'continuous')['intersections']
 oldset=set((int(a),float(t),int(z)) for a,t,z,k in between(work,'delivery')['intersections'])
 # Never introduce a new collision in any previously measured pose.
 for a,t,z,k in new:
  if round(t*4)==t*4 and (a,t,z) not in oldset:
   print('ROLLBACK: new collision before handoff, preserving previous path',flush=True)
   return
 copy_stage(work,'continuous','delivery')
 if crossed(work,'delivery'):
  step('rigid',work,'delivery','dense')
  step('subcheck',8,work/'dense.npz')
  if len(between(work,'dense')['intersections'])<len(new):copy_stage(work,'dense','delivery')
def fade(work):
 work=Path(work)
 if not crossed(work,'final'):return
 step('release_contact',work,'delivery','continuous')
 step('subcheck',8,work/'continuous.npz')
 adopt(work)
def solve(video,work):
 work=Path(work)
 with np.load(work/'fusion.npz')as d:
  if not d['valid'].any():raise ValueError('没有可稳定播放的手部轨迹。保留候选供检查。')
 step('sleeve',video,work);step('solve',work,'motion')
 step('separate',work,'motion','play')
 step('stabilize',work);measure(work,'final');choose(work);fade(work)
def export(work,folder,label,blend=True,fbx=True):
 export_base(work,folder,label,blend,fbx)
 for name in ('clear-rigid.json','delivery-rigid.json','dense-rigid.json','releases.json'):
  if (Path(work)/name).exists():shutil.copyfile(Path(work)/name,Path(folder)/name)
def start(video,root,folder,label,blend=True,fbx=True):
 work=select(video,root)
 solve(video,work);export(work,folder,label,blend,fbx);return work
if __name__=='__main__':
 cmd=sys.argv[1]
 if cmd=='choose':choose(sys.argv[2]);fade(sys.argv[2])
 elif cmd=='adopt':adopt(sys.argv[2])
 elif cmd=='finish':finish(sys.argv[2],sys.argv[3])
 elif cmd=='solve':solve(*sys.argv[2:])
 elif cmd=='export':export(*sys.argv[2:])
 else:raise ValueError(cmd)