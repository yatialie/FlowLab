"""Run the same contact refinement and the packaged game at full resolution, with a separate output root."""
from games import *
from articulation import adopt,export
from compare_rigid import compare
from concurrent.futures import ThreadPoolExecutor
from record import available
import numpy as np,sys
T=R/'Revision';V=T/'Clips';G=T/'Viewport';A=T/'Checks'
def pathset(k):
 base=R/'Runs'/k/'Selected';d=base/'Rechecked';src=R/'Data'/(k+'.mp4')
 prev=next(p for p in [base/'Tracked',base/'Playback'] if (p/'delivery.npz').exists())
 return d,prev,T/'Cases'/k,src
def prepare(k):
 A.mkdir(exist_ok=True,parents=True);V.mkdir(exist_ok=True,parents=True)
 d,old,dest,src=pathset(k)
 # Detector hashes must match before a new pose can enter a clip.
 for name in ('motion.npz','fusion.npz','final.npz','final-between.json'):
  assert sha(d/name)==sha(old/name),name
 if not (d/'prerelease.npz').exists():adopt(d)
 rows=[old/'delivery.npz',d/'final.npz',d/'prerelease.npz',d/'delivery.npz']
 if (old/'closure.npz').exists():rows.insert(1,old/'closure.npz')
 out=compare(rows,A/(k+'-motion-options.json'))
 stats=getdata(d/'delivery-between.json')
 assert len(stats['samples'])==8
 assert not stats['intersections'],(k,stats['samples'])
 export(d,dest,k)
 prev=dict(np.load(R/'Runs'/k/'Final/Hands.npz'))
 new=dict(np.load(dest/'Hands.npz'))
 for field in prev:
  if field=='review':continue
  assert np.array_equal(prev[field],new[field],equal_nan=True),field
 print('VALIDATED',k,'same tracks and angles',flush=True)
def getdata(file):return json.loads(Path(file).read_text(encoding='utf8'))
def shoot(k):
 d,old,dest,src=pathset(k)
 capture(d,dest/(k+'.ahp'),G,k,'delivery',2560)
 print('RENDERED',k,flush=True)
def make(k):
 d,old,dest,src=pathset(k)
 receipt=getdata(G/(k+'-proof.json'))
 assert sha(dest/(k+'.ahp'))==receipt['capture']['file'] and sha(PLAYER)==receipt['capture']['app']
 encode(src,G/k,V,k,titles[k]+'   /   60 fps',available(),1920,dest/'Hands.npz')
 print('ENCODED',k,flush=True)
def verify_clip(k):
 d,old,dest,src=pathset(k)
 verify(src,G/k,V,k)
 audit(k,'delivery',d,G/k,A)
 copy2(G/k/'poses.bin',dest/'UE-pose.bin')
 for name in [k+'-proof.json',k+'-luma.csv']:copy2(G/name,A/name)
 copy2(V/(k+'-sync.json'),A/(k+'-sync.json'))
 collect(k)
def collect(k):
 d,old,dest,src=pathset(k)
 assert getdata(A/(k+'-sync.json'))['fullDecode'] and getdata(A/(k+'-proof.json'))['pose']['allFrames']
 cmd='@echo off\r\nstart "" "%~dp0..\\..\\Windows\\NightShift.exe" -Take='+k+' -LoopReel -Info -windowed -ResX=1600 -ResY=900 -NoSplash -NoScreenMessages\r\n'
 (dest/'Play.cmd').write_bytes(cmd.encode('ascii'))
 for f in ('clear-between.json','depth-between.json','ordered-between.json','releases.json','clear-rigid.json','delivery-rigid.json','dense-rigid.json'):
  if (d/f).exists():copy2(d/f,A/(k+'-'+f))
 print('DECODED AND SYNCHRONIZED',k,flush=True)
if __name__=='__main__':
 if sys.argv[1]=='record':
  with ThreadPoolExecutor(2) as ex:
   shoot('Arcade')
   lab=ex.submit(shoot,'Lab')
   make('Arcade')
   a=ex.submit(verify_clip,'Arcade')
   lab.result();make('Lab');a.result();verify_clip('Lab')
  print('COMPLETE',flush=True)
 else:
  for k in sys.argv[2:]:dict(prepare=prepare,shoot=shoot,make=make,verify=verify_clip,collect=collect)[sys.argv[1]](k)