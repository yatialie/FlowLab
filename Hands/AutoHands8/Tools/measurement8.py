"""The single RGB measurement entry for both desktop processing and the old-video retest."""
from pathlib import Path
import json,os,sys,time,shutil,numpy as np,subprocess as sp
from stages import step,R
from guard import apply as disambiguate
from observe import votes
from rescue import ingest
from production import select
from record import sha,probe
def console(progress,message):print(f'@@ {progress:.3f} {message}',flush=True)
def measure(video,d,quality='full',fov=None,baseline=False,event=console):
 video=Path(video).resolve();d=Path(d).resolve();d.mkdir(exist_ok=True,parents=True)
 start=time.time();key=sha(video);signature=d/'input-rgb.json'
 params=dict(sha256=key,quality=quality,cameraOverride=fov)
 if signature.exists():
  assert json.loads(signature.read_text())==params,'Video or options changed'
 else:signature.write_text(json.dumps(params))
 if quality=='full' and not (R.parent/'weights/fah/model.pt').exists():raise FileNotFoundError('FAH-L 权重缺失，可选轻量模式')
 if baseline:step('detect',video,d,'base')
 event(.045,'从多帧估算镜头视角')
 if fov is None:
  try:step('lens',video,d)
  except sp.CalledProcessError:
   event(.06,'多帧求解失败，改用单帧多次估计')
   try:
    step('camera',video,d)
    alt=json.loads((d/'camera.json').read_text());alt['uncertain']=True
   except sp.CalledProcessError:
    event(.065,'没有可靠的镜头参数，使用 85° 并标记复查')
    alt={'fov':85.,'uncertain':True,'method':'fixed fallback'}
   (d/'optics.json').write_text(json.dumps(alt))
  camera=json.loads((d/'optics.json').read_text())
  if camera.get('rangeDeg',0)>11 and camera.get('geometry',{}).get('votes',0)<3:
   event(.063,'相机平移证据不足，独立复核焦距')
   try:
    step('camera',video,d)
    alt=json.loads((d/'camera.json').read_text())
    alt.update(uncertain=True,low_parallax=True,multiscale=camera['samples'])
    (d/'optics.json').write_text(json.dumps(alt))
   except sp.CalledProcessError:pass
  fov=json.loads((d/'optics.json').read_text())['fov']
 else:
  (d/'optics.json').write_text(json.dumps(dict(fov=float(fov),method='specified',uncertain=False)))
 if not 10.<=float(fov)<=155:raise ValueError('视角必须在 10 至 155 度之间')
 if baseline:step('detect',video,d,'camera','--fov',str(fov))
 args=['--model','fah' if quality=='full' else 'fah-s','--fov',str(fov),'--edge','1920','--enhance']
 event(.09,'正向识别左右手和接触概率')
 step('detect',video,d,'ahead',*args)
 event(.34,'反向追踪遮挡和短时漏检')
 step('detect',video,d,'return',*args,'--reverse','--flip')
 event(.585,'合并双向证据，检查镜头切换')
 step('fusion',video,d);disambiguate(d);votes(d)
 event(.59,'检查光照和暗部轨迹')
 selected=ingest(video,d,quality)
 event(.604,'按手型还原指节，检查图像运动和遮挡')
 step('reconstruct',selected);step('continuity',video,selected)
 event(.61,'复核快速移动、出画和短时中断')
 accepted=select(video,selected)
 for prev,name in [(d/'fusion.npz','initial.npz'),(selected/'fusion.npz','raw.npz'),(selected/'Active/fusion.npz','prior.npz'),(accepted/'fusion.npz','observations.npz')]:
  shutil.copyfile(prev,d/name)
 record=dict(**params,seconds=time.time()-start,stream=sha(d/'observations.npz'),camera=json.loads((d/'optics.json').read_text(encoding='utf8'))['fov'],fps=float(np.load(d/'observations.npz')['fps']))
 (d/'measured.json').write_text(json.dumps(record,indent=2))
 print('FROM RGB',d,record,flush=True)
 return accepted
def initial(root,k):
 d=root/k;video=R/'Data'/(k+'.mp4')
 measure(video,d)
if __name__=='__main__':
 for k in sys.argv[1:]:initial(R/'Full',k)
