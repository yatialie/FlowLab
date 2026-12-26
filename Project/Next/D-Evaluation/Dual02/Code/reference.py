"""B0 fixed raw-input control. No transfer of old fits or fitted skeletons."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[5]/'Hands/LensLab_Dual02/Scripts'))
from dual import *
assert V==0
prev=D.parent.parent/'NightShift-Dual01'
old=L.parent/'LensLab_Dual01'
for k in M:
 meta=load(prev/'Checks'/(k+'-capture.json'))
 assert meta['input']==load(old/'Inputs'/(k+'.json'))
 assert meta['input']['centreBcm']==POS and meta['sameSkeletonBytes']
 assert sha(old/'Render'/('Side'+k)/'poses.bin')==meta['B']['readback']==sha(BASE/'Cases'/(k+'110')/'template.bin')
 assert sha(old/'Tracks'/(k+'-Source.src'))==sha(OLD/'Reference'/(k+'.src'))
 folder=B/('Side'+k);folder.mkdir(exist_ok=True)
 shutil.copy2(old/'Render'/('Side'+k)/'poses.bin',folder/'poses.bin')
 for mode in ['Source','Mono']:shutil.copy2(old/'Tracks'/(k+'-'+mode+'.src'),T)
 for cam in 'AB':
  src=prev/'Original'/(k+'-'+cam+'.mp4')
  assert sha(src)==meta['input'][cam]
  shutil.copy2(src,D/'Original')
  target=J/(k+'-'+cam);target.mkdir(exist_ok=True)
  for tag in ['ahead','return','cuts']:
   raw=old/'Jobs'/(k+'-'+cam)/(tag+'.npz')
   if tag!='cuts':
    assert json.loads(str(np.load(raw)['config']))['sha']==meta['input'][cam]
    if cam=='A':assert sha(raw)==sha(OLD/'Jobs'/(k+'110')/(tag+'.npz'))
   shutil.copy2(raw,target)
 save(I/(k+'.json'),meta['input'])
 save(E/(k+'-capture.json'),dict(meta,reused='Dual01 raw RGB, raw observations and cut flags only'))
 print(k,meta['input']['frames'],'archived raw inputs verified')
