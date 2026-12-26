"""Evaluate the frozen Motion Fidelity engine with Game01 RGB only and new job storage."""
import os,sys,json,hashlib,subprocess as sp,time,traceback
from pathlib import Path
base=Path(__file__).resolve().parents[1]
lib=base.with_name('Game01')/'Library'
target=base/'Reference/Game01Old'
mf=Path(os.environ.get('MF_PROJECT','C:/agent/MotionFidelity')).resolve()
os.environ['MOTION_FIDELITY_JOBS']=str(target/'jobs')
os.environ['MOTION_BLENDER']=str(mf/'tools/blender-4.2.0-windows-x64/blender.exe')
sys.path.insert(0,str(mf))
from motionfidelity import VERSION,capture,media,store
assert VERSION=='0.4.0-preview.8'
def run():
 for c in json.loads((lib/'library.json').read_text(encoding='utf8'))['cases']:
  k=c['id']
  if c['view']!='body' or (sys.argv[1:] and k not in sys.argv[1:]):continue
  x=target/k;x.mkdir()
  f=lib/k/'rgb.mp4'
  assert store.digest(f)==c['proof']['rgb']
  t=time.perf_counter()
  print('start',k,flush=True)
  data={'id':k,'version':VERSION,'inputHash':store.digest(f),'frames':c['frames'],'stage':'capture'}
  try:
   rec=capture.analyze(str(f),precision='fp16',device='cuda',load='auto')
   assert not rec.get('cache_hit') and not rec.get('observations_reused')
   assert rec['frames']==c['frames'] and rec['sha256']==data['inputHash']
   data.update(job=rec['job'],stage='bake',captureSeconds=round(time.perf_counter()-t,3),pose=rec.get('pose_providers'))
   result=Path(media.export(rec['job'],0)['folder'])
   movie=store.read(result/'review.json')
   times=movie['frame_times_s']
   assert len(times)==c['frames'] and max(abs(a-i/30) for i,a in enumerate(times))<1e-4
   data.update(export=result.relative_to(target).as_posix(),stage='retarget')
   with (x/'retarget.log').open('wb') as log:
    sp.run(['node',str(mf/'desktop/export-ue.mjs'),str(result/'grounded.fbx'),'Manny',str(x/'Manny.json')],check=True,stdout=log,stderr=sp.STDOUT,creationflags=sp.CREATE_NO_WINDOW,cwd=target)
   pkg=store.read(x/'Manny.json')
   assert pkg['source_sha256']==store.digest(result/'grounded.fbx') and pkg['frames']/pkg['rate']+1.e-6>=times[-1]
   data.update(stage='ok',trackHash=store.digest(x/'Manny.json'),sourceHash=pkg['source_sha256'],fps=pkg['rate'],unavailable=movie['source'].get('unavailable',[]))
  except Exception as ex:
   (x/'error.txt').write_text(traceback.format_exc(),encoding='utf8')
   data.update(error=str(ex)[:500])
  data['elapsed']=round(time.perf_counter()-t,3)
  store.write(x/'result.json',data)
  print(k,data['stage'],data.get('error',''),data['elapsed'],flush=True)
  if data['stage'] in ['bake','retarget'] and data.get('error'):raise RuntimeError('Inspect '+str(x/'error.txt'))
if __name__=='__main__':run()
