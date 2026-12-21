"""Repeat every new contact decision and export from the pre-contact-pass poses under neutral keys.
Video identifiers, annotation files and any previously chosen offsets are not supplied to the solver.
This is a regression of the final mesh stage, not a repeat of the GPU detections.
"""
from stages import R,step
from record import sha
from articulation import choose,fade
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile,shutil,time,sys,json,numpy as np
def repeat(k,leaf):
 base=R/'Runs'/k/'Selected'/leaf
 end=R/'Runs'/k/'Selected/Rechecked'
 published=R/'Revision/Cases'/k
 t=time.time()
 with tempfile.TemporaryDirectory(dir=R/'Check',prefix='Autotest-')as tmp:
  dest=Path(tmp);log={}
  for file in ('motion.npz','fusion.npz','optics.json','final.npz','final-between.json'):
   shutil.copyfile(base/file,dest/file);log[file]=sha(dest/file)
  choose(dest);fade(dest)
  step('quality',dest,'delivery','Repeat',dest/'Export')
  a=dict(np.load(dest/'delivery.npz'));b=dict(np.load(end/'delivery.npz'))
  keys=['valid','obs','P','Q','kps','angles','handDelta','digitDelta','intersections']
  equal={key:bool(np.array_equal(a[key],b[key],equal_nan=True))for key in keys}
  summary=json.loads((dest/'delivery-between.json').read_text())
  expected=sha(published/(k+'.ahp'));actual=sha(dest/'Export/Repeat.ahp')
  res=dict(scope='From initial mesh pass to contact search, depth, release, eight samples per interval, runtime export. No frame-specific files or names.',inputHashes=log,identicalArrays=equal,intersections=len(summary['intersections']),frames=len(a['Q']),exportSha256=actual,expected=expected,exact=expected==actual,elapsed=time.time()-t)
  (R/'Check'/(k+'-determinism.json')).write_text(json.dumps(res,indent=2))
  assert expected==actual and all(equal.values()),res
  print('BIT IDENTICAL',actual,len(a['P']),flush=True)
if __name__=='__main__':
 with ThreadPoolExecutor(2) as ex:
  jobs=[ex.submit(repeat,k,leaf)for k,leaf in [('Arcade','Playback'),('Lab','Tracked')]]
  for f in jobs:f.result()
 print('EXACT REPLAY',flush=True)